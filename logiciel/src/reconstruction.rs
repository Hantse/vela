//! File d'attente d'un seul travail, conservée en mémoire. Seul le PLY terminé est publié.
use crate::{
    ApiError, Code, Shared, archive,
    calibration::{self, LensProfile, Session},
    cube::{self, Dimensions},
    error,
    scan::Status,
};
use axum::{
    Extension, Json, Router,
    body::Body,
    extract::{Path, State, rejection::JsonRejection},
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

pub type Queue = Arc<Broker>;
const MAX_MESH: u64 = 256 * 1024 * 1024;
const STALE: Duration = Duration::from_secs(120);

#[derive(Default)]
pub struct Broker {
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
    board: Option<(f64, u32, u32)>,
    calibration: Option<LensProfile>,
    reference_mm: Option<f64>,
    cube_mm: Option<Dimensions>,
    waiting_for_capture: bool,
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
    pub fn reserve_cube(&self, scan: &Status) -> Result<(), &'static str> {
        if !self.enabled() {
            return Err("Configure le nœud de reconstruction avant le contrôle du cube.");
        }
        let mut job = self.lock();
        if job.active() {
            return Err("Le nœud est déjà réservé pour un autre calcul.");
        }
        *job = Job {
            id: scan.id.clone(),
            state: "queued",
            count: scan.total,
            waiting_for_capture: true,
            calibration: scan.lens_profile.clone(),
            reference_mm: scan.reference_mm,
            cube_mm: scan.cube_mm,
            seen: job.seen,
            message: "En attente des photos du cube.",
            ..Job::default()
        };
        Ok(())
    }

    pub fn capture_finished(&self, scan: &Status) {
        let mut job = self.lock();
        if !job.waiting_for_capture || job.id != scan.id {
            return;
        }
        job.waiting_for_capture = false;
        if scan.state == "completed" && !scan.simulation && scan.taken == job.count && job.count > 0
        {
            job.message = "En attente du nœud pour le contrôle du cube.";
        } else if scan.state == "cancelled" {
            job.fail("Capture du cube annulée.");
            job.state = "cancelled";
        } else {
            job.fail("Série du cube incomplète. Aucun calcul lancé.");
        }
    }
    pub fn enabled(&self) -> bool {
        self.token.is_some()
    }
    pub fn calibration_status(&self, id: &str, count: u32) -> Option<(&'static str, &'static str)> {
        let job = self.lock();
        (job.board.is_some() && job.id == id && job.count == count)
            .then_some((job.state, job.message))
    }
    pub fn cancel_calibration(&self) {
        let mut job = self.lock();
        if job.board.is_some() {
            *job = Job {
                state: "idle",
                seen: job.seen,
                ..Job::default()
            };
        }
    }
    pub fn enqueue_calibration(&self, c: &Session, square_mm: f64) -> Result<(), ApiError> {
        if !self.enabled() {
            return Err(error(
                Code::SERVICE_UNAVAILABLE,
                "Nœud de calcul non configuré.",
            ));
        }
        let mut job = self.lock();
        if job.active() {
            return Err(error(Code::CONFLICT, "Un calcul est déjà en cours."));
        }
        *job = Job {
            id: c.id.clone(),
            count: c.count,
            state: "queued",
            board: Some((square_mm, c.width, c.height)),
            message: "En attente du nœud.",
            seen: job.seen,
            ..Job::default()
        };
        Ok(())
    }
    fn lock(&self) -> MutexGuard<'_, Job> {
        let mut j = self.job.lock().unwrap_or_else(|e| e.into_inner());
        if j.state == "running" && j.heartbeat.is_none_or(|t| t.elapsed() > STALE) {
            j.fail("Nœud déconnecté. Relance le calcul.");
        }
        j
    }
    fn view(&self, j: &Job) -> Json<Value> {
        Json(json!({
            "enabled": self.token.is_some(),
            "online": j.seen.is_some_and(|t|t.elapsed()<Duration::from_secs(45)),
            "scanId": j.id,
            "kind": if j.board.is_some() {"calibration"} else {"scan"},
            "metric": j.state=="completed" && j.reference_mm.is_some(),
            "state":j.state,
            "progress":j.progress,
            "message":j.message,
            "download": if j.state=="completed" && j.board.is_none() {format!("api/scans/{}/mesh.ply",j.id)} else {String::new()}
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
pub fn broker() -> Result<Queue, String> {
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
    Ok(broker)
}

pub fn routes(broker: Queue) -> Router<Shared> {
    Router::new()
        .merge(calibration::routes())
        .route("/reconstruction", get(status))
        .route("/reconstruction/{id}", post(enqueue))
        .route("/reconstruction/{id}/cancel", post(cancel))
        .route("/node/claim", post(claim))
        .route("/node/progress", post(update))
        .route("/node/mesh", post(upload))
        .route("/node/calibration", post(profile))
        .layer(Extension(broker))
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
    if entry
        .reference_mm
        .is_some_and(|mm| !(130.0..=150.0).contains(&mm))
    {
        return Err(error(Code::CONFLICT, "Référence du scan incorrecte."));
    }
    if entry
        .cube_mm
        .is_some_and(|v| !cube::valid_calipers(v) || entry.reference_mm.is_none())
    {
        return Err(error(
            Code::CONFLICT,
            "Mesures du cube ou référence du disque incorrectes.",
        ));
    }
    let calibration = LensProfile::for_scan(
        &s.config.data.join(&id),
        entry.calibrated || entry.reference_mm.is_some(),
        entry.full_res,
    )?;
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
        calibration,
        reference_mm: entry.reference_mm,
        cube_mm: entry.cube_mm,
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
    if j.waiting_for_capture {
        return Err(error(
            Code::CONFLICT,
            "Utilise l’arrêt du scan pour interrompre la prise de vues.",
        ));
    }
    j.fail("Reconstruction annulée.");
    j.state = "cancelled";
    Ok(q.view(&j))
}

async fn claim(Extension(q): Extension<Queue>, h: HeaderMap) -> Result<Json<Value>, ApiError> {
    q.authorize(&h)?;
    let mut j = q.lock();
    j.seen = Some(Instant::now());
    if j.state != "queued" || j.waiting_for_capture {
        return Ok(Json(Value::Null));
    }
    if (j.board.is_some() || j.calibration.is_some() || j.cube_mm.is_some())
        && h.get("x-vela-protocol").is_none_or(|v| v != "2")
    {
        j.message =
            "Ce calcul nécessite un nœud Vela compatible avec la calibration (protocole 2).";
        return Ok(Json(Value::Null));
    }
    if j.cube_mm.is_some() && h.get("x-vela-cube").is_none_or(|v| v != "1") {
        j.message = "Ce contrôle nécessite un nœud Vela compatible avec le cube.";
        return Ok(Json(Value::Null));
    }
    let mut bytes = [0; 16];
    getrandom::getrandom(&mut bytes)
        .map_err(|_| error(Code::INTERNAL_SERVER_ERROR, "Attribution impossible."))?;
    j.lease = format!("{:032x}", u128::from_le_bytes(bytes));
    j.heartbeat = j.seen;
    j.state = "running";
    j.message = "Transfert des photos.";
    Ok(Json(if let Some((square, width, height)) = j.board {
        json!({"kind":"calibration","scanId":j.id,"count":j.count,"job":j.lease,
                "squareMm":square,"width":width,"height":height})
    } else {
        let mut task = json!({"kind":"scan","scanId":j.id,"count":j.count,"job":j.lease,
                "calibration":j.calibration,"referenceMm":j.reference_mm});
        // Le nœud mesure à l'aveugle. Seul le Pi calcule les écarts.
        if j.cube_mm.is_some() {
            task["checkCube"] = true.into();
        }
        task
    }))
}

async fn profile(
    State(s): State<Shared>,
    Extension(q): Extension<Queue>,
    h: HeaderMap,
    body: Result<Json<LensProfile>, JsonRejection>,
) -> Result<Code, ApiError> {
    q.authorize(&h)?;
    let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    let mut j = q.lock();
    j.check(&h)?;
    if j.board.is_none() {
        return Err(error(Code::CONFLICT, "Ce travail attend un maillage."));
    }
    let result = body
        .map_err(|_| error(Code::BAD_REQUEST, "Profil de caméra illisible."))
        .and_then(|Json(model)| store.complete(&s.config, &j.id, j.count, model));
    if let Err(e) = result {
        j.fail("Profil optique refusé ou enregistrement impossible. Vérifie les photos et le stockage.");
        return Err(e);
    }
    j.state = "completed";
    j.lease.clear();
    j.progress = 100;
    j.message = "Profil optique actif pour les prochains scans.";
    Ok(Code::CREATED)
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
        "calibration" => "Détection du damier et calcul du profil.",
        "scale" => "Contrôle de la référence et mise à l’échelle.",
        "calibration_error" | "scale_error" | "dependency_error" => {
            j.fail(match r.stage.as_str() {
                "calibration_error"=>"Calibration refusée. Vérifie le damier, la netteté et les angles de prise de vue.",
                "scale_error"=>"Référence non vérifiée. Aucun maillage en millimètres n’a été publié.",
                _=>"Dépendance manquante sur le nœud. Consulte son journal.",
            });
            return Ok(Code::NO_CONTENT);
        }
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
    let (dir, path, measured) = {
        let mut j = q.lock();
        j.check(&h)?;
        if j.board.is_some() {
            return Err(error(
                Code::CONFLICT,
                "Ce travail attend un profil de caméra.",
            ));
        }
        let units = h.get("x-vela-units");
        if h.get_all("x-vela-units").iter().count() > 1
            || (j.cube_mm.is_some() && j.reference_mm.is_none())
            || (j.reference_mm.is_some() && units.is_none_or(|v| v != "mm"))
            || (j.reference_mm.is_none() && units.is_some_and(|v| v == "mm"))
        {
            j.fail("Unités du maillage incompatibles avec la référence demandée.");
            return Err(error(Code::CONFLICT, j.message));
        }
        let measured = cube::measurement(&h, j.cube_mm.is_some()).map_err(|why| {
            j.fail(why);
            error(Code::BAD_REQUEST, why)
        })?;
        let dir = s.config.data.join(&j.id);
        let path = dir.join(format!(".mesh-{}.part", j.lease));
        (dir, path, measured)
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
    let mesh = dir.join("mesh.ply");
    if mesh.exists() {
        j.fail("Maillage déjà disponible.");
        return Err(error(Code::CONFLICT, j.message));
    }
    // Publier le lien en dernier : un manque d'espace ne laisse pas un
    // maillage incomplet qui empêcherait une nouvelle demande de calcul.
    let publish = || -> std::io::Result<()> {
        if let Some(mm) = j.reference_mm {
            if let Some(calipers) = j.cube_mm {
                cube::persist(&temp.0, &dir, &j.id, mm, calipers, measured)?;
            }
            fs::write(dir.join("mesh.mm"), mm.to_string())?;
        }
        fs::hard_link(&temp.0, &mesh)
    };
    if publish().is_err() {
        j.fail("Impossible d’enregistrer le maillage. Vérifie le stockage et relance le calcul.");
        return Err(fail());
    }
    j.state = "completed";
    j.lease.clear();
    j.progress = 100;
    j.message = "Maillage disponible.";
    Ok(Code::CREATED)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        profile::Profile,
        scan::{Config, Scanner, Settings},
    };

    fn setup() -> (Shared, Queue, HeaderMap) {
        setup_with(true)
    }

    fn setup_with(enabled: bool) -> (Shared, Queue, HeaderMap) {
        let dir = env::temp_dir().join(format!(
            "vela-optics-{}",
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir(&dir).unwrap();
        let obj = json!({"session":{"id":"cal-123","width":2328,"height":1748,"focus":4.0,"count":12},"active":null});
        fs::write(dir.join("calibration.json"), obj.to_string()).unwrap();
        let q = Arc::new(Broker {
            token: enabled.then(|| "test".into()),
            job: Mutex::default(),
        });
        let s = Arc::new(
            Scanner::new(
                Config {
                    data: dir,
                    real: true,
                    full_res: false,
                    focus: Some(4.0),
                    reverse_arm: false,
                    reverse_table: false,
                },
                Arc::default(),
                Arc::default(),
                q.clone(),
            )
            .unwrap(),
        );
        let mut h = HeaderMap::new();
        h.insert(header::AUTHORIZATION, "Bearer test".parse().unwrap());
        (s, q, h)
    }

    fn enable_profile(s: &Shared) {
        let model: LensProfile = serde_json::from_value(json!({"width":2328,"height":1748,
            "params":[1400,1401,1164,874,0.01,-0.01,0,0],"used":12,"rms":0.4}))
        .unwrap();
        s.calibration
            .lock()
            .unwrap()
            .complete(&s.config, "cal-123", 12, model)
            .unwrap();
    }

    fn cube_settings() -> Settings {
        serde_json::from_value(json!({"profile":"low","settleMs":1000,"simulation":false,
            "confirmed":true,"referenceMm":140.0,"cubeMm":[49.5,50.0,50.25]}))
        .unwrap()
    }

    #[tokio::test]
    async fn cube_reserves_a_free_slot_until_capture_or_stop() {
        let (disabled, _, _) = setup_with(false);
        enable_profile(&disabled);
        assert!(disabled.reserve(cube_settings()).is_err());
        assert!(!disabled.current().busy());
        fs::remove_dir_all(&disabled.config.data).unwrap();

        let (s, q, mut h) = setup();
        assert!(s.reserve(cube_settings()).is_err());
        enable_profile(&s);
        for bad in [
            Settings {
                reference_mm: None,
                ..cube_settings()
            },
            Settings {
                cube_mm: Some([50., 61., 50.]),
                ..cube_settings()
            },
            Settings {
                confirmed: false,
                ..cube_settings()
            },
            Settings {
                simulation: true,
                ..cube_settings()
            },
        ] {
            assert!(s.reserve(bad).is_err());
        }
        q.lock().state = "queued";
        assert!(s.reserve(cube_settings()).is_err());
        assert!(!s.current().busy());
        q.lock().state = "idle";
        let first = s.reserve(cube_settings()).unwrap();
        assert_eq!(s.current().cube_mm, cube_settings().cube_mm);
        assert!(q.lock().active());
        h.insert("x-vela-protocol", "2".parse().unwrap());
        h.insert("x-vela-cube", "1".parse().unwrap());
        assert!(claim(Extension(q.clone()), h).await.unwrap().0.is_null());
        assert!(
            cancel(Extension(q.clone()), Path(first.id.clone()))
                .await
                .is_err()
        );
        assert_eq!(s.cancel().state, "stopping");
        s.execute(first);
        assert_eq!(q.lock().state, "cancelled");
        let failed = s.reserve(cube_settings()).unwrap();
        // Forcer un échec avant le premier accès au matériel.
        fs::create_dir(s.config.data.join(&failed.id)).unwrap();
        s.execute(failed);
        assert_eq!(q.lock().state, "error");
        assert!(!q.lock().active());
        fs::remove_dir_all(&s.config.data).unwrap();
    }

    #[tokio::test]
    async fn cube_is_claimed_blindly_and_report_follows_verified_mesh_after_retry() {
        for report in ["[50,49,50.75]", "invalid"] {
            let (s, q, mut h) = setup();
            enable_profile(&s);
            let mut scan = s.reserve(cube_settings()).unwrap();
            scan.state = "completed";
            scan.taken = scan.total;
            let dir = s.config.data.join(&scan.id);
            fs::create_dir(&dir).unwrap();
            scan.lens_profile.as_ref().unwrap().save(&dir).unwrap();
            fs::write(
                dir.join("manifest.json"),
                serde_json::to_vec(&scan).unwrap(),
            )
            .unwrap();
            q.capture_finished(&scan);
            h.insert("x-vela-cube", "1".parse().unwrap());
            assert!(
                claim(Extension(q.clone()), h.clone())
                    .await
                    .unwrap()
                    .0
                    .is_null()
            );
            h.remove("x-vela-cube");
            h.insert("x-vela-protocol", "2".parse().unwrap());
            assert!(
                claim(Extension(q.clone()), h.clone())
                    .await
                    .unwrap()
                    .0
                    .is_null()
            );
            h.insert("x-vela-cube", "1".parse().unwrap());
            let mesh = "ply\nformat ascii 1.0\nelement vertex 3\nelement face 1\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n";
            h.insert(header::CONTENT_LENGTH, mesh.len().into());
            h.insert("x-vela-units", "mm".parse().unwrap());
            for attempt in [None, Some(report)] {
                let job = claim(Extension(q.clone()), h.clone()).await.unwrap().0;
                assert_eq!(job["checkCube"], true);
                assert_eq!(job["referenceMm"], 140.0);
                assert!(job.get("cubeMm").is_none());
                h.insert("x-vela-job", job["job"].as_str().unwrap().parse().unwrap());
                if let Some(value) = attempt {
                    h.insert("x-vela-cube-mm", value.parse().unwrap());
                }
                let res = upload(
                    State(s.clone()),
                    Extension(q.clone()),
                    h.clone(),
                    Body::from(mesh),
                )
                .await;
                if attempt.is_none() {
                    assert!(res.is_err());
                    assert!(!dir.join("mesh.ply").exists());
                    assert!(!archive::read(&dir).unwrap().cube_error);
                    let _ = enqueue(
                        State(s.clone()),
                        Extension(q.clone()),
                        Path(scan.id.clone()),
                    )
                    .await
                    .unwrap();
                } else {
                    assert_eq!(res.unwrap(), Code::CREATED);
                }
            }
            let entry = archive::read(&dir).unwrap();
            assert!(entry.metric);
            assert_eq!(entry.cube_mm, scan.cube_mm);
            let valid = report != "invalid";
            assert_eq!(entry.cube_error, !valid);
            assert_eq!(entry.cube_measured_mm, valid.then_some([50., 49., 50.75]));
            assert_eq!(entry.cube_delta_mm, valid.then_some([0.5, -1., 0.5]));
            fs::write(dir.join("mesh.ply"), "replacement").unwrap();
            assert!(archive::read(&dir).unwrap().cube_measured_mm.is_none());
            fs::remove_dir_all(&s.config.data).unwrap();
        }
    }

    #[tokio::test]
    async fn calibration_requires_v2_and_lease_and_is_saved_per_scan() {
        let (s, q, mut h) = setup();
        let session: Session = serde_json::from_value(
            json!({"id":"cal-123","width":2328,"height":1748,"focus":4.0,"count":12}),
        )
        .unwrap();
        q.enqueue_calibration(&session, 16.0).unwrap();
        assert!(
            claim(Extension(q.clone()), h.clone())
                .await
                .unwrap()
                .0
                .is_null()
        );
        h.insert("x-vela-protocol", "2".parse().unwrap());
        let assignment = claim(Extension(q.clone()), h.clone()).await.unwrap().0;
        assert_eq!(assignment["kind"], "calibration");
        assert_eq!(assignment["squareMm"], 16.0);
        let model: LensProfile = serde_json::from_value(json!({"width":2328,"height":1748,
            "params":[1400,1401,1164,874,0.01,-0.01,0,0],"used":12,"rms":0.4}))
        .unwrap();
        assert!(
            profile(
                State(s.clone()),
                Extension(q.clone()),
                h.clone(),
                Ok(Json(model.clone()))
            )
            .await
            .is_err()
        );
        h.insert(
            "x-vela-job",
            assignment["job"].as_str().unwrap().parse().unwrap(),
        );
        assert_eq!(
            profile(
                State(s.clone()),
                Extension(q.clone()),
                h,
                Ok(Json(model.clone()))
            )
            .await
            .unwrap(),
            Code::CREATED
        );
        assert!(q.view(&q.lock()).0["download"] == "");
        let cfg = &s.config;
        assert_eq!(
            calibration::Store::load(&cfg.data).unwrap().compatible(cfg),
            Some(&model)
        );
        let settings = |mm| Settings {
            profile: Profile::Low,
            settle_ms: 1000,
            simulation: false,
            confirmed: true,
            reference_mm: Some(mm),
            cube_mm: None,
        };
        assert!(s.reserve(settings(151.0)).is_err());
        let scan = s.reserve(settings(140.0)).unwrap();
        assert_eq!(scan.lens_profile, Some(model.clone()));
        let dir = cfg.data.join(&scan.id);
        fs::create_dir(&dir).unwrap();
        scan.lens_profile.unwrap().save(&dir).unwrap();
        assert!(LensProfile::for_scan(&dir, true, Some(true)).is_err());
        assert_eq!(
            LensProfile::for_scan(&dir, true, Some(false)).unwrap(),
            Some(model)
        );
        fs::remove_dir_all(&cfg.data).unwrap();
    }

    #[tokio::test]
    async fn millimetres_require_both_a_reference_and_a_confirmation() {
        for (reference, units, ok) in [
            (Some(140.), true, true),
            (Some(140.), false, false),
            (None, true, false),
            (None, false, true),
        ] {
            let (s, q, mut h) = setup();
            let id = "scan-10";
            let dir = s.config.data.join(id);
            fs::create_dir(&dir).unwrap();
            let meta = json!({"id":id,"startedAt":1,"simulation":false,"state":"completed","profile":"low",
                "taken":16,"total":16,"referenceMm":reference,"metric":true});
            fs::write(dir.join("manifest.json"), meta.to_string()).unwrap();
            assert!(!archive::read(&dir).unwrap().metric);
            *q.lock() = Job {
                id: id.into(),
                state: "running",
                lease: "lease".into(),
                heartbeat: Some(Instant::now()),
                reference_mm: reference,
                ..Job::default()
            };
            h.insert("x-vela-job", "lease".parse().unwrap());
            if units {
                h.insert("x-vela-units", "mm".parse().unwrap());
            }
            let mesh = "ply\nformat ascii 1.0\nelement vertex 3\nelement face 1\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n";
            h.insert(header::CONTENT_LENGTH, mesh.len().into());
            let res = upload(State(s.clone()), Extension(q.clone()), h, Body::from(mesh)).await;
            assert_eq!(res.is_ok(), ok);
            let entry = archive::read(&dir).unwrap();
            assert_eq!(entry.metric, ok && units);
            assert_eq!(entry.mesh.is_empty(), !ok);
            fs::remove_dir_all(&s.config.data).unwrap();
        }
    }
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
