//! Vela — pilote hors ligne de COLMAP et du module optique facultatif.
use serde_json::Value;
use std::{
    env, fs,
    io::{self, Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    process::{Command, ExitCode},
    thread,
    time::{Duration, Instant},
};

const HELP: &str = "vela-reconstruct SCAN SORTIE [--masks MASQUES] [--calibration PROFIL.json] [--reference-mm 140] [--check-cube] [--dry-run]
vela-reconstruct calibrate SCAN PROFIL.json --square-mm 16 --width 2328 --height 1748 [--dry-run]
SCAN       dossier extrait contenant les JPG ou JPEG du Pi
SORTIE     nouveau dossier à créer dans un répertoire existant, hors du scan
--masks    dossier de masques PNG nommés image_0001.jpg.png, etc.
--calibration  profil OPENCV Vela, résolution identique à celle du scan
--reference-mm  distance mesurée sur la cible (130 à 150 mm), profil obligatoire
--check-cube  mesurer le cube témoin de 50 mm, nécessite --calibration et --reference-mm
--dry-run  contrôle les chemins et affiche les étapes sans rien écrire";

// Seul le code d'étape est transmis au Pi en cas d'erreur. Le détail reste local.
#[derive(Debug)]
struct StageError(&'static str, String);
impl std::fmt::Display for StageError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.1)
    }
}
impl std::error::Error for StageError {}
fn failure(stage: &'static str, reason: impl ToString) -> io::Error {
    io::Error::other(StageError(stage, reason.to_string()))
}
fn invalid(reason: impl ToString) -> io::Error {
    failure("calibration_error", reason)
}
pub fn error_stage(error: &io::Error) -> &'static str {
    error
        .get_ref()
        .and_then(|e| e.downcast_ref::<StageError>())
        .map_or("error", |e| e.0)
}

// Les coordonnées du centre sont déjà dans la convention COLMAP.
pub struct Profile {
    resolution: (u16, u16),
    params: String,
}
impl Profile {
    pub fn parse(json: &Value) -> io::Result<Self> {
        let bad = || invalid("Profil OPENCV absent ou incompatible.");
        let w = json["width"]
            .as_u64()
            .and_then(|n| u16::try_from(n).ok())
            .ok_or_else(bad)?;
        let h = json["height"]
            .as_u64()
            .and_then(|n| u16::try_from(n).ok())
            .ok_or_else(bad)?;
        let params = json["params"]
            .as_array()
            .filter(|v| v.len() == 8)
            .ok_or_else(bad)?;
        let p = params
            .iter()
            .map(|v| v.as_f64().filter(|x| x.is_finite()).ok_or_else(bad))
            .collect::<io::Result<Vec<_>>>()?;
        let (width, height) = (f64::from(w), f64::from(h));
        if w.min(h) < 240
            || !(0.3 * width < p[0] && p[0] < 4.0 * width)
            || !(0.85 < p[0] / p[1] && p[0] / p[1] < 1.15)
            || !(0.25 * width < p[2] - 0.5 && p[2] - 0.5 < 0.75 * width)
            || !(0.25 * height < p[3] - 0.5 && p[3] - 0.5 < 0.75 * height)
            || p[4..]
                .iter()
                .zip([2.0, 4.0, 0.1, 0.1])
                .any(|(x, limit)| x.abs() >= limit)
            || !json["rms"]
                .as_f64()
                .is_some_and(|x| (0.0..=1.5).contains(&x))
            || !(10..=24).contains(&json["used"].as_u64().unwrap_or(0))
        {
            return Err(bad());
        }
        Ok(Self {
            resolution: (w, h),
            params: p.iter().map(f64::to_string).collect::<Vec<_>>().join(","),
        })
    }
}

#[derive(Default)]
pub struct Metric {
    profile: Option<Profile>,
    reference: Option<f64>,
    check_cube: bool,
}
impl Metric {
    pub fn new(
        profile: Option<&Value>,
        reference: Option<f64>,
        check_cube: bool,
    ) -> io::Result<Self> {
        let profile = profile.map(Profile::parse).transpose()?;
        if check_cube && reference.is_none() {
            return Err(failure(
                "scale_error",
                "La vérification du cube exige une référence mesurée et un profil.",
            ));
        }
        if let Some(mm) = reference {
            if profile.is_none() {
                return Err(invalid("Profil requis pour le calcul en millimètres."));
            }
            if !(130.0..=150.0).contains(&mm) {
                return Err(failure(
                    "scale_error",
                    "La référence doit mesurer de 130 à 150 mm.",
                ));
            }
        }
        Ok(Self {
            profile,
            reference,
            check_cube,
        })
    }
}

// Le PC transmet seulement les dimensions observées. La comparaison appartient au Pi.
#[derive(Debug, PartialEq)]
pub enum CubeCheck {
    Measured([f64; 3]),
    Invalid,
}

impl CubeCheck {
    fn parse(report: &Value) -> io::Result<Self> {
        let bad = || failure("scale_error", "Rapport du cube absent ou invalide.");
        match (report.get("cubeMeasuredMm"), report.get("cubeError")) {
            (None, Some(Value::Bool(true))) => Ok(Self::Invalid),
            (Some(values), None) => {
                let dims: [f64; 3] = serde_json::from_value(values.clone()).map_err(|_| bad())?;
                if dims
                    .iter()
                    .all(|mm| mm.is_finite() && (25.0..=75.0).contains(mm))
                {
                    Ok(Self::Measured(dims))
                } else {
                    Err(bad())
                }
            }
            _ => Err(bad()),
        }
    }

    fn read(path: &Path) -> io::Result<Self> {
        let bad = || failure("scale_error", "Fichier mesh-mm.json absent ou illisible.");
        let file = fs::File::open(path).map_err(|_| bad())?;
        if !file
            .metadata()
            .is_ok_and(|m| m.is_file() && m.len() <= 65536)
        {
            return Err(bad());
        }
        let report = serde_json::from_reader(file).map_err(|_| bad())?;
        Self::parse(&report)
    }

    pub fn header(&self) -> String {
        match self {
            Self::Invalid => "invalid".into(),
            Self::Measured(v) => serde_json::json!(v).to_string(),
        }
    }
}

// Lire la taille au marqueur SOF sans décoder le JPEG ni charger l'image en mémoire.
fn jpeg_size(path: &Path) -> io::Result<(u16, u16)> {
    let bad = || io::Error::other("JPEG sans dimensions exploitables.");
    let mut f = io::BufReader::new(fs::File::open(path)?);
    fn byte(r: &mut impl Read) -> io::Result<u8> {
        let mut b = [0];
        r.read_exact(&mut b)?;
        Ok(b[0])
    }
    fn word(r: &mut impl Read) -> io::Result<u16> {
        let mut b = [0; 2];
        r.read_exact(&mut b)?;
        Ok(u16::from_be_bytes(b))
    }
    if word(&mut f)? != 0xffd8 {
        return Err(bad());
    }
    loop {
        if byte(&mut f)? != 0xff {
            return Err(bad());
        }
        let mut tag = byte(&mut f)?;
        while tag == 0xff {
            tag = byte(&mut f)?;
        }
        if matches!(tag, 0xd9 | 0xda) {
            return Err(bad());
        }
        let len = word(&mut f)?.checked_sub(2).ok_or_else(bad)?;
        if matches!(tag,0xc0..=0xc3|0xc5..=0xc7|0xc9..=0xcb|0xcd..=0xcf) && len >= 6 {
            byte(&mut f)?;
            let h = word(&mut f)?;
            return Ok((word(&mut f)?, h));
        }
        f.seek(SeekFrom::Current(i64::from(len)))?;
    }
}
fn check_size(scan: &Path, names: &[String], resolution: (u16, u16)) -> io::Result<()> {
    for name in names {
        if jpeg_size(&scan.join(name)).map_err(invalid)? != resolution {
            return Err(invalid(format!(
                "Résolution de {name} différente du profil."
            )));
        }
    }
    Ok(())
}

fn python(action: &str, dry: bool) -> io::Result<Command> {
    let path = match env::var_os("VELA_METRIC_SCRIPT") {
        Some(path) => PathBuf::from(path),
        None => env::current_exe()?.with_file_name("metric.py"),
    };
    if !dry && !path.is_file() {
        return Err(failure(
            "dependency_error",
            "Script metric.py introuvable à côté de l'exécutable.",
        ));
    }
    let default = if cfg!(windows) { "python" } else { "python3" };
    let mut cmd = Command::new(env::var_os("VELA_PYTHON").unwrap_or_else(|| default.into()));
    cmd.env_remove("PYTHONPATH")
        .env("PYTHONSAFEPATH", "1")
        .arg(path)
        .arg(action);
    Ok(cmd)
}

fn photos(scan: &Path, masks: Option<&Path>) -> io::Result<Vec<String>> {
    let mut list = Vec::new();
    for entry in fs::read_dir(scan)? {
        let entry = entry?;
        if !entry.file_type()?.is_file() {
            continue;
        }
        let name = entry
            .file_name()
            .into_string()
            .map_err(|_| io::Error::other("Nom non UTF-8"))?;
        let ext = name
            .rsplit_once('.')
            .map(|(_, ext)| ext.to_ascii_lowercase());
        if name.starts_with('.') || !matches!(ext.as_deref(), Some("jpg" | "jpeg")) {
            continue;
        }
        if name.contains(['\n', '\r']) || name.trim() != name {
            return Err(io::Error::other(
                "Nom de fichier incompatible avec la liste COLMAP",
            ));
        }
        if let Some(dir) = masks {
            let mask = dir.join(format!("{name}.png"));
            if !mask.is_file() {
                return Err(io::Error::other(format!(
                    "Masque absent : {}",
                    mask.display()
                )));
            }
        }
        list.push(name);
    }
    if list.len() < 3 {
        return Err(io::Error::other(
            "Au moins trois JPG nécessaires, vérifier le dossier extrait",
        ));
    }
    list.sort();
    Ok(list)
}

// Le premier entier non signé de images.bin indique le nombre de vues enregistrées.
fn best_model(sparse: &Path) -> io::Result<(u64, PathBuf)> {
    let mut models = Vec::new();
    for entry in fs::read_dir(sparse)? {
        let dir = entry?.path();
        let images = dir.join("images.bin");
        if images.is_file() {
            let mut count = [0; 8];
            fs::File::open(images)?.read_exact(&mut count)?;
            models.push((u64::from_le_bytes(count), dir));
        }
    }
    models
        .into_iter()
        .max()
        .filter(|(n, _)| *n >= 3)
        .ok_or_else(|| {
            io::Error::other("Aucun modèle utilisable. Vérifier netteté, recouvrement et masques.")
        })
}

fn execute(
    dry: bool,
    cmd: &mut Command,
    action: &str,
    report: &mut impl FnMut(&str, u8) -> io::Result<()>,
) -> io::Result<()> {
    println!("{cmd:?}");
    if !dry {
        let progress = match action {
            "feature_extractor" => 20,
            "exhaustive_matcher" => 30,
            "mapper" => 42,
            "image_undistorter" => 54,
            "patch_match_stereo" => 60,
            "stereo_fusion" => 83,
            "poisson_mesher" => 91,
            "calibration" => 40,
            "scale" => 95,
            _ => 0,
        };
        report(action, progress)?;
        let helper = matches!(action, "calibration" | "scale")
            && cmd.get_args().next() != Some("model_converter".as_ref());
        let mut child = cmd.env_remove("VELA_NODE_TOKEN").spawn().map_err(|e| {
            if helper {
                failure(
                    "dependency_error",
                    format!("Lancement de Python impossible ({e})"),
                )
            } else {
                io::Error::other(format!("Lancement de COLMAP impossible ({e})"))
            }
        })?;
        let mut heartbeat = Instant::now();
        let status = loop {
            if let Some(result) = child.try_wait()? {
                break result;
            }
            if heartbeat.elapsed() >= Duration::from_secs(8) {
                if let Err(e) = report(action, progress) {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(e);
                }
                heartbeat = Instant::now();
            }
            thread::sleep(Duration::from_millis(300));
        };
        if !status.success() {
            let stage = match action {
                _ if helper && status.code() == Some(3) => "dependency_error",
                "calibration" => "calibration_error",
                "scale" => "scale_error",
                _ => "error",
            };
            return Err(failure(stage, format!("Échec {action} ({status})")));
        }
    }
    Ok(())
}

fn colmap(step: &str) -> Command {
    let mut cmd = Command::new(env::var_os("VELA_COLMAP").unwrap_or_else(|| "colmap".into()));
    cmd.arg(step);
    cmd
}

pub fn calibrate(
    input: &Path,
    output: &Path,
    square: f64,
    width: u16,
    height: u16,
    dry: bool,
    mut report: impl FnMut(&str, u8) -> io::Result<()>,
) -> io::Result<Option<Value>> {
    let names = photos(input, None)?;
    if !(12..=24).contains(&names.len())
        || !(1.0..=100.0).contains(&square)
        || width.min(height) < 240
    {
        return Err(invalid(
            "12 à 24 JPEG, dimensions de 240 px minimum et carré de 1 à 100 mm requis.",
        ));
    }
    if output.try_exists()? || output.is_symlink() {
        return Err(invalid("Le fichier de profil ne doit pas déjà exister."));
    }
    check_size(input, &names, (width, height))?;
    let mut cmd = python("calibrate", dry)?;
    cmd.arg("--images")
        .arg(input)
        .arg("--square-mm")
        .arg(square.to_string())
        .arg("--width")
        .arg(width.to_string())
        .arg("--height")
        .arg(height.to_string())
        .arg("--output")
        .arg(output);
    execute(dry, &mut cmd, "calibration", &mut report)?;
    if dry {
        return Ok(None);
    }
    let json: Value = serde_json::from_reader(fs::File::open(output).map_err(invalid)?.take(16384))
        .map_err(invalid)?;
    let p = Profile::parse(&json)?;
    if p.resolution != (width, height) || json["used"].as_u64().unwrap_or(0) > names.len() as u64 {
        return Err(invalid("Profil incompatible avec la série de photos."));
    }
    Ok(Some(json))
}

fn parse<T: std::str::FromStr>(arg: Option<String>) -> io::Result<T> {
    arg.and_then(|s| s.parse().ok())
        .ok_or_else(|| io::Error::other(HELP))
}

fn run() -> io::Result<()> {
    let mut dry = false;
    let mut masks = None;
    let mut profile = None;
    let mut reference = None;
    let mut check_cube = false;
    let (mut width, mut height, mut square) = (None, None, None);
    let mut paths = Vec::new();
    let mut args = env::args().skip(1).peekable();
    let solve = args.next_if(|s| s == "calibrate").is_some();
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--help" | "-h" => {
                println!("{HELP}");
                return Ok(());
            }
            "--dry-run" => dry = true,
            "--check-cube" if !solve && !check_cube => check_cube = true,
            "--width" if solve && width.is_none() => width = Some(parse(args.next())?),
            "--height" if solve && height.is_none() => height = Some(parse(args.next())?),
            "--square-mm" if solve && square.is_none() => square = Some(parse(args.next())?),
            "--calibration" if !solve && profile.is_none() => {
                let path = args.next().ok_or_else(|| io::Error::other(HELP))?;
                profile = Some(serde_json::from_reader(fs::File::open(path)?.take(16384))?);
            }
            "--reference-mm" if !solve && reference.is_none() => {
                reference = Some(parse(args.next())?)
            }
            "--masks" if !solve && masks.is_none() => {
                masks = Some(fs::canonicalize(
                    args.next().ok_or_else(|| io::Error::other(HELP))?,
                )?)
            }
            other if other.starts_with('-') => return Err(io::Error::other(HELP)),
            _ => paths.push(PathBuf::from(arg)),
        }
    }
    let [input, output] = paths.as_slice() else {
        return Err(io::Error::other(HELP));
    };
    if solve {
        let (Some(width), Some(height), Some(square)) = (width, height, square) else {
            return Err(io::Error::other(HELP));
        };
        calibrate(input, output, square, width, height, dry, |_, _| Ok(()))?;
    } else {
        let metric = Metric::new(profile.as_ref(), reference, check_cube)?;
        reconstruct(input, output, masks, &metric, dry, |_, _| Ok(()))?;
    }
    Ok(())
}

pub fn reconstruct(
    input: &Path,
    output: &Path,
    masks: Option<PathBuf>,
    metric: &Metric,
    dry: bool,
    mut report: impl FnMut(&str, u8) -> io::Result<()>,
) -> io::Result<(PathBuf, Option<CubeCheck>)> {
    let mut stage = |dry, cmd: &mut Command| {
        let name = cmd
            .get_args()
            .next()
            .unwrap()
            .to_string_lossy()
            .into_owned();
        execute(dry, cmd, &name, &mut report)
    };
    let scan = input.canonicalize()?;
    let file = output.file_name().ok_or_else(|| io::Error::other(HELP))?;
    let parent = output
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    let out = parent.canonicalize()?.join(file);
    if out.try_exists()?
        || out.starts_with(&scan)
        || masks.as_ref().is_some_and(|p| out.starts_with(p))
    {
        return Err(io::Error::other(
            "Choisir une nouvelle sortie hors des photos et masques",
        ));
    }
    let names = photos(&scan, masks.as_deref())?;
    if let Some(p) = &metric.profile {
        check_size(&scan, &names, p.resolution)?;
    }
    // Vérifier la présence du script avant le calcul GPU.
    let mut scaling = metric.reference.map(|_| python("scale", dry)).transpose()?;
    println!("{} images. Résultats dans {}", names.len(), out.display());
    let db = out.join("database.db");
    let list = out.join("images.txt");
    let sparse = out.join("sparse");
    let dense = out.join("dense");
    let cloud = out.join("fused.ply");
    let mesh = out.join("mesh.ply");
    if !dry {
        fs::create_dir(&out)?;
        fs::create_dir(&sparse)?;
        fs::create_dir(&dense)?;
        fs::write(&list, names.join("\n") + "\n")?;
    }
    let mut extract = colmap("feature_extractor");
    extract
        .arg("--database_path")
        .arg(&db)
        .arg("--image_path")
        .arg(&scan)
        .arg("--image_list_path")
        .arg(&list)
        .args(["--ImageReader.single_camera", "1"]);
    if let Some(p) = &metric.profile {
        extract.args([
            "--ImageReader.camera_model",
            "OPENCV",
            "--ImageReader.camera_params",
            &p.params,
        ]);
    }
    if let Some(dir) = masks {
        extract.arg("--ImageReader.mask_path").arg(dir);
    } else {
        eprintln!("Sans masques, le fond immobile peut fausser la reconstruction.");
    }
    stage(dry, &mut extract)?;
    stage(
        dry,
        colmap("exhaustive_matcher").arg("--database_path").arg(&db),
    )?;
    let mut mapper = colmap("mapper");
    mapper
        .arg("--database_path")
        .arg(&db)
        .arg("--image_path")
        .arg(&scan)
        .arg("--output_path")
        .arg(&sparse);
    if metric.profile.is_some() {
        mapper.args([
            "--Mapper.ba_refine_focal_length",
            "0",
            "--Mapper.ba_refine_principal_point",
            "0",
            "--Mapper.ba_refine_extra_params",
            "0",
        ]);
    }
    stage(dry, &mut mapper)?;
    let model = if dry {
        sparse.join("MODELE_AVEC_LE_PLUS_DE_VUES")
    } else {
        let (count, dir) = best_model(&sparse)?;
        println!(
            "{} vues enregistrées sur {} dans {}",
            count,
            names.len(),
            dir.display()
        );
        dir
    };
    stage(
        dry,
        colmap("image_undistorter")
            .arg("--image_path")
            .arg(&scan)
            .arg("--input_path")
            .arg(&model)
            .arg("--output_path")
            .arg(&dense)
            .args(["--output_type", "COLMAP", "--max_image_size", "2000"]),
    )?;
    stage(
        dry,
        colmap("patch_match_stereo")
            .arg("--workspace_path")
            .arg(&dense)
            .args([
                "--workspace_format",
                "COLMAP",
                "--PatchMatchStereo.geom_consistency",
                "true",
            ]),
    )?;
    stage(
        dry,
        colmap("stereo_fusion")
            .arg("--workspace_path")
            .arg(&dense)
            .args(["--workspace_format", "COLMAP", "--input_type", "geometric"])
            .arg("--output_path")
            .arg(&cloud),
    )?;
    stage(
        dry,
        colmap("poisson_mesher")
            .arg("--input_path")
            .arg(&cloud)
            .arg("--output_path")
            .arg(&mesh),
    )?;
    if !dry && fs::metadata(&mesh)?.len() == 0 {
        return Err(io::Error::other("Maillage vide"));
    }
    let mesh = if let (Some(mm), Some(cmd)) = (metric.reference, scaling.as_mut()) {
        let txt = out.join("model-txt");
        if !dry {
            fs::create_dir(&txt)?;
        }
        execute(
            dry,
            colmap("model_converter")
                .arg("--input_path")
                .arg(&model)
                .arg("--output_path")
                .arg(&txt)
                .args(["--output_type", "TXT"]),
            "scale",
            &mut report,
        )?;
        let target = out.join("mesh-mm.ply");
        cmd.arg("--images")
            .arg(&scan)
            .arg("--model")
            .arg(txt)
            .arg("--reference-mm")
            .arg(mm.to_string())
            .arg("--mesh")
            .arg(&mesh)
            .arg("--output")
            .arg(&target);
        if metric.check_cube {
            cmd.arg("--check-cube");
        }
        execute(dry, cmd, "scale", &mut report)?;
        if !dry && !target.metadata().is_ok_and(|f| f.is_file() && f.len() > 0) {
            return Err(failure(
                "scale_error",
                "Maillage millimétrique vide ou absent.",
            ));
        }
        target
    } else {
        mesh
    };
    let cube = if metric.check_cube && !dry {
        let result = CubeCheck::read(&mesh.with_extension("json"))?;
        match &result {
            CubeCheck::Measured(_) => println!("Dimensions du cube en mm {}", result.header()),
            CubeCheck::Invalid => {
                eprintln!("Mesure du cube non fiable. Le maillage métrique reste disponible.")
            }
        }
        Some(result)
    } else {
        None
    };
    if !dry {
        println!("Maillage généré dans {}", mesh.display());
    }
    Ok((mesh, cube))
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
    use super::*;
    use serde_json::json;
    #[test]
    fn no_conversion_without_a_valid_camera() {
        let profile = json!({"width":2328,"height":1748,"params":[1400,1401,1164,874,0,0,0,0],"rms":0.8,"used":12});
        assert!(Metric::new(None, Some(140.0), false).is_err());
        assert!(Metric::new(Some(&profile), Some(140.0), false).is_ok());
        assert!(Metric::new(Some(&profile), Some(f64::NAN), false).is_err());
        assert!(Metric::new(None, Some(140.), true).is_err());
        assert!(Metric::new(Some(&profile), None, true).is_err());
        assert!(Metric::new(Some(&profile), Some(140.), true).is_ok());
        for (key, value) in [
            ("params", json!([1400, 1400])),
            ("used", json!(6)),
            ("rms", json!(3)),
        ] {
            let mut bad = profile.clone();
            bad[key] = value;
            assert!(Profile::parse(&bad).is_err());
        }
    }

    #[test]
    fn cube_report_preserves_the_observations() {
        let measured =
            CubeCheck::parse(&json!({"cubeMeasuredMm":[49.94,50.02,50.12],"mmPerUnit":1.0}))
                .unwrap();
        assert_eq!(measured.header(), "[49.94,50.02,50.12]");
        assert_eq!(
            CubeCheck::parse(&json!({"cubeError":true}))
                .unwrap()
                .header(),
            "invalid"
        );
        assert!(CubeCheck::parse(&json!({"cubeMeasuredMm":[25,50,75]})).is_ok());
    }

    #[test]
    fn ambiguous_or_malformed_cube_reports_fail_closed() {
        for report in [
            json!({}),
            json!({"cubeError":false}),
            json!({"cubeError":"true"}),
            json!({"cubeMeasuredMm":[49,50,51],"cubeError":true}),
            json!({"cubeMeasuredMm":null}),
            json!({"cubeMeasuredMm":[50,50]}),
            json!({"cubeMeasuredMm":[50,50,50,50]}),
            json!({"cubeMeasuredMm":["50",50,50]}),
            json!({"cubeMeasuredMm":[24.99,50,50]}),
            json!({"cubeMeasuredMm":[50,50,75.01]}),
            json!({"cubeMeasuredMm":[50,f64::INFINITY,50]}),
        ] {
            let err = CubeCheck::parse(&report).unwrap_err();
            assert_eq!(error_stage(&err), "scale_error");
        }
    }
}
