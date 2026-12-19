# Vela · Capture on Raspberry Pi Zero 2 W

The Raspberry Pi Zero 2 W hosts the Rust API and serves the Blazor WebAssembly files. The interface runs in your phone or computer browser. Once started, a scan continues on the Pi even if the page closes or Tailscale disconnects. For 3D processing, [connect a reconstruction node](../docs/Noeud.md) on your PC or export the photos.

**Simulation is enabled by default.** Vela targets the original Waveshare Stepper Motor HAT with two DRV8825 drivers. Two separate A4988 boards use a different pinout. Check the board before testing.

Only the Pi configuration file can enable hardware control. Restarting the service never starts a scan automatically.

## Choose a profile

| Profile | Arm positions above horizontal | Turntable step | Views per turn | Photos | Estimated time |
| --- | --- | ---: | ---: | ---: | ---: |
| Low | 15°, 30° | 45° | 8 | 16 | 3 min 12 s |
| Medium | 15°, 30° | 30° | 12 | 24 | 3 min 42 s |
| High | 10°, 20°, 30°, 40°, 45° | 15° | 24 | 120 | 12 min 44 s |
| Very High | 5°, 10°, 15°, 20°, 25°, 30°, 35°, 40°, 45° | 5° | 72 | 648 | 49 min 41 s |

- Use **Low** to adjust lighting and framing and check movement. **Medium** gives a quick trial on a simple, textured shape.
- **High** is the default and a good starting point for reconstruction.
- **Very High** captures 5.4 times as many images as High. It adds views around the object and near the horizontal plane. Surfaces hidden at 45° and the underside still need separate coverage. A matte, textured, evenly lit object makes matching views easier. See [Epic Games' capture tips](https://dev.epicgames.com/community/learning/courses/blA/unreal-engine-realityscan-photogrammetry-basics-by-quixel/GXLq/unreal-engine-realityscan-principles-of-camera-scanning).

Each series starts with a photo at 0° after the arm rises. The last move completes the turn without repeating the first photo. **Before any movement**, the Pi takes and discards a separate test shot. The default settling time is 1 s. Progress counts saved photos. The angles are commanded positions. No sensor measures actual position.

## Calibrate the camera and set the scale

From the acquisition screen, follow **Calibration** to `/calibration`. Print the A4 checkerboard and removable reference disc from the [calibration guide](../docs/Calibration.md) at 100% and measure an actual square. Set a fixed focus with `SCANNER_LENS_POSITION` in `/etc/scanner-pi.env` and restart the service with the arm secured and no scan in progress.

Capture 12–24 sharp photos of the full checkerboard at different positions, distances and angles. Enter the measured square size in millimeters and choose **Lancer la calibration**. Follow progress on the page, then check the accepted view count and RMS reprojection error in pixels. Choose **Acquisition** to return. The Pi applies a successful profile to new scans with matching resolution and focus. Calibration requires a real camera.

For metric reconstruction, mount the reference disc and measure the center-to-center distance between markers 00 and 06. With an active profile, select **Utiliser le disque de référence** and enter the measured distance, between 130 and 150 mm. Keep the markers visible during every scan with that option enabled. Check the scan history for **Maillage PLY · mm** before interpreting the mesh coordinates as millimeters.

For an [automatic cube check](../docs/Calibration.md#5-run-an-automatic-cube-check), use **Préparer le contrôle du cube** and enter measured X, Y and Z dimensions. The disc defines X along 09–03 and Y along 06–00. Z is height. These directions stay fixed to the printed disc as the platter turns. The 3D preview uses its own display coordinates.

## Explore the 3D scene

The scene shows the platter and camera around the object at their design positions. The platter sits in the XZ plane, Y points up and each floor grid square measures 25 mm. The platter is 210 mm in diameter and 6 mm thick. The optical center follows an arc of radius 245 mm around a point 40 mm above the platter center. The B0371 camera is in portrait orientation with the ribbon cable on the left when viewed from behind. Its displayed housing measures 35.12 × 40.12 × 14.9 mm. The view cone uses the [approximate IMX519 field of view](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/), 49.5° horizontally and 66° vertically in this orientation. The motion and view cone represent Pi commands. Check actual positions and the exact field of view on the physical scanner.

| Action | Control |
| --- | --- |
| Orbit the object | Drag in Perspective view |
| Pan | Right-click and drag, or use two fingers |
| Zoom | Mouse wheel or pinch |
| Frame the object | Double-click or press F with the view focused |
| Reset framing | Use the recenter button or press Home |
| Side, top and front views | Click X, Y or Z or choose a view from the menu |
| Look through the virtual arm camera | Choose **Caméra du bras**. Open **Dernière photo** for the actual JPEG during a hardware scan. |
| Show triangle edges | Use the wireframe button next to recenter |
| Enlarge | Use the lower-right button. The stop control remains accessible during a scan. |

The scene uses WebGL 2. Three.js and the model are served locally. Moving the view never commands the motors.

## Preview after the first turn

1. Check **Preview** below the scene before starting, during capture or after the first turn of the displayed scan. The browser remembers the setting.
2. The starting cylinder stays visible during the first turn. After the last move of that turn, the browser processes the first set of silhouettes in the background. The Pi can continue capturing. In simulation, sample silhouettes produce a clearly labeled simulated mesh.
3. In hardware mode, the browser downloads one image at a time from the Pi. It uses 8 views for Low, 12 for Medium, 24 for High and every third view for Very High, or 24 of 72. For processing, it downsamples the images and rotates landscape thumbnails 90° clockwise. Exported JPEGs keep the camera's original orientation. Check the direction with an asymmetric object before starting a series. A slow connection can delay the preview.
4. If the outlines agree, the initial mesh replaces the cylinder. Clear **Preview** to restore the cylinder. Closing the page stops the calculation. Reopen the same scan to run it again. The preview stays in browser memory. The ZIP always contains the captures and positions.

**For clean outlines**, center the entire object in the frame. Use a uniform matte background and platter that contrast with the object. Leave clear margins and avoid strong shadows. If processing fails, the cylinder remains visible with a message. After a network interruption, turn Preview off and back on to retry.

**Limitations.** The preview estimates the common volume of silhouettes using parallel projection, then scales it to fit the display. It cannot provide measurements or accurately recover hidden recesses, the underside or texture. Keep the original photos and process them on a PC for a detailed reconstruction.

## Read the time estimates

The initial estimate covers capture time on the Pi. It changes immediately with the profile and settling delay. The table assumes 1 s of settling, 2.5 s per photo including camera startup, one test shot, 3 ms per microstep and 260 ms per move. Verify these initial values on your scanner. Adding 0.5 s of settling adds 1 minute to High and 5 min 24 s to Very High.

During a scan, the page shows elapsed time and estimated time remaining. The Pi accounts for pending photos, moves and pauses, and updates its capture and motor timing estimates as it runs. It saves these measurements in a separate file for each resolution. Accelerated simulation uses its own timer and leaves the hardware estimates unchanged. The displayed time excludes downloading and reconstruction on the PC.

## Build from source

This folder contains the Rust and Blazor sources and 3D assets. Build the executables and installation archives locally using a recent stable Rust toolchain with Cargo and the .NET 10 SDK. Run the commands from this folder on the build PC.

### Test on Windows

Run these commands in PowerShell, then open [Vela locally](http://127.0.0.1:8787/). Press Ctrl+C to stop the server. Simulation saves only positions and the manifest in `scans`.

```powershell
cargo test --locked
dotnet publish ui/Vela.csproj -c Release -o publication
$env:SCANNER_WEB = (Resolve-Path publication/wwwroot).Path
$env:SCANNER_REAL = "0"
cargo run --locked -- serve
```

### Reproduce the 3D view

The `generate_scene.py` script builds the platter and camera from simple shapes without external CAD files. Use Python 3 to run `python generate_scene.py` and rebuild `ui/wwwroot/scanner.bin`, or add `--check` to validate it. This model is for display only. With Node.js 22, run `node --experimental-default-type=module test-scene.mjs` to check dimensions, five poses and simulated mesh generation after one Low turn. Three.js and OrbitControls include their [MIT license](ui/wwwroot/vendor/three-LICENSE.txt).

### Build the Pi kit on Linux

On the Pi, run `dpkg --print-architecture`. On a Debian or Ubuntu PC, install Python 3, the .NET 10 SDK and Rust with rustup. Choose the row for the Pi's operating system architecture.

| Architecture | System compiler | Rust target | Build |
| --- | --- | --- | --- |
| arm64 | `sudo apt install gcc-aarch64-linux-gnu` | `rustup target add aarch64-unknown-linux-gnu` | `sh build-kit.sh arm64` |
| armhf | `sudo apt install gcc-arm-linux-gnueabihf` | `rustup target add armv7-unknown-linux-gnueabihf` | `sh build-kit.sh armhf` |

The script checks the scene, runs the Rust tests, compiles the Pi executable and publishes the Blazor site. It packages these files and the systemd service in an archive for the chosen architecture. The commands below use `arm64`. For a 32-bit OS, replace `arm64` with `armhf` in the archive name.

## Install on the Pi

Use Raspberry Pi OS Bookworm or later with SSH enabled. If a previous version of scanner-pi is installed, back up its files before replacing the site and program. The installer preserves captures and configuration. Before upgrading, set `SCANNER_REAL=0` in `/etc/scanner-pi.env` and stop the service with no scan in progress.

1. Install Tailscale on the Pi, connect it to your private network and note its name. From the build PC, replace `utilisateur@nom-du-pi` with your SSH username and the Pi's hostname.

    ```sh
    scp scanner-pi-arm64.tar.gz utilisateur@nom-du-pi:~/
    ssh utilisateur@nom-du-pi
    ```

2. On the Pi, extract the kit to a fresh folder and install the service.

    ```sh
    cd "$(mktemp -d)"
    tar -xzf "$HOME/scanner-pi-arm64.tar.gz"
    cd scanner-pi
    sudo sh install.sh
    systemctl is-active scanner-pi
    curl -fsS http://127.0.0.1:8787/api/status
    ```

    Check that the service is active and `simulation` is `true`. The server listens only on `127.0.0.1:8787`.

3. Check that the Pi's Tailscale Serve HTTPS address is available.

    ```sh
    sudo tailscale serve status
    ```

    If HTTPS port 443 already serves another site, keep its configuration and choose an available HTTPS port with an option such as `--https=8443`. Otherwise run the following command.

    ```sh
    sudo tailscale serve --bg http://127.0.0.1:8787
    sudo tailscale serve status
    ```

    Follow the HTTPS activation link if Tailscale prompts you. Open the reported `https://…ts.net` address from an authorized device. The site and API share this address. See [Tailscale Serve documentation](https://tailscale.com/docs/reference/tailscale-cli/serve).

    **Access to motors and photos.** The app relies on Tailscale access control and has no additional password. Restrict HTTPS access to the Pi to authorized users before enabling hardware mode. Avoid Funnel and public internet forwarding. Stay with the scanner during movement.

4. Run Low in simulation. Check both series and the ZIP in the history. Then run High and test the stop control. Closing the browser does not stop the scanner.

## Enable the hardware

**Provide a mechanical restraint independent of the motor.** Both axes are disabled at completion, on stop or after an error. The arm can drop. There is no automatic homing or collision detection. Keep a physical motor power cutoff within reach. The web stop button depends on the network. Disconnect power before wiring, connecting a motor or changing switches.

### Configure the HAT

The [Waveshare schematic](https://files.waveshare.com/upload/4/4c/Stepper_Motor_HAT_Schematic.pdf) uses BCM numbers for the GPIO header. Numbers in parentheses below are physical pins on the 40-pin header.

| Output | STEP | DIR | nENBL | MODE0 | MODE1 | MODE2 |
| --- | --- | --- | --- | --- | --- | --- |
| M1 • platter | 19 (35) | 13 (33) | 12 (32) | D0 ON | D1 ON | D2 OFF |
| M2 • arm | 18 (12) | 24 (18) | 4 (7) | D3 ON | D4 ON | D5 OFF |

- Follow the **D0–D5 labels** when setting the switches. On this schematic ON closes the contact to ground and gives logic 0. OFF gives logic 1. For 1/16 microstepping, MODE0, MODE1 and MODE2 are 0, 0 and 1 on each axis. The software neither controls nor reads MODE lines. Check actual travel before installing the pinions.
- The [DRV8825](https://www.ti.com/lit/ds/symlink/drv8825.pdf) enables its outputs when nENBL is low. Its internal pull-down biases this input low. Provide an external 2.2 kΩ pull-up from each nENBL line to the Pi's 3.3 V rail so both motors remain disabled when the GPIOs are released. With the motors disconnected, verify these levels at power-up and service shutdown. Never apply 5 V to a Pi input. Check that no other function, particularly 1-Wire on BCM 4, reserves these pins.
- Identify both windings of each motor before connecting them to the channel's A and B outputs. Check each channel's current limit following the [HAT manual, pages 15–17](https://files.waveshare.com/upload/b/b2/Stepper_Motor_HAT_User_Manual_EN.pdf). The relationship between VREF and current depends on the sense resistors fitted to your board revision.

### Test in stages

1. Check the [Arducam IMX519](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/) using the service account while no scan is running. Install `rpicam-apps` first if needed and follow the manufacturer's instructions for your OS version. Check that the camera is recognized and produces a sharp photo.

    ```sh
    sudo -u scanner-pi rpicam-still --list-cameras
    sudo -u scanner-pi rpicam-still -n -t 1500 --width 2328 --height 1748 -q 94 -o /var/lib/scanner-pi/controle.jpg
    ```

    The default settings produce 2328 × 1748 pixel JPEGs. To try 16 MP, repeat with `--width 4656 --height 3496` and set `SCANNER_FULL_RES=1` after repeated successful captures. Monitor memory, sharpness, capture time and available storage. See [rpicam-still options](https://www.raspberrypi.com/documentation/accessories/camera-software.html).

2. Finish any scan, support the arm and stop the service before testing the motors.

    ```sh
    sudo systemctl stop scanner-pi
    cd /opt/scanner-pi
    ./scanner-pi plateau
    ./scanner-pi bras --monte
    ```

    Without `--tester`, the command does not access any GPIO. For a live test of a motor **with its pinion removed**, run `sudo -u scanner-pi ./scanner-pi plateau --tester` or the equivalent command with `bras`. The program waits for you to type `OUI` before rotating the motor shaft 45° once. Disconnect power before changing the wiring.

3. With the reductions assembled, the platter empty and the arm secured without the camera, check the direction and distance of each move separately.

    ```sh
    sudo -u scanner-pi ./scanner-pi plateau --monte --tester
    sudo -u scanner-pi ./scanner-pi bras --monte --tester
    ```

    The platter should rotate 15° and the arm should rise 1°. Use `--inverse` to reverse a test. If needed, set `SCANNER_REVERSE_BRAS=1` or `SCANNER_REVERSE_PLATEAU=1` in the configuration file. The command-line test uses its own options.

4. With motor power disconnected, check the travel path, ribbon cable and restraint by hand across the entire profile. Refit the camera and set the arm horizontal at 0°. Only then set `SCANNER_REAL=1`.

    ```sh
    sudo nano /etc/scanner-pi.env
    sudo systemctl start scanner-pi
    ```

    After further changes, secure the arm and run `sudo systemctl restart scanner-pi` with no scan running. Restore `SCANNER_REAL=0` to return to simulation.

5. Start with Low. Before **every** new scan, safely return the arm to horizontal at 0° by hand. It does not lower automatically. If the arm sags, a motor misses steps or the mechanism binds, stop testing and correct the problem before continuing.

## Reconstruct from the scan history

After [configuring the PC node](../docs/Noeud.md), check its status in the history and choose **Reconstruire** on a completed hardware scan. The PC downloads the photos, runs COLMAP and returns the model to the Pi. The page shows progress and lets you request cancellation or download the PLY file. A simulated scan does not produce the required JPEGs.

## Retrieve the data

Download the ZIP to your PC from the scan history. Each hardware scan includes numbered JPEGs. The archive includes `manifest.json`, `positions.csv` and, for calibrated scans, `calibration.json`. Positions record the commands sent to the platter and arm. If a scan is interrupted, you can still retrieve the saved photos. The service does not resume interrupted motion. Data stays in `/var/lib/scanner-pi/scan-…` until manually removed from the Pi.

ZIP export streams the files without duplicating photos on the SD card. The initial storage check reserves 3 MiB per standard-resolution image or 12 MiB at full resolution, plus 128 MiB of headroom. Verify these estimates on your scanner. Check free space with `df -h /var/lib/scanner-pi` and logs with `sudo journalctl -u scanner-pi -n 60 --no-pager`.

To upgrade the program, finish the scan, secure the arm, stop the service and install the new kit from a freshly extracted directory. The installer retains existing configuration and captures.

## Technical reference

- DRV8825 at 1/16 microstepping, 200 full steps per motor revolution, 6:1 platter reduction and 18:1 arm reduction. Hardware control checks the Pi model and GPIO controller before requesting the six lines.
- The platter uses 19,200 pulses per turn and the arm uses 160 pulses per degree. For 5° moves, platter steps follow a 267, 266, 267 pulse sequence. Rounding absolute target positions prevents cumulative drift. Check mechanical backlash and missed steps on the hardware.
- The API accepts `GET /api/status`, `GET /api/scans`, `POST /api/scans` and `POST /api/stop`. Commands require the `X-Scanner: 1` header. An example start request is `{"profile":"high","settleMs":1000,"confirmed":true,"simulation":true}`. The mode must match the server configuration. Arbitrary angles are rejected.
- Read `GET /api/calibration` for the current series and active profile. POST commands use `/api/calibration/capture`, `/api/calibration/solve`, `/api/calibration/reset` and `/api/calibration/disable`. The [local API example](../docs/Calibration.md#optional-local-api-call) shows how to queue a solve with `squareMm` and check its progress. Only send `referenceMm` with the scan start request when using the measured reference disc and a compatible active profile.
- To request automatic verification, include `"cubeMm":[50.02,49.94,50.12]` in a real metric scan request, using the actual caliper readings in X, Y, Z order. All three values must be within 40–60 mm. The Pi reserves the reconstruction slot at scan start. A complete capture triggers processing automatically. Omit `cubeMm` for normal scans.
- Follow `GET /api/status` and `GET /api/reconstruction`, then match the scan ID in `GET /api/scans`. The scan entry and exported ZIP manifest contain `cubeMm`, `cubeMeasuredMm`, `cubeDeltaMm` and `cubeError`. Each delta is the scanned dimension minus the caliper reading in millimetres. A failed fit has `cubeError: true` and no measured dimensions or deltas.

## Dépôt facultatif vers VelaScan

Cette fonction est désactivée par défaut. Sur le Pi, installe curl et les certificats
système (`sudo apt install curl ca-certificates`). Génère un code privé de gestion
avec `openssl rand -hex 32`, ajoute `SCANNER_PUBLISH_ADMIN=` suivi du code dans
`/etc/scanner-pi.env` (lisible par root uniquement), puis redémarre le service hors scan.
Garde ce code pour toi : il est distinct de la clé VelaScan. Utilise la page en
local sur le Pi, via un tunnel SSH vers son port 8787 ou via Tailscale Serve en HTTPS.

Dans ton compte sur https://velascan.online/, crée une clé de dépôt, puis ouvre
**Configurer VelaScan** dans Vela et saisis le code de gestion, le Client ID et la
clé API. La clé est conservée sur le Pi dans un fichier privé; elle n’est ni
affichée ni mémorisée dans le navigateur. **Retirer du Pi** supprime sa copie locale;
révoque aussi la clé depuis VelaScan si elle a été perdue ou partagée.

Après une reconstruction réelle à l’échelle millimétrique (hors cube de contrôle),
clique sur **Publier sur VelaScan** dans l’historique. Choisis titre, catégorie,
licence et éventuellement description et tags. Pour une carte ou une pièce précise, renseigne
le fabricant, le modèle et la révision réels dans **Référence exacte du matériel**.
Le bouton **Envoyer pour validation**
transfère uniquement le maillage PLY (50 Mio max) à VelaScan. Il ne rend pas le
scan public directement. Les scans locaux continuent à fonctionner sans compte,
sans clé et sans connexion internet.
