# Assembling the 210 mm turntable prototype

The large gear is part of the P01 platter. The motor drives a replaceable P02 pinion. Two stacked 608ZZ bearings in the P03 mounting plate guide the hub. No loose bearing balls are required. The rotation axis passes through the center of the top surface at Z = 0 mm.

The outer skirt of P01 extends down to Z = −15.3 mm, leaving a 2.7 mm gap above P03. The outside edge of the skirt has a 2.5 mm radius. The 0.8 mm top chamfer leaves a flat surface 208.4 mm in diameter. Before powering the motor, turn the platter by hand through a full revolution and check that the skirt clears the arm bracket. Printing the platter face down allows the skirt to build without supports.

| Hardware for the turntable | Quantity | Check before printing |
|---|---:|---|
| Short NEMA 17 motor | 1 | Body 42.3 × 42.3 × 23 mm, mounting holes 31 mm apart, Ø22 × 2 mm locating boss, Ø5 mm shaft protruding 20–22 mm, connector facing the center |
| 608ZZ bearing | 2 | Ø8 × Ø22 × 7 mm |
| M8 × 45 countersunk screw | 1 | 90° countersink, Ø18 mm maximum head diameter. Prefer a smooth shank that spans both bearings. |
| M8 locknut | 1 | 13 mm across flats, 8 mm high in the model |
| M3 × 14 countersunk screw | 4 | 90° countersink. Verify 4 mm of effective thread engagement in the motor. |
| M3 × 5 set screw and M3 nut | 1 set | Nut thickness 2.4 mm, 5.5 mm across flats |
| M3 base fasteners | 4 | Count these with the base hardware. Four Ø3.5 mm clearance holes on a Ø190 mm bolt circle. |

**Printing.** Place the working face of P01 and the large flat face of P03 against the print bed. Both parts are upside down relative to the STEP assembly. Print P02 and P04 upright as shown in the assembly. Leave the pinion nut pocket open at the top and check how the slicer bridges the small cross hole. Avoid excess material at the tooth roots. Test the bearing fit on a small sample first. The CAD parameter `ALESAGE_608` is 22.10 mm. Both outer races should stay in place without spinning in the housing or requiring excessive force during insertion.

1. Mount the motor under P03 with the four countersunk M3 screws. Keep their heads flush with or below the top surface. Check that the screws do not bottom out.
2. Insert both 608ZZ bearings from the top of P03, pressing only on their outer races. The second bearing should sit flush with the top of P03.
3. Insert the M3 nut on edge into P02 and start the set screw from the outside. Slide P02 onto the motor shaft. Place a temporary 1.5 mm shim between the pinion and P03 to set the height. Tighten the screw against the shaft flat if present. Remove the shim and check that the screw stays below the tooth roots.
4. Fit P01 and mesh the teeth. Insert the M8 screw from above. Slide the printed P04 thrust spacer onto the screw below the lower bearing, then install the locknut from below before closing the base. Keep the screw head flush or recessed. Tighten only enough to remove play without binding the bearings or crushing P04.
5. With power disconnected, connect the motor and lower P03 onto its four supports, checking cable clearance. The Ø8 mm service hole near the edge of P01 gives access to all four M3 base fasteners. Align the hole with the first fastener, then slowly turn the platter a quarter turn between screws.
6. Fit P05 into its Ø12 mm recess without glue. Print this plug with its wider face on the bed. To remove it, turn an M3 screw a few turns into the Ø2.6 mm pilot hole and pull. Check runout at the rim, free rotation through a full turn and cable clearance. Test the empty platter first, then add a small, centered weight. Off-center loading and maximum capacity still need physical testing.

**CAD checks.** All ten solids are valid, with no overlapping volume in the starting position. The gear ratio is 120/20 = 6. The 2D tooth profiles were checked at 361 positions over one full tooth pitch, corresponding to 3° of platter rotation and 18° of pinion rotation in the opposite direction. With the gears centered in their backlash and the axes 70.2 mm apart, the minimum flank gap was 0.136 mm. Check this theoretical unloaded clearance against the tolerances of your printer. The model omits small screws, connectors and cables.
