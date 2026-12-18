# Camera calibration and metric scale

[Download the two-page A4 PDF](https://hantse.github.io/vela/vela-targets-a4.pdf) · [Local copy](vela-targets-a4.pdf) · [PC node](Noeud.md)

Use page 2 to calibrate the camera. Use page 1 to set the scale of a reconstruction. A scan without the disc can still produce a mesh, but its units are arbitrary. Both targets work with the existing Ø210 mm turntable.

![Disc and camera target](../site/assets/targets.svg)

## 1. Prepare the printer and node

1. Print both pages on matte stock at **100%**, with scaling and fit-to-page disabled. Check the 100 mm line on each sheet with a ruler. Reprint if the horizontal and vertical scales differ. Avoid glare, curled paper and uneven adhesive.
2. Install the same [release](https://github.com/Hantse/vela/releases) on the [Pi](Raspberry-Pi.md) and [PC](Noeud.md). Keep the two node executables, `metric.py` and `requirements-metric.txt` together.
3. On the PC, use Python 3.11 or later. In the folder containing the node, install the optional dependencies. A virtual environment lets you keep the calibration tools separate from other Python projects.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-metric.txt
$env:VELA_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
```

**Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-metric.txt
export VELA_PYTHON="$PWD/.venv/bin/python"
```

Start the [node](Noeud.md) from that shell. The Rust node invokes OpenCV only for camera calibration and metric scaling. A regular scan needs no Python package on the Pi. Keep the node and its helper scripts in a trusted directory.

## 2. Fix focus and resolution

Check that the camera driver supports manual lens positioning. With the scanner idle and the arm supported, test the focus on a detailed object at the intended working distance. For a compatible driver, try `rpicam-still --autofocus-mode manual --lens-position 4.0 -o focus.jpg` on the Pi. Inspect the result. Treat this value as a starting point and tune it for your lens.

Set `SCANNER_LENS_POSITION` in `/etc/scanner-pi.env` to the value that produces a sharp image. Keep the same `SCANNER_FULL_RES` setting during calibration and scanning. Restart the service with `sudo systemctl restart scanner-pi` only when idle. Complete the [hardware checks](../logiciel/LIRE-MOI.md) before enabling real mode. The calibration commands only capture pictures. They do not home or move either axis.

## 3. Estimate the camera profile

1. Mount the **page 2** chessboard on a flat, rigid backing. The pattern has 10 × 7 squares and 9 × 6 inner corners. Measure the width of all ten squares, nominally 160 mm, and divide by ten.
2. From the acquisition screen, follow **Calibration** to the dedicated `/calibration` page. Enter the measured square size under **Côté mesuré en mm**. The nominal value is 16 mm.
3. Choose **Prendre une photo** for each of 12–24 sharp views. Move the board between views. Vary tilt, distance and position, including the edges of the frame. Keep the complete pattern visible. Use **Dernière photo** to inspect framing. Rotating a flat board around a single axis provides too little variation.
4. Choose **Lancer la calibration** once. The page shows progress as the PC node downloads the photos, detects corners and estimates the lens parameters. The node needs at least ten distinct usable views with varied tilt and enough image coverage. If it rejects the series, improve the lighting and vary the board positions.
5. Check the accepted view count and RMS reprojection error. RMS measures the corner fit in pixels. Profiles above 1.5 pixels RMS are rejected. The Pi saves the successful profile for subsequent scans. Use **Acquisition** to return to the scanner.

Recalibrate after changing the camera, lens, focus, resolution or cropping. Vela cannot detect a replacement camera of the same type. Check dimensional accuracy separately with an object of known length.

Vela uses the [OpenCV calibration model](https://docs.opencv.org/4.x/dc/dbb/tutorial_py_calibration.html) with two radial and two tangential terms. The worker converts pixel centres to [COLMAP coordinates](https://colmap.github.io/faq.html#using-calibration-from-opencv-kalibr-or-other-tools) before storing the profile. A scan snapshots the compatible profile so later calibration changes do not alter its reconstruction.

### Optional local API call

After capturing 12–24 photos in hardware mode, you can start the same calculation from a terminal on the Pi. Use the measured square size in millimetres. Skip the POST if you already started the job in the app.

```sh
curl -i http://127.0.0.1:8787/api/calibration/solve \
  -H 'X-Scanner: 1' -H 'Content-Type: application/json' \
  --data '{"squareMm":16}'
curl -sS http://127.0.0.1:8787/api/calibration
curl -sS http://127.0.0.1:8787/api/reconstruction
```

`202 Accepted` queues the job. Calibration and reconstruction share one slot. If the configured node is offline, the job waits for it to connect. Repeat the two GET requests to follow progress. The first returns the series `id`, `state`, `message` and compatible `profile`. Read `progress` from the second when `kind` is `calibration` and `scanId` matches the series. Wait until `state` is `completed` before using the new profile. On `error`, read the message and the PC log.

## 4. Set the scale for a scan

1. Remove the chessboard. Cut out the **page 1** disc, including the Ø22 mm centre hole. Align it with the centre bolt and attach it flat with removable matte adhesive. The Ø174 mm disc leaves 18 mm at the rim and keeps the service plug accessible. Check that the disc cannot slip or catch on the arm.
2. Measure the actual centre distance between markers **00** and **06**, nominally 140 mm. The small numbers identify the tags. Measure between the centres of the black squares. Check the perpendicular 03–09 span as well. If the two measurements differ materially, reprint or remount.
3. Select **Utiliser le disque de référence** and enter the measured distance, within 130–150 mm. Keep the tags visible around the object. The inner circle is Ø108 mm. A larger object can obscure too many markers. The marker disc and object must turn together.
4. Choose **Acquisition** and check the measured distance on the scan screen. Try High first to include steeper views. A shallow angle can make tags difficult to detect. Keep the background plain. If you use masks, exclude the stationary surroundings and retain the turning reference marks. Keep the disc attached for the entire scan.
5. Choose **Reconstruire**. Look for **mm** in the history. When importing the PLY, choose millimetres. PLY readers may ignore the units comment. Check a separate object of known length before relying on the dimensions. Remove visible disc geometry from the mesh if needed.

The worker detects [ArUco](https://docs.opencv.org/4.x/d5/dae/tutorial_aruco_detection.html) IDs 0–11 from dictionary 4×4_50. The 18 mm markers sit on a 70 mm radius. Their corners are triangulated from the original photos and the [registered COLMAP poses](https://colmap.github.io/format.html#images-txt). Each usable marker needs observations from at least three registered views with enough parallax. At least three markers, three chord measurements and a sufficiently wide span are required.

The worker checks chord ratios and marker sizes before scaling vertex coordinates. A failed scale check prevents metric upload. Inspect the PC log, improve coverage or repeat the scan. The PC retains the original unscaled mesh. The scaled PLY and adjacent JSON report record the conversion and the markers used. This step sets the scale and leaves the original coordinate axes and origin intact.

## 5. Run an automatic cube check

Download the [50 mm test cube](vela-check-cube-50mm.stl) here or from **Calibration** on the Pi. The app includes the STL and the PDF for offline use. The cube is separate from the 13 scanner parts.

1. Install matching Pi and PC releases with cube support. Set up the metric worker, complete the camera calibration and enable the measured reference disc. The check requires a real camera and a configured node.
2. Print the cube at 100% in matte filament. Add a different pattern of small contrasting dots to each face. Avoid a glossy or featureless finish.
3. Center the cube on the disc, with its bottom flat against the paper. Keep the markers visible. Align its edges with the two lines below. Mark X and Y on the cube so you can keep track of the axes. A quarter turn swaps the two readings.

| Axis | Caliper measurement |
|---|---|
| X | Between opposite sides along the line from 09 to 03 |
| Y | Between opposite sides along the line from 06 to 00 |
| Z | Height from the bottom to the top |

4. Choose **Préparer le contrôle du cube** in **Calibration**, or select **Vérifier un cube de 50 mm** in **Acquisition**. Enter the three actual measurements in millimetres. Each field accepts 40–60 mm. Use the disc axes above even if you rotate the 3D preview.
5. Try **High** first. Confirm the scanner is ready and choose **Lancer le contrôle du cube**. The Pi reserves the node and queues reconstruction after the last photo. You can close the browser. If the node is offline, the Pi waits for it to reconnect. After a service restart, choose **Relancer le calcul** for a completed capture that has no mesh.
6. In **Historique des scans**, read each signed difference in millimetres. The app subtracts the caliper value from the scanned value. For example, 50.15 mm scanned and 49.95 mm measured gives **+0.20 mm**. A negative value means the scan is smaller. Each check applies to one scan.

The PC uses the printed disc to set the scale and establish the measurement frame. It needs at least four well-distributed markers for this check. It fits the central areas of the four side faces and the top, compensates for small in-plane rotations and uses the paper plane as the bottom. A gap under the cube adds to the reported height. The Pi keeps the caliper values separate and computes the differences only after the PC returns the measurements.

If the cube is too far off center, badly aligned or lacks enough flat surface data, Vela can retain the metric mesh and show **Mesure non fiable**. Dashes mean no measurement. Check the placement, lighting and surface texture before scanning again. If disc scaling itself fails, the Pi receives no metric mesh. The check does not change the calibration. Displayed decimal places describe the calculation only. Check repeatability with several scans.

## Reproduce the checks

From the repository root in an isolated Python environment, run the following commands. The test projects both PDF pages through synthetic cameras, checks the recovered scale and exercises ASCII and binary PLY files. It also checks noisy cube meshes, missing faces, poor alignment and limited marker coverage.

```sh
python -m pip install -r reconstruction/requirements-metric.txt reportlab pymupdf
python docs/targets.py
python reconstruction/test_metric.py
```

Synthetic tests verify the calculation. Physical measurements still depend on print accuracy, focus, lens distortion, viewing angles and reconstruction quality.
