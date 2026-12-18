# The Vela mark

![Vela](logo/vela-gravure.svg)

Two sails form a V, with three stylised stars at the tips. The mark takes its name from Vela, the constellation of the Sails.

- [Full wordmark](logo/vela-gravure.svg) on a 53.46 × 16.50 mm canvas.
- [Symbol](logo/vela-symbole.svg) on a 16.50 × 16.50 mm canvas.

Both SVG files use closed paths and require no fonts. [Housing S01](../STL/S01_Cuve.stl) includes the engraving. An earlier unmarked Vela housing with the same geometry remains compatible. Only S01 changes.

![Engraving on the front of the housing](gravure.png)

The lettering sits on the front face (−Y), 62 mm below the turntable surface. The recess follows the housing radius at a constant 0.60 mm depth, leaving a nominal wall thickness of 2.40 mm. Inspect the details in the slicer before printing.

Edit [marque.py](../marque.py) and run `python marque.py` to regenerate the manufacturing, website and app SVGs. Follow the [export guide](../README.md#regenerate-and-verify-the-design) for the mechanical model. For a plain housing, pass `profondeur=0` to `graver` in [socle.py](../socle.py) before exporting.
