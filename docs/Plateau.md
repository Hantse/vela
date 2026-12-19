# Assembling the 210 mm turntable prototype

The large gear is part of the P01 platter. The motor drives a replaceable P02 pinion. Two stacked printed bushings in the P03 mounting plate guide the smooth M8 shank. The rotation axis passes through the center of the top surface at Z = 0 mm.

**Already printed P01 and P03?** Keep both. The [small-part archive](https://hantse.github.io/vela/Vela-bushings.zip) includes the bushing that fits the existing Ø22.1 mm seat. Use two copies. If you keep the original pair of 608ZZ bearings instead, keep their matching hardware and adjustment.

The outer skirt of P01 extends down to Z = −15.3 mm, leaving a 2.7 mm gap above P03. The outside edge of the skirt has a 2.5 mm radius. The 0.8 mm top chamfer leaves a flat surface 208.4 mm in diameter. Before powering the motor, turn the platter by hand through a full revolution and check that the skirt clears the arm bracket. Printing the platter face down allows the skirt to build without supports.

| Hardware for the turntable | Quantity | Check before printing |
|---|---:|---|
| Short NEMA 17 motor | 1 | Body 42.3 × 42.3 × 23 mm, mounting holes 31 mm apart, Ø22 × 2 mm locating boss, Ø5 mm shaft protruding 20–22 mm, connector facing the center |
| Printed bushings R02 and R03 | 2 | Print R02_Palier_M8_x2.stl twice. Each bushing is Ø22 × 7 mm with an Ø8.2 mm bore. |
| M8 × 45 countersunk screw | 1 | 90° countersink, Ø18 mm maximum head diameter. Check that the smooth shank reaches at least 32 mm from the top of the head. |
| M8 locknut | 1 | 13 mm across flats, 8 mm high in the model |
| M3 × 14 countersunk screw | 4 | 90° countersink. Verify 4 mm of effective thread engagement in the motor. |
| M3 × 5 set screw and M3 nut | 1 set | Nut thickness 2.4 mm, 5.5 mm across flats |
| M3 × 10 base screws | 4 | Count these with the base hardware. Four Ø3.5 mm clearance holes on a Ø190 mm bolt circle. |

**Printing.** Place the working face of P01 and the large flat face of P03 against the print bed. Both parts are upside down relative to the STEP assembly. Print P02 and P04 upright as shown in the assembly. Leave the pinion nut pocket open at the top and check how the slicer bridges the small cross hole. Avoid excess material at the tooth roots.

**Check the fit.** Print one bushing with its bore vertical. Remove any lip from the first layer. The bushing should push snugly into P03 by hand. Check that the smooth Ø8 mm shank turns freely inside the seated bushing and the bushing stays still. Adjust the bore or outside diameter on the small print if needed. The 14 mm stack starts 18 mm below the platter surface. Measure the actual screw before assembly to keep threads out of both bores.

1. Mount the motor under P03 with the four countersunk M3 screws. Keep their heads flush with or below the top surface. Check that the screws do not bottom out.
2. Push both printed bushings into P03 from the top. The second should sit flush with the top of P03. Test the shank through both bores together.
3. Insert the M3 nut on edge into P02 and start the set screw from the outside. Slide P02 onto the motor shaft. Place a temporary 1.5 mm shim between the pinion and P03 to set the height. Tighten the screw against the shaft flat if present. Remove the shim and check that the screw stays below the tooth roots.
4. Fit P01 and mesh the teeth. Insert the M8 screw from above. Slide the printed P04 thrust spacer onto the screw below the lower bushing and install the locknut. Keep the screw head flush or recessed. Leave **0.1–0.2 mm of axial play** with the locking ring fully engaged. Check by gently lifting the hub. Avoid preload on the plastic.
5. With power disconnected, connect the platter motor to the lead for M1 on the [arm-mounted HAT](Bras.md). Route it through the S01 side slot with the arm motor lead and low-voltage DC pair. Keep the wires clear of the centre nut as you lower P03 onto its four supports. The Ø8 mm service hole near the edge of P01 gives access to all four M3 base screws. Align the hole with the first screw, then slowly turn the platter a quarter turn between screws. Use the Ø2.6 mm pilot holes in the current S01 or keep the inserts in an earlier housing. Stop tightening as soon as the deck is seated.
6. Fit P05 into its Ø12 mm recess without glue. Print this plug with its wider face on the bed. To remove it, turn an M3 screw a few turns into the Ø2.6 mm pilot hole and pull.
7. Hold a fixed pointer just above the rim and turn P01 slowly through a full revolution. Check for changes in the gap, then repeat against the outer edge. If the rim wobbles or the gears bind, check that the bushings sit squarely and the locknut allows free movement. Test the empty platter first, then add a small, centered weight. Recheck play after the first run. Off-center loading and maximum capacity still need physical testing.

**CAD checks.** All ten solids are valid, with no overlapping volume in the starting position. The gear ratio is 120/20 = 6. The 2D tooth profiles were checked at 361 positions over one full tooth pitch, corresponding to 3° of platter rotation and 18° of pinion rotation in the opposite direction. With the gears centered in their backlash and the axes 70.2 mm apart, the minimum flank gap was 0.136 mm. Check this theoretical unloaded clearance against the tolerances of your printer. The model omits small screws, connectors and cables.
