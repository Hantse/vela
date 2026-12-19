// SPDX-License-Identifier: GPL-3.0-only
use crate::{ApiError, Shared, archive, error};
use axum::{
    Json, Router,
    extract::{DefaultBodyLimit, Extension, Path as RoutePath, State, rejection::JsonRejection},
    http::{HeaderMap, StatusCode as Code, header},
    routing::{get, post},
};
use serde::{Deserialize, Serialize};
use std::{
    env, fs,
    io::{self, Read, Write},
    path::Path,
    process::{Command, Stdio},
    sync::Arc,
};
use subtle::ConstantTimeEq;
use tokio::sync::Semaphore;

const DESTINATION: &str = "https://velascan.online/api/v1/device/scans";
const MAX_MESH: u64 = 50 * 1024 * 1024;

struct Publishing {
    admin: Option<String>,
    slot: Arc<Semaphore>,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Credentials {
    client_id: String,
    api_key: String,
}

#[derive(Deserialize)]
struct ChangeCredentials {
    credentials: Option<Credentials>,
}

#[derive(Deserialize)]
struct Submission {
    title: String,
    description: String,
    #[serde(default)]
    manufacturer: String,
    #[serde(default)]
    model: String,
    #[serde(default)]
    revision: String,
    category: String,
    tags: Vec<String>,
    license: String,
    consent: bool,
}

#[derive(Deserialize, Serialize)]
struct Receipt {
    id: String,
    status: String,
}

pub fn routes() -> Router<Shared> {
    let admin = env::var("SCANNER_PUBLISH_ADMIN").ok()
        .filter(|value| value.len() == 64 && value.bytes().all(|b| b.is_ascii_hexdigit()));
    let publishing = Arc::new(Publishing { admin, slot: Arc::new(Semaphore::new(1)) });
    Router::new()
        .route("/publishing", get(status).post(configure))
        .route("/publishing/{id}", post(publish))
        .layer(DefaultBodyLimit::max(32 * 1024))
        .layer(Extension(publishing))
}

fn credential_path(data: &Path) -> std::path::PathBuf {
    data.join(".publishing").join("credentials.json")
}

async fn status(
    State(s): State<Shared>,
    Extension(p): Extension<Arc<Publishing>>,
) -> Json<serde_json::Value> {
    Json(serde_json::json!({
        "enabled": p.admin.is_some(),
        "configured": p.admin.is_some() && credential_path(&s.config.data).is_file()
    }))
}

fn authorize(p: &Publishing, headers: &HeaderMap) -> Result<(), ApiError> {
    let denied = || error(Code::FORBIDDEN, "Code de gestion ou origine refusés.");
    let admin = p.admin.as_ref().ok_or_else(denied)?;
    let host = headers.get(header::HOST).and_then(|v| v.to_str().ok()).ok_or_else(denied)?;
    let name = host.split(':').next().unwrap_or("");
    let origin = headers.get(header::ORIGIN).and_then(|v| v.to_str().ok()).ok_or_else(denied)?;
    let expected = if matches!(name, "localhost" | "127.0.0.1") {
        format!("http://{host}")
    } else if name.ends_with(".ts.net") {
        format!("https://{host}")
    } else {
        return Err(denied());
    };
    let supplied = headers.get("x-vela-publish-admin").ok_or_else(denied)?;
    if origin != expected || !bool::from(admin.as_bytes().ct_eq(supplied.as_bytes())) {
        return Err(denied());
    }
    Ok(())
}

fn valid_credential(value: &str, len: usize) -> bool {
    value.len() == len && value.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

#[cfg(unix)]
fn save(path: &Path, credentials: &Credentials) -> io::Result<()> {
    use std::os::unix::fs::{DirBuilderExt, OpenOptionsExt, PermissionsExt};
    let dir = path.parent().ok_or_else(|| io::Error::other("missing parent"))?;
    match fs::DirBuilder::new().mode(0o700).create(dir) {
        Ok(()) => (),
        Err(e) if e.kind() == io::ErrorKind::AlreadyExists => (),
        Err(e) => return Err(e),
    }
    let metadata = fs::symlink_metadata(dir)?;
    if !metadata.is_dir() || metadata.permissions().mode() & 0o077 != 0 {
        return Err(io::Error::other("private directory required"));
    }
    let temp = dir.join(".credentials.new");
    // Unique per write: an interrupted old write never blocks credential rotation.
    let mut random = [0u8; 8];
    getrandom::getrandom(&mut random).map_err(|_| io::Error::other("random unavailable"))?;
    let temp = temp.with_extension(format!("{:016x}", u64::from_ne_bytes(random)));
    let result = (|| {
        let mut f = fs::OpenOptions::new().create_new(true).write(true).mode(0o600).open(&temp)?;
        serde_json::to_writer(&mut f, credentials)?;
        f.sync_all()?;
        fs::rename(&temp, path)?;
        Ok(())
    })();
    if result.is_err() { let _ = fs::remove_file(temp); }
    result
}

#[cfg(not(unix))]
fn save(_: &Path, _: &Credentials) -> io::Result<()> {
    Err(io::Error::other("scanner publishing storage requires Unix"))
}

async fn configure(
    State(s): State<Shared>,
    Extension(p): Extension<Arc<Publishing>>,
    headers: HeaderMap,
    body: Result<Json<ChangeCredentials>, JsonRejection>,
) -> Result<Code, ApiError> {
    authorize(&p, &headers)?;
    let Json(update) = body.map_err(|_| error(Code::BAD_REQUEST, "Configuration invalide."))?;
    let slot = p.slot.clone().try_acquire_owned().map_err(|_| error(Code::CONFLICT, "Un envoi est déjà en cours."))?;
    let path = credential_path(&s.config.data);
    tokio::task::spawn_blocking(move || {
        let _slot = slot;
        if let Some(credentials) = update.credentials {
            if !valid_credential(&credentials.client_id, 32) || !valid_credential(&credentials.api_key, 64) {
                return Err(error(Code::BAD_REQUEST, "Identifiants VelaScan invalides."));
            }
            save(&path, &credentials)
        } else {
            match fs::remove_file(&path) {
                Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(()),
                result => result,
            }
        }.map_err(|_| error(Code::INTERNAL_SERVER_ERROR, "Impossible de modifier la clé sur le Pi."))?;
        Ok(Code::NO_CONTENT)
    }).await.map_err(|_| error(Code::INTERNAL_SERVER_ERROR, "Configuration indisponible."))?
}

fn valid_text(value: &str, max: usize, allow_empty: bool) -> bool {
    (allow_empty || !value.trim().is_empty())
        && value.chars().count() <= max
        && !value.chars().any(|c| c.is_control() && !matches!(c, '\r' | '\n' | '\t'))
}

fn valid_identity(value: &str, max: usize) -> bool {
    let value = value.trim();
    value.encode_utf16().count() <= max && !value.chars().any(char::is_control)
}

// Values go to curl via stdin, not arguments, environment variables, logs, or a temporary file.
// Quoting follows curl's config syntax. form-string prevents @file expansion for metadata.
fn option(config: &mut Vec<u8>, name: &str, value: &str) {
    let escaped = value.replace('\\', "\\\\").replace('"', "\\\"")
        .replace('\n', "\\n").replace('\r', "\\r").replace('\t', "\\t");
    writeln!(config, "{name} = \"{escaped}\"").expect("memory write");
}
fn curl_config(credentials: &Credentials, scan: &Submission) -> Vec<u8> {
    let mut config = Vec::new();
    option(&mut config, "url", DESTINATION);
    option(&mut config, "header", &format!("X-Vela-Client-Id: {}", credentials.client_id));
    option(&mut config, "header", &format!("X-Vela-Api-Key: {}", credentials.api_key));
    option(&mut config, "form", "file=@mesh.ply;filename=scan.ply;type=application/octet-stream");
    for (name, value) in [
        ("title", scan.title.as_str()), ("description", scan.description.as_str()),
        ("category", scan.category.as_str()), ("license", scan.license.as_str()),
        ("unit", "mm"), ("consent", "true"),
    ] {
        option(&mut config, "form-string", &format!("{name}={value}"));
    }
    for (name, value) in [
        ("manufacturer", scan.manufacturer.trim()),
        ("model", scan.model.trim()),
        ("revision", scan.revision.trim()),
    ] {
        if !value.is_empty() {
            option(&mut config, "form-string", &format!("{name}={value}"));
        }
    }
    for tag in &scan.tags {
        option(&mut config, "form-string", &format!("tags={tag}"));
    }
    config
}

fn submit(dir: &Path, credentials: &Credentials, scan: &Submission) -> Result<Receipt, ApiError> {
    let unavailable = || error(Code::BAD_GATEWAY, "VelaScan n’a pas confirmé le dépôt. Vérifie ton compte avant de réessayer.");
    let mut child = Command::new("/usr/bin/curl")
        .args(["--disable", "--proxy", "", "--silent", "--globoff", "--proto", "=https", "--connect-timeout", "10",
            "--max-time", "180", "--max-filesize", "32768", "--write-out", "\n%{http_code}", "--config", "-"])
        .current_dir(dir)
        .env_clear()
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null())
        .spawn().map_err(|_| unavailable())?;
    let written = child.stdin.take().ok_or_else(unavailable)?
        .write_all(&curl_config(credentials, scan));
    if written.is_err() {
        let _ = child.kill();
        let _ = child.wait();
        return Err(unavailable());
    }
    let mut output = Vec::new();
    let read = child.stdout.take().ok_or_else(unavailable)?.take(32773).read_to_end(&mut output);
    if read.is_err() || output.len() >= 32773 {
        let _ = child.kill();
        let _ = child.wait();
        return Err(unavailable());
    }
    if !child.wait().map_err(|_| unavailable())?.success() { return Err(unavailable()); }
    let border = output.iter().rposition(|b| *b == b'\n').ok_or_else(unavailable)?;
    match &output[border+1..] {
        b"201" => {
            let item: Receipt = serde_json::from_slice(&output[..border]).map_err(|_| unavailable())?;
            if !item.status.eq_ignore_ascii_case("pending") || item.id.is_empty() || item.id.len() > 120 {
                return Err(unavailable());
            }
            Ok(item)
        },
        b"401" | b"403" => Err(error(Code::UNAUTHORIZED, "VelaScan a refusé la clé. Vérifie la configuration du Pi.")),
        b"400" | b"415" | b"422" => Err(error(Code::UNPROCESSABLE_ENTITY, "VelaScan a refusé le maillage ou les informations du dépôt.")),
        b"413" => Err(error(Code::PAYLOAD_TOO_LARGE, "Le fichier dépasse la limite de VelaScan.")),
        b"409" => Err(error(Code::CONFLICT, "Ce scan est déjà déposé. Consulte ton compte VelaScan.")),
        b"507" => Err(error(Code::INSUFFICIENT_STORAGE, "Quota de stockage VelaScan atteint.")),
        b"429" => Err(error(Code::TOO_MANY_REQUESTS, "Dépôt temporairement limité. Vérifie ton quota VelaScan.")),
        _ => Err(unavailable()),
    }
}

async fn publish(
    State(s): State<Shared>,
    Extension(p): Extension<Arc<Publishing>>,
    RoutePath(id): RoutePath<String>,
    headers: HeaderMap,
    body: Result<Json<Submission>, JsonRejection>,
) -> Result<(Code, Json<Receipt>), ApiError> {
    authorize(&p, &headers)?;
    let Json(mut scan) = body.map_err(|_| error(Code::BAD_REQUEST, "Dépôt invalide."))?;
    scan.title = scan.title.trim().into();
    scan.category = scan.category.trim().into();
    if !scan.consent || !valid_text(&scan.title, 100, false)
        || !valid_text(&scan.category, 48, false) || !valid_text(&scan.description, 1600, true)
        || !valid_identity(&scan.manufacturer, 80) || !valid_identity(&scan.model, 80)
        || !valid_identity(&scan.revision, 60)
        || !matches!(scan.license.as_str(), "CC0-1.0" | "CC-BY-4.0" | "CC-BY-SA-4.0")
        || scan.tags.len() > 8 || !scan.tags.iter().all(|tag| valid_text(tag, 32, false))
    { return Err(error(Code::BAD_REQUEST, "Vérifie les champs et l’autorisation de publication.")); }
    if !archive::valid_id(&id) { return Err(error(Code::NOT_FOUND, "Maillage introuvable.")); }
    let slot = p.slot.clone().try_acquire_owned().map_err(|_| error(Code::CONFLICT, "Un envoi est déjà en cours."))?;
    let dir = s.config.data.join(&id);
    let path = credential_path(&s.config.data);
    tokio::task::spawn_blocking(move || {
        let _slot = slot;
        let missing_credentials = || error(Code::PRECONDITION_FAILED, "Enregistre une clé VelaScan sur ce Pi.");
        let credentials: Credentials = serde_json::from_slice(&fs::read(path).map_err(|_| missing_credentials())?)
            .map_err(|_| missing_credentials())?;
        if !valid_credential(&credentials.client_id, 32) || !valid_credential(&credentials.api_key, 64) {
            return Err(missing_credentials());
        }
        let entry = archive::read(&dir).filter(|e| e.state == "completed" && !e.simulation
            && e.cube_mm.is_none() && e.metric && !e.mesh.is_empty())
            .ok_or_else(|| error(Code::CONFLICT, "Seul un maillage réel en millimètres peut être publié."))?;
        drop(entry);
        let mesh = fs::symlink_metadata(dir.join("mesh.ply"))
            .map_err(|_| error(Code::NOT_FOUND, "Maillage introuvable."))?;
        if !mesh.is_file() || mesh.len() == 0 || mesh.len() > MAX_MESH {
            return Err(error(Code::PAYLOAD_TOO_LARGE, "Le PLY doit être un fichier de 50 Mio au maximum."));
        }
        submit(&dir, &credentials, &scan).map(|receipt| (Code::CREATED, Json(receipt)))
    }).await.map_err(|_| error(Code::BAD_GATEWAY, "L’envoi n’a pas été confirmé."))?
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn outbound_form_keeps_user_text_literal_and_never_redirects() {
        let credentials = Credentials { client_id: "id-1".into(), api_key: "key_1".into() };
        let scan = Submission {
            title: "title".into(), description: "@secret\nform = evil".into(), category: "electronics".into(),
            manufacturer: String::new(), model: String::new(), revision: String::new(),
            tags: vec!["uno".into(), "\"dos".into()], license: "CC0-1.0".into(), consent: true,
        };
        let config = String::from_utf8(curl_config(&credentials, &scan)).unwrap();
        assert!(config.contains("\nheader = \"X-Vela-Api-Key: key_1\"\n"));
        assert!(config.contains("\nform-string = \"description=@secret\\nform = evil\"\n"));
        assert!(config.contains("\nform-string = \"tags=uno\"\nform-string = \"tags=\\\"dos\"\n"));
        assert!(config.contains("\nform-string = \"unit=mm\"\n"));
        assert!(!config.contains("location"));
    }

    #[test]
    fn exact_scan_identity_is_optional_and_preserves_distinct_revisions() {
        let credentials = Credentials { client_id: "id".into(), api_key: "key".into() };
        let mut scan: Submission = serde_json::from_value(serde_json::json!({
            "title": "Dev board", "description": "", "category": "electronics",
            "tags": [], "license": "CC0-1.0", "consent": true
        })).unwrap();
        let unset = String::from_utf8(curl_config(&credentials, &scan)).unwrap();
        for field in ["manufacturer=", "model=", "revision="] {
            assert!(!unset.contains(field));
        }
        scan.manufacturer = " Espressif ".into();
        scan.model = "ESP32-S3-DevKitC-1".into();
        for revision in ["v1.0", "v1.1"] {
            scan.revision = revision.into();
            let config = String::from_utf8(curl_config(&credentials, &scan)).unwrap();
            assert!(config.contains("manufacturer=Espressif"));
            assert!(config.contains("model=ESP32-S3-DevKitC-1"));
            assert!(config.contains(&format!("revision={revision}")));
        }
        assert!(valid_identity(&"a".repeat(60), 60));
        assert!(!valid_identity(&"a".repeat(61), 60));
        assert!(!valid_identity("v1\nv2", 60));
    }

    #[test]
    fn rejects_missing_bad_and_insecure_origin() {
        let p = Publishing { admin: Some("a".repeat(64)), slot: Arc::new(Semaphore::new(1)) };
        let mut headers = HeaderMap::new();
        headers.insert(header::HOST, "scanner.example.ts.net".parse().unwrap());
        headers.insert("x-vela-publish-admin", "a".repeat(64).parse().unwrap());
        assert!(authorize(&p, &headers).is_err());
        headers.insert(header::ORIGIN, "http://scanner.example.ts.net".parse().unwrap());
        assert!(authorize(&p, &headers).is_err());
        headers.insert(header::ORIGIN, "https://scanner.example.ts.net".parse().unwrap());
        assert!(authorize(&p, &headers).is_ok());
        headers.insert("x-vela-publish-admin", "b".repeat(64).parse().unwrap());
        assert!(authorize(&p, &headers).is_err());
    }
}

