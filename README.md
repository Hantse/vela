<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/assets/vela-light.svg">
  <img src="site/assets/vela.svg" alt="Vela" width="220">
</picture>

# Vela · An open-source turntable scanner

[Interactive model](https://hantse.github.io/vela/) · [Components](https://hantse.github.io/vela/#components) · [Assembly guide](docs/Montage.md) · [Documentation](https://hantse.github.io/vela/docs/) · [Downloads](https://hantse.github.io/vela/#downloads)

Build a photogrammetry scanner with a Raspberry Pi Zero 2 W and a 3D printer. The Pi rotates the object, raises the camera between passes and captures a set of photos. A Windows or Linux PC can turn those photos into a PLY mesh and send it back to the Pi.

![The Vela housing, camera and turntable](docs/gravure.png)

**Digital prototype.** The mechanical design and software have been tested with CAD checks, camera fixtures and synthetic targets. The physical build, brake holding torque, camera driver, full GPU reconstruction and real-world dimensional accuracy still need testing. Measure your hardware and print small fit samples before committing to the larger parts.

## Get the latest release

| Device | Download |
|---|---|
| Existing Raspberry Pi OS installation | [64-bit arm64](https://github.com/Hantse/vela/releases/latest/download/scanner-pi-arm64.tar.gz) · [32-bit armhf](https://github.com/Hantse/vela/releases/latest/download/scanner-pi-armhf.tar.gz) |
| PC reconstruction node and CLI | [Windows x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-windows-x64.zip) · [Linux x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-linux-x64.zip) |
| Fabrication | [23 STL files and mechanical sources](https://github.com/Hantse/vela/releases/latest/download/vela-stl.zip) · [Bill of materials](Nomenclature.csv) · [STEP assembly](Scanner.step) |
| Existing Vela build | [Arm-mounted Pi kit](https://hantse.github.io/vela/Vela-arm.zip) · [Printed bushings and spacers](https://hantse.github.io/vela/Vela-bushings.zip) · [Print quantities and dimensions](docs/Montage.md#print-list) |
| Calibration | [A4 marker disc and chessboard](https://hantse.github.io/vela/vela-targets-a4.pdf) · [50 mm check cube](docs/vela-check-cube-50mm.stl) · [Automatic XYZ check](docs/Calibration.md#5-run-an-automatic-cube-check) |

Use the same [release](https://github.com/Hantse/vela/releases) for the node and Pi. Check the [SHA-256 hashes](https://github.com/Hantse/vela/releases/latest/download/SHA256SUMS.txt) before installation.

## Build and scan

1. **Check the parts.** Open the [interactive model](https://hantse.github.io/vela/Visite.html) or download [Visite.html](Visite.html) for offline use. Inspect the [drive](docs/Transmission.png), [electronics](docs/Implantation.png), [exploded assembly](docs/demontage.png), [top](docs/plan.png), [front](docs/face.png) and [underside](docs/dessous.png). Purchased components use simplified envelopes. Check the fasteners, connectors and cable path against the actual parts.
2. **Print and assemble.** Use the [illustrated assembly PDF](docs/vela-assembly.pdf) and follow the [build sequence](docs/Montage.md), [turntable guide](docs/Plateau.md) and [camera arm guide](docs/Bras.md). The [Vela engraving](docs/Logo.md) is built into S01. Check the 300 mm ribbon path with a paper strip before fitting the camera.
3. **Install the [Pi kit](docs/Raspberry-Pi.md).** The Rust API serves the Blazor WebAssembly scan app locally. Use SSH or private Tailscale access. Open **Calibration** and follow the [automatic calibration guide](docs/Calibration.md). Check camera output, direction of travel and brake retention before enabling motion. Support the arm and set it level by hand before each scan.
4. **Capture a series.** In the [French-language scan app](logiciel/LIRE-MOI.md), choose Low, Medium, High or Very High for 16, 24, 120 or 648 photos. The app estimates remaining time. Preview can build a rough silhouette model after the first rotation.
5. **Reconstruct.** Connect the [PC node](docs/Noeud.md) with COLMAP and CUDA. Select **Reconstruire** in scan history, follow progress and download the PLY. For offline processing use the [standalone CLI](reconstruction/README.md).
6. **For metric output**, complete [camera calibration](docs/Calibration.md) before the scan. Use the printed marker disc, check its actual size and request millimetres. The Pi estimates the camera profile. The PC uses the marker disc to scale the mesh. An unscaled mesh has arbitrary units.

The public project site serves build files and guides. The private scan app, photos and results stay on the Pi and the connected PC unless you explicitly submit a reconstructed PLY to [VelaScan](https://velascan.online/). Photos are never included in that submission. See the [scan app guide](logiciel/LIRE-MOI.md) for opt-in setup.

## Hardware

The Pi Zero 2 W and HAT ride on the arm with the camera. The **300 mm CSI ribbon** stays on the arm. Only the two motor leads and the low-voltage DC pair flex at the pivot.

A complete scanner takes **31 pieces from 23 STL files**. Vela uses replaceable printed plain bushings on smooth M5 and M8 shanks. Print the spacers, stop sleeve, brake washer and feet too. Use metal screws, nuts and load-spreading washers.

**Already printed the 210 mm Vela platter?** Keep the platter, deck, gears and B02 camera elbow. To move the Pi onto the arm, [print the revised B01 beam, B03 backplate and B04 cover](https://hantse.github.io/vela/Vela-arm.zip). Both upgrade kits include RS10. Print four standoffs in total or reuse yours. Keep an older S01 and its M3 inserts if the protected wire bundle fits the side opening without pinching.

| Assembly | Specification |
|---|---|
| Turntable | Ø210 mm, 20/120 printed gears and two printed M8 bushings |
| Housing | Ø204 mm with a flat side. Turntable surface 100 mm above the base, excluding feet |
| Elevation | 0–45°, two stages of 20/60 and 20/120, two printed M5 bushings, stop sleeve and friction brake |
| Camera | Arducam IMX519 in B0371 ABS housing, portrait orientation, hollow arm, pivot 40 mm above the turntable |
| Controller | Arm-mounted Pi Zero 2 W with [Waveshare Stepper Motor HAT 15669](https://www.waveshare.com/product/raspberry-pi/stepper-motor-hat.htm) and two DRV8825 drivers |
| Print bed | Each part fits a 256 × 256 mm bed. Largest nominal dimension 213 mm |

Use an independent restraint to catch the arm. With power off, [test the brake](docs/Montage.md#4-arm-and-friction-brake) under the weight of the complete Pi enclosure, boards, wiring and a dummy camera load. Watch for drift over time. The travel stop alone cannot hold the arm. Keep hands and cables clear of the sector gear opening. Supervise the prototype during operation.

## Regenerate and verify the design

Use an isolated Python 3.12 or 3.13 environment. Run from the repository root.

```sh
python -m pip install -r requirements.txt
python marque.py
python Scanner.py
python controle.py
python controle_plateau.py
python controle_bras.py
python impression.py
python controle_paliers.py
python visite.py
```

Dimensions are in millimetres with Z up and the origin at the centre of the turntable surface. The main assemblies are defined in `plateau.py`, `socle.py`, `elevation.py`, `bras.py` and `boitier_pi.py`. The [print list](docs/Montage.md#print-list) maps repeated instances in the STEP model to a single STL. Inspect supports and overhangs in your slicer.

- The assembly contains 40 solids. The stationary check tests pairs with overlapping bounds for interference above 0.001 mm³. Check the printed bushing fits and axial play on the actual hardware.
- Gear checks cover 361 positions across one tooth pitch and 1,801 positions across the arm sweep. The theoretical minimum flank clearance is about 0.136 mm and the clearance to the cover is 2.44 mm. Measure actual print tolerances.
- [Camera and scale tests](reconstruction/test_metric.py) project the printable PDF through known virtual cameras. Their errors do not establish the accuracy of a physical scanner.

## Build and publish

Pushes to `master` run [Vela CI](https://github.com/Hantse/vela/actions/workflows/build.yml) and [GitHub Pages](https://github.com/Hantse/vela/actions/workflows/pages.yml). The site builds its documentation directly from the Markdown files. Register new guides in `site/guides.py`. To preview the site locally, run these commands from the repository root with Python 3.10 or later, then open [localhost](http://127.0.0.1:8000/).

```sh
python -m pip install -r site/requirements.txt
python site/build.py _site
python site/test_docs.py _site
python -m http.server 8000 --bind 127.0.0.1 --directory _site
```

To publish a version, choose an unused `vX.Y.Z` identifier, tag a tested commit and push the tag. Replace the example version below before running the commands.

```sh
version=vX.Y.Z
git tag -a "$version" -m "Vela $version"
git push origin "$version"
```

The workflow rebuilds both Pi kits, the nodes and the STL files from that tag. It checks the archives, links and checksums, then uploads all assets before publishing the release. The site follows the latest release. After an interrupted upload, inspect the logs and any draft before retrying. Keep published tags unchanged.

The optional reconstruction Docker build runs on manual dispatch. Publishing to GHCR is opt-in. Keep scans and credentials outside the repository.

## Licences

[Hardware and mechanical sources](LICENSE.md) use CERN-OHL-S-2.0. Original software uses GPL-3.0-only. Third-party components retain their own licences.
