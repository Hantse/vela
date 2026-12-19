"""Vela • arm-mounted Zero 2 W and HAT. Local hardware envelopes in mm.

At zero elevation the Pi faces outwards (-X). Its CSI end faces the elbow
(-Y), the header runs along the upper edge and the wiring exits towards
the pivot (+Y). Fasten the lid from the beam side before mounting the arm.
"""
# SPDX-License-Identifier: CERN-OHL-S-2.0
import build123d as b
from paliers import FILAMENT, ring

Y, Z = -90, 27
MOUNTS = [(y, z) for y in (-128, -52) for z in (-6, 60)]
PI = [(y, z) for y in (-119, -61) for z in (51.5, 28.5)]
HAT = [(y, z) for y in (-119, -61) for z in (51.5, 2.5)]
PLATE, OUTER = -148, -199
WALL = 2


def block(start, end, y, z, width, height, radius=0):
    body = b.Pos(start, y-width/2, z-height/2)*b.Solid.make_box(end-start, width, height)
    if radius:
        body = body.fillet(radius, body.edges().filter_by(b.Axis.X))
    return body


def bore(start, end, y, z, diameter):
    plane = b.Plane(origin=(start, y, z), z_dir=(1, 0, 0))
    return b.Solid.make_cylinder(diameter/2, end-start, plane)


def plate():
    # Keep both bearing surfaces of the plate flat. Flush heads on the
    # beam side let the PCB screws be fitted before the plate is installed.
    body = block(PLATE, -144, Y, Z, 88, 78, 9)
    tools = [bore(-149, -143, y, z, 3.4) for y, z in MOUNTS + [(-69, 40), (-105, 40)]]
    for y, z in PI:
        tools += [bore(-149, -143, y, z, 2.9),
                  b.Solid.make_cone(0, 3.65, 3.65, b.Plane(origin=(-146.65, y, z), z_dir=(1,0,0)))]
    for y in (-114, -90, -66):
        tools.append(block(-149, -143, y, 7, 18, 24, 4))
    return body.cut(*tools)


def cover():
    shell = block(OUTER, PLATE, Y, Z, 88, 78, 9)
    shell = shell.fillet(3, shell.edges().group_by(b.Axis.X)[0])
    shell = shell.cut(block(OUTER+WALL, PLATE+1, Y, Z, 84, 74, 7))
    # Four corner pillars run down to the print bed. Blind M3 pilots.
    pillars = [bore(OUTER+1, PLATE, y, z, 9) for y, z in MOUNTS]
    shell = shell.fuse(*pillars)
    tools = [bore(PLATE-7, PLATE+1, y, z, 2.6) for y, z in MOUNTS]
    # Open slots accept already terminated wires as the cover slides on.
    tools += [block(-166, -147, -133, 40, 6, 24),
              block(-187, -147, -47, 21, 6, 19)]
    # Lacing holes straddle the harness on the pivot side.
    for z in (7.5, 34.5):
        tools.append(block(-176, -170, -47, z, 6, 3))
    # Slots above and below the driver bank, plus a vent field
    # on the flat outside. Print the lid on its closed (-X) face.
    for y in range(-117, -62, 9):
        tools.append(block(OUTER-1, OUTER+3, y, Z, 4, 38, 1.9))
    for x in range(-192, -157, 8):
        vent = b.Pos(x-2, Y-25.5, Z-41)*b.Solid.make_box(4, 51, 82)
        tools.append(vent.fillet(1.9, vent.edges().filter_by(b.Axis.Z)))
    return shell.cut(*tools)


def pieces():
    pi = block(-155.6, -154, Y, 40, 65, 30, 3).cut(
        *(bore(-156, -153, y, z, 2.75) for y, z in PI))
    hat = block(-169.6, -168, Y, Z, 65, 56, 3).cut(
        *(bore(-170, -167, y, z, 3) for y, z in HAT))
    items = [
        ("B03_Platine_Pi", plate(), "#35444c"),
        ("B04_Capot_Pi", cover(), "#273238"),
        ("RS01_Pi_Zero_2_W", pi, "#347761"),
        ("RS02_GPIO_2x20", block(-168, -155.6, Y, 51.5, 51, 5.1), "#273238"),
        ("RS03_Waveshare_HAT", hat, "#315989"),
        ("RS04_Reserve_composants", block(-188, -169.6, Y, Z, 55, 49), "#66859b"),
    ]
    for i, (y, z) in enumerate(PI):
        code = f"RS{10+i}"
        name = code + "_Entretoise_Pi" + ("_x4" if i == 0 else "")
        items.append((name, ring(code, -154, -148, y=y, z=z, horizontal=True), FILAMENT))
    return items
