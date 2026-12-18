use crate::{
    camera::{self, check, wait},
    motion::{Axis, Motors, PAR_DEGRE_BRAS},
    profile::Profile,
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

pub struct Config {
    pub data: PathBuf,
    pub real: bool,
    pub full_res: bool,
    pub reverse_arm: bool,
    pub reverse_table: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Settings {
    pub profile: Profile,
    pub settle_ms: u32,
    pub simulation: bool,
    pub confirmed: bool,
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Status {
    pub id: String,
    pub started_at: u64,
    pub simulation: bool,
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
}

impl Status {
    fn idle(simulation: bool) -> Self {
        Self {
            id: String::new(),
            started_at: 0,
            simulation,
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
}

pub fn filename(n: u32) -> String {
    format!("image_{n:04}.jpg")
}

impl Scanner {
    pub fn new(config: Config, shutdown: Arc<AtomicBool>, stop: Arc<AtomicBool>) -> Self {
        let mut idle = Status::idle(!config.real);
        idle.timer = Timer::idle(Calibration::load(&config.data, config.full_res));
        let status = Mutex::new(idle);
        Self {
            config,
            shutdown,
            status,
            stop,
        }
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
        let mut s = self.lock();
        if s.busy() {
            return Err("Un scan est déjà en cours.");
        }
        if settings.simulation == self.config.real {
            return Err("Le mode du scanner a changé. Actualise la page.");
        }
        if !settings.confirmed {
            return Err("Confirme la préparation du scanner.");
        }
        if !(300..=5000).contains(&settings.settle_ms) {
            return Err("Stabilisation attendue entre 300 et 5 000 ms.");
        }
        self.stop.store(false, Ordering::Release);
        if self.shutdown.load(Ordering::Acquire) {
            return Err("Arrêt du service en cours.");
        }
        let time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| "Horloge du Pi invalide.")?;
        let p = settings.profile;
        *s = Status {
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
            timer: s.timer.begin(p, settings.settle_ms, settings.simulation),
            full_res: self.config.full_res,
            ..Status::idle(settings.simulation)
        };
        Ok(s.clone())
    }

    pub fn execute(&self, initial: Status) {
        let dir = self.config.data.join(&initial.id);
        let created = fs::create_dir(&dir);
        let result = match &created {
            Ok(()) => std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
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
        if self.config.real && status.taken > 0 {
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
    }

    fn shoot(&self, dir: &Path, start: &Status) -> Result<(), String> {
        let cfg = &self.config;
        let p = start.profile;
        check(&self.stop)?;
        if cfg.real {
            let bytes = fs2::available_space(dir).map_err(|e| e.to_string())?;
            // Budget de départ, puis contrôle régulier en cours de capture.
            if bytes
                < (u64::from(start.total) * if cfg.full_res { 12 } else { 3 } + 128) * 1024 * 1024
            {
                return Err("Espace libre insuffisant sur le Pi pour ce profil.".into());
            }
            camera::capture(dir, None, cfg.full_res, &self.stop)?;
            self.lock().timer.captured();
        }
        check(&self.stop)?;
        let mut motors = Motors::open(cfg.real)?;
        let result = self.cycle(dir, p, start.settle_ms, &mut motors);
        motors.release()?;
        result
    }

    fn cycle(
        &self,
        dir: &Path,
        p: Profile,
        settle_ms: u32,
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
            if cfg.real {
                self.lock()
                    .timer
                    .moved((height - previous) * PAR_DEGRE_BRAS);
            }
            previous = height;
            for k in 0..p.views() {
                {
                    let mut s = self.lock();
                    s.view = k + 1;
                    s.angle = k * p.step();
                    s.phase = "settling";
                }
                wait(if cfg.real { settle_ms.into() } else { 65 }, &self.stop)?;
                {
                    let mut s = self.lock();
                    s.phase = "capturing";
                    if cfg.real {
                        s.timer.settled(settle_ms);
                    }
                }
                let n = ring as u32 * p.views() + k + 1;
                let file = filename(n);
                if cfg.real {
                    if fs2::available_space(dir).map_err(|e| e.to_string())? < 128 * 1024 * 1024 {
                        return Err("Capture interrompue. Espace libre inférieur à 128 Mio.".into());
                    }
                    camera::capture(dir, Some(&file), cfg.full_res, &self.stop)?;
                } else {
                    wait(55, &self.stop)?;
                }
                let snapshot = {
                    let mut s = self.lock();
                    s.taken = n;
                    if cfg.real {
                        s.timer.captured();
                        s.photo = format!("api/scans/{}/{}", s.id, file);
                    }
                    s.timer.refresh();
                    s.clone()
                };
                snapshot.persist(dir)?;
                self.lock().phase = "rotating";
                // Dernier déplacement inclus pour refermer le tour. Pas de photo à 360°.
                motors.turn(Axis::Plateau, p.advance(k), cfg.reverse_table, &self.stop)?;
                if !cfg.real {
                    wait(30, &self.stop)?;
                }
                let mut s = self.lock();
                s.angle = (k + 1) * p.step() % 360;
                if cfg.real {
                    s.timer.moved(p.advance(k));
                } else {
                    s.timer.simulated_view();
                }
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn simulated() -> Scanner {
        Scanner::new(
            Config {
                data: std::env::temp_dir(),
                real: false,
                full_res: false,
                reverse_arm: false,
                reverse_table: false,
            },
            Arc::default(),
            Arc::default(),
        )
    }
    fn settings() -> Settings {
        Settings {
            profile: Profile::High,
            settle_ms: 1000,
            confirmed: true,
            simulation: true,
        }
    }
    #[test]
    fn one_scan_at_a_time() {
        let s = simulated();
        assert!(
            s.reserve(Settings {
                simulation: false,
                ..settings()
            })
            .is_err()
        );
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
        let s = simulated();
        s.shutdown.store(true, Ordering::Release);
        assert!(s.reserve(settings()).is_err());
    }
}
