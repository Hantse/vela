//! Contrôle du cube. La mesure du nœud ne dépend pas des cotes au pied à coulisse.
use axum::http::HeaderMap;
use serde::{Deserialize, Serialize};
use std::{fs, io, path::Path, time::SystemTime};

pub type Dimensions = [f64; 3];

pub fn valid_calipers(values: Dimensions) -> bool {
    values.into_iter().all(|mm| (40.0..=60.0).contains(&mm))
}

fn valid_mesh(values: Dimensions) -> bool {
    values.into_iter().all(|mm| (25.0..=75.0).contains(&mm))
}

const HEADER: &str = "x-vela-cube-mm";
const FILE: &str = "cube.json";

// Une absence de valeurs ne signifie un échec d'ajustement que si le nœud
// l'a signalé explicitement. Les en-têtes ambigus refusent tout le dépôt.
pub fn measurement(
    headers: &HeaderMap,
    required: bool,
) -> Result<Option<Dimensions>, &'static str> {
    let bad = "Mesures du cube absentes ou invalides.";
    let mut values = headers.get_all(HEADER).iter();
    match (required, values.next(), values.next()) {
        (false, None, None) => Ok(None),
        (true, Some(h), None) if h == "invalid" => Ok(None),
        (true, Some(h), None) => serde_json::from_slice::<Dimensions>(h.as_bytes())
            .ok()
            .filter(|&v| valid_mesh(v))
            .map(Some)
            .ok_or(bad),
        _ => Err(bad),
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Report {
    scan_id: String,
    reference_mm: f64,
    cube_mm: Dimensions,
    measured_mm: Option<Dimensions>,
    failed: bool,
    bytes: u64,
    modified: SystemTime,
}

// Écrire le rapport avant la publication du lien mesh.ply. Les lecteurs
// ignorent le rapport tant que le maillage métrique n'a pas été publié.
pub fn persist(
    mesh: &Path,
    dir: &Path,
    id: &str,
    reference: f64,
    calipers: Dimensions,
    measured: Option<Dimensions>,
) -> io::Result<()> {
    let meta = fs::metadata(mesh)?;
    let report = Report {
        scan_id: id.into(),
        reference_mm: reference,
        cube_mm: calipers,
        measured_mm: measured,
        failed: measured.is_none(),
        bytes: meta.len(),
        modified: meta.modified()?,
    };
    let path = dir.join("cube.tmp");
    let file = fs::File::create(&path)?;
    serde_json::to_writer(&file, &report)?;
    file.sync_all()?;
    drop(file);
    fs::rename(path, dir.join(FILE))
}

pub fn read(dir: &Path, id: &str, reference: f64, calipers: Dimensions) -> Option<Dimensions> {
    let report: Report = serde_json::from_slice(&fs::read(dir.join(FILE)).ok()?).ok()?;
    let mesh = fs::metadata(dir.join("mesh.ply")).ok()?;
    if report.failed
        || report.scan_id != id
        || report.reference_mm != reference
        || report.cube_mm != calipers
        || !valid_calipers(calipers)
        || report.bytes != mesh.len()
        || report.modified != mesh.modified().ok()?
    {
        return None;
    }
    report.measured_mm.filter(|&v| valid_mesh(v))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn dimensions_require_three_finite_values_and_a_single_header() {
        assert!(valid_calipers([40., 50., 60.]));
        for bad in [39.99, 60.01, f64::INFINITY, f64::NAN] {
            assert!(!valid_calipers([50., bad, 50.]));
        }
        let mut h = HeaderMap::new();
        assert_eq!(measurement(&h, false), Ok(None));
        assert!(measurement(&h, true).is_err());
        for bad in [
            "",
            "null",
            "[50,50]",
            "[50,50,50,50]",
            r#"["50",50,50]"#,
            "[24.99,50,50]",
            "[50,50,75.01]",
            "[1e999,50,50]",
        ] {
            h.insert(HEADER, bad.parse().unwrap());
            assert!(measurement(&h, true).is_err());
        }
        h.insert(HEADER, "invalid".parse().unwrap());
        assert_eq!(measurement(&h, true), Ok(None));
        assert!(measurement(&h, false).is_err());
        h.insert(HEADER, "[25,50,75]".parse().unwrap());
        assert_eq!(measurement(&h, true), Ok(Some([25., 50., 75.])));
        assert!(measurement(&h, false).is_err());
        h.append(HEADER, "invalid".parse().unwrap());
        assert!(measurement(&h, true).is_err());
    }
}
