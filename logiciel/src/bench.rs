//! Essai ponctuel des sorties M1 et M2 du HAT.
use crate::motion::{Axis, Motors, PAR_DEGRE_BRAS, TOUR};
use std::io::{self, Write};
use std::sync::atomic::{AtomicBool, Ordering};

const USAGE: &str = "Usage : scanner-pi plateau|bras [--monte] [--inverse] [--tester]";

struct Test {
    axis: Axis,
    mounted: bool,
    reverse: bool,
    real: bool,
}

impl Test {
    fn parse(args: &[String]) -> Result<Self, String> {
        let mut axis = None;
        let (mut mounted, mut reverse, mut real) = (false, false, false);
        for arg in args {
            match arg.as_str() {
                "plateau" if axis.is_none() => axis = Some(Axis::Plateau),
                "bras" if axis.is_none() => axis = Some(Axis::Bras),
                "--monte" => mounted = true,
                "--inverse" => reverse = true,
                "--tester" => real = true,
                _ => return Err(format!("Argument inconnu ou en trop « {arg} ». {USAGE}")),
            }
        }
        Ok(Self {
            axis: axis.ok_or(USAGE)?,
            mounted,
            reverse,
            real,
        })
    }

    fn movement(&self) -> (u32, &'static str) {
        match (self.mounted, self.axis) {
            (false, _) => (400, "45° sur l’arbre moteur sans pignon"),
            (true, Axis::Plateau) => (TOUR / 24, "15° sur le plateau à vide"),
            (true, Axis::Bras) => (PAR_DEGRE_BRAS, "1° sur le bras soutenu, sans caméra"),
        }
    }
}

fn confirm() -> io::Result<bool> {
    println!("Vérifie la VREF, les câbles, le sens et le dégagement.");
    println!("Assure le bras avec une retenue indépendante. Éloigne les doigts des engrenages.");
    println!("Les DEUX moteurs seront libérés en fin de test.");
    print!("Tape OUI pour un mouvement unique ou Entrée pour annuler > ");
    io::stdout().flush()?;
    let mut reply = String::new();
    io::stdin().read_line(&mut reply)?;
    Ok(reply.trim() == "OUI")
}

pub fn run(args: &[String], cancel: &AtomicBool) -> Result<(), String> {
    if args.iter().any(|a| a == "-h" || a == "--help") {
        println!("{USAGE}");
        println!("Sans --monte, retire le pignon. Avec --monte, sécurise l’axe et son réducteur.");
        println!("--inverse change le sens. Sans --tester, simulation sans accès GPIO.");
        return Ok(());
    }
    let test = Test::parse(args)?;
    let (pulses, description) = test.movement();
    println!(
        "{:?} • BCM (STEP, DIR, EN) = {:?} • DIR = {}",
        test.axis,
        test.axis.pins(),
        u8::from(test.reverse)
    );
    println!("{pulses} impulsions • déplacement théorique de {description}.");
    if test.real && !confirm().map_err(|e| format!("Confirmation impossible ({e})."))? {
        println!("Annulé.");
        return Ok(());
    }
    if cancel.load(Ordering::Acquire) {
        return Err("Essai annulé.".into());
    }
    let mut motors = Motors::open(test.real)?;
    motors.turn(test.axis, pulses, test.reverse, cancel)?;
    motors.release()?;
    if test.real {
        println!("Impulsions envoyées. Moteurs libérés. Contrôle le déplacement réel.");
    } else {
        println!("Simulation terminée. Aucun accès aux GPIO.");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parse(line: &str) -> Result<Test, String> {
        Test::parse(
            &line
                .split_whitespace()
                .map(str::to_owned)
                .collect::<Vec<_>>(),
        )
    }

    #[test]
    fn bench_moves_at_sixteenth_steps() {
        let loose = parse("bras").unwrap();
        assert_eq!(loose.movement().0, 400);
        assert!(!loose.real && !loose.reverse);
        let arm = parse("bras --monte --inverse").unwrap();
        assert_eq!(arm.movement().0, 160);
        assert!(arm.reverse && !arm.real);
        let table = parse("--monte plateau --tester").unwrap();
        assert_eq!(table.movement().0, 800);
        assert!(table.real);
    }

    #[test]
    fn rejects_incomplete_or_ambiguous_test() {
        for args in ["", "--tester", "bras plateau", "bras --test", "bras --mon"] {
            assert!(parse(args).is_err());
        }
    }
}
