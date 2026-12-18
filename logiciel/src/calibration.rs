//! Calibration optique. Un cliché de damier ne sollicite jamais les moteurs.
//! Verrouiller le magasin avant le statut du scan ou la file de calcul.
use crate::{
    ApiError, Code, Shared, camera, error,
    reconstruction::Queue,
    scan::{Config, filename},
};
use axum::{
    Extension, Json, Router,
    body::Body,
    extract::{Path, State, rejection::JsonRejection},
    http::header,
    response::Response,
    routing::{get, post},
};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    fs, io,
    path::Path as Dir,
    sync::atomic::Ordering,
    time::{SystemTime, UNIX_EPOCH},
};
use tokio_util::io::ReaderStream;

const MAX_PHOTOS: u32 = 24;
const MIN_PHOTOS: u32 = 12;
const FILE: &str = "calibration.json";

fn conflict(message: &str) -> ApiError {
    error(Code::CONFLICT, message)
}
fn storage(_: io::Error) -> ApiError {
    error(
        Code::INSUFFICIENT_STORAGE,
        "Impossible d’enregistrer la calibration sur le Pi.",
    )
}

#[derive(Clone, Serialize, Deserialize, Debug, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct LensProfile {
    width: u32,
    height: u32,
    params: [f64; 8],
    rms: f64,
    used: u32,
}

impl LensProfile {
    fn valid(&self) -> bool {
        let w = f64::from(self.width);
        let h = f64::from(self.height);
        let [fx, fy, cx, cy, k1, k2, p1, p2] = self.params;
        [false, true]
            .into_iter()
            .any(|full| camera::resolution(full) == (self.width, self.height))
            && (10..=MAX_PHOTOS).contains(&self.used)
            && (0.0..=1.5).contains(&self.rms)
            && self.params.iter().all(|v| v.is_finite())
            // Mêmes bornes que metric.py. Les centres optiques COLMAP
            // sont décalés d'un demi-pixel par rapport à OpenCV.
            && 0.3*w < fx && fx < 4.0*w
            && 0.85 < fx/fy && fx/fy < 1.15
            && 0.25*w < cx - 0.5 && cx - 0.5 < 0.75*w
            && 0.25*h < cy - 0.5 && cy - 0.5 < 0.75*h
            && k1.abs() < 2.0 && k2.abs() < 4.0
            && p1.abs() < 0.1 && p2.abs() < 0.1
    }

    pub fn save(&self, dir: &Dir) -> Result<(), String> {
        fs::write(
            dir.join(FILE),
            serde_json::to_vec_pretty(self).map_err(|e| e.to_string())?,
        )
        .map_err(|e| format!("Écriture du profil impossible ({e})."))
    }

    pub fn for_scan(
        dir: &Dir,
        required: bool,
        full: Option<bool>,
    ) -> Result<Option<Self>, ApiError> {
        let bad = || conflict("Profil optique du scan absent ou incompatible.");
        let bytes = match fs::read(dir.join(FILE)) {
            Err(e) if !required && e.kind() == io::ErrorKind::NotFound => return Ok(None),
            data => data.map_err(|_| bad())?,
        };
        let model: Self = serde_json::from_slice(&bytes).map_err(|_| bad())?;
        if !model.valid()
            || full.is_some_and(|f| camera::resolution(f) != (model.width, model.height))
        {
            return Err(bad());
        }
        Ok(Some(model))
    }
}

#[derive(Clone, Serialize, Deserialize)]
struct Active {
    focus: f64,
    profile: LensProfile,
}

#[derive(Clone, Serialize, Deserialize)]
pub struct Session {
    pub id: String,
    pub count: u32,
    pub width: u32,
    pub height: u32,
    focus: f64,
    #[serde(default)]
    solved: bool,
}

fn valid_id(id: &str) -> bool {
    id.strip_prefix("cal-")
        .is_some_and(|v| (1..=24).contains(&v.len()) && v.bytes().all(|b| b.is_ascii_digit()))
}

impl Session {
    fn matches(&self, cfg: &Config) -> bool {
        cfg.real
            && cfg.focus == Some(self.focus)
            && camera::resolution(cfg.full_res) == (self.width, self.height)
    }
}

#[derive(Default, Clone, Serialize, Deserialize)]
pub struct Store {
    session: Option<Session>,
    active: Option<Active>,
    #[serde(skip)]
    pub capturing: bool,
}

impl Store {
    pub fn load(dir: &Dir) -> Result<Self, String> {
        let bytes = match fs::read(dir.join(FILE)) {
            Ok(data) => data,
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(Self::default()),
            Err(e) => return Err(format!("Lecture du profil optique impossible ({e}).")),
        };
        let state: Self =
            serde_json::from_slice(&bytes).map_err(|e| format!("Calibration illisible ({e})."))?;
        if state
            .session
            .as_ref()
            .is_some_and(|s| !valid_id(&s.id) || s.count > MAX_PHOTOS)
            || state.active.as_ref().is_some_and(|a| !a.profile.valid())
        {
            return Err("Fichier de calibration incorrect.".into());
        }
        Ok(state)
    }
    fn persist(&self, dir: &Dir) -> Result<(), ApiError> {
        let path = dir.join("calibration.tmp");
        let bytes = serde_json::to_vec_pretty(self).map_err(|e| storage(e.into()))?;
        fs::write(&path, bytes)
            .and_then(|_| fs::rename(path, dir.join(FILE)))
            .map_err(storage)
    }
    pub fn compatible(&self, cfg: &Config) -> Option<&LensProfile> {
        let a = self.active.as_ref()?;
        (cfg.real
            && cfg.focus == Some(a.focus)
            && (a.profile.width, a.profile.height) == camera::resolution(cfg.full_res))
        .then_some(&a.profile)
    }

    fn replace(&mut self, cfg: &Config) -> Result<(), ApiError> {
        let focus = cfg.focus.ok_or_else(|| {
            conflict("Règle SCANNER_LENS_POSITION pour verrouiller la mise au point.")
        })?;
        let (width, height) = camera::resolution(cfg.full_res);
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| conflict("Horloge du Pi invalide."))?;
        let id = format!("cal-{}", stamp.as_nanos());
        let target = cfg.data.join(&id);
        fs::create_dir(&target).map_err(storage)?;
        let mut next = self.clone();
        let old = next.session.replace(Session {
            id,
            count: 0,
            focus,
            width,
            height,
            solved: false,
        });
        if let Err(e) = next.persist(&cfg.data) {
            let _ = fs::remove_dir(target);
            return Err(e);
        }
        *self = next;
        // Ne supprimer que les clichés de la session précédente après validation du nouvel état.
        if let Some(old) = old {
            let path = cfg.data.join(old.id);
            for n in 1..=old.count {
                let _ = fs::remove_file(path.join(filename(n)));
            }
            let _ = fs::remove_dir(path);
        }
        Ok(())
    }

    pub fn complete(
        &mut self,
        cfg: &Config,
        id: &str,
        count: u32,
        model: LensProfile,
    ) -> Result<(), ApiError> {
        let mut next = self.clone();
        let session = next
            .session
            .as_mut()
            .filter(|s| s.matches(cfg) && s.id == id && s.count == count)
            .ok_or_else(|| conflict("Session remplacée ou réglages modifiés."))?;
        if !model.valid()
            || model.used > count
            || (model.width, model.height) != (session.width, session.height)
        {
            return Err(error(
                Code::BAD_REQUEST,
                "Profil invalide. Vérifie la résolution, les paramètres et l’erreur de reprojection.",
            ));
        }
        session.solved = true;
        next.active = Some(Active {
            focus: session.focus,
            profile: model,
        });
        next.persist(&cfg.data)?;
        *self = next;
        Ok(())
    }
}

pub fn routes() -> Router<Shared> {
    Router::new()
        .route("/calibration", get(status))
        .route("/calibration/capture", post(capture))
        .route("/calibration/reset", post(reset))
        .route("/calibration/disable", post(disable))
        .route("/calibration/solve", post(solve))
        .route("/calibration/{id}/{file}", get(photo))
}

async fn status(State(s): State<Shared>, Extension(q): Extension<Queue>) -> Json<Value> {
    let cfg = &s.config;
    let (width, height) = camera::resolution(cfg.full_res);
    let store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    let session = store.session.as_ref();
    let id = session.map_or("", |c| c.id.as_str());
    let count = session.map_or(0, |c| c.count);
    let photo = if count > 0 {
        format!("api/calibration/{id}/{}", filename(count))
    } else {
        String::new()
    };
    let (state, message) = if !cfg.real {
        (
            "idle",
            "Le damier nécessite la caméra réelle. Aucun profil simulé n’est créé.",
        )
    } else if cfg.focus.is_none() {
        (
            "idle",
            "Règle SCANNER_LENS_POSITION puis redémarre le service.",
        )
    } else if store.capturing {
        ("capturing", "Prise de vue du damier.")
    } else if session.is_some_and(|c| !c.matches(cfg)) {
        (
            "error",
            "La résolution ou la mise au point a changé. Réinitialise la série.",
        )
    } else if let Some(status) = q.calibration_status(id, count) {
        status
    } else if session.is_some_and(|c| c.solved) {
        ("completed", "Calibration calculée.")
    } else if count > 0 {
        (
            "collecting",
            "Change la position et l’inclinaison du damier entre deux photos.",
        )
    } else {
        ("idle", "Place le damier dans le champ de la caméra.")
    };
    Json(
        json!({"simulation":!cfg.real,"enabled":q.enabled(),"focus":cfg.focus,
        "width":width,"height":height,"id":id,"count":count,"lastPhoto":photo,
        "state":state,"message":message,"profile":store.compatible(cfg)}),
    )
}

fn available(s: &Shared, store: &Store) -> Result<(), ApiError> {
    if !s.config.real {
        return Err(conflict(
            "La calibration nécessite la caméra réelle. Désactive la simulation après les essais.",
        ));
    }
    if s.shutdown.load(Ordering::Acquire) {
        return Err(conflict("Arrêt du service en cours."));
    }
    if store.capturing || s.current().busy() {
        return Err(conflict("La caméra est occupée par un scan ou une photo."));
    }
    Ok(())
}

async fn reset(State(s): State<Shared>, Extension(q): Extension<Queue>) -> Result<Code, ApiError> {
    let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    available(&s, &store)?;
    store.replace(&s.config)?;
    q.cancel_calibration();
    Ok(Code::NO_CONTENT)
}

async fn disable(
    State(s): State<Shared>,
    Extension(q): Extension<Queue>,
) -> Result<Code, ApiError> {
    let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    available(&s, &store)?;
    let mut next = store.clone();
    next.active = None;
    next.persist(&s.config.data)?;
    *store = next;
    q.cancel_calibration();
    Ok(Code::NO_CONTENT)
}

fn take(s: Shared, q: Queue) -> Result<Code, ApiError> {
    let cfg = &s.config;
    let (dir, n) = {
        let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
        available(&s, &store)?;
        if store.session.is_none() {
            store.replace(cfg)?;
        }
        let c = store.session.as_ref().unwrap();
        if !c.matches(cfg) {
            return Err(conflict(
                "Réinitialise la série après modification de la mise au point ou de la résolution.",
            ));
        }
        if c.count >= MAX_PHOTOS {
            return Err(conflict(
                "Série complète. Calcule le profil ou réinitialise la série.",
            ));
        }
        if q.calibration_status(&c.id, c.count)
            .is_some_and(|(state, _)| matches!(state, "queued" | "running"))
        {
            return Err(conflict("Calcul de calibration en cours."));
        }
        let dir = cfg.data.join(&c.id);
        let n = c.count + 1;
        if fs2::available_space(&dir).map_err(storage)? < 144 * 1024 * 1024 {
            return Err(error(
                Code::INSUFFICIENT_STORAGE,
                "Espace libre insuffisant pour un cliché.",
            ));
        }
        s.stop.store(false, Ordering::Release);
        if s.shutdown.load(Ordering::Acquire) {
            return Err(conflict("Arrêt du service en cours."));
        }
        store.capturing = true;
        (dir, n)
    };
    // Le code de capture n'ouvre aucun GPIO. Le verrou est libéré pendant l'exposition.
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        camera::capture(&dir, Some(&filename(n)), cfg.full_res, cfg.focus, &s.stop)
    }));
    let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    store.capturing = false;
    result
        .map_err(|_| conflict("Erreur interne de la caméra."))?
        .map_err(|e| error(Code::SERVICE_UNAVAILABLE, &e))?;
    let mut next = store.clone();
    let session = next.session.as_mut().unwrap();
    session.count = n;
    session.solved = false;
    if let Err(e) = next.persist(&cfg.data) {
        let _ = fs::remove_file(dir.join(filename(n)));
        return Err(e);
    }
    *store = next;
    Ok(Code::CREATED)
}

async fn capture(
    State(s): State<Shared>,
    Extension(q): Extension<Queue>,
) -> Result<Code, ApiError> {
    tokio::task::spawn_blocking(move || take(s, q))
        .await
        .map_err(|_| conflict("Capture interrompue."))?
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Board {
    square_mm: f64,
}

async fn solve(
    State(s): State<Shared>,
    Extension(q): Extension<Queue>,
    body: Result<Json<Board>, JsonRejection>,
) -> Result<Code, ApiError> {
    let Json(board) =
        body.map_err(|_| error(Code::BAD_REQUEST, "Indique la largeur d’une case en mm."))?;
    let store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    available(&s, &store)?;
    if !(1.0..=100.0).contains(&board.square_mm) {
        return Err(error(
            Code::BAD_REQUEST,
            "Une case doit mesurer de 1 à 100 mm.",
        ));
    }
    let c = store
        .session
        .as_ref()
        .filter(|c| c.matches(&s.config) && (MIN_PHOTOS..=MAX_PHOTOS).contains(&c.count))
        .ok_or_else(|| conflict("Prends entre 12 et 24 photos avec les mêmes réglages."))?;
    let folder = s.config.data.join(&c.id);
    if !(1..=c.count).all(|n| folder.join(filename(n)).is_file()) {
        return Err(conflict(
            "Une photo de la série manque. Réinitialise la série.",
        ));
    }
    q.enqueue_calibration(c, board.square_mm)?;
    Ok(Code::ACCEPTED)
}

async fn photo(
    State(s): State<Shared>,
    Path((id, file)): Path<(String, String)>,
) -> Result<Response, ApiError> {
    let miss = || error(Code::NOT_FOUND, "Photo de calibration introuvable.");
    let n = file
        .strip_prefix("image_")
        .and_then(|f| f.strip_suffix(".jpg"))
        .and_then(|v| v.parse::<u32>().ok())
        .filter(|&n| n > 0 && filename(n) == file)
        .ok_or_else(miss)?;
    {
        let store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
        store
            .session
            .as_ref()
            .filter(|c| c.id == id && c.count >= n)
            .ok_or_else(miss)?;
    }
    let f = tokio::fs::File::open(s.config.data.join(id).join(file))
        .await
        .map_err(|_| miss())?;
    Ok(Response::builder()
        .header(header::CONTENT_TYPE, "image/jpeg")
        .body(Body::from_stream(ReaderStream::new(f)))
        .unwrap())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn model() -> LensProfile {
        LensProfile {
            width: 2328,
            height: 1748,
            params: [1400.0, 1401.0, 1164.0, 874.0, 0.01, -0.01, 0.0, 0.0],
            rms: 0.4,
            used: 12,
        }
    }

    #[test]
    fn bounds_match_the_node_and_reject_invalid_numbers() {
        assert!(model().valid());
        for (i, v) in [
            (0, 0.0),
            (1, 3.0),
            (2, 582.5),
            (3, 1730.0),
            (4, 2.0),
            (5, -4.0),
            (6, 0.1),
            (7, f64::NAN),
        ] {
            let mut profile = model();
            profile.params[i] = v;
            assert!(!profile.valid());
        }
        assert!(
            !LensProfile {
                rms: 1.51,
                ..model()
            }
            .valid()
        );
        assert!(!LensProfile { used: 9, ..model() }.valid());
        assert!(!valid_id("cal-../other"));
    }

    #[test]
    fn reset_keeps_the_last_success_only_for_matching_camera_settings() {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let mut cfg = Config {
            data: std::env::temp_dir().join(format!("vela-board-{stamp}")),
            real: true,
            full_res: false,
            focus: Some(4.0),
            reverse_arm: false,
            reverse_table: false,
        };
        fs::create_dir(&cfg.data).unwrap();
        let mut store = Store::default();
        store.replace(&cfg).unwrap();
        let series = store.session.as_mut().unwrap();
        series.count = 12;
        let id = series.id.clone();
        store.complete(&cfg, &id, 12, model()).unwrap();
        assert!(
            store
                .complete(
                    &cfg,
                    &id,
                    12,
                    LensProfile {
                        used: 13,
                        ..model()
                    }
                )
                .is_err()
        );
        store.replace(&cfg).unwrap();
        let saved = Store::load(&cfg.data).unwrap();
        assert_eq!(saved.compatible(&cfg), Some(&model()));
        assert_eq!(saved.session.as_ref().unwrap().count, 0);
        assert_ne!(saved.session.as_ref().unwrap().id, id);
        cfg.focus = Some(4.1);
        assert!(saved.compatible(&cfg).is_none());
        cfg.focus = Some(4.0);
        cfg.full_res = true;
        assert!(saved.compatible(&cfg).is_none());
        cfg.full_res = false;
        cfg.real = false;
        assert!(saved.compatible(&cfg).is_none());
        fs::remove_dir_all(&cfg.data).unwrap();
    }
}
