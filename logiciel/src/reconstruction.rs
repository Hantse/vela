//! File d'attente d'un seul travail, conservée en mémoire. Seul le PLY terminé est publié.
use crate::{ApiError, Code, Shared, archive, error};
use axum::{
    Extension, Json, Router,
    body::Body,
    extract::{Path, State},
    http::{HeaderMap, header},
    routing::{get, post},
};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    env, fs,
    path::PathBuf,
    sync::{Arc, Mutex, MutexGuard},
    time::{Duration, Instant},
};
use subtle::ConstantTimeEq;
use tokio::io::AsyncWriteExt;
use tokio_stream::StreamExt;

type Queue = Arc<Broker>;
const MAX_MESH: u64 = 256 * 1024 * 1024;
const STALE: Duration = Duration::from_secs(120);

struct Broker {
    token: Option<String>,
    job: Mutex<Job>,
}
#[derive(Default)]
struct Job {
    id: String,
    count: u32,
    lease: String,
    state: &'static str,
    progress: u8,
    message: &'static str,
    seen: Option<Instant>,
    heartbeat: Option<Instant>,
}

impl Job {
    fn active(&self) -> bool {
        matches!(self.state, "queued" | "running")
    }
    fn fail(&mut self, reason: &'static str) {
        self.state = "error";
        self.message = reason;
        self.lease.clear();
    }
    fn check(&mut self, headers: &HeaderMap) -> Result<(), ApiError> {
        if self.state != "running"
            || headers
                .get("x-vela-job")
                .is_none_or(|v| v.as_bytes() != self.lease.as_bytes())
        {
            return Err(error(Code::CONFLICT, "Travail expiré ou annulé."));
        }
        let now = Instant::now();
        self.heartbeat = Some(now);
        self.seen = Some(now);
        Ok(())
    }
}
impl Broker {
    fn lock(&self) -> MutexGuard<'_, Job> {
        let mut j = self.job.lock().unwrap_or_else(|e| e.into_inner());
        if j.state == "running" && j.heartbeat.is_none_or(|t| t.elapsed() > STALE) {
            j.fail("Nœud déconnecté. Relance la reconstruction.");
        }
        j
    }
    fn view(&self, j: &Job) -> Json<Value> {
        Json(json!({
            "enabled": self.token.is_some(),
            "online": j.seen.is_some_and(|t|t.elapsed()<Duration::from_secs(45)),
            "scanId": j.id,
            "state":j.state,
            "progress":j.progress,
            "message":j.message,
            "download": if j.state=="completed" {format!("api/scans/{}/mesh.ply",j.id)} else {String::new()}
        }))
    }
    fn authorize(&self, h: &HeaderMap) -> Result<(), ApiError> {
        let provided = h
            .get(header::AUTHORIZATION)
            .and_then(|s| s.as_bytes().strip_prefix(b"Bearer "));
        if self
            .token
            .as_ref()
            .zip(provided)
            .is_some_and(|(key, value)| bool::from(key.as_bytes().ct_eq(value)))
        {
            return Ok(());
        }
        Err(error(Code::UNAUTHORIZED, "Nœud non autorisé."))
    }
}
pub fn routes() -> Result<Router<Shared>, String> {
    let token = match env::var("VELA_NODE_TOKEN") {
        Ok(t) if t.len() == 64 && t.bytes().all(|v| v.is_ascii_hexdigit()) => Some(t),
        Err(env::VarError::NotPresent) => None,
        _ => return Err("VELA_NODE_TOKEN doit contenir 64 caractères hexadécimaux.".into()),
    };
    let broker = Arc::new(Broker {
        token,
        job: Mutex::new(Job {
            state: "idle",
            ..Job::default()
        }),
    });
    Ok(Router::new()
        .route("/reconstruction", get(status))
        .route("/reconstruction/{id}", post(enqueue))
        .route("/reconstruction/{id}/cancel", post(cancel))
        .route("/node/claim", post(claim))
        .route("/node/progress", post(update))
        .route("/node/mesh", post(upload))
        .layer(Extension(broker)))
}

async fn status(Extension(q): Extension<Queue>) -> Json<Value> {
    q.view(&q.lock())
}

async fn enqueue(
    State(s): State<Shared>,
    Extension(q): Extension<Queue>,
    Path(id): Path<String>,
) -> Result<Json<Value>, ApiError> {
    if q.token.is_none() {
        return Err(error(
            Code::SERVICE_UNAVAILABLE,
            "Nœud de reconstruction non configuré.",
        ));
    }
    if !archive::valid_id(&id) {
        return Err(error(Code::NOT_FOUND, "Scan inconnu."));
    }
    let path = s.config.data.join(&id);
    let entry = tokio::task::spawn_blocking(move || archive::read(&path))
        .await
        .ok()
        .flatten()
        .ok_or_else(|| error(Code::NOT_FOUND, "Scan inconnu."))?;
    if entry.simulation || entry.state != "completed" || entry.taken != entry.total {
        return Err(error(Code::CONFLICT, "Sélectionne un scan réel terminé."));
    }
    let mut job = q.lock();
    if job.active() {
        return Err(error(
            Code::CONFLICT,
            "Une reconstruction est déjà en cours.",
        ));
    }
    if !entry.mesh.is_empty() || s.config.data.join(&id).join("mesh.ply").exists() {
        return Err(error(Code::CONFLICT, "Maillage déjà disponible."));
    }
    *job = Job {
        id,
        count: entry.taken,
        state: "queued",
        message: "En attente du nœud.",
        seen: job.seen,
        ..Job::default()
    };
    Ok(q.view(&job))
}
async fn cancel(
    Extension(q): Extension<Queue>,
    Path(id): Path<String>,
) -> Result<Json<Value>, ApiError> {
    let mut j = q.lock();
    if !j.active() || j.id != id {
        return Err(error(Code::CONFLICT, "Travail déjà terminé."));
    }
    j.fail("Reconstruction annulée.");
    j.state = "cancelled";
    Ok(q.view(&j))
}

async fn claim(Extension(q): Extension<Queue>, h: HeaderMap) -> Result<Json<Value>, ApiError> {
    q.authorize(&h)?;
    let mut j = q.lock();
    j.seen = Some(Instant::now());
    if j.state != "queued" {
        return Ok(Json(Value::Null));
    }
    let mut bytes = [0; 16];
    getrandom::getrandom(&mut bytes)
        .map_err(|_| error(Code::INTERNAL_SERVER_ERROR, "Attribution impossible."))?;
    j.lease = format!("{:032x}", u128::from_le_bytes(bytes));
    j.heartbeat = j.seen;
    j.state = "running";
    j.message = "Transfert des photos.";
    Ok(Json(json!({"scanId":j.id,"count":j.count,"job":j.lease})))
}

#[derive(Deserialize)]
struct Report {
    progress: u8,
    stage: String,
}
async fn update(
    Extension(q): Extension<Queue>,
    h: HeaderMap,
    Json(r): Json<Report>,
) -> Result<Code, ApiError> {
    q.authorize(&h)?;
    let mut j = q.lock();
    j.check(&h)?;
    let message = match r.stage.as_str() {
        "photos" => "Transfert des photos.",
        "feature_extractor" => "Détection des points caractéristiques.",
        "exhaustive_matcher" => "Appariement des vues.",
        "mapper" => "Estimation de la position des caméras.",
        "image_undistorter" => "Correction de la distorsion.",
        "patch_match_stereo" => "Calcul des cartes de profondeur.",
        "stereo_fusion" => "Fusion du nuage de points.",
        "poisson_mesher" => "Création du maillage.",
        "upload" => "Transfert du maillage vers le Pi.",
        "error" => {
            j.fail("Échec du calcul ou du transfert. Consulte le journal du nœud.");
            return Ok(Code::NO_CONTENT);
        }
        _ => return Err(error(Code::BAD_REQUEST, "Étape inconnue.")),
    };
    j.message = message;
    j.progress = j.progress.max(r.progress.min(99));
    Ok(Code::NO_CONTENT)
}

struct Temporary(PathBuf);
impl Drop for Temporary {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

// Contrôle de l'en-tête uniquement. La géométrie reste à contrôler dans un éditeur.
fn ply(header: &[u8], len: u64) -> bool {
    let Some(end) = header
        .windows(11)
        .position(|w| w == b"end_header\n")
        .map(|p| p + 11)
        .or_else(|| {
            header
                .windows(12)
                .position(|w| w == b"end_header\r\n")
                .map(|p| p + 12)
        })
    else {
        return false;
    };
    let Ok(data) = std::str::from_utf8(&header[..end]) else {
        return false;
    };
    let mut lines = data.lines();
    let positive = |prefix: &str| {
        data.lines().any(|l| {
            l.strip_prefix(prefix)
                .and_then(|n| n.trim().parse::<u64>().ok())
                .is_some_and(|n| n > 0 && n < len)
        })
    };
    len > end as u64
        && lines.next() == Some("ply")
        && matches!(
            lines.next(),
            Some(
                "format ascii 1.0"
                    | "format binary_little_endian 1.0"
                    | "format binary_big_endian 1.0"
            )
        )
        && positive("element vertex ")
        && positive("element face ")
}

async fn upload(
    State(s): State<Shared>,
    Extension(q): Extension<Queue>,
    h: HeaderMap,
    body: Body,
) -> Result<Code, ApiError> {
    q.authorize(&h)?;
    let (dir, path) = {
        let mut j = q.lock();
        j.check(&h)?;
        let dir = s.config.data.join(&j.id);
        let path = dir.join(format!(".mesh-{}.part", j.lease));
        (dir, path)
    };
    let len = h
        .get(header::CONTENT_LENGTH)
        .and_then(|v| v.to_str().ok()?.parse::<u64>().ok())
        .filter(|n| (1..=MAX_MESH).contains(n))
        .ok_or_else(|| {
            error(
                Code::PAYLOAD_TOO_LARGE,
                "PLY avec taille connue, 256 Mio maximum.",
            )
        })?;
    let fail = || {
        error(
            Code::INSUFFICIENT_STORAGE,
            "Espace ou écriture insuffisants sur le Pi.",
        )
    };
    if fs2::available_space(&dir).map_err(|_| fail())? < len + 128 * 1024 * 1024 {
        return Err(fail());
    }
    let temp;
    let mut file = tokio::fs::File::create_new(&path)
        .await
        .map_err(|_| fail())?;
    temp = Temporary(path);
    let mut bytes = body.into_data_stream();
    let mut header = Vec::new();
    let mut size = 0;
    let bad = || error(Code::BAD_REQUEST, "Transfert interrompu ou PLY invalide.");
    while let Some(chunk) = tokio::time::timeout(Duration::from_secs(30), bytes.next())
        .await
        .map_err(|_| bad())?
    {
        let chunk = chunk.map_err(|_| bad())?;
        size += chunk.len() as u64;
        if size > len {
            return Err(bad());
        }
        q.lock().check(&h)?;
        header.extend_from_slice(&chunk[..chunk.len().min(16384 - header.len())]);
        file.write_all(&chunk).await.map_err(|_| fail())?;
    }
    if size != len || !ply(&header, len) {
        return Err(bad());
    }
    file.sync_all().await.map_err(|_| fail())?;
    drop(file);
    let mut j = q.lock();
    j.check(&h)?;
    fs::hard_link(&temp.0, dir.join("mesh.ply")).map_err(|_| fail())?;
    j.state = "completed";
    j.lease.clear();
    j.progress = 100;
    j.message = "Maillage disponible.";
    Ok(Code::CREATED)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn header_is_checked() {
        let data = b"ply\nformat ascii 1.0\nelement vertex 3\nelement face 1\nend_header\n";
        assert!(ply(data, 100));
        assert!(!ply(data, data.len() as u64));
        assert!(!ply(b"<html>", 120));
    }
    #[test]
    fn polls_do_not_keep_an_abandoned_job_alive() {
        let broker = Broker {
            token: None,
            job: Mutex::new(Job {
                state: "running",
                heartbeat: Some(Instant::now() - STALE),
                seen: Some(Instant::now()),
                ..Job::default()
            }),
        };
        assert_eq!(broker.lock().state, "error");
    }
}
