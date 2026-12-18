//! Nœud Vela en mode client. Aucun port ouvert sur le PC.
#[allow(dead_code)]
#[path = "main.rs"]
mod pipeline;

use serde_json::{json, Value};
use std::{
    env,
    fs::{self, File},
    io::{self, Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    process::ExitCode,
    thread,
    time::Duration,
};

const HELP:&str="vela-node [--once]\nVariables requises : VELA_PI_URL, VELA_NODE_TOKEN (64 chiffres hexadécimaux).\nFacultatives : VELA_WORK (dossier local), VELA_COLMAP (exécutable), VELA_PYTHON, VELA_METRIC_SCRIPT.\n--once interroge le Pi une fois, traite au plus un travail puis sort.";
const LIMIT: u64 = 64 * 1024 * 1024;

struct Client {
    url: String,
    token: String,
    work: PathBuf,
    agent: ureq::Agent,
}

fn valid_url(url: &str) -> bool {
    let Some((scheme, authority)) = url.split_once("://") else {
        return false;
    };
    let (host, port) = authority.split_once(':').unwrap_or((authority, "443"));
    if !port.parse::<u16>().is_ok_and(|v| v > 0) {
        return false;
    }
    match scheme {
        "http" => matches!(host, "127.0.0.1" | "localhost"),
        "https" => {
            host.ends_with(".ts.net")
                && host.split('.').all(|label| {
                    !label.is_empty()
                        && label.len() <= 63
                        && !label.starts_with('-')
                        && !label.ends_with('-')
                        && label
                            .bytes()
                            .all(|v| v.is_ascii_alphanumeric() || v == b'-')
                })
        }
        _ => false,
    }
}

fn http(result: Result<ureq::Response, ureq::Error>) -> io::Result<ureq::Response> {
    match result {
        Ok(res) if (200..300).contains(&res.status()) => Ok(res),
        Ok(_) => Err(io::Error::other("Redirection refusée.")),
        Err(ureq::Error::Status(code, _)) => Err(io::Error::other(format!(
            "Le Pi a refusé la requête (HTTP {code})."
        ))),
        Err(ureq::Error::Transport(t)) => Err(io::Error::other(format!(
            "Communication avec le Pi impossible ({t})."
        ))),
    }
}
impl Client {
    fn connect() -> io::Result<Self> {
        let url = env::var("VELA_PI_URL")
            .unwrap_or_default()
            .trim_end_matches('/')
            .to_owned();
        if !valid_url(&url) {
            return Err(io::Error::other(
                "VELA_PI_URL doit viser https://nom.tailnet.ts.net ou http://127.0.0.1:8787.",
            ));
        }
        let token = env::var("VELA_NODE_TOKEN").unwrap_or_default();
        if token.len() != 64 || !token.bytes().all(|c| c.is_ascii_hexdigit()) {
            return Err(io::Error::other(
                "VELA_NODE_TOKEN doit contenir 64 caractères hexadécimaux.",
            ));
        }
        let work = PathBuf::from(env::var_os("VELA_WORK").unwrap_or_else(|| "vela-work".into()));
        fs::create_dir_all(&work)?;
        let agent = ureq::AgentBuilder::new()
            .redirects(0)
            .timeout_connect(Duration::from_secs(8))
            .timeout(Duration::from_secs(30))
            .build();
        Ok(Self {
            url,
            token,
            work,
            agent,
        })
    }
    fn post(&self, path: &str) -> ureq::Request {
        self.agent
            .post(&format!("{}/api/node/{path}", self.url))
            .set("X-Scanner", "1")
            .set("Authorization", &format!("Bearer {}", self.token))
    }
    fn report(&self, job: &str, stage: &str, progress: u8) -> io::Result<()> {
        http(
            self.post("progress")
                .set("X-Vela-Job", job)
                .send_json(json!({"stage":stage,"progress":progress})),
        )?;
        Ok(())
    }
    fn photo(&self, scan: &str, name: &str, dir: &Path) -> io::Result<()> {
        let route = if scan.starts_with("cal-") {
            "calibration"
        } else {
            "scans"
        };
        let res = http(
            self.agent
                .get(&format!("{}/api/{route}/{scan}/{name}", self.url))
                .timeout(Duration::from_secs(75))
                .call(),
        )?;
        if res.content_type() != "image/jpeg" {
            return Err(io::Error::other("Type de photo invalide."));
        }
        let file = dir.join(name);
        let mut dst = File::create_new(&file)?;
        let length = io::copy(&mut res.into_reader().take(LIMIT + 1), &mut dst)?;
        drop(dst);
        if !(1025..=LIMIT).contains(&length) {
            return Err(io::Error::other("Taille de photo invalide."));
        }
        let mut check = File::open(file)?;
        let mut magic = [0; 2];
        check.read_exact(&mut magic)?;
        let mut end = [0; 2];
        check.seek(SeekFrom::End(-2))?;
        check.read_exact(&mut end)?;
        if magic != [255, 216] || end != [255, 217] {
            return Err(io::Error::other("JPEG incomplet."));
        }
        Ok(())
    }
    fn run(&self, id: &str, count: u64, job: &str, data: &Value) -> io::Result<()> {
        let solving = id.starts_with("cal-");
        let reference = match &data["referenceMm"] {
            Value::Null => None,
            v => Some(
                v.as_f64()
                    .ok_or_else(|| io::Error::other("Référence invalide."))?,
            ),
        };
        let profile = &data["calibration"];
        let check_cube = match data.get("checkCube") {
            None | Some(Value::Bool(false)) => false,
            Some(Value::Bool(true)) if !solving => true,
            _ => {
                return Err(io::Error::other(
                    "Demande de vérification du cube invalide.",
                ))
            }
        };
        let metric = pipeline::Metric::new(
            (!profile.is_null()).then_some(profile),
            reference,
            check_cube,
        )?;
        let dir = self.work.join(format!("{id}-{job}"));
        fs::create_dir(&dir)?;
        let input = dir.join("photos");
        let output = dir.join("resultat");
        fs::create_dir(&input)?;
        println!("Réception de {count} photos pour {id}.");
        let mut next = 0;
        let mut heartbeat = std::time::Instant::now();
        for n in 1..=count {
            let progress = (n * 19 / count) as u8;
            if progress >= next || heartbeat.elapsed() >= Duration::from_secs(8) {
                self.report(job, "photos", progress)?;
                next = progress + 1;
                heartbeat = std::time::Instant::now();
            }
            self.photo(id, &format!("image_{n:04}.jpg"), &input)?;
        }
        if solving {
            let dimension = |name: &str| {
                data[name]
                    .as_u64()
                    .and_then(|n| u16::try_from(n).ok())
                    .unwrap_or_default()
            };
            let result = pipeline::calibrate(
                &input,
                &dir.join("profile.json"),
                data["squareMm"].as_f64().unwrap_or_default(),
                dimension("width"),
                dimension("height"),
                false,
                |stage, progress| self.report(job, stage, progress),
            )?
            .ok_or_else(|| io::Error::other("Profil absent."))?;
            http(
                self.post("calibration")
                    .set("X-Vela-Job", job)
                    .send_json(result),
            )?;
            println!("{id} terminé. Profil envoyé au Pi.");
            return Ok(());
        }
        let masks = self.work.join("masques").join(id);
        let (path, cube) = pipeline::reconstruct(
            &input,
            &output,
            masks.is_dir().then_some(masks),
            &metric,
            false,
            |stage, progress| self.report(job, stage, progress),
        )?;
        self.report(job, "upload", 98)?;
        let mesh = File::open(path)?;
        let size = mesh.metadata()?.len();
        if size > 256 * 1024 * 1024 {
            return Err(io::Error::other(
                "Maillage supérieur à 256 Mio. Le fichier reste sur le PC.",
            ));
        }
        let mut upload = self.post("mesh");
        if reference.is_some() {
            upload = upload.set("X-Vela-Units", "mm");
        }
        if let Some(result) = cube {
            upload = upload.set("X-Vela-Cube-Mm", &result.header());
        }
        http(
            upload
                .set("X-Vela-Job", job)
                .set("Content-Type", "application/octet-stream")
                .set("Content-Length", &size.to_string())
                .timeout(Duration::from_secs(600))
                .send(mesh),
        )?;
        println!("{id} terminé. Maillage envoyé au Pi.");
        Ok(())
    }
    fn poll(&self) -> io::Result<()> {
        let response = http(
            self.post("claim")
                .set("X-Vela-Protocol", "2")
                .set("X-Vela-Cube", "1")
                .call(),
        )?;
        let data: Value = serde_json::from_reader(response.into_reader().take(4096))?;
        if data.is_null() {
            return Ok(());
        }
        let id = data["scanId"].as_str().unwrap_or_default();
        let job = data["job"].as_str().unwrap_or_default();
        let count = data["count"].as_u64().unwrap_or(0);
        let prefix = match &data["kind"] {
            Value::Null => "scan-", // Compatibilité avec les anciens Pi.
            v if v == "scan" => "scan-",
            v if v == "calibration" => "cal-",
            _ => return Err(io::Error::other("Type de travail inconnu.")),
        };
        if !id
            .strip_prefix(prefix)
            .is_some_and(|s| (1..=24).contains(&s.len()) && s.bytes().all(|c| c.is_ascii_digit()))
            || job.len() != 32
            || !job.bytes().all(|b| b.is_ascii_hexdigit())
            || !(3..=648).contains(&count)
        {
            return Err(io::Error::other(
                "Identifiants ou nombre de photos invalides.",
            ));
        }
        let result = self.run(id, count, job, &data);
        if let Err(e) = &result {
            let _ = self.report(job, pipeline::error_stage(e), 0);
        }
        result
    }
}

fn run() -> io::Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    let once = match args.as_slice() {
        [] => false,
        [arg] if arg == "--once" => true,
        [arg] if arg == "--help" || arg == "-h" => {
            println!("{HELP}");
            return Ok(());
        }
        _ => return Err(io::Error::other(HELP)),
    };
    let client = Client::connect()?;
    println!("Nœud Vela connecté en mode client à {}.", client.url);
    loop {
        let result = client.poll();
        if once {
            return result;
        }
        if let Err(e) = result {
            eprintln!("{e}");
        }
        thread::sleep(Duration::from_secs(5));
    }
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("{e}");
            ExitCode::FAILURE
        }
    }
}
#[cfg(test)]
mod tests {
    #[test]
    fn allowlist() {
        for u in [
            "http://localhost:8787",
            "http://127.0.0.1",
            "https://pi.example.ts.net",
        ] {
            assert!(super::valid_url(u));
        }
        for u in [
            "http://pi.example.ts.net",
            "https://host@pi.example.ts.net",
            "https://pi.example.ts.net.fake",
            "http://localhost/path",
            "https://x.ts.net:0",
            "https://x.ts.net:443#",
        ] {
            assert!(!super::valid_url(u));
        }
    }
}
