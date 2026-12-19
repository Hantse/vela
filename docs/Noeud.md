# Vela PC node

Run `vela-node` on your PC to process jobs requested from the scanner's Blazor interface. The PC polls the Pi every five seconds and downloads only the photos needed for a requested job. The Pi keeps the original photos and the final mesh. The PC keeps a working copy and all intermediate files. The node opens no listening port.

For a one-off reconstruction without a connection to the Pi, use the [standalone CLI](../reconstruction/README.md).

## 1. Connect the Pi

Install Vela and configure [Tailscale Serve](https://tailscale.com/kb/1312/serve) on the Pi. Restrict access to people allowed to use the motors and download scans. The node secret authenticates job requests from the PC. Anyone who can reach the scanner interface can still operate it and download photos. Keep this service private and avoid public exposure through Funnel.

Generate a random secret on the Pi with `openssl rand -hex 32`. Save it in a password manager and use `sudoedit /etc/scanner-pi.env` to add one line beginning with `VELA_NODE_TOKEN=` followed directly by all 64 hexadecimal characters. The browser never needs the token. Keep it out of source control, the web directory, URLs, command arguments and container images.

When no scan is in progress, protect the configuration file and restart the service.

```sh
sudo chown root:root /etc/scanner-pi.env
sudo chmod 600 /etc/scanner-pi.env
sudo systemctl restart scanner-pi
sudo tailscale serve --bg http://127.0.0.1:8787
```

Copy the full HTTPS hostname displayed by Tailscale. If you changed `SCANNER_PORT`, use the matching loopback port. Omitting `VELA_NODE_TOKEN` disables the node. An empty or malformed token prevents service startup.

## 2. Install the PC tools

Install Tailscale and [COLMAP with CUDA](https://colmap.github.io/install.html). Check that `colmap -h` lists `patch_match_stereo` and `poisson_mesher`. Download the node for [Windows x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-windows-x64.zip) or [Linux x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-linux-x64.zip). Use the [same release](https://github.com/Hantse/vela/releases) as the Pi, especially for calibration and scale jobs. Extract the complete package. On Linux, run `chmod +x vela-node vela-reconstruct` in the extracted folder. The [CLI guide](../reconstruction/README.md) includes source build instructions.

Automatic camera calibration runs on the Pi. For the optional manual PC calibration, cube verification or millimetre output, install Python 3.11+ and the optional OpenCV packages in a virtual environment. Follow the [native setup commands](../reconstruction/README.md#optional-camera-profile-and-millimetre-scale) before starting the node. These commands install `requirements-metric.txt` and set `VELA_PYTHON` and `VELA_METRIC_SCRIPT`. Keep the shell open. The node uses a trusted local `metric.py` next to the executable by default. Review the [calibration procedure](Calibration.md) before capturing the checkerboard or scale target.

## 3. Start the node

Use the directory containing the extracted executables. Replace the sample hostname and paths. Choose a working drive with several dozen GB free. The first example uses Windows PowerShell.

```powershell
$env:VELA_PI_URL = "https://scanner.example.ts.net"
$env:VELA_WORK = "D:\Vela"
$env:VELA_COLMAP = "D:\COLMAP\bin\colmap.exe"
$key = Read-Host "Node secret" -AsSecureString
$env:VELA_NODE_TOKEN = [System.Net.NetworkCredential]::new("", $key).Password
try { .\vela-node.exe } finally { Remove-Item Env:VELA_NODE_TOKEN }
```

On Linux with COLMAP in the PATH, use Bash.

```bash
export VELA_PI_URL=https://scanner.example.ts.net
export VELA_WORK="$HOME/Vela"
read -rs -p "Node secret " VELA_NODE_TOKEN
export VELA_NODE_TOKEN
./vela-node
unset VELA_NODE_TOKEN
```

| Variable | Purpose |
| --- | --- |
| `VELA_PI_URL` | Required. HTTPS root URL ending in `.ts.net` with no path. Local testing also accepts HTTP on `127.0.0.1` or `localhost`. Redirects are refused. |
| `VELA_NODE_TOKEN` | Required on both machines. The node removes it from the environment of COLMAP and Python. |
| `VELA_WORK` | PC storage directory. Defaults to `vela-work` under the current directory. |
| `VELA_COLMAP` | Optional path to the COLMAP executable. Defaults to `colmap`. |
| `VELA_PYTHON` | Optional Python executable path. Defaults to `python` on Windows and `python3` on Linux. |
| `VELA_METRIC_SCRIPT` | Optional override for the trusted local calibration and scaling script. |

Use `vela-node --once` to poll once, process at most one job and exit. Without this flag the node keeps polling.

## 4. Request a job

1. Wait for the scanner interface to show an online node. A queued job can also wait for a PC that connects later. Vela handles one job at a time.
2. If you want metric output, complete [camera calibration](Calibration.md) before scanning the object. Use the printed scale target and the measured distance between opposite marker centres during the scan. Calibration requires a real camera. Only captured photos can be reconstructed.
3. For a stationary background, prepare optional [PNG masks](../reconstruction/README.md#prepare-the-photos) before requesting reconstruction. Place them in `VELA_WORK/masques/scan-123/image_0001.jpg.png`, adjusting the scan ID and photo number. If that directory exists, every photo needs a matching mask.
4. Request reconstruction for a completed physical scan. Progress tracks image transfer and processing stages. It does not predict remaining time.
5. Download the PLY from scan history. Check the reported units, inspect the surface and verify a known dimension. When a scale measurement fails, Vela withholds the result from the Pi. An unscaled mesh may remain on the PC.

The PC saves each job in its own directory below `VELA_WORK`. Calibration jobs produce `cal-<id>-<job>/profile.json`. Reconstruction jobs keep their files in `scan-<id>-<job>/resultat`. The original `mesh.ply` there uses reconstruction units. A verified scale job produces a separate `mesh-mm.ply` and `mesh-mm.json`. The node uploads only the requested mesh. Existing published meshes are never overwritten.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Offline node or HTTP 401 | Open the scanner's Tailscale URL from the PC. Check the exact hostname, token and service status. A node appears offline after 45 seconds without contact. |
| A calibration job stays queued | Match the PC and Pi releases. Calibration and fixed-camera jobs require node protocol version 2. |
| A cube check stays queued | Wait for the full capture. Use a matching node that advertises cube support and install the matching metric worker. After a Pi service restart, use **Relancer le calcul** in history for a complete capture. |
| The mesh is available but the cube values are missing | Check `cubeReason` in the local `mesh-mm.json`. Review placement, lighting and texture in the [cube guide](Calibration.md#5-run-an-automatic-cube-check). |
| Calibration or scale failed | Check the PC terminal, Python environment, photo resolution, marker visibility and printed dimensions. The Pi receives a short error category. The local log contains the details. |
| Job interrupted | The Pi releases a job after 120 seconds without a progress update or heartbeat. Cancellation invalidates the reservation immediately. The PC stops at its next exchange. Queue state is in memory, so submit interrupted work again after restarting the Pi. |
| Mesh upload failed | The Pi accepts a PLY up to 256 MiB and requires 128 MiB of disk reserve. It checks the header for vertices and faces. Publication uses a hard link on the same filesystem, such as ext4. The local copy stays on the PC. |

## NVIDIA Docker option

The [Dockerfile](../reconstruction/Dockerfile) builds both programs. The container needs access to the Pi's Tailscale hostname and write access to the working volume. From the repository root in Bash, with `VELA_PI_URL`, `VELA_WORK` and `VELA_NODE_TOKEN` already set, run the following.

```bash
mkdir -p "$VELA_WORK"
docker build -t vela-reconstruct:local reconstruction
docker run --rm --gpus all --user "$(id -u):$(id -g)" \
  --env VELA_PI_URL --env VELA_NODE_TOKEN --env VELA_WORK=/work \
  --mount "type=bind,src=$VELA_WORK,dst=/work" \
  --entrypoint /usr/local/bin/vela-node vela-reconstruct:local
```

Restrict access to the Docker daemon. On rented GPU infrastructure, use the standalone CLI with one scan and keep the Pi token private.

## Local integration test

Build both projects in debug mode and run the test from the repository root. Add `.exe` to the two executable paths on Windows.

```sh
cargo build --locked --manifest-path logiciel/Cargo.toml
cargo build --locked --manifest-path reconstruction/Cargo.toml --bins
python3 reconstruction/test_node.py logiciel/target/debug/scanner-pi reconstruction/target/debug/vela-node
```

The test uses temporary loopback ports, synthetic photos, a simulated job server and local stand-ins for COLMAP and the optical helper. It exercises job handling, cancellation, redirects, fixed camera parameters and millimetre uploads. It does not operate motors or measure optical accuracy.
