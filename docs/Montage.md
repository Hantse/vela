# Assemble the Vela prototype

[Download the illustrated assembly manual · A4 PDF](vela-assembly.pdf)

Follow the 28 numbered operations in the PDF. Orange highlights the parts to add. Check the hardware against the [bill of materials](../Nomenclature.csv) before printing the large parts.

Download the [STL files for the current release](https://github.com/Hantse/vela/releases/latest/download/vela-stl.zip). For an earlier version, use the matching archive and guide from the [release notes](https://github.com/Hantse/vela/releases).

Download the [interactive model](../Visite.html) and open it in a browser. Part IDs match the [STL files](../STL/) and the bodies in the [STEP assembly](../Scanner.step). IDs starting with R, RE, RB or RS identify purchased parts or volumes used to check clearance. The model omits the cables and most fasteners.

## 1. Check the components before printing the large parts

- Measure the short NEMA 17 motor. Check the 31 × 31 mm hole spacing, Ø22 × 2 mm locating boss, Ø5 mm shaft, 20–22 mm shaft projection from the mounting face and connector position. The WOOWAIR kit reference alone cannot confirm these dimensions. The design allows for a 22 mm shaft with a clearance groove under the platter. For a shorter shaft, check that the set screws will bear on it and adjust the mounting plate if necessary.
- Measure the length of the screws that enter the motor. Check the 1/4-20 thread in the camera housing and the placement of the HAT connectors. Verify the revision of the [Waveshare Stepper Motor HAT 15669 with two DRV8825 drivers](https://www.waveshare.com/product/raspberry-pi/stepper-motor-hat.htm).
- Print E02 and E03 first. Check the fit of the nut inserted edgewise, the shaft and the 685ZZ bearings. Test the gear mesh at a centre distance of 40.2 mm. Try an insert and a 608 bearing in a scrap test piece. The theoretical clearance between tooth flanks is only about 0.136 mm halfway through the backlash travel. Check elephant foot compensation.
- Start with PETG, a 0.16 or 0.20 mm layer height and four perimeters. Check flow, bridging, heat resistance and warping on large surfaces. Print one of each STL at 100% in millimetres. The files are oriented for the print bed. Inspect local overhangs on E01, E03, E05 and the cross holes in your slicer. Keep the arm channels clear.

## 2. Base housing and side plate

S01 includes the [Vela engraving](Logo.md). A smooth Vela housing also fits.

1. Fit the four M3 inserts into the posts on S01 without distorting the top face. Check that the Ø4.1 × 7 mm pilot holes match your inserts. Attach the feet to the underside.
2. Fit the arm motor to E01 with the shaft pointing away from the base. Install four M3 × 10 screws in the counterbores. Check that the thread engagement is about 4.7 mm and shorten the screws if necessary. The heads must sit flush or below the surface.
3. Pass the motor through the flat side of the housing. Secure E01 with the **two upper M4 × 25 screws** and fit their locknuts inside. Leave the two lower holes free for E05. Check the route of the motor wiring before tightening.
4. If you have not tested the motors individually, follow the [software guide](../logiciel/LIRE-MOI.md) with the pinions removed. Disconnect all power before making any changes.

## 3. Side reduction gears

1. Fit pinion E02 using the procedure for P02 in the [platter guide](Plateau.md). Leave a 1 mm gap between the outer face of E01 and the adjacent face of the pinion. The set screw must bear on the shaft and stay below the tooth roots.
2. Press a 685ZZ bearing into each face of E03. Fit the 8 mm sleeve RE04 between the inner races. The small 20-tooth gear faces outwards. From outside to inside, assemble the M5 screw head, narrow washer, E03 with its two bearings, 2 mm spacer RE05, E01 and the wall of S01. Fit the locknut inside. Check for free rotation without excessive play.
3. The 20/60 and 20/120 stages give an overall reduction of 18:1. E04 uses only a sector of the second driven gear. Support the arm and test the movement in small increments. Do not use the mechanical stops as home sensors.

## 4. Arm and friction brake

1. Prepare B01 and B02 as shown in the [arm guide](Bras.md). Before fitting the camera, route a test strip and then the ribbon cable through the elbow and arm beam. Bring the cable out through the side opening. Attach the beam to E04 with two M4 × 30 screws. The low-profile heads, at most 2.2 mm high, face E01. The nuts go on the exposed side.
2. Support the arm while assembling the pivot. From the outside towards the base, fit the M8 screw head, washer, B01, E04, 3 mm friction washer RE06, E01, second washer and locknut. Mesh the teeth with the arm horizontal.
3. Insert RE07 into the curved slot. The M4 × 35 screw and its nut secure the sleeve to E01. Leave the sector free to slide. The screw head sits on the outside, over the sleeve. Verify that no threads or screw heads touch the arm, cover or platter.
4. Adjust friction with a dummy load and a support that will catch the arm if it slips. The spur gear drive can be back-driven. **Do not rely on the motor to hold the arm when power is off.** If the arm drops under its own weight or friction causes missed steps, stop testing and adjust the brake. Holding torque and stability with the camera still need to be measured.
5. Fit E05 from outside with its two bosses resting on E01. Pass the two lower M4 × 55 screws through to the inside of the housing. Check screw head and sector clearance at both ends of travel. The upper opening remains exposed. Keep fingers, hair and cables clear of the mechanism.

## 5. Electronics and cables

1. With power disconnected, prepare the Pi Zero 2 W and its 2 × 20 header. Fasten the four 6 mm standoffs from underneath S01. Point the CSI connector towards the arm motor. The four mounting holes follow the [manufacturer’s drawing](https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-mechanical-drawing.pdf).
2. Route the ribbon cable through the housing slot towards the camera, leaving a loose loop outside the mechanism. Measure the required length over the full range of motion. Avoid twisting or tight folds and check contact orientation. Use soft restraints on stationary sections. Mount the camera in portrait orientation after checking the brake and cable routing.
3. Plug in the HAT. Both drivers are on the board. Verify the orientation of the 40-pin connector and keep ports, heatsinks and vents clear. The CAD model reserves space for the components. Check their actual shape, the connectors and the wire bend radii on the board you received.
4. Connect the platter motor to M1 and the arm motor to M2. Identify both windings of each motor before connecting them. Check polarity and protective devices before wiring the DC input to the rear panel socket. If the HAT regulator powers the Pi, avoid connecting another 5 V supply in parallel. Follow the [Waveshare instructions](https://www.waveshare.com/wiki/Stepper_Motor_HAT) and the current limit and nENBL pull-up instructions in the [software guide](../logiciel/LIRE-MOI.md). Never connect or disconnect motors while powered.
5. On model 15669, set each group of three switches to ON, ON, OFF for 1/16 microstepping, following labels D0 through D5. Verify the actual board revision. Keep wiring below the mounting plate and clear of the rotating centre nut. Keep the mains power supply outside the housing.

## 6. Close the housing and test the scanner

Fit P01 through P05 as shown in the [platter guide](Plateau.md). The service opening lets you remove the complete platter assembly with the arm still installed. Check free rotation and skirt clearance before the first test.

1. With motor power disconnected, open [Calibration](Calibration.md) and check the camera. The Pi cannot verify the wiring or direction of the motors.
2. With the arm supported and no load fitted, check the direction of each axis and then the brake. Confirm the horizontal 0° starting position before each series. The scanner has no home sensor or obstacle detection.
3. Test the full travel in small increments without a load. Check the cables at the pivot, motor and HAT temperatures, missed steps, platter runout and holding ability with power off. Stop at the first sign of rubbing.
4. Run a supervised Low test first. Then try High with a matte, textured object for reconstruction. Before resetting the arm, support it and stop the service. Avoid spinning the motors quickly by hand. Do not force the gears while engaged.

## Regenerate the illustrated manual

The [page layout](assembly_guide.py) and [3D renderer](assembly_render.cjs) use the geometry embedded in `Visite.html`. From the repository root, use Node.js 18 or later and run these commands after updating the 3D model.

```sh
python -m pip install numpy pillow reportlab
python docs/assembly_guide.py
```
