//! One job per Pi. The service owns the camera even when the browser disconnects.
//! No path in this module initializes the motor controller.
use super::*;
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

#[derive(Clone)]
pub(super) struct Progress {
    pub state: &'static str,
    pub message: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(super) struct Options {
    square_mm: f64,
    focus: Option<f64>,
}

#[derive(Deserialize)]
struct Inspection {
    accepted: bool,
    message: String,
}

// The service only executes helpers from its own installation, never a scan directory.
pub(super) fn helper() -> Option<PathBuf> {
    let path = std::env::current_exe().ok()?.with_file_name("calibrate.py");
    (cfg!(target_os = "linux") && path.is_file() && path.with_file_name("metric.py").is_file())
        .then_some(path)
}

fn reserve(store: &mut Store, cfg: &Config, options: &Options) -> Result<(), ApiError> {
    if !(1.0..=100.0).contains(&options.square_mm)
        || options.focus.is_some_and(|v| !(0.0..=32.0).contains(&v))
    {
        return Err(error(
            Code::BAD_REQUEST,
            "Vérifie la taille des cases et la position de l’objectif.",
        ));
    }
    if options.focus.is_some() && cfg.focus.is_some() && options.focus != cfg.focus {
        return Err(conflict(
            "La mise au point est déjà imposée par la configuration du Pi.",
        ));
    }
    if let Some(c) = &store.session {
        if c.solved || c.square_mm.is_none() {
            return Err(conflict(
                "Recommence la série avant de lancer une nouvelle calibration.",
            ));
        }
        if c.count > 0
            && (!c.matches(cfg)
                || c.square_mm != Some(options.square_mm)
                || options.focus.is_some_and(|f| f != c.focus))
        {
            return Err(conflict(
                "Reprends avec les mêmes réglages ou recommence la série.",
            ));
        }
    }
    store.capturing = true;
    store.progress = Some(Progress {
        state: "auto",
        message: "Garde le damier net au centre, à la distance de l’objet.".into(),
    });
    Ok(())
}

pub(super) async fn start(
    State(s): State<Shared>,
    body: Result<Json<Options>, JsonRejection>,
) -> Result<Code, ApiError> {
    let Json(options) =
        body.map_err(|_| error(Code::BAD_REQUEST, "Paramètres de calibration invalides."))?;
    let script = {
        let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
        available(&s, &store)?;
        let script =
            helper().ok_or_else(|| conflict("Installe le kit Pi avec la calibration locale."))?;
        s.stop.store(false, Ordering::Release);
        if s.shutdown.load(Ordering::Acquire) {
            return Err(conflict("Arrêt du service en cours."));
        }
        reserve(&mut store, &s.config, &options)?;
        script
    };
    tokio::task::spawn_blocking(move || {
        let result =
            std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| run(&s, &script, &options)))
                .unwrap_or_else(|_| Err("Erreur interne de calibration.".to_string()));
        let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
        store.capturing = false;
        store.progress = match result {
            Ok(()) => None,
            Err(_) if s.stop.load(Ordering::Acquire) => Some(Progress {
                state: "paused",
                message: "En pause. Les vues validées sont enregistrées.".into(),
            }),
            Err(message) => Some(Progress {
                state: "error",
                message,
            }),
        };
    });
    Ok(Code::ACCEPTED)
}

pub(super) async fn pause(State(s): State<Shared>) -> Result<Code, ApiError> {
    let store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    if !store.capturing || store.progress.is_none() {
        return Err(conflict("Aucune calibration automatique en cours."));
    }
    s.stop.store(true, Ordering::Release);
    Ok(Code::ACCEPTED)
}

fn update(s: &Shared, state: &'static str, message: impl Into<String>) {
    let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    store.progress = Some(Progress {
        state,
        message: message.into(),
    });
}

fn python<T: serde::de::DeserializeOwned>(
    s: &Shared,
    script: &Dir,
    c: &Session,
    action: &str,
    arg: &str,
) -> Result<T, String> {
    camera::check(&s.stop)?;
    let mut child = Command::new("python3")
        .args(["-I", "-B"])
        .arg(script)
        .args([
            action,
            &c.width.to_string(),
            &c.height.to_string(),
            arg,
            &c.count.to_string(),
        ])
        .current_dir(s.config.data.join(&c.id))
        .env_remove("VELA_NODE_TOKEN")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Python indisponible sur le Pi ({e})."))?;
    let start = Instant::now();
    loop {
        match child.try_wait() {
            Ok(Some(_)) => break,
            Ok(None)
                if start.elapsed() < Duration::from_secs(120)
                    && camera::wait(80, &s.stop).is_ok() => {}
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return Err("Analyse interrompue ou trop longue. Vérifie la charge du Pi.".into());
            }
        }
    }
    let output = child
        .wait_with_output()
        .map_err(|e| format!("Lecture du résultat impossible ({e})."))?;
    if !output.status.success() {
        let stderr = String::from_utf8_lossy(&output.stderr);
        eprintln!("Calibration {action}: {stderr}");
        let msg = stderr.trim();
        return Err(if msg.is_empty() || msg.contains('\n') || msg.len() > 320 {
            "L’analyse a échoué. Vérifie le damier et l’installation du kit Pi.".into()
        } else {
            msg.to_string()
        });
    }
    serde_json::from_slice(&output.stdout).map_err(|_| "Réponse invalide du calcul optique.".into())
}

fn failure((_, Json(e)): ApiError) -> String {
    e["error"]
        .as_str()
        .unwrap_or("Enregistrement impossible.")
        .to_owned()
}

fn run(s: &Shared, script: &Dir, options: &Options) -> Result<(), String> {
    let cfg = &s.config;
    let resume = s
        .calibration
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .session
        .clone()
        .filter(|c| c.count > 0);
    let mut c = if let Some(c) = resume {
        c
    } else {
        let focus = match cfg.focus.or(options.focus) {
            Some(f) => f,
            None => camera::autofocus(&cfg.data, cfg.full_res, &s.stop)?,
        };
        camera::check(&s.stop)?;
        let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
        store
            .new_series(cfg, focus, Some(options.square_mm))
            .map_err(failure)?;
        store.session.clone().unwrap()
    };
    let dir = cfg.data.join(&c.id);
    let mut misses = 0;
    while c.count < c.target {
        camera::check(&s.stop)?;
        if fs2::available_space(&dir).map_err(|e| e.to_string())? < 144 * 1024 * 1024 {
            return Err("Espace libre insuffisant pour un cliché.".into());
        }
        let name = filename(c.count + 1);
        camera::capture(&dir, Some(&name), cfg.full_res, Some(c.focus), &s.stop)?;
        let result = python::<Inspection>(s, script, &c, "inspect", &name);
        if !matches!(&result, Ok(r) if r.accepted) {
            let _ = fs::remove_file(dir.join(&name));
        }
        let view = result?;
        c.attempts = c.attempts.saturating_add(1);
        if view.accepted {
            c.count += 1;
            misses = 0;
        } else {
            misses += 1;
        }
        {
            let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
            let mut next = store.clone();
            next.session = Some(c.clone());
            next.persist(&cfg.data).map_err(failure)?;
            *store = next;
        }
        if misses >= 6 {
            return Err(format!(
                "Six vues refusées. {} Reprends quand le damier est prêt.",
                view.message
            ));
        }
        update(s, "auto", view.message);
        if c.count < c.target {
            camera::wait(2400, &s.stop)?;
        }
    }
    update(s, "localSolve", "Calcul du profil optique sur le Pi…");
    let result = python::<LensProfile>(s, script, &c, "solve", &options.square_mm.to_string());
    let mut store = s.calibration.lock().unwrap_or_else(|e| e.into_inner());
    camera::check(&s.stop)?;
    match result {
        Ok(model) => store.complete(cfg, &c.id, c.count, model).map_err(failure),
        Err(message) if c.count < MAX_PHOTOS => {
            // Resume with more diverse views instead of solving the identical data again.
            c.target = (c.count + 4).min(MAX_PHOTOS);
            let mut next = store.clone();
            next.session = Some(c);
            next.persist(&cfg.data).map_err(failure)?;
            *store = next;
            Err(format!("{message} Reprends pour ajouter quatre vues."))
        }
        Err(message) => Err(message),
    }
}
