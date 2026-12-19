# Camera calibration and metric scale

[Download the two-page A4 PDF](https://hantse.github.io/vela/vela-targets-a4.pdf) · [Local copy](vela-targets-a4.pdf) · [PC node](Noeud.md)

Use page 2 to calibrate the camera. Use page 1 to set the scale of a reconstruction. A scan without the disc can still produce a mesh, but its units are arbitrary. Both targets work with the existing Ø210 mm turntable.

After fitting the printed bushings or moving the Pi onto the arm, check [platter runout and gear mesh](Plateau.md) and [arm stability under load](Montage.md#4-arm-and-friction-brake). Check the image with the 300 mm ribbon latched and the Pi cover closed. Correct any binding, wobble or drift before scanning. Camera calibration cannot compensate for mechanical movement.

![Disc and camera target](../site/assets/targets.svg)

## 1. Prepare the board

Install the [Pi kit](Raspberry-Pi.md). Its single service starts the web app, checks the camera and runs the optical calculation locally. The motors stay still. You can calibrate with motor power disconnected and without setting up a PC node.

1. Print **page 2** of the A4 PDF on matte paper at **100%**. Turn off fit-to-page. Check the 100 mm reference lines with a ruler and reprint if the scales differ.
2. Mount the sheet on a flat, rigid backing. The board has 10 × 7 squares and 9 × 6 inner corners. Measure the width of all ten squares, nominally 160 mm, and divide by ten.
3. In the Pi app, open **Calibration**. Check **Côté d’une case en mm**. The default is 16 mm. Hold the full board near the centre of the frame at the distance where you will scan objects.

## 2. Start automatic calibration

Choose **Lancer la calibration automatique** once. The Pi sets the focus and captures the series. Leave the lens and camera mount untouched.

- Hold the board still for each shot. When a view is accepted, follow the next prompt. Change its tilt and move it towards different frame edges. Keep all the squares visible with a light margin. Rotating a flat board on the platter alone provides too little variation.
- Watch the accepted count and last image. The Pi discards missing, blurred, too small or near-identical views. After six consecutive rejections it stops trying. Adjust the board or lighting, then resume.
- **Mettre en pause** keeps the accepted views. **Reprendre la calibration** continues with the same focus, square size and resolution. A browser disconnect leaves the job running. After a service restart, resume from the page. A new series clears the previous board photos and keeps the last successful profile until a replacement is validated.

If the [camera driver](https://www.raspberrypi.com/documentation/accessories/camera-software.html) does not report its lens position, enter a known sharp value in **Options avancées** before starting. An existing `SCANNER_LENS_POSITION` setting takes precedence. If the camera is unavailable, check the CSI ribbon and camera driver with the Pi powered down before reconnecting hardware. Restart the Pi after connecting the camera.

## 3. Check the result

After 12 accepted views, the Pi estimates the lens parameters and saves a valid profile automatically. If coverage is poor, follow the feedback and resume with four more views at a time, up to 24. If the full series fails, correct the focus, lighting or board placement and start a fresh series.

Check the retained view count and RMS reprojection error. This measures the corner fit in pixels. Vela requires at least ten useful views and rejects profiles above 1.5 pixels RMS. Check dimensional accuracy separately with an object of known length.

Choose **Acquisition** to return. The Pi reuses the saved focus and profile for new scans at the same resolution. Recalibrate after changing the camera, lens, focus, resolution or cropping. Vela cannot detect a replacement camera of the same type.

Vela uses the [OpenCV calibration model](https://docs.opencv.org/4.x/dc/dbb/tutorial_py_calibration.html) with two radial and two tangential terms. The worker converts pixel centres to [COLMAP coordinates](https://colmap.github.io/faq.html#using-calibration-from-opencv-kalibr-or-other-tools) before storing the profile. A scan snapshots the compatible profile so later calibration changes do not alter its reconstruction.

### Optional local API call

The app already makes these calls. To automate the same workflow from the Pi, use the measured square size in millimetres.

```sh
curl -i http://127.0.0.1:8787/api/calibration/auto \
  -H 'X-Scanner: 1' -H 'Content-Type: application/json' \
  --data '{"squareMm":16}'
curl -sS http://127.0.0.1:8787/api/calibration
```

`202 Accepted` starts a background task. Read `state`, `message`, `count`, `target` and `profile` from the GET response. POST to `/api/calibration/pause` with the same header to pause. Repeat the first call to resume.

### Optional PC workflow

The manual controls under **Options avancées** use a fixed `SCANNER_LENS_POSITION` and a [configured PC node](Noeud.md) with the metric dependencies. Collect 12–24 views with **Prendre une photo** and choose **Calculer sur le PC**. The manual series uses `/api/calibration/capture` and `/api/calibration/solve`. Start a fresh series to switch methods.

## 4. Set the scale for a scan

Metric reconstruction and cube verification require the [PC node](Noeud.md) and its [metric dependencies](../reconstruction/README.md#optional-camera-profile-and-millimetre-scale). Print **page 1** at 100% and check the scale as above.

1. Remove the chessboard. Cut out the **page 1** disc, including the Ø22 mm centre hole. Align it with the centre bolt and attach it flat with removable matte adhesive. The Ø174 mm disc leaves 18 mm at the rim and keeps the service plug accessible. Check that the disc cannot slip or catch on the arm.
2. Measure the actual centre distance between markers **00** and **06**, nominally 140 mm. The small numbers identify the tags. Measure between the centres of the black squares. Check the perpendicular 03–09 span as well. If the two measurements differ materially, reprint or remount.
3. Select **Utiliser le disque de référence** and enter the measured distance, within 130–150 mm. Keep the tags visible around the object. The inner circle is Ø108 mm. A larger object can obscure too many markers. The marker disc and object must turn together.
4. Choose **Acquisition** and check the measured distance on the scan screen. Try High first to include steeper views. A shallow angle can make tags difficult to detect. Keep the background plain. If you use masks, exclude the stationary surroundings and retain the turning reference marks. Keep the disc attached for the entire scan.
5. Choose **Reconstruire**. Look for **mm** in the history. When importing the PLY, choose millimetres. PLY readers may ignore the units comment. Check a separate object of known length before relying on the dimensions. Remove visible disc geometry from the mesh if needed.

The worker detects [ArUco](https://docs.opencv.org/4.x/d5/dae/tutorial_aruco_detection.html) IDs 0–11 from dictionary 4×4_50. The 18 mm markers sit on a 70 mm radius. Their corners are triangulated from the original photos and the [registered COLMAP poses](https://colmap.github.io/format.html#images-txt). Each usable marker needs observations from at least three registered views with enough parallax. At least three markers, three chord measurements and a sufficiently wide span are required.

The worker checks chord ratios and marker sizes before scaling vertex coordinates. A failed scale check prevents metric upload. Inspect the PC log, improve coverage or repeat the scan. The PC retains the original unscaled mesh. The scaled PLY and adjacent JSON report record the conversion and the markers used. This step sets the scale and leaves the original coordinate axes and origin intact.

## 5. Run an automatic cube check

Download the [50 mm test cube](vela-check-cube-50mm.stl) here or from **Calibration** on the Pi. The app includes the STL and the PDF for offline use. The cube is separate from the scanner’s STL set.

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
