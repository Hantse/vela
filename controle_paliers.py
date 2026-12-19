"""Check the printed hardware against the exported STEP, STL files and parts list."""
# SPDX-License-Identifier: CERN-OHL-S-2.0
from collections import Counter
import csv
from math import cos, dist, isclose, radians, sin, sqrt
from pathlib import Path
import struct

import build123d as b
from OCP.BRepAdaptor import BRepAdaptor_Surface

from paliers import GROUPS, OWNER, RINGS

ROOT = Path(__file__).resolve().parent
parts = {p.label.split("_")[0]: p for p in b.import_step(ROOT/"Scanner.step").children}
assert len(parts) == 40


def close(a, b):
    return isclose(a, b, abs_tol=0.0001)


def check(actual, expected, code):
    assert all(close(a, e) for a, e in zip(actual, expected, strict=True)), (code, actual, expected)


def cylinder(code, diameter, center, length, axis=2):
    """Match an actual cylindrical face with the right axis, diameter and end planes."""
    for face in parts[code].faces():
        if face.geom_type != b.GeomType.CYLINDER:
            continue
        surface = BRepAdaptor_Surface(face.wrapped).Cylinder()
        if not close(2*surface.Radius(), diameter):
            continue
        box = face.bounding_box()
        if (close(abs(surface.Axis().Direction().Coord(axis+1)), 1)
                and close(tuple(box.size)[axis], length)
                and all(close(a, e) for a, e in zip(box.center(), center))):
            return
    raise AssertionError((code, diameter, center, length))


def sleeve(code, center):
    od, bore, height, lead = RINGS[OWNER[code]]
    horizontal = code.startswith(("RE", "RS"))
    box = parts[code].bounding_box()
    check(box.center(), center, code)
    check(box.size, (height, od, od) if horizontal else (od, od, height), code)
    for diameter in (od, bore):
        cylinder(code, diameter, center, height-2*lead, 0 if horizontal else 2)


# The old metal-bearing seats must still accept the new bushing pairs.
cylinder("P03", 22.1, (0, 0, -25), 14)
cylinder("E03", 11.1, (-126.475, 0, -30.2), 5.05, 0)
cylinder("E03", 11.1, (-113.525, 0, -30.2), 5.05, 0)
cylinder("E03", 8, (-120, 0, -30.2), 7.9, 0)
check(RINGS["R02"][:3], (22, 8.2, 7), "R02")
check(RINGS["RE02"][:3], (11, 5.2, 5), "RE02")
check(RINGS["RE04"][:3], (7.5, 5.3, 8), "RE04")
sleeve("R02", (0, 0, -21.5))
sleeve("R03", (0, 0, -28.5))
for code, x in [("RE02", -126.5), ("RE04", -120), ("RE03", -113.5), ("RE05", -110)]:
    sleeve(code, (x, 0, -30.2))
sleeve("RE06", (-119.5, 0, 40))
sleeve("RE07", (-124.25, 0, 18))
for code, y, z in (("RS10", -119, 51.5), ("RS11", -119, 28.5),
                   ("RS12", -61, 51.5), ("RS13", -61, 28.5)):
    sleeve(code, (-151, y, z))
    cylinder("B03", 2.9, (-146.6, y, z), 2.8, 0)
    cylinder("RS01", 2.75, (-154.8, y, z), 1.6, 0)
for y in (-69, -105):
    cylinder("B01", 2.6, (-139.5, y, 40), 9, 0)
    cylinder("B03", 3.4, (-146, y, 40), 4, 0)
for y in (-128, -52):
    for z in (-6, 60):
        cylinder("B03", 3.4, (-146, y, z), 4, 0)
        cylinder("B04", 2.6, (-151.5, y, z), 7, 0)
for code, i, j in (("RS14", -1, -1), ("RS15", -1, 1), ("RS16", 1, -1), ("RS17", 1, 1)):
    box = parts[code].bounding_box()
    check(box.center(), (66*i, 58*j, -102.5), code)
    check(box.size, (14, 14, 5), code)
    cylinder("S01", 2.6, (95*i/sqrt(2), 95*j/sqrt(2), -27.5), 7)


# Rotation about X cannot change the X extent of the pod. Include 2.2 mm
# low screw heads on the beam side and the complete fixed gear cover.
moving = ("B03", "B04", "RS01", "RS02", "RS03", "RS04", *GROUPS["RS10"])
right = max(parts[k].bounding_box().max.X for k in moving) + 2.2
left = min(part.bounding_box().min.X for k, part in parts.items()
           if k not in moving and k not in ("B01", "B02", "RB01"))
assert left - right > .79, (left, right)

# The ribbon is in the arm frame. Sample its centreline from the camera
# centre projection around the 22 mm elbow, through a smooth S bend, to
# the nominal CSI edge. Connector insertion and slack are checked by hand.
path = [(0, -254.9), (-115, -254.9)]
for i in range(1, 91):
    a = radians(i)
    path.append((-115 - 22*sin(a), -232.9 - 22*cos(a)))
for i in range(81):
    u = i/80
    path.append((-137 - 19*(3*u*u - 2*u*u*u), -179 + 42*u))
path.append((-156, -122.5))
length = sum(dist(a, b) for a, b in zip(path, path[1:]))
assert 250 < length < 280
for x, y in path:
    if x > -29:
        continue  # open run from ABS housing into B02
    for z in (31, 40, 49):
        for k in (("B02",) if y < -200 else ("B01", "B03", "B04")):
            assert not parts[k].is_inside((x, y, z)), (k, x, y, z)
# Nominal openings for the motor leads and DC pair. No cable or plug
# flexibility is assumed by these two checks.
angle = radians(212.75)
for s in (-7.5, 0, 7.5):
    for z in (-84, -75, -66):
        assert not parts["S01"].is_inside((100*cos(angle)-s*sin(angle), 100*sin(angle)+s*cos(angle), z))
for x in (-186, -172, -149):
    for z in (12, 21, 30):
        assert not parts["B04"].is_inside((x, -47, z))
print(f"Pod X clearance {left-right:.2f} mm, nominal CSI centreline {length:.1f} mm")


def verify_mesh(file):
    """Binary STL. Each edge must be used twice with opposite winding."""
    data = file.read_bytes()
    n, = struct.unpack_from("<I", data, 80)
    assert len(data) == 84 + 50*n and n > 0, file
    edges = Counter()
    volume6 = 0.
    heights = []
    for tri in struct.iter_unpack("<12x9f2x", data[84:]):
        a, b, c = tri[:3], tri[3:6], tri[6:]
        heights.extend((a[2], b[2], c[2]))
        edges.update(((a, b), (b, c), (c, a)))
        volume6 += (a[0]*(b[1]*c[2]-b[2]*c[1]) + a[1]*(b[2]*c[0]-b[0]*c[2])
                    + a[2]*(b[0]*c[1]-b[1]*c[0]))
    assert all(a != b and count == edges[b, a] == 1 for (a, b), count in edges.items()), file
    assert close(min(heights), 0) and volume6 > 0, file
    code = file.stem.split("_")[0]
    assert isclose(volume6/6, parts[code].volume, rel_tol=.005), file
    if code in GROUPS:
        assert close(max(heights), 5 if code == "RS14" else RINGS[code][2]), file


files = sorted((ROOT/"STL").glob("*.stl"))
assert len(files) == 23 and len(OWNER) == 16
assert {p.stem for p in files if p.stem.startswith("R")} == {parts[k].label for k in GROUPS}
for file in files:
    verify_mesh(file)
with (ROOT/"Nomenclature.csv").open(encoding="utf-8-sig", newline="") as stream:
    printed = {row["Dimensions or reference"].split()[0]: int(row["Qty"])
               for row in csv.DictReader(stream, delimiter=";") if row["Part"].startswith("Printed ")}
assert printed == {k: len(ids) for k, ids in GROUPS.items()}
print("Checked STEP fits, all 23 closed meshes and 16 printed hardware instances.")
