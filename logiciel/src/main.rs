mod archive;
mod bench;
mod calibration;
mod camera;
mod cube;
mod motion;
mod profile;
mod publishing;
mod reconstruction;
mod scan;
mod timing;

use axum::{
    Json, Router,
    body::Body,
    extract::{DefaultBodyLimit, Path, Request, State, rejection::JsonRejection},
    http::{HeaderValue, Method, StatusCode as Code, header},
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::{get, get_service, post},
};
use scan::{Config, Scanner, Settings, Status};
use std::{
    env, fs,
    path::PathBuf,
    process::ExitCode,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::Duration,
};
use tokio_stream::wrappers::ReceiverStream;
use tokio_util::io::ReaderStream;
use tower_http::{
    services::{ServeDir, ServeFile},
    set_header::SetResponseHeaderLayer,
};

type Shared = Arc<Scanner>;
type ApiError = (Code, Json<serde_json::Value>);
fn error(code: Code, message: &str) -> ApiError {
    (code, Json(serde_json::json!({"error":message})))
}

async fn gate(req: Request, next: Next) -> Response {
    let host = req
        .headers()
        .get(header::HOST)
        .and_then(|v| v.to_str().ok())
        .unwrap_or_default();
    let name = host.split(':').next().unwrap_or("");
    let allowed = matches!(name, "127.0.0.1" | "localhost") || name.ends_with(".ts.net");
    if !allowed
        || (req.method() == Method::POST
            && (req.headers().get("x-scanner").is_none_or(|v| v != "1")
                || req
                    .headers()
                    .get("sec-fetch-site")
                    .is_some_and(|v| v == "cross-site")))
    {
        return error(Code::FORBIDDEN, "Commande ou origine refusée.").into_response();
    }
    next.run(req).await
}

#[derive(serde::Serialize)]
struct DeviceStatus {
    #[serde(flatten)]
    status: Status,
    #[serde(flatten)]
    hardware: scan::Hardware,
}

fn report(s: &Shared, status: Status) -> Json<DeviceStatus> {
    Json(DeviceStatus {
        status,
        hardware: s.config.hardware.clone(),
    })
}

async fn status(State(s): State<Shared>) -> Json<DeviceStatus> {
    report(&s, s.current())
}
async fn cancel(State(s): State<Shared>) -> Json<DeviceStatus> {
    report(&s, s.cancel())
}

async fn start(
    State(s): State<Shared>,
    body: Result<Json<Settings>, JsonRejection>,
) -> Result<Json<DeviceStatus>, ApiError> {
    let Json(settings) =
        body.map_err(|_| error(Code::BAD_REQUEST, "Profil ou paramètres invalides."))?;
    let status = s
        .reserve(settings)
        .map_err(|msg| error(Code::CONFLICT, msg))?;
    let response = report(&s, status.clone());
    tokio::task::spawn_blocking(move || s.execute(status));
    Ok(response)
}

async fn history(State(s): State<Shared>) -> Result<Json<Vec<archive::Entry>>, ApiError> {
    let fail = || {
        error(
            Code::INTERNAL_SERVER_ERROR,
            "Lecture de l’historique impossible.",
        )
    };
    tokio::task::spawn_blocking(move || {
        let now = s.current();
        archive::list(&s.config.data, if now.busy() { &now.id } else { "" })
    })
    .await
    .map_err(|_| fail())?
    .map(Json)
    .map_err(|_| fail())
}

async fn file(
    State(s): State<Shared>,
    Path((id, name)): Path<(String, String)>,
) -> Result<Response, ApiError> {
    let miss = || error(Code::NOT_FOUND, "Fichier introuvable.");
    if !archive::valid_id(&id) {
        return Err(miss());
    }
    let dir = s.config.data.join(&id);
    if name == "mesh.ply" {
        let f = tokio::fs::File::open(dir.join(name))
            .await
            .map_err(|_| miss())?;
        return Ok((
            [
                (header::CONTENT_TYPE, "application/octet-stream".to_owned()),
                (
                    header::CONTENT_DISPOSITION,
                    format!("attachment; filename=\"{id}.ply\""),
                ),
            ],
            Body::from_stream(ReaderStream::new(f)),
        )
            .into_response());
    }
    if name == "archive.zip" {
        let now = s.current();
        if now.id == id && now.busy() {
            return Err(error(Code::CONFLICT, "Scan en cours."));
        }
        let path = dir.clone();
        let entry = tokio::task::spawn_blocking(move || archive::read(&path))
            .await
            .ok()
            .flatten()
            .filter(|e| e.taken > 0)
            .ok_or_else(miss)?;
        let (tx, rx) = tokio::sync::mpsc::channel(4);
        tokio::task::spawn_blocking(move || archive::stream(&dir, &entry, tx));
        Ok((
            [
                (header::CONTENT_TYPE, "application/zip".to_string()),
                (
                    header::CONTENT_DISPOSITION,
                    format!("attachment; filename=\"{id}.zip\""),
                ),
            ],
            Body::from_stream(ReceiverStream::new(rx)),
        )
            .into_response())
    } else {
        let Some(n) = name
            .strip_prefix("image_")
            .and_then(|v| v.strip_suffix(".jpg"))
            .and_then(|v| v.parse::<u32>().ok())
        else {
            return Err(miss());
        };
        if name != scan::filename(n) || !(1..=648).contains(&n) {
            return Err(miss());
        }
        let f = tokio::fs::File::open(dir.join(name))
            .await
            .map_err(|_| miss())?;
        Ok((
            [(header::CONTENT_TYPE, "image/jpeg")],
            Body::from_stream(ReaderStream::new(f)),
        )
            .into_response())
    }
}

fn flag(name: &str) -> Result<bool, String> {
    match env::var(name).as_deref() {
        Ok("1") => Ok(true),
        Ok("0") | Err(env::VarError::NotPresent) => Ok(false),
        _ => Err(format!("{name} doit valoir 0 ou 1.")),
    }
}

async fn serve(stop: Arc<AtomicBool>, shutdown: Arc<AtomicBool>) -> Result<(), String> {
    let web = PathBuf::from(env::var_os("SCANNER_WEB").unwrap_or_else(|| "wwwroot".into()));
    if !web.join("index.html").is_file() {
        return Err("Interface Blazor absente. Vérifie SCANNER_WEB.".into());
    }
    let data = PathBuf::from(env::var_os("SCANNER_DATA").unwrap_or_else(|| "scans".into()));
    fs::create_dir_all(&data).map_err(|e| e.to_string())?;
    let hardware = scan::Hardware::probe();
    if !hardware.hardware_message.is_empty() {
        eprintln!("{}", hardware.hardware_message);
    }
    let config = Config {
        data,
        hardware,
        focus: match env::var("SCANNER_LENS_POSITION") {
            Ok(value) => Some(camera::parse_focus(&value)?),
            Err(env::VarError::NotPresent) => None,
            _ => return Err("SCANNER_LENS_POSITION invalide.".into()),
        },
        full_res: flag("SCANNER_FULL_RES")?,
        reverse_arm: flag("SCANNER_REVERSE_BRAS")?,
        reverse_table: flag("SCANNER_REVERSE_PLATEAU")?,
    };
    let broker = reconstruction::broker()?;
    let scanner = Arc::new(Scanner::new(
        config,
        shutdown.clone(),
        stop,
        broker.clone(),
    )?);
    let api = Router::new()
        .merge(reconstruction::routes(broker))
        .merge(publishing::routes())
        .route("/status", get(status))
        .route("/scans", get(history).post(start))
        .route("/stop", post(cancel))
        .route("/scans/{id}/{file}", get(file))
        .layer(DefaultBodyLimit::max(4096))
        .layer(SetResponseHeaderLayer::overriding(
            header::CACHE_CONTROL,
            HeaderValue::from_static("no-store"),
        ));
    let calibration_page = get_service(
        ServeFile::new(web.join("index.html"))
            .precompressed_br()
            .precompressed_gzip(),
    );
    let app = Router::new()
        .nest("/api", api)
        .route("/calibration", calibration_page.clone())
        .route("/calibration/", calibration_page)
        .fallback_service(ServeDir::new(web).precompressed_br().precompressed_gzip())
        .layer(middleware::from_fn(gate))
        .layer(SetResponseHeaderLayer::overriding(
            header::X_FRAME_OPTIONS,
            HeaderValue::from_static("DENY"),
        ))
        .with_state(scanner);
    let port: u16 = env::var("SCANNER_PORT")
        .unwrap_or_else(|_| "8787".into())
        .parse()
        .map_err(|_| "SCANNER_PORT invalide.")?;
    let listener = tokio::net::TcpListener::bind(("127.0.0.1", port))
        .await
        .map_err(|e| e.to_string())?;
    println!("Vela • http://127.0.0.1:{port}/");
    axum::serve(listener, app)
        .with_graceful_shutdown(async move {
            while !shutdown.load(Ordering::Acquire) {
                tokio::time::sleep(Duration::from_millis(100)).await;
            }
        })
        .await
        .map_err(|e| e.to_string())
}

fn run() -> Result<(), String> {
    let args: Vec<_> = env::args().skip(1).collect();
    let stop = Arc::new(AtomicBool::new(false));
    let shutdown = Arc::new(AtomicBool::new(false));
    let (a, b) = (shutdown.clone(), stop.clone());
    ctrlc::set_handler(move || {
        a.store(true, Ordering::Release);
        b.store(true, Ordering::Release);
    })
    .map_err(|e| e.to_string())?;
    match args.first().map(String::as_str) {
        Some("serve") if args.len() == 1 => tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()
            .map_err(|e| e.to_string())?
            .block_on(serve(stop, shutdown)),
        Some("plateau" | "bras") => bench::run(&args, &stop),
        Some("-h" | "--help") | None => {
            println!("scanner-pi serve\nscanner-pi plateau|bras [--monte] [--inverse] --tester");
            Ok(())
        }
        _ => Err("Commande invalide. Consulte scanner-pi --help.".into()),
    }
}

fn main() -> ExitCode {
    if let Err(e) = run() {
        eprintln!("{e}");
        ExitCode::FAILURE
    } else {
        ExitCode::SUCCESS
    }
}
