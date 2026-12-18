# Reconstruct a Vela scan

Use `vela-reconstruct` to process a folder of photos on a Windows or Linux PC. The Rust executable runs [COLMAP](https://colmap.github.io/cli.html) locally. Its default mode needs neither a Pi connection nor a Python installation. To start jobs from the scanner interface and send the mesh back to the Pi, use the [PC node](../docs/Noeud.md).

## Install

Download the [Windows x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-windows-x64.zip) or [Linux x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-linux-x64.zip) package and extract it. For a native installation, install [COLMAP with CUDA](https://colmap.github.io/install.html). Check that `colmap -h` lists `patch_match_stereo` and `poisson_mesher`. If COLMAP is outside your PATH, set `VELA_COLMAP` to its executable.

To build both Rust executables from the repository root, run the following command with Rust 1.86 or newer.

```sh
cargo build --locked --release --manifest-path reconstruction/Cargo.toml --bins
```

With the default Cargo configuration, the binaries are in `reconstruction/target/release`. On Linux, run `chmod +x vela-reconstruct vela-node` after extracting a release archive.

## Prepare the photos

1. Download and extract one completed physical scan. Point the program at the folder containing its JPG or JPEG files. It skips nested folders, dotfiles and other extensions.
2. Start with the High profile and a matte object with a textured surface. Keep the resolution and focus fixed. Look for useful surface details shared by successive views.
3. On a turntable, features in a stationary background can dominate matching. For better control, supply one [mask](https://colmap.github.io/faq.html) per image in a separate folder. Make each PNG the same size as its photo. Use white for the subject and black for the background. Name the mask for `image_0001.jpg` exactly `image_0001.jpg.png`. Masks affect feature extraction. Background fragments can still remain in the dense mesh.

## Run locally

Open PowerShell in the folder containing the executables. Replace the sample paths. The parent of the output folder must already exist. Use a fresh output name for every attempt, including retries.

```powershell
.\vela-reconstruct.exe --help
.\vela-reconstruct.exe D:\Scans\object D:\Scans\run-01 --masks D:\Scans\masks --dry-run
.\vela-reconstruct.exe D:\Scans\object D:\Scans\run-01 --masks D:\Scans\masks
```

Omit `--masks D:\Scans\masks` if no masks are available. On Linux, use `./vela-reconstruct` with local paths. A dry run lists commands and checks the requested inputs and destinations without creating output. It does not test the installed GPU stack or evaluate image quality.

COLMAP compares all image pairs, so a 648-photo job can take considerably longer than a 120-photo job. Vela selects the sparse model with the most registered views and limits the long edge to 2,000 pixels for dense reconstruction. If few photos register, inspect overlap, focus and masks before increasing the photo count.

| File | Contents |
| --- | --- |
| `fused.ply` | Dense point cloud in reconstruction units |
| `mesh.ply` | Poisson surface in reconstruction units |
| `mesh-mm.ply` | Surface scaled in millimetres, only after successful marker verification |
| `mesh-mm.json` | Measured scale factor, reference distance and accepted markers for a successful metric run |

Inspect the mesh for holes, filled-in surfaces and background fragments. Verify a known dimension before using a mesh to design mating parts.

## Optional camera profile and millimetre scale

See the [calibration guide](../docs/Calibration.md) for the printable targets, camera settings and measurement procedure. Calculating an optical profile or scaling a mesh uses Python 3.11+ with OpenCV. Applying an existing profile without requesting scale only needs the Rust executable and COLMAP.

For a native setup, run the following in the directory containing `requirements-metric.txt` and `metric.py` from the same Vela release. In a source checkout this is `reconstruction/`. Use an isolated environment and point the executable at the trusted script.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-metric.txt
$env:VELA_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
$env:VELA_METRIC_SCRIPT = (Resolve-Path .\metric.py).Path
```

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-metric.txt
export VELA_PYTHON="$PWD/.venv/bin/python"
export VELA_METRIC_SCRIPT="$PWD/metric.py"
```

The executable looks for `metric.py` beside itself by default. It uses `python` on Windows and `python3` on Linux unless you set `VELA_PYTHON`. Only use a script you trust. Keep these environment variables when returning to the executable folder.

1. Take 12 to 24 different photos of the checkerboard. Store them as lowercase `.jpg` files in a separate folder. Measure a printed square and use the actual image dimensions. The example uses a 16 mm square and 2328 × 1748 photos.
2. For metric output, put the scale target on the turntable during the object scan. Measure the centre-to-centre distance between opposite markers. Replace 140 with the measured distance in millimetres. Vela accepts 130–150 mm.
3. Run the following in the executable folder. Skip the first command if you have the matching Vela profile already.

```powershell
.\vela-reconstruct.exe calibrate D:\Scans\board D:\Scans\profile.json --square-mm 16 --width 2328 --height 1748
.\vela-reconstruct.exe D:\Scans\object D:\Scans\run-02 --calibration D:\Scans\profile.json --reference-mm 140
```

Omit `--reference-mm 140` to use fixed intrinsics without assigning a physical scale. The profile stores the eight [COLMAP OPENCV parameters](https://colmap.github.io/faq.html) in the order `fx, fy, cx, cy, k1, k2, p1, p2`. Vela converts the principal point convention during calibration. Do not shift it a second time. Recalibrate whenever focus, resolution or the lens changes.

For scale recovery Vela exports the selected camera poses and triangulates printed markers from the original photos. If validation fails, the process exits with an error. Any `mesh.ply` left on disk is still in arbitrary units.

### Automatic cube measurement

For a [50 mm cube check](../docs/Calibration.md#5-run-an-automatic-cube-check), the node automatically requests measurements. To test a saved photo set locally, add `--check-cube` to the reconstruction command with both `--calibration` and `--reference-mm`. The worker writes `discFrame` and `cubeMeasuredMm` in X, Y, Z order to `mesh-mm.json`. The PLY keeps its original coordinate frame. If only the cube fit fails, the metric mesh remains available and the report includes `cubeError` and `cubeReason`. The Pi compares successful dimensions against the caliper readings saved with the scan.

## Docker and NVIDIA

The [Dockerfile](Dockerfile) targets Linux amd64 and pins the [COLMAP image](https://hub.docker.com/r/colmap/colmap/tags) by digest. On Windows, use [Docker Desktop with WSL 2 GPU support](https://docs.docker.com/desktop/features/gpu/). Allow several GB for the image and additional workspace for intermediate results. Moving scan output to another drive does not move Docker's own storage.

From `reconstruction/` in a source checkout, use the following PowerShell commands. Create the parent folder `D:\Scans\results` first.

```powershell
docker build --platform linux/amd64 -t vela-reconstruct:local .
docker run --rm --gpus all --entrypoint nvidia-smi vela-reconstruct:local
docker run --rm --gpus all --network none `
  --mount "type=bind,src=D:\Scans\object,dst=/scan,readonly" `
  --mount "type=bind,src=D:\Scans\masks,dst=/masks,readonly" `
  --mount "type=bind,src=D:\Scans\results,dst=/out" `
  vela-reconstruct:local /scan /out/run-01 --masks /masks --dry-run
```

Remove `--dry-run` to calculate. Without masks, remove both the mask mount and `--masks /masks`. On Linux, grant UID 10001 write access to the output directory or add `--user "$(id -u):$(id -g)"` before the image name.

## Remote GPU option

The same image can run on a compatible NVIDIA instance such as [Vast.ai](https://docs.vast.ai/guides/templates/advanced-setup). Use a private transfer method for the selected scan and masks. Check how the template handles entrypoints and mount a writable results volume. Once files are available inside the container, an interactive session can run the local CLI.

```sh
/usr/local/bin/vela-reconstruct /workspace/scan /workspace/results/run-01 --masks /workspace/masks
```

Keep images, masks, results and the Pi token out of Git and container registries. A remote operator may have access to data on the instance. Use local processing for sensitive scans. Download results before releasing rented compute and check any remaining storage charges.
