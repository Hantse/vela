use std::{
    fs::{self, File},
    io::{Read, Seek, SeekFrom},
    path::Path,
    process::{Command, Stdio},
    sync::atomic::{AtomicBool, Ordering},
    thread,
    time::{Duration, Instant},
};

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

fn verify(path: &Path) -> std::io::Result<()> {
    let mut file = File::open(path)?;
    let mut start = [0; 2];
    let mut end = [0; 2];
    file.read_exact(&mut start)?;
    file.seek(SeekFrom::End(-2))?;
    file.read_exact(&mut end)?;
    if start == [0xff, 0xd8] && end == [0xff, 0xd9] && file.metadata()?.len() > 1024 {
        Ok(())
    } else {
        Err(std::io::Error::other("JPEG incomplet"))
    }
}

// Le premier appel est un cliché de contrôle hors série, avant toute impulsion.
pub fn capture(
    dir: &Path,
    name: Option<&str>,
    full_res: bool,
    stop: &AtomicBool,
) -> Result<(), String> {
    check(stop)?;
    let part = dir.join(".capture.jpg");
    let mut child = Command::new("rpicam-still")
        .env_remove("VELA_NODE_TOKEN")
        .args([
            "--nopreview",
            "--timeout",
            "1500",
            "--width",
            if full_res { "4656" } else { "2328" },
            "--height",
            if full_res { "3496" } else { "1748" },
            "--quality",
            "94",
            "--encoding",
            "jpg",
            "--output",
        ])
        .arg(&part)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .spawn()
        .map_err(|e| format!("Impossible de lancer rpicam-still ({e})."))?;
    let started = Instant::now();
    let result = loop {
        match child.try_wait() {
            Ok(Some(s)) if s.success() => {
                break verify(&part).map_err(|e| format!("Photo absente ou incomplète ({e})."));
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
