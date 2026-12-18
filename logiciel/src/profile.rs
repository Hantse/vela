use crate::motion::TOUR;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, PartialEq, Debug, Default, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Profile {
    Low,
    Medium,
    #[default]
    High,
    VeryHigh,
}

impl Profile {
    pub fn elevations(self) -> &'static [u32] {
        match self {
            Self::Low | Self::Medium => &[15, 30],
            Self::High => &[10, 20, 30, 40, 45],
            Self::VeryHigh => &[5, 10, 15, 20, 25, 30, 35, 40, 45],
        }
    }

    pub fn step(self) -> u32 {
        match self {
            Self::Low => 45,
            Self::Medium => 30,
            Self::High => 15,
            Self::VeryHigh => 5,
        }
    }

    pub fn views(self) -> u32 {
        360 / self.step()
    }
    pub fn total(self) -> u32 {
        self.views() * self.elevations().len() as u32
    }

    // Arrondi de la cible absolue. Un intervalle de 5° vaut 266 + 2/3 impulsions.
    pub fn target(self, index: u32) -> u32 {
        (index * TOUR + self.views() / 2) / self.views()
    }

    pub fn advance(self, index: u32) -> u32 {
        self.target(index + 1) - self.target(index)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Profile::*;

    #[test]
    fn exact_profiles_and_closed_loops() {
        for (profile, elevations, step, total) in [
            (Low, vec![15, 30], 45, 16),
            (Medium, vec![15, 30], 30, 24),
            (High, vec![10, 20, 30, 40, 45], 15, 120),
            (VeryHigh, vec![5, 10, 15, 20, 25, 30, 35, 40, 45], 5, 648),
        ] {
            assert_eq!(profile.elevations(), elevations);
            assert_eq!(profile.step(), step);
            assert_eq!(profile.total(), total);
            let mut pulses = 0;
            for k in 0..profile.views() {
                let error = (pulses as f64 * 360. / TOUR as f64 - (step * k) as f64).abs();
                assert!(error < 0.01);
                pulses += profile.advance(k);
            }
            assert_eq!(pulses, 19_200);
        }
        assert_eq!(VeryHigh.advance(0), 267);
        assert_eq!(VeryHigh.advance(1), 266);
        assert_eq!(VeryHigh.advance(2), 267);
    }
}
