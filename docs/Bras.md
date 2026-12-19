# Arm, camera and Pi enclosure

The Pi Zero 2 W and HAT move with the camera. The [300 mm Standard to Mini camera ribbon](https://www.raspberrypi.com/products/camera-cable/) runs through B02 and B01 to the camera end of the enclosure. Only the two motor leads and the low-voltage DC pair need a flexible loop at the pivot.

**Upgrading?** Download the [four STL files and assembly notes](https://hantse.github.io/vela/Vela-arm.zip). Replace the old B01 beam and print B03 and B04. Keep the B02 elbow. Reuse four printed RS10 standoffs or print four copies. The [small-part kit](https://hantse.github.io/vela/Vela-bushings.zip) contains the same RS10 file. Keep an older S01 if its side slot clears the protected wire bundle.

| Part | Quantity | Function | Overall X × Y × Z dimensions in mm |
|---|---|---|---|
| B01_Longeron | 1 | Arm beam and sector gear mount | 33 × 213 × 26 |
| B02_Coude_camera | 1 | Elbow, cable channel and adjustable mounting plate | 173.5 × 64.9 × 26 |
| B03_Platine_Pi | 1 | Pi backplate on the outside of B01 | 4 × 88 × 78 |
| B04_Capot_Pi | 1 | Vented cover for Pi and HAT | 51 × 88 × 78 |
| RS10_Entretoise_Pi_x4 | 4 | Standoffs between B03 and the Pi | 6 × 5.5 × 5.5 |
| RB01_Arducam_B0371 | 1 | Clearance model of the IMX519 camera in its ABS housing | 35.12 × 14.9 × 40.12 |

The model represents the space occupied by the [B0371 module](https://www.arducam.com/imx519-autofocus-camera-module-for-raspberry-pi-arducam-b0371.html). Check that your housing has the 1/4-20 thread on the back. The mounting dimensions come from the manufacturer's STEP file. The simplified clearance model was drawn for this project.

## Print and route the ribbon

1. Print B01 and B02 flat as shown in the 0° assembly. Both parts are 26 mm thick. Keep supports out of the 9.5 × 21 mm channel. Check the bridges at the elbow, side opening and horizontal holes in your slicer. Deburr the channel before inserting the ribbon cable.
2. Print B03 with its countersunk face (+X) against the bed and B04 with its closed outer face (−X) against the bed. Check the vents and the four corner pillars in the slicer.
3. Try a **300 mm paper strip** as wide as the ribbon. Start at the camera socket, pass through B02 around the 22 mm centreline radius and into B01. Bring the strip out of the side window 133–180 mm from the pivot. Guide it through the camera end of B04 to the CSI socket. The nominal centreline is about 265 mm from the projected camera centre to the Pi board edge. Allow for both connector depths and broad bends. Check the actual sockets, contact orientation and cable bend limits before using the ribbon.
4. With power disconnected, feed the narrow 22-contact end along the tested route. Leave the 15-contact end at the camera. Keep the ribbon flat and clear of all screw holes.
5. Join the flanges with two M3 × 16 screws, four M3 flat washers and two M3 locknuts. The Ø3.4 mm holes are 24 mm apart. Tighten gradually without crushing the mounting ears. Check that the threads extend through the locking ring.

## Fit the Pi and HAT

Work on the bench before installing the arm or gear cover E05. The beam side faces the platter (+X). The outside faces away from the platter (−X).

1. Insert four **M2.5 × 16 screws with 90° countersunk heads** from the beam side of B03. Use heads up to Ø5 mm. Check with a straightedge that they sit flush. The threads point outwards.
2. Hold B03 against B01 with the countersunk face against the beam. Drive two M3 × 12 screws from outside into the Ø2.6 mm pilots in B01. Use heads up to 3 mm high. Leave the four corner holes free for the cover.
3. Slide one 6 mm RS10 standoff over each M2.5 screw. Fit the [Pi Zero 2 W](https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-mechanical-drawing.pdf) with the CSI socket towards the camera and the GPIO header along the top. Fit four M2.5 locknuts. Check clearances to the components and tighten gently without bending the board.
4. Insert the 22-contact end straight into the CSI socket and close the latch. Install the microSD card and plug the HAT onto the 40-pin header. Check alignment, connector reach, heatsinks and wire bend radii. Follow the [HAT wiring and switch settings](Montage.md#fit-the-pi-before-mounting-the-arm).
5. Pass both motor leads and the DC pair from the rear jack through the side opening in S01. Feed the protected bundle into the **39 × 19 mm U-shaped opening** at the pivot end of B04. Use its two lacing holes for a soft tie around the sleeve. Secure the other end to the base. Leave a loose loop at the pivot, clear of the gears, screws, platter and CSI ribbon.
6. Lower B04 over the stack. Check that no edge bears on a cable or connector. From the beam side, drive four **low-profile M3 × 10 screws** through the corners of B03 into B04. Keep the head diameter at or below 6 mm and height at or below **2.2 mm** for clearance to E05. Keep all vents clear.

## Check the brake and mount the camera

1. Support the arm and attach B01 to the sector gear with two M4 × 30 screws at radii of 21 and 40 mm. Fit the M8 pivot through the Ø8.6 mm hole. Install the printed TPU washer RE06 between E04 and E01. RE07 guides the slot and cannot carry the arm.
2. Use an independent restraint and [test the brake with power off](Montage.md#4-arm-and-friction-brake). Keep the closed enclosure, both boards and all cables installed. Secure a dummy load matching the camera at the camera mount. Watch for drift before fitting the real camera.
3. Place the back of the Arducam against the mounting plate in portrait orientation with the cable exit facing the elbow. Use a wide-head 1/4-20 UNC camera screw measuring 8 mm under the head. The 5 mm plate leaves 3 mm of thread protruding. Verify this engagement on the actual housing before tightening and add a washer if needed. Centre the screw in the ±3 mm adjustment slot. Aim the camera at a target 40 mm above the centre of the platter. Secure it without overtightening the insert. Connect the 15-contact end with the power off.
4. Support the arm and check the full 0–45° range slowly. The protected loop should flex without tugging on either end. Check that B04 and its fasteners clear E05 and the base throughout the sweep. Repeat the brake test with the camera fitted. Check capture, image orientation and HAT temperature with the enclosure closed.

For an optional finish, paint a thin copper-orange stripe (#e47b45) along the outer edges of both flanges. Leave mating faces and washer seats unpainted.

## CAD reference at 0°

All coordinates are in millimetres. The origin is at the centre of the platter surface. The closed enclosure spans X = −199 to −144, Y = −134 to −46 and Z = −12 to 66.

| Feature | Location |
|---|---|
| B01 ribbon exit | Y = −180 to −133 on the outside face |
| B03 backplate | X = −148 to −144 |
| B03 to B01 | Y = −105 and −69 at Z = 40 |
| Four Pi screws | Y = −119 and −61 at Z = 28.5 and 51.5 |
| Pi board | X = −155.6 to −154, Y = −122.5 to −57.5, Z = 25 to 55 |
| CSI end | Near X = −155, Y = −122.5, Z = 40 |
| HAT board | X = −169.6 to −168, Y = −122.5 to −57.5, Z = −1 to 55 |
| Four B04 screws | Y = −128 and −52 at Z = −6 and 60 |
| S01 side opening | 16 × 22 mm centred at (−84, −54, −75) |

With the arm horizontal, the nominal optical opening is centered at (0, −245, 40) mm and faces +Y. The arm rises by rotating in the negative direction around an axis parallel to X through (0, 0, 40). At 45°, the opening is at (0, −173.2, 213.2) mm. In this coordinate system the housing screw axis lies 2.36 mm to the right of the optical axis. Focus and usable field of view still need testing on the actual camera.

## Load and drift

With solid prints at 1.27 g/cm³, estimated masses are 73.5 g for B01, 41 g for B02, 27.7 g for B03 and 57.0 g for B04. Actual mass depends on walls and infill. Weigh the complete assembly including boards, hardware and wiring.

With the arm horizontal, **each 100 g added 90 mm from the pivot adds about 0.088 N·m** of static torque. At that distance B03 and B04 alone add about 0.075 N·m, assuming solid prints. This estimate excludes electronics, cable pull, acceleration and any safety margin.

The holding torque of RE06 is unverified. Keep an independent restraint in place. Mark the angle and watch for drift as the washer compresses over time. Recheck after the first short movements. Stop if the arm sags, a cable pulls or the drive misses steps.
