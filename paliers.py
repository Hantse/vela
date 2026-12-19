"""Vela • replaceable printed journal bushings and small hardware, in mm.

The E03 and P03 seats and all gear centre distances are retained. The M5
and M8 screws are the smooth journals. Bore clearance is diametral.
"""
# SPDX-License-Identifier: CERN-OHL-S-2.0
from math import isclose
import build123d as b

# The first instance supplies the single print file for each group.
GROUPS = {
    "R02":  ("R02", "R03"),
    "RE02": ("RE02", "RE03"),
    "RE04": ("RE04",),
    "RE05": ("RE05",),
    "RE06": ("RE06",),
    "RE07": ("RE07",),
    "RS10": ("RS10", "RS11", "RS12", "RS13"),
    "RS14": ("RS14", "RS15", "RS16", "RS17"),
}
OWNER = {part: master for master, parts in GROUPS.items() for part in parts}
FILAMENT = "#d2984b"
FLEX = "#76594c"
PAD = "#3e4549"

# Outside diameter, bore, height, 45 degree lead. Tune fits on test prints.
M5_BORE, M8_BORE = 5.20, 8.20
RINGS = {
    "R02":  (22.0, M8_BORE, 7.0, .30),
    "RE02": (11.0, M5_BORE, 5.0, .25),
    "RE04": (7.5, 5.3, 8.0, .12),
    "RE05": (9.0, 5.3, 2.0, .15),
    "RE06": (26.0, 8.5, 3.0, 0),
    "RE07": (6.0, 4.2, 12.5, 0),
    "RS10": (5.5, 2.9, 6.0, .15),
}
FOOT_X, FOOT_Y = 66., 58.
FEET = tuple((x,y) for x in (-FOOT_X,FOOT_X) for y in (-FOOT_Y,FOOT_Y))


def ring(code, start, end, x=0, y=0, z=0, *, horizontal=False):
    """Place a local +Z ring by its two end planes and journal centre."""
    od, bore, h, lead = RINGS[OWNER[code]]
    assert isclose(end - start, h, abs_tol=1e-7)
    body = b.Solid.make_cylinder(od/2, h)
    body = body.cut(b.Solid.make_cylinder(bore/2, h+2, b.Plane(origin=(0,0,-1))))
    if lead:
        edges = [e for e in body.edges() if e.geom_type == b.GeomType.CIRCLE]
        body = body.chamfer(lead, None, edges)
    # Horizontal datum is the outboard (-X) face of the sleeve.
    origin = (start,y,z) if horizontal else (x,y,start)
    datum = b.Plane(origin=origin, z_dir=(1,0,0) if horizontal else (0,0,1))
    return datum.location * body


def foot(x, y, base):
    """Full Ø14 adhesive face at the housing. Print this face down."""
    pad = b.Solid.make_cylinder(7, 5)
    pad = pad.chamfer(.65, None, pad.edges().group_by(b.Axis.Z)[0])
    return b.Pos(x, y, base-5)*pad
