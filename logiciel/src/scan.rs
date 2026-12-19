use crate::{
    calibration::{LensProfile, Store},
    camera::{self, check, wait},
    cube::{self, Dimensions},
    motion::{Axis, Motors, PAR_DEGRE_BRAS},
    profile::Profile,
    reconstruction::Queue,
    timing::{Calibration, Timer},
};
use serde::{Deserialize, Serialize};
use std::{
    fs,
    path::{Path, PathBuf},
    sync::{
        Arc, Mutex, MutexGuard,
        atomic::{AtomicBool, Ordering},
    },
    time::{SystemTime, UNIX_EPOCH},
};

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Hardware {
    pub camera_available: bool,
    pub motors_available: bool,
    pub hardware_message: String,
}

impl Hardware {
    pub fn probe() -> Self {
        let camera = camera::probe();
        let motors = Motors::probe();
        Self {
            camera_available: camera.is_ok(),
            motors_available: motors.is_ok(),
            hardware_message: [camera.err(), motors.err()]
                .into_iter()
                .flatten()
                .collect::<Vec<_>>()
                .join(" "),
        }
    }

    #[cfg(test)]
    pub fn fixture() -> Self {
        Self {
            camera_available: true,
            motors_available: true,
            hardware_message: String::new(),
        }
    }
}

pub struct Config {
    pub data: PathBuf,
    pub hardware: Hardware,
    pub full_res: bool,
    pub focus: Option<f64>,
    pub reverse_arm: bool,
    pub reverse_table: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Settings {
    pub profile: Profile,
    pub settle_ms: u32,
    pub confirmed: bool,
    pub reference_mm: Option<f64>,
    pub cube_mm: Option<Dimensions>,
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Status {
    pub id: String,
    pub started_at: u64,
    pub state: &'static str,
    pub phase: &'static str,
    pub profile: Profile,
    pub settle_ms: u32,
    pub taken: u32,
    pub total: u32,
    pub views: u32,
    pub rings: u32,
    pub ring: u32,
    pub view: u32,
    pub angle: u32,
    pub elevation: u32,
    pub message: String,
    pub photo: String,
    pub elevations: &'static [u32],
    pub step: u32,
    #[serde(flatten)]
    timer: Timer,
    pub full_res: bool,
    pub focus: Option<f64>,
    #[serde(rename = "cameraCalibrated")]
    pub calibrated: bool,
    pub reference_mm: Option<f64>,
    pub cube_mm: Option<Dimensions>,
    #[serde(skip)]
    pub lens_profile: Option<LensProfile>,
}

impl Status {
    fn idle() -> Self {
        Self {
            id: String::new(),
            started_at: 0,
            state: "idle",
            phase: "idle",
            profile: Profile::default(),
            settle_ms: 1000,
            taken: 0,
            total: 0,
            views: 0,
            rings: 0,
            ring: 0,
            view: 0,
            angle: 0,
            elevation: 0,
            message: String::new(),
            photo: String::new(),
            elevations: &[],
            step: 0,
            timer: Timer::idle(Calibration::default()),
            full_res: false,
            focus: None,
            calibrated: false,
            reference_mm: None,
            cube_mm: None,
            lens_profile: None,
        }
    }

    pub fn busy(&self) -> bool {
        matches!(self.state, "running" | "stopping")
    }
    fn persist(&self, dir: &Path) -> Result<(), String> {
        let tmp = dir.join("manifest.tmp");
        let bytes = serde_json::to_vec_pretty(self).map_err(|e| e.to_string())?;
        fs::write(&tmp, bytes)
            .and_then(|_| fs::rename(tmp, dir.join("manifest.json")))
            .map_err(|e| format!("Écriture du suivi impossible ({e})."))
    }
}

pub struct Scanner {
    pub config: Config,
    pub shutdown: Arc<AtomicBool>,
    status: Mutex<Status>,
    pub stop: Arc<AtomicBool>,
    pub calibration: Mutex<Store>,
    queue: Queue,
}

pub fn filename(n: u32) -> String {
    format!("image_{n:04}.jpg")
}

impl Scanner {
    pub fn new(
        config: Config,
        shutdown: Arc<AtomicBool>,
        stop: Arc<AtomicBool>,
        queue: Queue,
    ) -> Result<Self, String> {
        let mut idle = Status::idle();
        idle.timer = Timer::idle(Calibration::load(&config.data, config.full_res));
        idle.full_res = config.full_res;
        idle.focus = config.focus;
        let calibration = Mutex::new(Store::load(&config.data)?);
        let status = Mutex::new(idle);
        Ok(Self {
            config,
            shutdown,
            status,
            stop,
            calibration,
            queue,
        })
    }

    fn lock(&self) -> MutexGuard<'_, Status> {
        self.status.lock().unwrap_or_else(|e| e.into_inner())
    }
    pub fn current(&self) -> Status {
        let mut current = self.lock().clone();
        current.timer.refresh();
        current
    }
    pub fn cancel(&self) -> Status {
        let mut s = self.lock();
        if s.busy() {
            self.stop.store(true, Ordering::Release);
            s.state = "stopping";
            s.timer.refresh();
        }
        s.clone()
    }
    // Réservation et changement de mode sous le même verrou, même avec deux navigateurs.
    pub fn reserve(&self, settings: Settings) -> Result<Status, &'static str> {
        // Ordre unique des verrous pour les deux usages de la caméra.
        let calibration = self.calibration.lock().unwrap_or_else(|e| e.into_inner());
        if calibration.capturing {
            return Err("Une photo de calibration est en cours.");
        }
        let mut s = self.lock();
        if s.busy() {
            return Err("Un scan est déjà en cours.");
        }
        if !self.config.hardware.camera_available || !self.config.hardware.motors_available {
            return Err("Caméra ou contrôleur GPIO indisponible sur le Pi.");
        }
        if !settings.confirmed {
            return Err("Confirme la préparation du scanner.");
        }
        if !(300..=5000).contains(&settings.settle_ms) {
            return Err("Stabilisation attendue entre 300 et 5 000 ms.");
        }
        let lens_profile = calibration.compatible(&self.config).cloned();
        if let Some(mm) = settings.reference_mm {
            if !(130.0..=150.0).contains(&mm) {
                return Err(
                    "La distance mesurée sur le disque doit être comprise entre 130 et 150 mm.",
                );
            }
            if lens_profile.is_none() {
                return Err(
                    "Une calibration compatible est nécessaire pour le disque de référence.",
                );
            }
        }
        if let Some(values) = settings.cube_mm {
            if !cube::valid_calipers(values) {
                return Err("Indique les trois mesures du cube entre 40 et 60 mm.");
            }
            if settings.reference_mm.is_none() || lens_profile.is_none() {
                return Err(
                    "Le contrôle du cube exige un scan réel avec calibration et disque de référence.",
                );
            }
        }
        self.stop.store(false, Ordering::Release);
        if self.shutdown.load(Ordering::Acquire) {
            return Err("Arrêt du service en cours.");
        }
        let time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| "Horloge du Pi invalide.")?;
        let p = settings.profile;
        let next = Status {
            id: format!("scan-{}", time.as_nanos()),
            started_at: time.as_secs(),
            state: "running",
            phase: "preparing",
            profile: p,
            settle_ms: settings.settle_ms,
            rings: p.elevations().len() as u32,
            views: p.views(),
            total: p.total(),
            elevations: p.elevations(),
            step: p.step(),
            timer: s.timer.begin(p, settings.settle_ms),
            full_res: self.config.full_res,
            focus: calibration.scan_focus(&self.config),
            reference_mm: settings.reference_mm,
            cube_mm: settings.cube_mm,
            calibrated: lens_profile.is_some(),
            lens_profile,
            ..Status::idle()
        };
        // Réserver avant de publier le scan, sans garder le verrou du nœud
        // pendant la capture. Une requête refusée ne démarre aucun mouvement.
        if next.cube_mm.is_some() {
            self.queue.reserve_cube(&next)?;
        }
        *s = next;
        Ok(s.clone())
    }

    pub fn execute(&self, initial: Status) {
        let dir = self.config.data.join(&initial.id);
        let created = fs::create_dir(&dir);
        let result = match &created {
            Ok(()) => std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                if let Some(profile) = &initial.lens_profile {
                    profile.save(&dir)?;
                }
                initial.persist(&dir)?;
                self.shoot(&dir, &initial)
            }))
            .unwrap_or_else(|_| Err("Erreur interne. Vérifie le scanner.".into())),
            Err(e) => Err(format!("Création du dossier de capture impossible ({e}).")),
        };
        // Ne pas libérer la réservation tant que les axes et le manifeste ne sont pas finalisés.
        let mut status = self.lock();
        let mut end = if self.stop.load(Ordering::Acquire) {
            "cancelled"
        } else if result.is_err() {
            "error"
        } else {
            "completed"
        };
        if let Err(e) = result {
            if end == "error" || e.contains("non confirmé") {
                end = "error";
                eprintln!("{e}");
                status.message = e;
            }
        }
        status.timer.finish();
        if status.taken > 0 {
            if let Err(e) = status
                .timer
                .calibration
                .save(&self.config.data, self.config.full_res)
            {
                eprintln!("Mémorisation des durées impossible ({e}).");
            }
        }
        status.state = end;
        status.phase = end;
        if created.is_ok() {
            if let Err(e) = status.persist(&dir) {
                status.message = e;
                status.state = "error";
                status.phase = "error";
            }
        }
        if status.cube_mm.is_some() {
            self.queue.capture_finished(&status);
        }
    }

    fn shoot(&self, dir: &Path, start: &Status) -> Result<(), String> {
        let cfg = &self.config;
        let p = start.profile;
        check(&self.stop)?;
        let bytes = fs2::available_space(dir).map_err(|e| e.to_string())?;
        // Budget de départ, puis contrôle régulier en cours de capture.
        if bytes < (u64::from(start.total) * if cfg.full_res { 12 } else { 3 } + 128) * 1024 * 1024
        {
            return Err("Espace libre insuffisant sur le Pi pour ce profil.".into());
        }
        camera::capture(dir, None, cfg.full_res, start.focus, &self.stop)?;
        self.lock().timer.captured();
        check(&self.stop)?;
        let mut motors = Motors::open()?;
        let result = self.cycle(dir, p, start.settle_ms, start.focus, &mut motors);
        motors.release()?;
        result
    }

    fn cycle(
        &self,
        dir: &Path,
        p: Profile,
        settle_ms: u32,
        focus: Option<f64>,
        motors: &mut Motors,
    ) -> Result<(), String> {
        let cfg = &self.config;
        let mut previous = 0;
        for (ring, &height) in p.elevations().iter().enumerate() {
            {
                let mut s = self.lock();
                s.ring = ring as u32 + 1;
                s.elevation = height;
                s.view = 1;
                s.angle = 0;
                s.phase = "lifting";
            }
            motors.turn(
                Axis::Bras,
                (height - previous) * PAR_DEGRE_BRAS,
                cfg.reverse_arm,
                &self.stop,
            )?;
            self.lock()
                .timer
                .moved((height - previous) * PAR_DEGRE_BRAS);
            previous = height;
            for k in 0..p.views() {
                {
                    let mut s = self.lock();
                    s.view = k + 1;
                    s.angle = k * p.step();
                    s.phase = "settling";
                }
                wait(settle_ms.into(), &self.stop)?;
                {
                    let mut s = self.lock();
                    s.phase = "capturing";
                    s.timer.settled(settle_ms);
                }
                let n = ring as u32 * p.views() + k + 1;
                let file = filename(n);
                if fs2::available_space(dir).map_err(|e| e.to_string())? < 128 * 1024 * 1024 {
                    return Err("Capture interrompue. Espace libre inférieur à 128 Mio.".into());
                }
                camera::capture(dir, Some(&file), cfg.full_res, focus, &self.stop)?;
                let snapshot = {
                    let mut s = self.lock();
                    s.taken = n;
                    s.timer.captured();
                    s.photo = format!("api/scans/{}/{}", s.id, file);
                    s.timer.refresh();
                    s.clone()
                };
                snapshot.persist(dir)?;
                self.lock().phase = "rotating";
                // Dernier déplacement inclus pour refermer le tour. Pas de photo à 360°.
                motors.turn(Axis::Plateau, p.advance(k), cfg.reverse_table, &self.stop)?;
                let mut s = self.lock();
                s.angle = (k + 1) * p.step() % 360;
                s.timer.moved(p.advance(k));
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn scanner_fixture() -> Scanner {
        Scanner::new(
            Config {
                data: std::env::temp_dir(),
                hardware: Hardware::fixture(),
                full_res: false,
                focus: None,
                reverse_arm: false,
                reverse_table: false,
            },
            Arc::default(),
            Arc::default(),
            Arc::default(),
        )
        .unwrap()
    }
    fn settings() -> Settings {
        Settings {
            profile: Profile::High,
            settle_ms: 1000,
            confirmed: true,
            reference_mm: None,
            cube_mm: None,
        }
    }
    #[test]
    fn reject_legacy_requests_and_uncalibrated_metric_scans() {
        let scanner = scanner_fixture();
        let old = r#"{"profile":"low","settleMs":1000,"confirmed":true,"simulation":true}"#;
        assert!(serde_json::from_str::<Settings>(old).is_err());
        scanner.calibration.lock().unwrap().capturing = true;
        assert!(scanner.reserve(settings()).is_err());
        scanner.calibration.lock().unwrap().capturing = false;
        assert!(
            scanner
                .reserve(Settings {
                    reference_mm: Some(140.0),
                    ..settings()
                })
                .is_err()
        );
        assert!(!scanner.reserve(settings()).unwrap().calibrated);
    }

    #[test]
    fn camera_profile_does_not_shadow_the_timing_calibration_in_history() {
        let s = scanner_fixture();
        let mut scan = s.reserve(settings()).unwrap();
        scan.calibrated = true;
        let bytes = serde_json::to_vec(&scan).unwrap();
        let entry: crate::archive::Entry = serde_json::from_slice(&bytes).unwrap();
        assert!(entry.calibrated);
        let mut old: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
        old.as_object_mut().unwrap().remove("cameraCalibrated");
        old["calibrated"] = true.into();
        assert!(
            !serde_json::from_value::<crate::archive::Entry>(old)
                .unwrap()
                .calibrated
        );
    }

    #[test]
    fn missing_hardware_never_starts_a_scan() {
        let mut s = scanner_fixture();
        s.config.hardware.camera_available = false;
        assert!(s.reserve(settings()).is_err());
        s.config.hardware.camera_available = true;
        s.config.hardware.motors_available = false;
        assert!(s.reserve(settings()).is_err());
        assert_eq!(s.current().state, "idle");
    }

    #[test]
    fn one_scan_at_a_time() {
        let s = scanner_fixture();
        assert!(
            s.reserve(Settings {
                confirmed: false,
                ..settings()
            })
            .is_err()
        );
        assert!(
            s.reserve(Settings {
                settle_ms: 0,
                ..settings()
            })
            .is_err()
        );
        assert_eq!(s.reserve(settings()).unwrap().total, 120);
        assert!(s.reserve(settings()).is_err());
        assert_eq!(s.cancel().state, "stopping");
        assert!(s.reserve(settings()).is_err());
        assert!(s.stop.load(Ordering::Acquire));
    }
    #[test]
    fn never_start_during_shutdown() {
        let s = scanner_fixture();
        s.shutdown.store(true, Ordering::Release);
        assert!(s.reserve(settings()).is_err());
    }
}
