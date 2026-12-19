use std::{
    fs::{self, File},
    io::{Read, Seek, SeekFrom},
    path::Path,
    process::{Command, Stdio},
    sync::atomic::{AtomicBool, Ordering},
    thread,
    time::{Duration, Instant},
};

// Listing cameras does not capture an image or request a GPIO line.
pub fn probe() -> Result<(), String> {
    let mut child = Command::new("rpicam-still")
        .arg("--list-cameras")
        .env_remove("VELA_NODE_TOKEN")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|_| "rpicam-still indisponible sur cet appareil.".to_string())?;
    let start = Instant::now();
    loop {
        match child.try_wait() {
            Ok(Some(_)) => break,
            Ok(None) if start.elapsed() < Duration::from_secs(8) => {
                thread::sleep(Duration::from_millis(50))
            }
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return Err("La caméra ne répond pas. Vérifie la nappe et le pilote.".into());
            }
        }
    }
    let out = child.wait_with_output().map_err(|e| e.to_string())?;
    let listed = [out.stdout, out.stderr].iter().any(|b| {
        String::from_utf8_lossy(b).lines().any(|line| {
            line.split_once(':')
                .is_some_and(|(index, name)| index.trim() == "0" && !name.trim().is_empty())
        })
    });
    if out.status.success() && listed {
        Ok(())
    } else {
        Err("Aucune caméra détectée. Vérifie la nappe et le pilote, puis redémarre le Pi.".into())
    }
}

pub fn check(stop: &AtomicBool) -> Result<(), String> {
    if stop.load(Ordering::Acquire) {
        Err("Arrêt demandé.".into())
    } else {
        Ok(())
    }
}

pub fn wait(ms: u64, stop: &AtomicBool) -> Result<(), String> {
    let delay = Duration::from_millis(ms);
    let begin = Instant::now();
    loop {
        check(stop)?;
        let remaining = delay.saturating_sub(begin.elapsed());
        if remaining.is_zero() {
            return Ok(());
        }
        thread::sleep(remaining.min(Duration::from_millis(20)));
    }
}

pub fn parse_focus(value: &str) -> Result<f64, String> {
    value
        .parse::<f64>()
        .ok()
        .filter(|n| (0.0..=32.0).contains(n))
        .ok_or_else(|| "SCANNER_LENS_POSITION attend une valeur de 0 à 32.".into())
}

pub fn resolution(full_res: bool) -> (u32, u32) {
    if full_res { (4656, 3496) } else { (2328, 1748) }
}

// Ignorer les segments EXIF (dont la vignette) et lire les dimensions du cadre JPEG.
fn frame_size(file: &mut File) -> std::io::Result<(u32, u32)> {
    file.seek(SeekFrom::Start(2))?;
    while file.stream_position()? < 1024 * 1024 {
        let mut marker = [0; 4];
        file.read_exact(&mut marker)?;
        let len = u16::from_be_bytes([marker[2], marker[3]]);
        if marker[0] != 0xff || len < 2 || matches!(marker[1], 0xda | 0xd9) {
            break;
        }
        if matches!(marker[1], 0xc0..=0xc3) && len >= 8 {
            let mut size = [0; 5];
            file.read_exact(&mut size)?;
            return Ok((
                u16::from_be_bytes([size[3], size[4]]) as u32,
                u16::from_be_bytes([size[1], size[2]]) as u32,
            ));
        }
        file.seek(SeekFrom::Current(i64::from(len) - 2))?;
    }
    Err(std::io::Error::other("Taille JPEG introuvable"))
}

fn verify(path: &Path, required: Option<(u32, u32)>) -> std::io::Result<()> {
    let mut file = File::open(path)?;
    let mut start = [0; 2];
    let mut end = [0; 2];
    file.read_exact(&mut start)?;
    file.seek(SeekFrom::End(-2))?;
    file.read_exact(&mut end)?;
    if start != [0xff, 0xd8] || end != [0xff, 0xd9] || file.metadata()?.len() <= 1024 {
        return Err(std::io::Error::other("JPEG incomplet"));
    }
    if let Some(size) = required {
        if frame_size(&mut file)? != size {
            return Err(std::io::Error::other("Résolution de la photo incorrecte"));
        }
    }
    Ok(())
}

fn camera_command(full_res: bool, focus: Option<f64>) -> Command {
    let (width, height) = resolution(full_res);
    let mut cmd = Command::new("rpicam-still");
    cmd.env_remove("VELA_NODE_TOKEN").args([
        "--nopreview",
        "--timeout",
        "1500",
        "--width",
        &width.to_string(),
        "--height",
        &height.to_string(),
        "--quality",
        "94",
        "--encoding",
        "jpg",
    ]);
    if let Some(position) = focus {
        cmd.args([
            "--autofocus-mode",
            "manual",
            "--lens-position",
            &position.to_string(),
        ]);
    }
    cmd
}

// Le premier appel est un cliché de contrôle hors série, avant toute impulsion.
pub fn capture(
    dir: &Path,
    name: Option<&str>,
    full_res: bool,
    focus: Option<f64>,
    stop: &AtomicBool,
) -> Result<(), String> {
    expose(
        camera_command(full_res, focus),
        dir,
        name,
        focus.map(|_| resolution(full_res)),
        stop,
    )
}

fn lens_position(metadata: &str) -> Option<f64> {
    metadata.lines().find_map(|line| {
        let (key, value) = line.split_once('=')?;
        if key.trim() == "LensPosition" {
            parse_focus(value.trim()).ok()
        } else {
            None
        }
    })
}

// Probe once at the working distance. Only subsequent locked shots enter the profile.
pub fn autofocus(dir: &Path, full_res: bool, stop: &AtomicBool) -> Result<f64, String> {
    let path = dir.join(".focus.txt");
    if path.exists() {
        fs::remove_file(&path).map_err(|e| format!("Métadonnées inaccessibles ({e})."))?;
    }
    let mut cmd = camera_command(full_res, None);
    cmd.args([
        "--autofocus-on-capture",
        "--metadata-format",
        "txt",
        "--metadata",
    ])
    .arg(&path);
    let result = expose(cmd, dir, None, Some(resolution(full_res)), stop).and_then(|_| {
        fs::read_to_string(&path)
            .ok()
            .and_then(|data| lens_position(&data))
            .ok_or_else(|| {
                "Position de l’objectif indisponible. Indique une valeur dans les options avancées."
                    .to_string()
            })
    });
    let _ = fs::remove_file(path);
    result
}

fn expose(
    mut command: Command,
    dir: &Path,
    name: Option<&str>,
    size: Option<(u32, u32)>,
    stop: &AtomicBool,
) -> Result<(), String> {
    check(stop)?;
    let part = dir.join(".capture.jpg");
    let mut child = command
        .arg("--output")
        .arg(&part)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .spawn()
        .map_err(|e| format!("Impossible de lancer rpicam-still ({e})."))?;
    let started = Instant::now();
    let result = loop {
        match child.try_wait() {
            Ok(Some(s)) if s.success() => {
                break verify(&part, size)
                    .map_err(|e| format!("Photo absente ou incomplète ({e})."));
            }
            Ok(Some(s)) => {
                break Err(format!(
                    "Échec caméra ({s}). Vérifie rpicam-still et le journal du service."
                ));
            }
            Ok(None) => {}
            Err(e) => break Err(format!("Erreur caméra ({e}).")),
        }
        if started.elapsed() > Duration::from_secs(30) {
            break Err("La caméra ne répond plus (30 s).".to_owned());
        }
        if let Err(e) = wait(40, stop) {
            break Err(e);
        }
    };
    if result.is_err() {
        let _ = child.kill();
        let _ = child.wait();
    }
    let result = result.and_then(|_| check(stop)).and_then(|_| {
        if let Some(name) = name {
            fs::rename(&part, dir.join(name))
                .map_err(|e| format!("Enregistrement impossible ({e})."))?;
        }
        Ok(())
    });
    if name.is_none() || result.is_err() {
        let _ = fs::remove_file(part);
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn focus_probe_requires_a_finite_lens_position() {
        assert_eq!(
            lens_position("ExposureTime=52\nLensPosition=4.125\n"),
            Some(4.125)
        );
        for bad in [
            "LensPosition=NaN",
            "LensPosition=-1",
            "LensPosition=99",
            "OtherLensPosition=4.0",
        ] {
            assert_eq!(lens_position(bad), None);
        }
    }

    #[test]
    fn same_manual_focus_and_resolution_for_each_capture() {
        for value in ["NaN", "inf", "-0.1", "32.1", "4,0", ""] {
            assert!(parse_focus(value).is_err());
        }
        let manual = camera_command(true, Some(parse_focus("4.25").unwrap()));
        let args: Vec<_> = manual.get_args().map(|s| s.to_str().unwrap()).collect();
        assert!(
            args.windows(4)
                .any(|s| s == ["--autofocus-mode", "manual", "--lens-position", "4.25"])
        );
        assert!(
            args.windows(4)
                .any(|s| s == ["--width", "4656", "--height", "3496"])
        );
        assert!(
            !camera_command(false, None)
                .get_args()
                .any(|v| v == "--lens-position")
        );
    }

    #[test]
    fn jpeg_dimensions_must_match_the_profile() {
        let path = std::env::temp_dir().join(format!("vela-size-{}.jpg", std::process::id()));
        // Une vignette EXIF factice précède la trame principale.
        let mut data = vec![
            0xff, 0xd8, 0xff, 0xe1, 0, 6, 0xff, 0xc0, 0, 5, 0xff, 0xc0, 0, 11, 8, 6, 212, 9, 24,
        ];
        data.resize(1152, 0);
        data.extend([0xff, 0xd9]);
        fs::write(&path, data).unwrap();
        assert!(verify(&path, Some(resolution(false))).is_ok());
        assert!(verify(&path, Some(resolution(true))).is_err());
        fs::remove_file(path).unwrap();
    }
}
