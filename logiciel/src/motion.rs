//! Waveshare Stepper Motor HAT, deux DRV8825. Les DIP règlent le 1/16
//! (D0..D5 = ON, ON, OFF, ON, ON, OFF). Les lignes de mode restent libres.
//! nENBL doit être rappelé au 3,3 V hors commande. Retenue mécanique du bras requise.
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

pub const TOUR: u32 = 200 * 16 * 6;
pub const PAR_DEGRE_BRAS: u32 = 200 * 16 * 18 / 360;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Axis {
    Plateau,
    Bras,
}

impl Axis {
    /// Numéros BCM (STEP, DIR, nENBL) du HAT original, M1 puis M2.
    pub(crate) const fn pins(self) -> (u32, u32, u32) {
        match self {
            Self::Plateau => (19, 13, 12),
            Self::Bras => (18, 24, 4),
        }
    }
}

#[cfg(any(target_os = "linux", test))]
const IDLE: [(u32, bool); 6] = {
    let (ps, pd, pe) = Axis::Plateau.pins();
    let (bs, bd, be) = Axis::Bras.pins();
    [
        (pe, true),
        (be, true),
        (ps, false),
        (bs, false),
        (pd, false),
        (bd, false),
    ]
};

#[cfg(any(target_os = "linux", test))]
fn is_zero_2_w(compatible: &str) -> bool {
    let mut ids = compatible.split('\0');
    ids.clone().any(|id| id == "raspberrypi,model-zero-2-w") && ids.any(|id| id == "brcm,bcm2837")
}

#[cfg(target_os = "linux")]
mod pi {
    use super::{IDLE, is_zero_2_w};
    use gpiocdev::{Chip, Request, chip, line::Values};

    pub fn idle() -> Values {
        IDLE.into_iter()
            .map(|(pin, high)| (pin, high.into()))
            .collect()
    }

    pub fn controller() -> Result<std::path::PathBuf, String> {
        let board = std::fs::read_to_string("/proc/device-tree/compatible")
            .map_err(|e| format!("Identification du Raspberry Pi impossible ({e})."))?;
        if !is_zero_2_w(&board) {
            return Err("Commande réservée au Raspberry Pi Zero 2 W (BCM2837).".into());
        }
        for path in chip::chips().map_err(|e| format!("Inventaire GPIO impossible ({e})."))? {
            let info = Chip::from_path(&path)
                .and_then(|chip| chip.info())
                .map_err(|e| format!("Accès à {} impossible ({e}).", path.display()))?;
            if info.label == "pinctrl-bcm2835" {
                return Ok(path);
            }
        }
        Err("Contrôleur GPIO pinctrl-bcm2835 introuvable.".into())
    }
    pub fn acquire() -> Result<Request, String> {
        // Only reserve outputs after an explicit scan or bench confirmation.
        Request::builder()
            .on_chip(controller()?)
            .with_consumer("vela")
            .with_output_lines(&idle())
            .request()
            .map_err(|e| format!("Réservation des six GPIO impossible ({e})."))
    }
}

enum Driver {
    #[cfg(test)]
    Recorder,
    #[cfg(target_os = "linux")]
    Gpio(gpiocdev::Request),
    Released,
}

pub struct Motors {
    driver: Driver,
    #[cfg(test)]
    writes: Vec<(u32, bool)>,
}

fn check(cancel: &AtomicBool) -> Result<(), String> {
    if cancel.load(Ordering::Acquire) {
        Err("Mouvement annulé.".into())
    } else {
        Ok(())
    }
}

impl Motors {
    pub fn probe() -> Result<(), String> {
        #[cfg(target_os = "linux")]
        {
            pi::controller().map(|_| ())
        }
        #[cfg(not(target_os = "linux"))]
        {
            Err("Les moteurs nécessitent un Pi Zero 2 W.".into())
        }
    }

    pub fn open() -> Result<Self, String> {
        #[cfg(target_os = "linux")]
        {
            Ok(Self {
                driver: Driver::Gpio(pi::acquire()?),
                #[cfg(test)]
                writes: IDLE.to_vec(),
            })
        }
        #[cfg(not(target_os = "linux"))]
        {
            Err("Les moteurs nécessitent un Pi Zero 2 W.".into())
        }
    }

    #[cfg(test)]
    fn recorder() -> Self {
        Self {
            driver: Driver::Recorder,
            writes: IDLE.to_vec(),
        }
    }

    fn write(&mut self, pin: u32, high: bool) -> Result<(), String> {
        #[cfg(not(any(test, target_os = "linux")))]
        let _ = (pin, high);
        match &self.driver {
            Driver::Released => Err("Moteurs déjà libérés.".into()),
            #[cfg(test)]
            Driver::Recorder => {
                self.writes.push((pin, high));
                Ok(())
            }
            #[cfg(target_os = "linux")]
            Driver::Gpio(req) => req
                .set_value(pin, high.into())
                .map_err(|e| format!("Échec d’écriture GPIO {pin} ({e}).")),
        }
    }

    /// L'axe déplacé garde son couple entre deux photos, y compris pendant
    /// le déplacement de l'autre axe. Une erreur arrête les deux immédiatement.
    pub fn turn(
        &mut self,
        axis: Axis,
        pulses: u32,
        reverse: bool,
        cancel: &AtomicBool,
    ) -> Result<(), String> {
        if let Err(error) = self.move_axis(axis, pulses, reverse, cancel) {
            self.release().map_err(|e| format!("{error} {e}"))?;
            return Err(error);
        }
        Ok(())
    }

    fn move_axis(
        &mut self,
        axis: Axis,
        pulses: u32,
        reverse: bool,
        cancel: &AtomicBool,
    ) -> Result<(), String> {
        check(cancel)?;
        if pulses == 0 {
            return Ok(());
        }
        let (step, dir, en) = axis.pins();
        let wait = |ms| std::thread::sleep(Duration::from_millis(ms));
        self.write(dir, reverse)?;
        wait(10);
        check(cancel)?;
        self.write(en, false)?;
        wait(100);
        for _ in 0..pulses {
            check(cancel)?;
            self.write(step, true)?;
            wait(1);
            self.write(step, false)?;
            wait(2);
        }
        wait(150);
        check(cancel)
    }

    pub fn release(&mut self) -> Result<(), String> {
        match &self.driver {
            Driver::Released => (),
            #[cfg(test)]
            Driver::Recorder => self.writes.extend(IDLE),
            #[cfg(target_os = "linux")]
            Driver::Gpio(req) => req.set_values(&pi::idle()).map_err(|e| {
                format!("Arrêt des moteurs non confirmé ({e}). Soutiens le bras et coupe le 12 V.")
            })?,
        }
        self.driver = Driver::Released;
        Ok(())
    }
}

impl Drop for Motors {
    fn drop(&mut self) {
        if let Err(e) = self.release() {
            eprintln!("{e}");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_zero_2_w() {
        assert!(is_zero_2_w("raspberrypi,model-zero-2-w\0brcm,bcm2837\0"));
        assert!(!is_zero_2_w("raspberrypi,3-model-b\0brcm,bcm2837\0"));
        assert!(!is_zero_2_w("raspberrypi,model-zero-2-w\0"));
    }

    #[test]
    fn hat_idle_disables_both_axes_before_step_and_direction() {
        assert_eq!(
            IDLE,
            [
                (12, true),
                (4, true),
                (19, false),
                (18, false),
                (13, false),
                (24, false)
            ]
        );
        assert_eq!((TOUR, PAR_DEGRE_BRAS), (19_200, 160));
    }

    #[test]
    fn two_axes_hold_until_release() {
        let cancel = AtomicBool::new(false);
        let mut m = Motors::recorder();
        m.turn(Axis::Bras, 1, true, &cancel).unwrap();
        m.turn(Axis::Plateau, 2, false, &cancel).unwrap();
        assert_eq!(
            &m.writes[6..],
            &[
                (24, true),
                (4, false),
                (18, true),
                (18, false),
                (13, false),
                (12, false),
                (19, true),
                (19, false),
                (19, true),
                (19, false),
            ]
        );
        m.release().unwrap();
        m.release().unwrap();
        assert_eq!(&m.writes[16..], &IDLE);
        assert!(m.turn(Axis::Bras, 1, false, &cancel).is_err());
    }

    #[test]
    fn cancellation_disables_both_without_more_pulses() {
        let cancel = AtomicBool::new(false);
        let mut m = Motors::recorder();
        m.turn(Axis::Bras, 0, false, &cancel).unwrap();
        assert_eq!(m.writes, IDLE);
        m.turn(Axis::Bras, 1, false, &cancel).unwrap();
        cancel.store(true, Ordering::Release);
        assert!(m.turn(Axis::Plateau, TOUR, true, &cancel).is_err());
        assert_eq!(&m.writes[10..], &IDLE);
    }
}
