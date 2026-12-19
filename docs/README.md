# Build and operate Vela

[Explore in 3D](https://hantse.github.io/vela/) · [Downloads](https://hantse.github.io/vela/#downloads) · [Overview](../README.md) · [Bill of materials](../Nomenclature.csv)

For a new scanner, follow the [print list](Montage.md#print-list) for **31 pieces from 23 STL files**.

For an existing build, keep the platter, gears, deck and B02 camera elbow. Check whether the older S01 side slot clears the protected wiring. The [arm upgrade](https://hantse.github.io/vela/Vela-arm.zip) replaces B01 and adds B03, B04 and four RS10 standoffs. The [printed hardware upgrade](https://hantse.github.io/vela/Vela-bushings.zip) includes the same standoffs. Print them only once.

| Step | Guide |
|---|---|
| 1. Check dimensions and print test parts | [Illustrated PDF](vela-assembly.pdf), [assembly guide](Montage.md) and [STL files](../STL/) |
| 2. Assemble the housing, motors and reduction gears | [Base](Montage.md#2-base-housing-and-side-plate), [turntable](Plateau.md), [engraving](Logo.md) |
| 3. Fit the Pi, HAT, camera and 300 mm ribbon to the arm | [Arm and camera](Bras.md) |
| 4. Install or update Vela on the Pi | [Raspberry Pi OS kits and SSH](Raspberry-Pi.md) |
| 5. Check wiring and test the motors | [Scan app](../logiciel/LIRE-MOI.md) |
| 6. Calibrate the camera on the Pi | [Calibration](Calibration.md) and [A4 targets](vela-targets-a4.pdf) |
| 7. Connect a PC for reconstruction | [Reconstruction node](Noeud.md) or [manual CLI](../reconstruction/README.md) |

![Exploded view of the Vela prototype](demontage.png)

These dimensions and illustrations describe a digital prototype. Check that the bushings turn freely on the smooth shanks and the motor and DC leads flex clear of the gears. Restrain the arm independently and [test the brake](Montage.md#4-arm-and-friction-brake) with power off and the full weight of the camera, Pi enclosure, boards and cables.
