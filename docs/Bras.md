## Arm and camera

The arm consists of two hollow parts. The outer 4.5 mm radius continues around the elbow, and the cable channel has 2.1 mm corner radii. The two flanges meet on flat faces. Mount the camera in portrait orientation with the ribbon cable pointing into the elbow. Check image rotation in the capture software and keep the same orientation throughout each scan.

| Part | Quantity | Function | Overall X × Y × Z dimensions in mm |
|---|---|---|---|
| B01_Longeron | 1 | Arm beam and sector gear mount | 33 × 213 × 26 |
| B02_Coude_camera | 1 | Elbow, cable channel and adjustable mounting plate | 173.5 × 64.9 × 26 |
| RB01_Arducam_B0371 | 1 | Clearance model of the IMX519 camera in its ABS housing | 35.12 × 14.9 × 40.12 |

The model represents the space occupied by the [B0371 module](https://www.arducam.com/imx519-autofocus-camera-module-for-raspberry-pi-arducam-b0371.html). Check that your housing has the 1/4-20 thread on the back. The mounting dimensions come from the manufacturer's STEP file. The simplified clearance model was drawn for this project.

### Assembly

1. Print B01 and B02 flat as shown in the 0° assembly. Both parts are 26 mm thick. Keep supports out of the 9.5 × 21 mm channel. Check the bridges at the elbow, side opening and horizontal holes in your slicer. Deburr the channel before inserting the ribbon cable.
2. First test the path with a strip of material as wide as the ribbon cable. Guide it around the bend, which has a centerline radius of 22 mm. Starting at the camera end, feed the narrow end of the CSI ribbon cable through B02 and then B01. Bring it out through the slot on the outside of the beam, 55–86 mm from the pivot. Allow about 300 mm from the camera connector to this opening, then measure the remaining run to the Pi. Include a slack loop that accommodates the full range of motion. Check contact orientation, bend radii and reliable capture before final assembly.
3. Join the flanges with two M3 × 16 screws, four M3 flat washers and two M3 locknuts. The Ø3.4 mm holes are 24 mm apart. Tighten gradually without crushing the mounting ears. Check that the threads extend through the locking ring.
4. Fit the beam to the M8 pivot through the Ø8.6 mm clearance hole. Attach it to the sector gear with two M4 screws at radii of 21 and 40 mm. The beam takes up 14 mm of length on the pivot and each screw. Check the mechanical restraint before mounting the camera.
5. Place the back of the Arducam against the mounting plate with the cable exit facing the elbow. Use a wide-head 1/4-20 UNC camera screw measuring 8 mm under the head. The 5 mm plate leaves 3 mm of thread protruding. Verify this engagement on the actual housing before tightening and add a washer if needed. Center the screw in the ±3 mm adjustment slot. Aim the camera at a target 40 mm above the center of the platter. Secure it without overtightening the insert.
6. Support the arm and check the full 0–45° range slowly before starting a scan. Route the cable loop along the outside, away from gear teeth, screw heads and the platter. Make sure the cable does not pull on its connector. The model omits the ribbon cable and arm fasteners.

For an optional finish, paint a thin copper-orange stripe (#e47b45) along the outer edges of both flanges. Leave mating faces and washer seats unpainted.

### Checks and limitations

With the arm horizontal, the nominal optical opening is centered at (0, −245, 40) mm and faces +Y. The arm rises by rotating in the negative direction around an axis parallel to X through (0, 0, 40). At 45°, the opening is at (0, −173.2, 213.2) mm. In this coordinate system the housing screw axis lies 2.36 mm to the right of the optical axis. Focus and usable field of view still need testing on the actual camera.

All three solids are valid and have no overlapping volume. The clearance check against a Ø210 mm disc 20 mm thick and centered at Z = 0 passed at 0°, 15°, 30° and 45°. This check excludes deflection and cable motion.

Assuming solid parts and a density of 1.27 g/cm³, B01 weighs about 56 g and B02 about 41 g. With an estimated camera mass of 25 g, static torque at the horizontal position is about 0.21 N·m. Adding 20 g of fasteners and cable near the end raises this to about 0.26 N·m. These estimates exclude the sector gear, friction, dynamic loads and any safety margin. Weigh the actual assembly and test the restraint with the power off before use.
