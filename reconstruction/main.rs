//! Vela — pilote hors ligne de COLMAP. Compilation directe avec rustc.
use std::{
    env, fs,
    io::{self, Read},
    path::{Path, PathBuf},
    process::{Command, ExitCode},
    thread,
    time::{Duration, Instant},
};

const HELP: &str = "vela-reconstruct SCAN SORTIE [--masks MASQUES] [--dry-run]
SCAN       dossier extrait contenant les JPG ou JPEG du Pi
SORTIE     nouveau dossier à créer dans un répertoire existant, hors du scan
--masks    dossier de masques PNG nommés image_0001.jpg.png, etc.
--dry-run  contrôle les chemins et affiche les étapes sans rien écrire";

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
    report: &mut impl FnMut(&str, u8) -> io::Result<()>,
) -> io::Result<()> {
    println!("{cmd:?}");
    if !dry {
        let name = cmd
            .get_args()
            .next()
            .unwrap()
            .to_string_lossy()
            .into_owned();
        let progress = match name.as_str() {
            "feature_extractor" => 20,
            "exhaustive_matcher" => 30,
            "mapper" => 42,
            "image_undistorter" => 54,
            "patch_match_stereo" => 60,
            "stereo_fusion" => 83,
            "poisson_mesher" => 91,
            _ => 0,
        };
        report(&name, progress)?;
        let mut child = cmd
            .env_remove("VELA_NODE_TOKEN")
            .spawn()
            .map_err(|e| io::Error::other(format!("Lancement de COLMAP impossible ({e})")))?;
        let mut heartbeat = Instant::now();
        let status = loop {
            if let Some(result) = child.try_wait()? {
                break result;
            }
            if heartbeat.elapsed() >= Duration::from_secs(8) {
                if let Err(e) = report(&name, progress) {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(e);
                }
                heartbeat = Instant::now();
            }
            thread::sleep(Duration::from_millis(300));
        };
        if !status.success() {
            return Err(io::Error::other(format!("Échec de COLMAP ({status})")));
        }
    }
    Ok(())
}

fn colmap(step: &str) -> Command {
    let mut cmd = Command::new(env::var_os("VELA_COLMAP").unwrap_or_else(|| "colmap".into()));
    cmd.arg(step);
    cmd
}

fn run() -> io::Result<()> {
    let mut dry = false;
    let mut masks = None;
    let mut paths = Vec::new();
    let mut args = env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--help" | "-h" => {
                println!("{HELP}");
                return Ok(());
            }
            "--dry-run" => dry = true,
            "--masks" if masks.is_none() => {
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
    reconstruct(input, output, masks, dry, |_, _| Ok(()))
}

pub fn reconstruct(
    input: &Path,
    output: &Path,
    masks: Option<PathBuf>,
    dry: bool,
    mut report: impl FnMut(&str, u8) -> io::Result<()>,
) -> io::Result<()> {
    let mut stage = |dry, cmd: &mut Command| execute(dry, cmd, &mut report);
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
    stage(
        dry,
        colmap("mapper")
            .arg("--database_path")
            .arg(&db)
            .arg("--image_path")
            .arg(&scan)
            .arg("--output_path")
            .arg(&sparse),
    )?;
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
            .arg(model)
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
    if !dry {
        if fs::metadata(&mesh)?.len() == 0 {
            return Err(io::Error::other("Maillage vide"));
        }
        println!("Maillage généré dans {}", mesh.display());
    }
    Ok(())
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
