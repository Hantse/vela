use crate::{
    motion::{PAR_DEGRE_BRAS, TOUR},
    profile::Profile,
};
use serde::{Deserialize, Serialize};
use std::{
    fs,
    path::{Path, PathBuf},
    time::Instant,
};

// Une moyenne glissante par résolution. Aucun apprentissage en simulation.
#[derive(Clone, Copy, Serialize, Deserialize)]
pub struct Calibration {
    camera_ms: u64,
    pulse_us: u64,
    measured: bool,
}
impl Default for Calibration {
    fn default() -> Self {
        Self {
            camera_ms: 2500,
            pulse_us: 3000,
            measured: false,
        }
    }
}

impl Calibration {
    fn file(dir: &Path, full: bool) -> PathBuf {
        dir.join(if full {
            "temps-16mp.json"
        } else {
            "temps-4mp.json"
        })
    }
    pub fn load(dir: &Path, full: bool) -> Self {
        fs::read(Self::file(dir, full))
            .ok()
            .and_then(|b| serde_json::from_slice::<Self>(&b).ok())
            .filter(|c| {
                (100..=30_000).contains(&c.camera_ms) && (3000..=20000).contains(&c.pulse_us)
            })
            .unwrap_or_default()
    }
    pub fn save(self, dir: &Path, full: bool) -> std::io::Result<()> {
        let path = Self::file(dir, full);
        let tmp = path.with_extension("tmp");
        fs::write(&tmp, serde_json::to_vec(&self)?)?;
        fs::rename(tmp, path)
    }
    fn estimates(self) -> Estimates {
        let estimate = |p| Work::new(p, 1000).millis(self);
        Estimates {
            low: estimate(Profile::Low),
            medium: estimate(Profile::Medium),
            high: estimate(Profile::High),
            very_high: estimate(Profile::VeryHigh),
        }
    }
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "kebab-case")]
struct Estimates {
    low: u64,
    medium: u64,
    high: u64,
    very_high: u64,
}

#[derive(Clone, Default)]
struct Work {
    pulses: u32,
    moves: u32,
    photos: u32,
    wait_ms: u32,
}
impl Work {
    fn new(profile: Profile, settle: u32) -> Self {
        let rings = profile.elevations().len() as u32;
        let height = profile.elevations().last().copied().unwrap_or(0);
        Self {
            pulses: rings * TOUR + height * PAR_DEGRE_BRAS,
            moves: profile.total() + rings,
            photos: profile.total() + 1,
            wait_ms: profile.total() * settle,
        }
    }
    fn millis(&self, c: Calibration) -> u64 {
        // 10 ms pour DIR, 100 ms pour EN, 150 ms après le mouvement.
        u64::from(self.pulses) * c.pulse_us / 1000
            + u64::from(self.moves) * 260
            + u64::from(self.photos) * c.camera_ms
            + u64::from(self.wait_ms)
    }
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Timer {
    elapsed_ms: u64,
    remaining_ms: u64,
    capture_ms: u64,
    calibrated: bool,
    estimates: Estimates,
    #[serde(skip)]
    pub calibration: Calibration,
    #[serde(skip)]
    start: Option<Instant>,
    #[serde(skip)]
    checkpoint: Instant,
    #[serde(skip)]
    work: Work,
    #[serde(skip)]
    sim_total: u32,
    #[serde(skip)]
    sim_done: u32,
}
impl Timer {
    pub fn idle(c: Calibration) -> Self {
        Self {
            start: None,
            checkpoint: Instant::now(),
            elapsed_ms: 0,
            remaining_ms: 0,
            calibration: c,
            capture_ms: c.camera_ms,
            calibrated: c.measured,
            estimates: c.estimates(),
            work: Work::default(),
            sim_total: 0,
            sim_done: 0,
        }
    }
    pub fn begin(&self, p: Profile, settle: u32, simulation: bool) -> Self {
        let mut timer = Self::idle(self.calibration);
        timer.start = Some(timer.checkpoint);
        if simulation {
            timer.sim_total = p.total();
        } else {
            timer.work = Work::new(p, settle);
        }
        timer.refresh();
        timer
    }
    pub fn refresh(&mut self) {
        let Some(start) = self.start else { return };
        let now = Instant::now();
        self.elapsed_ms = now.duration_since(start).as_millis() as u64;
        let elapsed_phase = now.duration_since(self.checkpoint).as_millis() as u64;
        let budget = if self.sim_total > 0 {
            let mean = if self.sim_done == 0 {
                150
            } else {
                self.checkpoint.duration_since(start).as_millis() as u64 / u64::from(self.sim_done)
            };
            u64::from(self.sim_total - self.sim_done) * mean
        } else {
            self.work.millis(self.calibration)
        };
        self.remaining_ms = budget.saturating_sub(elapsed_phase).max(1);
        self.capture_ms = self.calibration.camera_ms;
        self.calibrated = self.calibration.measured;
        self.estimates = self.calibration.estimates();
    }
    pub fn moved(&mut self, pulses: u32) {
        let elapsed_us = self.checkpoint.elapsed().as_micros() as u64;
        self.checkpoint = Instant::now();
        self.work.moves -= 1;
        self.work.pulses -= pulses;
        let sample = (elapsed_us.saturating_sub(260000) / u64::from(pulses)).clamp(3000, 20000);
        self.calibration.pulse_us = (self.calibration.pulse_us * 3 + sample) / 4;
    }
    pub fn settled(&mut self, ms: u32) {
        self.work.wait_ms -= ms;
        self.checkpoint = Instant::now();
    }
    pub fn captured(&mut self) {
        let ms = self.checkpoint.elapsed().as_millis() as u64;
        self.checkpoint = Instant::now();
        self.work.photos -= 1;
        let c = &mut self.calibration;
        let sample = ms.clamp(100, 30000);
        c.camera_ms = if c.measured {
            (c.camera_ms * 3 + sample) / 4
        } else {
            sample
        };
        c.measured = true;
    }
    pub fn simulated_view(&mut self) {
        self.sim_done += 1;
        self.checkpoint = Instant::now();
    }
    pub fn finish(&mut self) {
        self.refresh();
        self.start = None;
        self.remaining_ms = 0;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn estimate_has_camera_check_stops_lift_and_last_move() {
        let c = Calibration::default();
        assert_eq!(
            c.estimates().low,
            2 * 57600 + 30 * 480 + 18 * 260 + 17 * 2500 + 16 * 1000
        );
        assert_eq!(c.estimates().high, 764600);
        assert_eq!(c.estimates().very_high, 2_981_320);
        assert_eq!(
            Work::new(Profile::High, 1300).millis(c),
            c.estimates().high + 120 * 300
        );
    }
    #[test]
    fn simulation_does_not_change_physical_estimates() {
        let mut timer = Timer::idle(Calibration::default()).begin(Profile::High, 1500, true);
        assert_eq!(timer.remaining_ms, 120 * 150);
        timer.simulated_view();
        timer.finish();
        assert_eq!(timer.remaining_ms, 0);
        assert!(!timer.calibrated);
        assert_eq!(timer.estimates.high, 764600);
    }
    #[test]
    fn real_budget_consumes_each_operation() {
        let p = Profile::VeryHigh;
        let mut t = Timer::idle(Calibration::default()).begin(p, 1000, false);
        t.captured();
        let mut last = 0;
        for &h in p.elevations() {
            t.moved((h - last) * PAR_DEGRE_BRAS);
            last = h;
            for k in 0..p.views() {
                t.settled(1000);
                t.captured();
                t.moved(p.advance(k));
            }
        }
        assert_eq!(t.work.millis(t.calibration), 0);
        t.finish();
        assert!(t.calibrated);
        assert_eq!(t.remaining_ms, 0);
    }
}
