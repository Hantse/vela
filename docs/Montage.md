# Assemble the Vela prototype

[Download the illustrated assembly manual · A4 PDF](vela-assembly.pdf)

Follow the 28 numbered operations in the PDF. Orange highlights the parts to add. This page groups the same work by assembly. Check the hardware against the [bill of materials](../Nomenclature.csv) before printing the large parts.

Download the [STL files for the current release](https://github.com/Hantse/vela/releases/latest/download/vela-stl.zip). For an earlier version, use the matching archive and guide from the [release notes](https://github.com/Hantse/vela/releases).

Open the [interactive model](../Visite.html) in a browser to find each part in the [STEP assembly](../Scanner.step). Repeated parts have separate IDs in the assembly and share one STL. The interactive view shows a suggested route for the camera ribbon and the sleeved wiring. The STEP file omits cables and most fasteners.

## Print list

For a new build, print **31 pieces from 23 STL files**. Print one each of S01, P01–P05, E01–E05 and B01–B04, then the 16 pieces below. Each file contains one piece. The `x2` and `x4` suffixes give the number of copies to make.

| STL file | Copies | Assembly IDs | Outside Ø × height in mm | Bore Ø in mm |
|---|---:|---|---:|---:|
| `R02_Palier_M8_x2.stl` | 2 | R02, R03 · platter bushings | 22 × 7 | 8.2 |
| `RE02_Palier_M5_x2.stl` | 2 | RE02, RE03 · gear bushings | 11 × 5 | 5.2 |
| `RE04_Entretoise_8.stl` | 1 | RE04 · centre spacer | 7.5 × 8 | 5.3 |
| `RE05_Cale_2.stl` | 1 | RE05 · thrust spacer | 9 × 2 | 5.3 |
| `RE06_Frein.stl` | 1 | RE06 · friction washer | 26 × 3 | 8.5 |
| `RE07_Butee.stl` | 1 | RE07 · stop sleeve | 6 × 12.5 | 4.2 |
| `RS10_Entretoise_Pi_x4.stl` | 4 | RS10–RS13 · Pi standoffs | 5.5 × 6 | 2.9 |
| `RS14_Pied_x4.stl` | 4 | RS14–RS17 · feet | 14 × 5 | — |

**Upgrading an existing Vela?** Keep the platter, deck, gears and B02 elbow. Check the side slot in S01 before deciding whether to reuse the housing.

| Upgrade | What to print |
|---|---|
| [Move the Pi onto the arm](https://hantse.github.io/vela/Vela-arm.zip) | Replace B01 and print B03, B04 and four RS10 standoffs. The revised B01 has an earlier cable exit and two mounting holes. |
| [Use printed bushings and spacers](https://hantse.github.io/vela/Vela-bushings.zip) | Print the 16 pieces in the table above. Both kits include RS10. Print **four in total**. |

The bushings fit the original 685ZZ seats in E03 and 608ZZ seats in P03. If you already have working metal bearings, you can keep both bearings and their matching spacers on that axis. Use one complete arrangement per axis. The instructions below cover the printed version.

## 1. Check the components before printing the large parts

- Measure the short NEMA 17 motor. Check the 31 × 31 mm hole spacing, Ø22 × 2 mm locating boss, Ø5 mm shaft, 20–22 mm shaft projection from the mounting face and connector position. The WOOWAIR kit reference alone cannot confirm these dimensions. The design allows for a 22 mm shaft with a clearance groove under the platter. For a shorter shaft, check that the set screws will bear on it and adjust the mounting plate if necessary.
- Measure the length of the screws that enter the motor. Check the 1/4-20 thread in the camera housing and the placement of the HAT connectors. Verify the revision of the [Waveshare Stepper Motor HAT 15669 with two DRV8825 drivers](https://www.waveshare.com/product/raspberry-pi/stepper-motor-hat.htm).
- Start with PETG for the rigid pieces and firm TPU for RE06 and the four feet. Use 100% scale in millimetres. Try a 0.16 or 0.20 mm layer height and four perimeters where the wall allows. Print the bushings with their bores vertical. Inspect the thin walls of RE07 and the overhangs in E01, E03 and E05 in your slicer. Keep the arm channels clear.
- Print one bushing of each size first. Check for a first-layer lip, a raised seam or an undersized bore. The bushing should push snugly into its seat by hand and stay there as the smooth screw shank turns inside. Try a small test hole of Ø11.1 mm for E03 or Ø22.1 mm for P03. Check the fit again after insertion. Adjust hole or contour compensation on the small part and reprint it if it binds or spins in the seat.
- Check the actual screw shanks before assembly. On the M5 axle, allow at least 21 mm of smooth shank below the head. On the countersunk M8 platter screw, the smooth section must extend to at least 32 mm from the top of the head. Verify that neither bushing runs on threads and that the locknuts engage fully.
- Print E02 and E03 and test the pinion nut, shaft and gear mesh at a centre distance of 40.2 mm. The theoretical clearance between tooth flanks is about 0.136 mm halfway through the backlash travel. Check each full revolution for tight spots.

## 2. Base housing and side plate

S01 includes the [Vela engraving](Logo.md). Try passing the two motor leads and the low-voltage DC pair through the 16 × 22 mm side opening in a flexible sleeve. An older S01 has a narrower opening. Keep it if the bundle passes freely without pinching or rubbing. Leave any old Pi mounting holes unused.

1. Check the four posts in S01. The new Ø2.6 × 7 mm pilot holes take M3 × 10 screws directly through P03. Test the thread on a scrap piece first. On an older housing with Ø4.1 mm holes, keep or fit the matching M3 heat-set inserts. A bare Ø4.1 mm hole will not hold an M3 screw.
2. Attach the four TPU feet to the underside with thin double-sided adhesive. Place their centres at all four combinations of X = ±66 mm and Y = ±58 mm from the platter axis. Stick the broad face to S01 with the chamfered edge towards the table. No drilling is needed. Check that the base sits level.
3. Fit the arm motor to E01 with the shaft pointing away from the base. Install four M3 × 10 screws in the counterbores. Check that the thread engagement is about 4.7 mm and shorten the screws if necessary. The heads must sit flush or below the surface.
4. Pass the motor through the flat side of the housing. Secure E01 with the **two upper M4 × 25 screws** and fit their locknuts inside. Leave the two lower holes free for E05. Check the route of the motor wiring before tightening.

### Fit the Pi before mounting the arm

1. Disconnect power. With B01 and B02 on the bench, try a 300 mm paper strip the width of the camera ribbon. Follow the [arm guide](Bras.md) through the elbow, beam and side window to the camera end of the Pi. Allow room for insertion and broad bends. Feed the 22-contact end of the 300 mm CSI ribbon along the same path. Join B01 and B02. The entire ribbon stays on the arm.
2. Before fitting B03 to B01, insert four M2.5 × 16 screws with 90° countersunk heads from the beam side of B03. **All four heads must sit flush.** Secure B03 to the beam with two M3 × 12 screws from the outside. Slide the four 6 mm RS10 standoffs onto the projecting M2.5 screws.
3. Fit the Pi with its CSI connector facing the camera. Fit the locknuts gently and latch the ribbon after checking contact orientation. Seat the HAT on the 40-pin header. Check component, connector and heatsink clearance.
4. On model 15669, set each group of three switches to ON, ON, OFF for 1/16 microstepping, following labels D0 through D5. Verify the actual board revision. Follow the [Waveshare instructions](https://www.waveshare.com/wiki/Stepper_Motor_HAT) and the current limit and nENBL pull-up instructions in the [software guide](../logiciel/LIRE-MOI.md).
5. Bring the protected bundle from S01 to the pivot end of B04. Identify both windings for each motor. Connect the platter lead to M1 and the arm lead to M2. Check polarity and protective devices before wiring the low-voltage DC input to the rear jack. Keep the mains power supply outside the scanner. If the HAT regulator powers the Pi, avoid connecting another 5 V supply in parallel. Never connect or disconnect motors while powered.
6. Before fitting the pinions, follow the [software guide](../logiciel/LIRE-MOI.md) to test the motors individually. Disconnect all power before making any changes. Leave B04 open until you have checked the wiring and gear train.

## 3. Side reduction gears

![Exploded view of the two E03 bushings and their spacers](gear-bushings.png)

*From left to right, RE02 is the outer bushing, RE04 the 8 mm centre spacer, RE03 the inner bushing and RE05 the 2 mm thrust spacer against E01.*

1. Fit pinion E02 using the procedure for P02 in the [platter guide](Plateau.md). Leave a 1 mm gap between the outer face of E01 and the adjacent face of the pinion. The set screw must bear on the shaft and stay below the tooth roots.
2. Seat one printed M5 bushing in the small gear face of E03. From the other side, slide **RE04, the 8 mm spacer**, onto a smooth Ø5 guide and into the gear. Seat the second identical bushing in the large gear face. The spacer sits between the bushings. Slide the guide out and check that all three bores line up.
3. Face the small 20-tooth gear outwards. From outside to inside, fit the M5 × 50 screw, thin washer, assembled E03, **RE05, the 2 mm spacer**, E01 and the wall of S01. Fit the locknut inside.
4. Set the locknut to leave **0.1–0.2 mm of axial play** as a starting point. Check movement along the screw by gently pushing and pulling the gear. Avoid preload on the plastic. Turn the gear slowly by hand and check for free rotation, rubbing and side wobble before loading the arm.
5. The 20/60 and 20/120 stages give an overall reduction of 18:1. E04 uses only a sector of the second driven gear. Support the arm and test the movement in small increments. Do not use the mechanical stops as home sensors.

## 4. Arm and friction brake

### Close the Pi enclosure

Leave a loose loop at the pivot. Secure the sleeve to the fixed base and to the lacing holes at the pivot end of B04. Check that the leads and ribbon pass through opposite ends of B04. Fit four M3 × 10 screws from the back of B03 into B04 while you still have access. Use heads up to Ø6 mm and **2.2 mm high** to clear E05. Check connector clearance and cable bend radii before tightening.

### Fit the pivot and test the brake

1. Support the assembled arm and attach the beam to E04 with two M4 × 30 screws. The low-profile heads, at most 2.2 mm high, face E01. The nuts go on the exposed side.
2. Support the arm while assembling the pivot. From the outside towards the base, fit the M8 × 55 screw, wide metal washer, B01, E04, **3 mm printed TPU friction washer RE06**, E01, second wide washer and locknut. Mesh the teeth with the arm horizontal. Keep the friction faces clean and dry.
3. Insert the printed RE07 sleeve into the curved slot. The M4 × 35 screw and its nut secure the sleeve to E01. Leave the sector free to slide. The screw head sits on the outside, over the sleeve. Verify that no threads or screw heads touch the arm, cover or platter. RE07 guides the slot and cannot support the arm.
4. **Use an independent restraint to catch the arm.** With power off and the complete enclosure, Pi, HAT and wiring fitted, add a dummy load matching the camera at its mounting point. Adjust the pivot locknut gradually until the arm holds. Mark its position and watch for slow drift under load. At horizontal, every 100 g added 90 mm from the pivot adds about 0.088 N·m. The holding torque of RE06 is unverified. Stop if the arm sags, the TPU deforms or friction causes missed steps.
5. Fit E05 from outside with its two bosses resting on E01. Pass the two lower M4 × 55 screws through to the inside of the housing. Check screw head and sector clearance at both ends of travel. The upper opening remains exposed. Keep fingers, hair and cables clear of the mechanism.

## 5. Camera and cable checks

1. Support the arm, remove the dummy load and fit the [camera in portrait orientation](Bras.md). Connect the 15-contact end of the ribbon with power disconnected. Recheck the brake with the real camera fitted.
2. Check travel from 0° to 45° with the arm supported. Keep the motor and DC loop away from screws, teeth, the CSI ribbon and the platter. Make sure the loop stays loose at both ends of travel without pulling on the boards or folding sharply.
3. Check that the Pi cover clears E05 and the base throughout the sweep. Inside S01, secure the wires below the deck away from the rotating centre nut. Stop if a connector shifts, a cable rubs or the housing catches.

## 6. Close the housing and test the scanner

Fit P01 through P05 and both printed M8 bushings as shown in the [platter guide](Plateau.md). The service opening lets you remove the complete platter assembly with the arm still installed. Check free rotation and skirt clearance before the first test.

1. With motor power disconnected, open [Calibration](Calibration.md) and check the camera. The Pi cannot verify the wiring or direction of the motors.
2. With the arm supported and no load fitted, check the direction of each axis and then the brake. Confirm the horizontal 0° starting position before each series. The scanner has no home sensor or obstacle detection.
3. Test the full travel in small increments with the platter empty. Check the loop, motor and HAT temperatures with B04 closed, missed steps and platter runout. With power off, recheck the brake after the first short movements and again after a period at rest. TPU can compress over time. Stop at the first sign of rubbing.
4. Run a supervised Low test first. Then try High with a matte, textured object for reconstruction. Before resetting the arm, support it and stop the service. Avoid spinning the motors quickly by hand. Do not force the gears while engaged.

## Regenerate the illustrated manual

The [page layout](assembly_guide.py) and [3D renderer](assembly_render.cjs) use the geometry embedded in `Visite.html`. From the repository root, use Node.js 18 or later and run these commands after updating the 3D model.

```sh
python -m pip install numpy pillow reportlab
python docs/assembly_guide.py
```
