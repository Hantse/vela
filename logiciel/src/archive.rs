use crate::{
    cube::{self, Dimensions},
    profile::Profile,
    scan::filename,
};
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, File},
    io::{self, Write},
    path::Path,
};
use tokio::sync::mpsc::Sender;
use zip::{CompressionMethod, ZipWriter, write::SimpleFileOptions};

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Entry {
    pub id: String,
    pub started_at: u64,
    pub simulation: bool,
    pub state: String,
    pub profile: Profile,
    pub taken: u32,
    pub total: u32,
    #[serde(default)]
    pub download: String,
    #[serde(default)]
    pub mesh: String,
    #[serde(default, rename = "cameraCalibrated")]
    pub calibrated: bool,
    #[serde(default)]
    pub reference_mm: Option<f64>,
    #[serde(default)]
    pub cube_mm: Option<Dimensions>,
    #[serde(skip_deserializing)]
    pub cube_measured_mm: Option<Dimensions>,
    #[serde(skip_deserializing)]
    pub cube_delta_mm: Option<Dimensions>,
    #[serde(skip_deserializing)]
    pub cube_error: bool,
    #[serde(default)]
    pub metric: bool,
    #[serde(default, skip_serializing)]
    pub full_res: Option<bool>,
}

pub fn valid_id(id: &str) -> bool {
    id.strip_prefix("scan-")
        .is_some_and(|s| (1..=24).contains(&s.len()) && s.bytes().all(|n| n.is_ascii_digit()))
}

pub fn read(dir: &Path) -> Option<Entry> {
    let mut entry: Entry =
        serde_json::from_slice(&fs::read(dir.join("manifest.json")).ok()?).ok()?;
    if !valid_id(&entry.id)
        || dir.file_name()? != entry.id.as_str()
        || entry.total != entry.profile.total()
        || entry.taken > entry.total
    {
        return None;
    }
    if matches!(entry.state.as_str(), "running" | "stopping") {
        // Une ancienne session interrompue n'est jamais relancée automatiquement.
        entry.state = "error".into();
    }
    entry.download = if entry.taken > 0 {
        format!("api/scans/{}/archive.zip", entry.id)
    } else {
        String::new()
    };
    entry.mesh = if dir.join("mesh.ply").is_file() {
        format!("api/scans/{}/mesh.ply", entry.id)
    } else {
        String::new()
    };
    // Le manifeste d'acquisition ne prouve pas qu'un changement d'échelle a réussi.
    entry.metric = !entry.simulation
        && !entry.mesh.is_empty()
        && entry.reference_mm.is_some_and(|mm| {
            (130.0..=150.0).contains(&mm)
                && fs::read_to_string(dir.join("mesh.mm")).ok() == Some(mm.to_string())
        });
    if let (true, Some(calipers), Some(reference)) =
        (entry.metric, entry.cube_mm, entry.reference_mm)
    {
        entry.cube_measured_mm = cube::read(dir, &entry.id, reference, calipers);
        entry.cube_error = entry.cube_measured_mm.is_none();
        entry.cube_delta_mm = entry
            .cube_measured_mm
            .map(|m| std::array::from_fn(|i| m[i] - calipers[i]));
    }
    Some(entry)
}

pub fn list(base: &Path, active: &str) -> io::Result<Vec<Entry>> {
    let mut entries = Vec::new();
    for dir in fs::read_dir(base)? {
        let dir = dir?;
        let name = dir.file_name();
        let name = name.to_string_lossy();
        if name != active && valid_id(&name) && dir.file_type()?.is_dir() {
            entries.extend(read(&dir.path()));
        }
    }
    entries.sort_unstable_by(|a, b| b.id.cmp(&a.id));
    Ok(entries)
}

// Contre-pression du lecteur HTTP, sans deuxième copie des photos sur la carte SD.
pub type Part = io::Result<Vec<u8>>;
struct Channel(Sender<Part>);
impl Write for Channel {
    fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
        self.0
            .blocking_send(Ok(buf.to_vec()))
            .map_err(|_| io::ErrorKind::BrokenPipe)?;
        Ok(buf.len())
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

pub fn stream(dir: &Path, e: &Entry, tx: Sender<Part>) {
    let out = io::BufWriter::with_capacity(64 * 1024, Channel(tx.clone()));
    if let Err(err) = pack(dir, e, out) {
        eprintln!("Export ZIP interrompu ({err}).");
        let _ = tx.blocking_send(Err(io::Error::other(err.to_string())));
    }
}

fn pack(dir: &Path, e: &Entry, mut out: impl Write) -> Result<(), Box<dyn std::error::Error>> {
    let mut zip = ZipWriter::new_stream(&mut out);
    let options = SimpleFileOptions::default().compression_method(CompressionMethod::Stored);
    zip.start_file("manifest.json", options)?;
    let mut meta: serde_json::Value =
        serde_json::from_slice(&fs::read(dir.join("manifest.json"))?)?;
    meta["state"] = e.state.clone().into();
    meta["metric"] = e.metric.into();
    if e.cube_mm.is_some() {
        meta["cubeMeasuredMm"] = serde_json::json!(e.cube_measured_mm);
        meta["cubeDeltaMm"] = serde_json::json!(e.cube_delta_mm);
        meta["cubeError"] = e.cube_error.into();
    }
    serde_json::to_writer_pretty(&mut zip, &meta)?;
    if e.calibrated {
        zip.start_file("calibration.json", options)?;
        io::copy(&mut File::open(dir.join("calibration.json"))?, &mut zip)?;
    }
    zip.start_file("positions.csv", options)?;
    writeln!(
        zip,
        "index,ring,elevation_deg,azimuth_deg,table_pulses,filename"
    )?;
    let p = e.profile;
    for n in 0..e.taken {
        let ring = n / p.views();
        let k = n % p.views();
        let name = if e.simulation {
            String::new()
        } else {
            filename(n + 1)
        };
        writeln!(
            zip,
            "{},{},{},{},{},{}",
            n + 1,
            ring + 1,
            p.elevations()[ring as usize],
            k * p.step(),
            p.target(k),
            name
        )?;
    }
    if !e.simulation {
        for n in 1..=e.taken {
            let name = filename(n);
            zip.start_file(&name, options)?;
            io::copy(&mut File::open(dir.join(name))?, &mut zip)?;
        }
    }
    zip.finish()?;
    out.flush()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn real_export_includes_only_recorded_photos() {
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let id = format!("scan-{stamp}");
        let tmp = std::env::temp_dir().join(&id);
        fs::create_dir(&tmp).unwrap();
        let meta = serde_json::json!({"id":id,"startedAt":1,"simulation":false,"state":"running","profile":"low","taken":1,"total":16});
        fs::write(tmp.join("manifest.json"), meta.to_string()).unwrap();
        fs::write(tmp.join(filename(1)), [42; 8192]).unwrap();
        let e = read(&tmp).unwrap();
        assert_eq!(e.state, "error");
        let mut bytes = Vec::new();
        pack(&tmp, &e, &mut bytes).unwrap();
        let mut reader = zip::ZipArchive::new(io::Cursor::new(bytes)).unwrap();
        assert_eq!(reader.len(), 3);
        assert_eq!(reader.by_name("image_0001.jpg").unwrap().size(), 8192);
        fs::remove_file(tmp.join(filename(1))).unwrap();
        fs::remove_file(tmp.join("manifest.json")).unwrap();
        fs::remove_dir(tmp).unwrap();
    }
    #[test]
    fn only_scan_ids() {
        for id in [
            "../scan-123",
            "scan-12/..",
            "scan-",
            "scan-3.exe",
            "scan-3:4",
        ] {
            assert!(!valid_id(id));
        }
        assert!(valid_id("scan-1234567"));
    }
}
