"""Build the English A4 manual from Visite.html and the STL filenames.

Run python docs/assembly_guide.py after visite.py. Requires Node 18 or later
and Python packages numpy, pillow and reportlab. No browser, GPU or CAD kernel.
"""
# SPDX-License-Identifier: GPL-3.0-only
# Fabrication drawings and geometry: CERN-OHL-S-2.0
import base64
import csv
import json
import math
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/vela-assembly.pdf"
SITE = "https://hantse.github.io/vela/"
INK, MAIN, SUB, HOT = "#182927", "#303f3c", "#51605e", "#c54514"
PANEL, LIGHT, LINE, WHITE = "#eef1ef", "#f7f7f3", "#ccd3d0", "#ffffff"
ORANGE, GREY, STEEL = "#ff8945", "#c4d2d3", "#85999e"
W, H = A4
DX, DY, DZ = np.eye(3)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
TOP = (0, -.01, 1)
SIDE = (-1, -.02, .02)
ISO = (-1, -1.35, 1.15)
FONT = "Helvetica"
BOLD = "Helvetica-Bold"
MONO = "Courier-Bold"
STLS = sorted((ROOT / "STL").glob("*.stl"))
MESH = {}
COLOR = {}


def load():
    text = (ROOT / "Visite.html").read_text(encoding="utf-8")
    start = text.index("[", text.index("for(const {name,color,xyz,indices} of "))
    data = json.JSONDecoder().raw_decode(text, start)[0]
    for part in data:
        name = part["name"].split("_")[0]
        MESH[name] = np.frombuffer(base64.b64decode(part["xyz"]), "<f4").reshape(-1, 3)
        COLOR[name] = part["color"]
    assert {file.stem.split("_")[0] for file in STLS} == {k for k in MESH if k[0] != "R"}
    assert len(STLS) == 13 and len(MESH) == 34


def rgb(color):
    return list(bytes.fromhex(color[1:]))


def rect(x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, H-y-h, w, h, stroke=0, fill=1)


def text(x, y, s, size=11, font=FONT, color=INK, align=0, limit=None):
    if limit is not None and c.stringWidth(s, font, size) > limit:
        raise ValueError(f"{s!r} too long for {limit} pt")
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    [c.drawString, c.drawCentredString, c.drawRightString][align](x, H-y, s)


def para(x, y, w, s, size=11, leading=14, color=MAIN, max_lines=3):
    lines = []
    for word in s.split():
        if lines and c.stringWidth(lines[-1]+" "+word, FONT, size) <= w:
            lines[-1] += " "+word
        else:
            lines.append(word)
    if len(lines) > max_lines:
        raise ValueError(f"{s!r} needs {len(lines)} lines in {w} pt")
    for i, line in enumerate(lines):
        text(x, y+i*leading, line, size, FONT, color, limit=w)


def logo(x, y, width, color=INK):
    svg = (ROOT / "docs/logo/vela-gravure.svg").read_text(encoding="utf-8")
    c.saveState()
    c.translate(x, H-y)
    c.scale(width/324, -width/324)
    c.setFillColor(HexColor(color))
    for cx, cy, r in re.findall(r'cx="([\d.]+)" cy="([\d.]+)" r="([\d.]+)"', svg):
        c.circle(float(cx), float(cy), float(r), stroke=0, fill=1)
    for outline in re.findall(r' d="(.*?)"', svg):
        path = c.beginPath()
        for polygon in outline.split("Z"):
            if not polygon:
                continue
            points = np.fromstring(polygon[1:], sep=" ").reshape(-1, 2)
            path.moveTo(*points[0])
            for point in points[1:]:
                path.lineTo(*point)
            path.close()
        c.drawPath(path, fillMode=0, fill=1, stroke=0)
    c.restoreState()


def line(points, color, width, dashed=False):
    c.saveState()
    if dashed:
        c.setDash(4, 3)
    c.setLineCap(1)
    c.setLineJoin(1)
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    p = c.beginPath()
    p.moveTo(points[0][0], H-points[0][1])
    for x, y in points[1:]:
        p.lineTo(x, H-y)
    c.drawPath(p)
    c.restoreState()


def arrow(points, dashed=False):
    direction = np.subtract(points[-1], points[-2])
    size = min(9, np.linalg.norm(direction)*.36)
    d = direction / np.linalg.norm(direction)
    v = np.array((-d[1], d[0]))
    end = points[-1] - size*d
    head = [end+size*.46*v, points[-1], end-size*.46*v]
    for color, lw in [(WHITE, 5.2), (HOT, 2.4)]:
        line(points[:-1]+[end+size*.74*d], color, lw, dashed)
        line(head, color, lw)


def dot(x, y, number, dark=INK):
    c.setStrokeColor(HexColor(WHITE))
    c.setLineWidth(1.3)
    c.setFillColor(HexColor(dark))
    c.circle(x, H-y, 10, stroke=1, fill=1)
    text(x, y+3.4, str(number), 10, BOLD, WHITE, 1)


def badge(x, y, label, bg=INK, fg=WHITE):
    rect(x, y, c.stringWidth(label, MONO, 9.5)+18, 19, bg)
    text(x+9, y+12.6, label, 9.5, MONO, fg)


def link(x, y, url, title, size=10, color=HOT, align=0):
    text(x, y, title, size, BOLD, color, align)
    width = c.stringWidth(title, BOLD, size)
    left = x-align*width/2
    c.linkURL(url, (left, H-y-4, left+width, H-y+size+2), relative=0)


def axis(camera):
    a = np.array(camera, dtype=float)
    a /= np.linalg.norm(a)
    u = np.cross(DZ, a)
    u /= np.linalg.norm(u)
    return np.array([u, np.cross(a, u), a])


def ring(center, direction, length, radius, hole=0, sides=32, radius2=None):
    """Schematic purchased hardware shown in the gaps left by the CAD model."""
    center, d = np.array(center), np.array(direction, dtype=float)
    u = np.roll(d, 1)
    v = np.cross(d, u)
    vertices, faces = [], []
    for r, sign in ((radius, -1), (radius2 or radius, 1), (hole, 1), (hole, -1)):
        for i in range(sides):
            angle = 2*math.pi*i/sides
            vertices.append(center+d*(sign*length/2)+r*(math.cos(angle)*u+math.sin(angle)*v))
    for j in range(4):
        for i in range(sides):
            a = j*sides+i
            b = j*sides+(i+1) % sides
            e, f = (a+sides) % len(vertices), (b+sides) % len(vertices)
            faces.extend([a, b, e, e, b, f])
    return np.array(vertices).ravel().round(5).tolist(), faces


def screw(base, direction, diameter, length, countersunk=False, head=None):
    """Represent a screw by its bearing face, with +axis pointing toward the head."""
    p, d, r = np.array(base), np.array(direction), diameter/2
    h = head or diameter
    return [ring(p-d*length/2, d, length, r),
            ring(p+d*h/2, d, h, r if countersunk else 1.85*r, r*.4, radius2=1.85*r)]


def diagram(keys, new="", camera=ISO, shift=None, center=None, span=None,
            hardware=(), arrows=(), marks=(), cable=(), cover=False):
    return locals()


def render(view, box, bg=PANEL, factor=3):
    x, y, w, h = box
    basis = axis(view["camera"])
    rows, shapes = [], []
    for key in view["keys"].split():
        offset = (view["shift"] or {}).get(key, (0, 0, 0))
        color = COLOR[key] if view["cover"] else (
            ORANGE if key in view["new"].split() else STEEL if key.startswith("R") else GREY)
        rows.append((key, list(offset), rgb(color)))
        shapes.append(MESH[key]+offset)
    for mesh in view["hardware"]:
        rows.append((mesh, [0, 0, 0], rgb(ORANGE)))
        shapes.append(np.array(mesh[0]).reshape(-1, 3))
    if view["center"] is None:
        coords = np.vstack(shapes) @ basis[:2].T
        origin = (coords.max(0)+coords.min(0))/2
        scale = .87*min(np.array([w, h])/np.ptp(coords, axis=0))
    else:
        origin = basis[:2] @ np.asarray(view["center"])
        scale = w/view["span"]
    width, height = round(w*factor), round(h*factor)
    request = dict(width=width, height=height, parts=rows, basis=basis.tolist(),
                   origin=origin.tolist(), scale=scale*factor, bg=rgb(bg))
    renderer.stdin.write((json.dumps(request)+"\n").encode())
    renderer.stdin.flush()
    image = Image.frombytes("RGB", (width, height), renderer.stdout.read(width*height*3))
    image = image.resize((round(w*2), round(h*2)), Image.Resampling.LANCZOS)
    c.drawImage(ImageReader(image), x, H-y-h, w, h)

    def xy(p):
        return [x+w/2, y+h/2]+(basis[:2] @ p-origin)*[scale, -scale]

    if view["cable"]:
        arrow([xy(point) for point in view["cable"]], dashed=True)
    for a, b in view["arrows"]:
        arrow([xy(a), xy(b)])
    for n, (point, dx, dy) in enumerate(view["marks"], 1):
        p = xy(point)
        q = p+[dx, dy]
        if not (x+10 <= q[0] <= x+w-10 and y+10 <= q[1] <= y+h-10):
            print("Check marker", c.getPageNumber(), n, q)
        line([p, q], WHITE, 3.5)
        line([p, q], INK, 1.15)
        dot(*q, n)


def page(label, title):
    key = f"p{c.getPageNumber()}"
    c.bookmarkPage(key)
    c.addOutlineEntry(title, key)
    logo(33, 25, 68)
    text(120, 41, "ASSEMBLY   /   "+label.upper(), 10, MONO, SUB)
    text(W-33, 41, f"{c.getPageNumber():02d}", 11, MONO, INK, 2)
    rect(33, 58, W-66, .7, LINE)
    rect(33, 787, W-66, .7, LINE)
    text(33, 808, "VELA   /   DIGITAL PROTOTYPE", 9.5, MONO, SUB)
    link(W-33, 808, SITE+"docs/assembly/", "hantse.github.io/vela/docs/assembly/", align=2)


def cover():
    c.bookmarkPage("start")
    c.addOutlineEntry("Build Vela", "start")
    logo(34, 34, 104)
    text(W-33, 55, "OPEN HARDWARE   /   Ø210 MM", 11, MONO, SUB, 2)
    text(33, 140, "Build Vela", 63, BOLD)
    rect(35, 162, 38, 4, HOT)
    text(86, 169, "A turntable scanner for photogrammetry", 18, FONT, MAIN)
    render(diagram(" ".join(MESH), camera=(-1.6, .7, 1.05), cover=True),
           (0, 192, W, 401), LIGHT)
    badge(33, 214, "ASSEMBLY MANUAL")
    text(33, 636, "Read before printing", 21, BOLD)
    para(33, 666, 518, "Vela is a digital prototype. Its physical assembly, brake torque, clearances under load and cable travel still need testing. Measure the components in your hands. Begin with fit samples. Keep the arm supported and disconnect power before changing hardware.", 12, 16, MAIN, 4)
    rect(33, 743, W-66, .7, LINE)
    link(33, 770, SITE, "3D model and parts list")
    link(W-33, 770, "https://github.com/Hantse/vela", "Source files on GitHub", align=2)
    text(33, 808, "© 2026 Vela contributors    /    CERN-OHL-S-2.0    /    Dimensions in mm    /    Illustrations not to scale", 10, FONT, SUB)
    c.showPage()


def inventory():
    page("Before you begin", "Print checklist")
    text(33, 105, "Print checklist", 31, BOLD)
    link(W-33, 103, SITE+"#pieces", "Get the 13 STL files", align=2)
    para(33, 134, 520, "Print one of each at 100% in the supplied orientation. Try PETG, four walls and 0.16 or 0.20 mm layers. Inspect bridges, channels and cross holes in your slicer.", 11.6, 15)
    for i, label in enumerate(["Housing", "Side plate", "Arm pinion", "Compound gear", "Sector", "Gear cover",
                                "Arm beam", "Elbow", "Platter", "Pinion", "Deck", "Thrust spacer", "Access plug"]):
        key = "S01 E01 E02 E03 E04 E05 B01 B02 P01 P02 P03 P04 P05".split()[i]
        x, y = 33+i % 3*179, 173+i//3*101
        camera = (-1, -.65, .5) if key.startswith("E") else (1, -.6, 1)
        if key == "B02":
            camera = (-.29, -1, 1.2)
        if key == "P01":
            camera = (1, -.6, -1.3)
        render(diagram(key, key, camera), (x, y, 170, 68), LIGHT, 2)
        text(x, y+84, key, 10.5, MONO, HOT)
        text(x+28, y+84, label, 11, BOLD)
    rect(212, 577, 349, 92, PANEL)
    text(226, 600, "HOW TO READ THE STEPS", 10, MONO)
    rect(226, 616, 14, 14, ORANGE)
    text(248, 627, "Add or adjust now", 10.5, BOLD)
    rect(385, 616, 14, 14, STEEL)
    text(407, 627, "Already fitted", 10.5, BOLD)
    text(226, 653, "Dashed arrows trace the ribbon through hidden channels.", 10.5)
    text(33, 699, "Gather the hardware", 17, BOLD)
    para(33, 719, 524, "Check the bill of materials. Small hardware is schematic and some items are omitted for clarity. Electronics are clearance models. Labels on your actual boards take priority.", 11, 14)
    link(33, 764, SITE+"#components", "Components and quantities")
    link(W-33, 764, SITE+"Nomenclature.csv", "Download bill of materials (CSV)", align=2)
    c.showPage()


def step(group, title, parts, main, actions, detail, note, check):
    index = c.getPageNumber()-2
    page(group, f"{index:02d}   {title}")
    rect(33, 78, 57, 48, INK)
    rect(33, 78, 4, 48, HOT)
    text(63, 112, f"{index:02d}", 29, BOLD, WHITE, 1)
    text(104, 112, title, 26, BOLD, limit=460)
    items = parts.split("|")
    gap = (W-66)/len(items)
    for i, item in enumerate(items):
        x = 33+i*gap
        if i:
            rect(x, 147, .6, 45, LINE)
        code, name = (part.strip() for part in item.rsplit("/", 1))
        pt = x+gap/2
        text(pt, 164, code, 12, BOLD, HOT, 1, gap-5)
        text(pt, 182, name, 10.5, FONT, MAIN, 1, gap-5)
    if callable(main):
        main()
    else:
        render(main, (33, 204, W-66, 308))
    for i, action in enumerate(actions):
        y = 546+i*77
        dot(44, y-4, i+1)
        heading, body = action.split("|")
        text(63, y, heading, 13.5, BOLD, limit=290)
        para(63, y+18, 289, body, 11.3, 14, MAIN)
    render(detail, (370, 535, W-403, 124), LIGHT)
    rect(370, 659, W-403, 19, INK)
    text(379, 672, note.upper(), 9.5, MONO, WHITE, limit=175)
    rect(370, 694, 3, 65, HOT)
    para(383, 705, 178, check, 10.7, 13.3, MAIN, 5)
    c.showPage()


def fix(x, y, z, direction, size, length, head=None):
    return screw((x, y, z), direction, size, length, head=head)


def group_view(keys, focus, camera, center, span, **kw):
    return diagram(keys, focus, camera, center=center, span=span, **kw)


def manual():
    cover()
    inventory()
    d, close = diagram, group_view
    group = "Base and drive"
    step(group, "Test the two gears",
         "1 × E02/20-tooth pinion|1 × E03/60 + 20 teeth|2 × NEMA 17/Check both motors|1 × 685ZZ/Bearing sample",
         d("E02 E03", "E02 E03", (-1, -.62, .32),
           marks=[((-119, 0, -70.4), -48, -5), ((-119, 0, -60), 62, -6), ((-129, 0, -30.2), -48, -28)]),
         ["Measure both shafts|Check Ø5 shafts projecting 20–22 mm, Ø22 × 2 bosses, 31 × 31 hole spacing and 42.3 × 42.3 × 23 bodies. Check connector clearance.",
          "Try a dry mesh|Print E02 and E03 first. Test on parallel axes 40.2 mm apart. Turn slowly. Clear any flared edges and adjust print flow if the teeth bind.",
          "Test bearing and insert fits|Check the 685ZZ seats in E03. Test a 608ZZ and a heat-set insert on scrap before printing the deck or base."],
         close("RE01", "RE01", (-.6, -1, .6), (-100, 0, -70), 72),
         "Motor envelope", "Check thread depths on both motors. Test each shaft and M3 nut pocket before fitting the gears.")
    v = 95/math.sqrt(2)
    bosses = [(x, y) for x in (-v, v) for y in (-v, v)]
    step(group, "Prepare the housing",
         "1 × S01/Housing|4 × M3/Heat-set inserts|4 × feet/At least 4 mm high",
         d("S01", camera=(-.45, -1, 1.65),
           hardware=[ring((x,y,-6), Z, 6, 2.45, 1.5) for x,y in bosses],
           arrows=[((x,y,-11), (x,y,-24)) for x,y in bosses]),
         ["Match the inserts|Measure the insert body and length. S01 has four Ø4.1 pilot holes, 7 mm deep, in the tall posts around the rim.",
          "Seat all four inserts|Support the housing and set each insert square to its post. Follow the insert maker’s method. Let the plastic cool before checking the fit.",
          "Attach the feet underneath|Place four feet on flat, solid areas. Keep the Pi mounting holes clear. Allow space for screw heads under the housing."],
         d("S01", camera=(.4, -1, -1.7), hardware=[ring((x,y,-103), Z, 5, 7.5) for x in (-55,55) for y in (-55,55)]),
         "Suggested foot layout", "Keep each insert flush. The deck must rest on all four posts without rocking.")
    motor = "E01 RE01"
    arm_bolts = sum([fix(-131, y, z, -DX, 3, 10) for y in (-15.5, 15.5) for z in (-85.9,-54.9)], [])
    step(group, "Fit the arm motor",
         "1 × E01/Side plate|1 × RE01/Arm motor|4 × M3 × 10/Socket heads",
         d(motor, "RE01", (-.47,-1,.4), shift={"RE01":(55,0,0)}, hardware=arm_bolts,
           arrows=[((-68,0,-70.4),(-99,0,-70.4)),((-120,-15.5,-54.9),(-108,-15.5,-54.9))]),
         ["Orient the plate|Stand E01 with the narrow neck up. The flat face with recessed screw holes faces away from the housing.",
          "Seat the locating boss|Feed the shaft through the large central opening from the inside. The motor body fits in the square pocket. Leave the pinion off.",
          "Tighten diagonally|Insert four M3 screws from outside. Verify about 4.7 mm thread engagement. Shorten the screws if they would bottom out."],
         close(motor, "RE01", (-1,-.38,.22), (-109,0,-70.4), 80),
         "Shaft faces out", "Socket heads must sit flush or lower. Check that the lead can reach the driver without crossing the shaft.")
    base = "S01 "+motor
    step(group, "Attach the side plate",
         "1 × S01/Housing|1 × E01/Motor fitted|2 × M4 × 25/Upper screws|2 × M4/Locknuts",
         d(base, motor, (-.55,-1,.63), shift={k:(-59,0,0) for k in motor.split()},
           hardware=sum([fix(-196,y,-37,-DX,4,25) for y in (-31,31)],[]),
           arrows=[((-136,0,-70), (-97,0,-70)),((-170,-31,-37),(-157,-31,-37))]),
         ["Guide the motor into S01|Pass the motor through the square side opening. Route the lead inside and keep it clear of the joint.",
          "Fit the upper pair only|Use the two upper M4 × 25 screws from outside. Hold a locknut on each screw inside the wall. Seat the plate evenly.",
          "Keep both lower holes free|The longer screws for the gear cover will use these holes. Keep power disconnected during assembly."],
         close(motor, "", SIDE, (-108,0,-56), 121, hardware=sum([fix(-104,y,-37,-DX,4,25) for y in (-31,31)],[])),
         "Upper screws only", "Recheck the motor lead. Both lower counterbores must remain accessible.")


    group = "Control electronics"
    pillars = "RS10 RS11 RS12 RS13"
    pi = "RS01 RS02 "+pillars
    pins = "RS03"
    stack = pi+" "+pins
    step(group, "Seat the Raspberry Pi",
         "1 × Pi Zero 2 W/2 × 20 header + SD|4 × M2.5/6 mm spacers|4 × M2.5 × 7/From below|4 × M2.5 × 4/From above",
         d(pi, "RS01 RS02", (.2,-1,.58), shift={"RS01":(0,0,14),"RS02":(0,0,14)},
           hardware=sum([fix(x,y,z,Z,2.5,4) if z>-75 else fix(x,y,z,-DZ,2.5,7)
                         for x in (-29,29) for y in (-24.5,-1.5) for z in (-65,-107)], []),
           arrows=[((x,-24.5,-76),(x,-24.5,-89)) for x in (-29,29)]),
         ["Prepare the Pi|Leave power disconnected. Install the microSD and check the soldered 40-pin header. Identify the camera connector at the short edge.",
          "Secure the spacers|Fit four 6 mm insulating spacers inside S01. Feed the 7 mm screws through the floor from below. Check 3 mm engagement.",
          "Point CSI toward the arm motor|Fit the Pi to the spacers using four 4 mm screws. Check 2.4 mm engagement and leave the camera socket accessible."],
         close(base+" "+pi, "RS01", TOP, (0,-11,-95), 255),
         "Floor position", "The housing floor lies between each lower screw head and spacer. The exploded view omits it for clarity.")
    step(group, "Fit the dual driver",
         "1 × HAT 15669/Original Waveshare|2 × 2.2 kOhm/Check nENBL pull-ups|1 × jack/Rear DC input",
         d(stack, pins, (.55,-1,.52), shift={"RS03":(0,0,28)},
           arrows=[((x,-24.5,-50),(x,-24.5,-76)) for x in (-21,21)]),
         ["Check the board revision|Use the original HAT with two DRV8825 drivers. If the board differs, check the pin map and every clearance before continuing.",
          "Check the enable lines|Follow the wiring checks on the next page. Prepare both nENBL pull-ups before covering the GPIO header. Keep power off.",
          "Align all 40 pins|Match pin 1 on each board. Press straight down without shifting the connector by a row. Check clearance for the camera ribbon."],
         close("S01 "+stack, pins, (.3,-1,1.8), (0,0,-80), 209),
         "Board footprint", "Install the jack in the rear Ø12.6 hole. Inspect the connector labels on your HAT. CAD shows only board outlines.")
    wiring()
    group = "Arm reduction"
    gear = motor+" E02"
    step(group, "Lock the arm pinion",
         "1 × E02/20 teeth|1 × M3 nut/2.4 mm thick|1 × M3 × 5/Set screw|1 mm/Temporary shim",
         close(gear, "E02", (-.66,-1,.34), (-119,0,-70.4), 108,
               shift={"E02":(-28,0,0)}, arrows=[((-137,0,-70.4),(-122,0,-70.4))]),
         ["Load the nut first|With power off, slide an M3 nut edgewise into E02. Start the set screw through the side hole. Keep the shaft bore clear.",
          "Set a 1 mm gap|Slide E02 onto the Ø5 shaft. Place a 1 mm temporary shim between the pinion and the outside face of E01.",
          "Secure and remove the shim|Tighten against the shaft flat if present. Check shaft engagement. Keep the set screw below the tooth roots."],
         d("E02", "E02", (1,-.38,.73)),
         "Nut pocket on E02", "Support the housing. The pinion must clear the plate through a full turn. Remove all temporary shims.")
    double = "E03 RE02 RE03 RE04"
    step(group, "Build the compound gear",
         "1 × E03/60 and 20 teeth|2 × 685ZZ/5 × 11 × 5 bearings|1 × RE04/8 mm metal sleeve",
         d(double, "RE02 RE03 RE04", (-.38,-1,.35), shift={"RE02":(-38,0,0),"RE03":(34,0,0),"RE04":(-25,0,0)},
           arrows=[((-80,0,-30.2),(-110,0,-30.2)),((-140,0,-30.2),(-129,0,-30.2))]),
         ["Start on the large face|Seat one 685ZZ in the recess on the 60-tooth side. Apply force to the outer race only. Keep the bearing square.",
          "Insert the 8 mm sleeve|Feed RE04 into the opposite opening until it rests against the first bearing’s inner race. Align the bores with a smooth Ø5 guide.",
          "Fit the second bearing|Seat it on the 20-tooth side. Check that the sleeve stays between the inner races. Both bearings should sit flush."],
         close(double, "RE02", (-1,-.55,.65), (-128,0,-30.2), 39),
         "Small gear faces out", "RE04 is the 8 mm sleeve inside the gear. Keep the separate 2 mm spacer RE05 for the next step.")
    train = gear+" "+double+" RE05"
    step(group, "Install the gear axle",
         "1 × M5 × 50/Axle or screw|1 × M5/Thin washer|1 × RE05/2 mm spacer|1 × M5/Locknut",
         close(train, double+" RE05", (-.44,-1,.54), (-147,0,-37), 192,
               shift={**{k:(-35,0,0) for k in double.split()}, "RE05":(-13,0,0)},
               hardware=fix(-230,0,-30.2,-DX,5,50)+[ring((-172,0,-30.2), X, 1, 4, 2.6)],
               arrows=[((-140,0,-30.2),(-126,0,-30.2)),((-175,0,-30.2),(-164,0,-30.2))]),
         ["Prepare the axle|Slide a narrow washer under the M5 head. Pass the smooth Ø5 seat through the bearings, entering at the small gear.",
          "Add RE05|Place the 2 mm spacer on the axle between E03 and E01. Feed the axle through the plate and housing. Mesh E03 with E02.",
          "Fit the inner locknut|Keep the washer on the inner race only. Remove excess play without binding the bearings. Check full nut engagement."],
         close(train, "E03", SIDE, (-120,0,-51), 133),
         "20 to 60 teeth", "The 60-tooth wheel engages the motor pinion. Its smaller wheel remains outside to drive the arm sector.")
    group = "Camera arm"
    beam = "B01 B02"
    route = [(-29,-254.9,40),(-115,-254.9,40)]
    route.extend([(-115-22*math.sin(a),-232.9-22*math.cos(a),40) for a in np.linspace(.15, math.pi/2, 10)])
    route += [(-137,-200,40),(-137,-70.5,40),(-167,-70.5,40)]
    step(group, "Thread the camera ribbon",
         "1 × B02/Elbow|1 × B01/Beam|1 × CSI cable/22 to 15 contacts|1 × test strip/Ribbon width",
         d(beam, beam, (-1,-.17,1.8), cable=route),
         ["Test the path|Deburr the 9.5 × 21 channel. Pass a test strip around the bend and through both parts. Check contact orientation at both ends.",
          "Feed the narrow end|Enter B02 beside the camera mount and guide the ribbon around the 22 mm bend radius. Continue into B01. Avoid creases.",
          "Exit the beam|Bring the ribbon out of the side window 55–86 mm from the pivot. Leave slack outside and protect both loose ends."],
         close("B01", "B01", (-1,-.1,.35), (-137,-70,40), 74, cable=route[-2:]),
         "Outer side window", "Allow about 300 mm from camera to window. Measure the full cable run on your build, including the moving loop.")
    step(group, "Join the arm halves",
         "2 × M3 × 16/Flange screws|4 × M3/Flat washers|2 × M3/Locknuts",
         close(beam, "B02", (-.39,-1,.57), (-137,-212,40), 125,
               shift={"B02":(0,-29,0)}, arrows=[((x,-227,40),(x,-201,40)) for x in (-149,-125)]),
         ["Align the flat faces|Support both halves. Check the ribbon lies in the channel as you bring the two flanges together. Keep the cable off the joint faces.",
          "Fit the screw pairs|Place a washer under each screw head. Pass each M3 × 16 through the aligned holes. Fit a washer and locknut on the opposite side.",
          "Tighten gradually|Alternate sides so the flanges close evenly. Keep the printed ears intact. Check that the ribbon still has room to slide."],
         close(beam, "", (1,.56,.64), (-137,-200,40), 71,
               hardware=sum([fix(x,-194,40,DY,3,16) for x in (-149,-125)], [])),
         "24 mm hole spacing", "Verify that both screws extend through the locking ring. Use only enough torque to seat the parts.")
    arm = "B01 E04"
    step(group, "Fasten the sector",
         "1 × E04/Toothed sector|2 × M4 × 30/Low-profile heads|2 × M4/Washers|2 × M4/Locknuts",
         close(arm, "E04", (.74,-1,.54), (-110,-15,21), 201,
               shift={"E04":(35,0,0)}, hardware=sum([fix(-49,y,40,DX,4,30,2.2) for y in (-21,-40)], []),
               arrows=[((-97,y,40),(-130,y,40)) for y in (-21,-40)]),
         ["Show the inner face|Turn the supported arm so the side opposite the cable window faces you. Match the large pivot bores on B01 and E04.",
          "Pass the screws from E04|Use the two holes 21 and 40 mm from the pivot. The low heads face the side plate E01 when installed. Maximum head height is 2.2 mm.",
          "Secure from the outside|Fit washers and locknuts on the exposed B01 side. Tighten evenly. Keep the large M8 pivot hole free."],
         close(arm, "E04", SIDE, (-137,-17,40), 88,
               hardware=[ring((-148,y,40), X, 5, 4, 2.1, 6) for y in (-21,-40)]),
         "Outer nut side", "The teeth point down toward E03. Check head and thread clearance over the entire 45° travel.")
    pivot = train+" "+arm+" RE06"
    step(group, "Assemble the pivot",
         "1 × M8 × 55/Smooth pivot seat|2 × M8/Wide washers|1 × RE06/Friction washer|1 × M8/Locknut",
         close(pivot, arm+" RE06", (-.34,-1,.5), (-175,0,40), 211,
               shift={"B01":(-44,0,0),"E04":(-44,0,0),"RE06":(-23,0,0)},
               hardware=fix(-257,0,40,-DX,8,55)+[ring((-195,0,40), X, 2, 11, 4.3),
                 ring((-95,0,40), X, 2, 11, 4.3),ring((-80,0,40), X, 8, 7.5, 4.2, 6)],
               arrows=[((-161,0,40),(-145,0,40)),((-135,0,40),(-117,0,40))]),
         ["Support the arm horizontally|Block the arm at 0°. From the outside, feed the M8 screw through a wide washer, B01 and E04.",
          "Insert the brake washer|Slip the Ø26 × 3 friction washer RE06 between E04 and E01. Mesh the sector teeth with the small wheel on E03.",
          "Close the stack|Pass the axle through E01. Fit the second wide washer and locknut inside. Keep the support in place while adjusting friction."],
         close(pivot, "RE06", (-.09,1,.05), (-123,0,40), 51),
         "3 mm friction washer", "The second drive stage engages the sector at 0°. Combined reduction is 18:1. The gears can be back-driven.")
    guide = pivot+" RE07"
    step(group, "Fit the travel stop",
         "1 × RE07/Ø6 × 12.5 sleeve|1 × M4 × 35/Head Ø8 max|1 × M4/Locknut",
         close(guide, "RE07", (-.88,-1,.16), (-153,3,18), 144, shift={"RE07":(-26,0,0)},
               hardware=fix(-211,0,18,-DX,4,35), arrows=[((-143,0,18),(-130,0,18))]),
         ["Locate the slot|Support the arm at 0°. Find the curved slot below the pivot in E04. Line up the lower end with the Ø4.5 hole in E01.",
          "Slide in RE07|Seat the smooth sleeve against E01. Pass the M4 × 35 from outside through the sleeve and side plate. Fit the locknut inside.",
          "Check the restraint|Clamp the sleeve to E01. Leave E04 free to slide around it. Check for rubbing at the screw head and sector."],
         close(guide, "RE07", SIDE, (-127,9,22), 52),
         "Sleeve in the slot", "The slot limits travel mechanically. Vela has no home sensor. Never drive into the stops to set zero.")
    step(group, "Check the brake",
         "1 × support/Under the camera end|1 × dummy load/Match camera mass|Power off/No motor torque",
         d(guide+" B02", "RE06", (-1,-.37,.36),
           marks=[((-10,-260,40),-9,48),((-144,0,40),19,-32),((-125,0,-29),63,30)]),
         ["Set a catch under the arm|Keep the camera off. Secure a dummy load matching the camera and its fasteners at the mounting plate. Guard the full drop path.",
          "Adjust friction gradually|With power disconnected, adjust the M8 locknut in small increments. Keep hands away from teeth. Test the hold just above the catch.",
          "Stop if the arm slips|Do not fit the camera until the brake holds without power. Recheck with the real load supported. Excess friction can cause missed steps."],
         close(pivot, "RE06", (-.34,.9,.42), (-130,0,40), 73,
               hardware=fix(-146,0,40,-DX,8,55)+[ring((-145,0,40), X, 2, 11, 4.3)]),
         "Adjust at the pivot", "Holding torque and load limits remain unverified. Keep the arm supported when handling or servicing the scanner.")
    covered = guide+" E05"
    step(group, "Close the gear housing",
         "1 × E05/Gear cover|2 × M4 × 55/Lower screws|2 × M4/Locknuts",
         close(covered+" S01", "E05", (-.65,-1,.45), (-150,0,-31), 339, shift={"E05":(-70,0,0)},
               arrows=[((-177,y,-81),(-109,y,-81)) for y in (-31,31)]),
         ["Place the cover|Support the arm. Fit E05 over the gears from outside. Seat both tubular bosses against E01. Keep the ribbon outside.",
          "Use the lower pair|Pass both M4 × 55 screws through E05, E01 and S01. Fit the locknuts from inside the base and tighten evenly.",
          "Inspect the upper opening|Check screw heads and the moving sector at both ends of travel during commissioning. Keep hair, fingers and cables clear."],
         close(covered, "E05", (-1,-.23,.1), (-135,0,-72), 117,
               hardware=sum([fix(-136.6,y,-81,-DX,4,55) for y in (-31,31)], [])),
         "Two lower fasteners", "The upper opening remains exposed. The cover protects only the lower gears.")


    camera = "B02 RB01"
    step(group, "Mount the camera",
         "1 × RB01/Arducam B0371|1 × 1/4-20 UNC/Wide head, 8 mm|5 mm/Plate thickness",
         close(camera, "RB01", (1,.48,.46), (0,-248,40), 143, shift={"RB01":(0,30,0)},
               hardware=fix(2.36,-290,40,-DY,6.35,8,2.7),
               arrows=[((2.36,-229,40),(2.36,-259,40)),((2.36,-281,40),(2.36,-266,40))]),
         ["Support the camera end|Remove the dummy load. Place the camera upright in portrait orientation with the lens facing the platter and its cable exit toward the elbow.",
          "Set the slot position|Center the screw in the adjustment slot. The 8 mm screw projects about 3 mm beyond the plate. Check the actual housing before tightening.",
          "Aim and secure|With the arm level, aim at a point 40 mm above the platter center. Allow ±3 mm of adjustment. Protect the threaded insert from overtightening."],
         close(camera, "RB01", (-.41,1,.31), (-8,-247,40), 85),
         "Lens toward platter", "Check the 1/4-20 thread in the ABS housing. Add a washer if needed. Repeat the brake check with the arm supported.")
    sub = covered+" S01 B02 RB01 "+stack
    loop = [(-144,-70.5,40),(-163,-82,28),(-170,-90,-8),(-154,-96,-52),
            (-122,-84,-73),(-85,-54,-75),(-58,-43,-78),(-33,-13,-88)]
    step(group, "Leave a moving loop",
         "1 × CSI ribbon/From the arm|Soft guides/Fixed sections only|Power off/Check both latches",
         close(sub, "RS01", (-1.25,-1,.89), (-110,-47,-29), 297, cable=loop),
         ["Route outside the gears|Guide the narrow end from the beam window through the slot on the arm side of S01. Leave a loose loop outside the gear cover.",
          "Connect the ribbon|Check contact orientation at each end. Open the latches, seat the cable squarely and close the latches gently. Lift the HAT if needed.",
          "Check the whole arc|Use soft restraints only on fixed sections. During testing, watch the loop through 0–45°. Stop if a connector pulls or the ribbon catches."],
         close("S01 "+pi, "RS01", TOP, (-56,-24,-82), 132, cable=loop[-3:]),
         "Route to the CSI socket", "The dashed path is schematic. Measure it with a test strip. The 600 mm estimate must be checked against your actual path.")
    group = "Turntable"
    deck = "P03 R01"
    screw_pts = [(x,y) for x in (54.7,85.7) for y in (-15.5,15.5)]
    step(group, "Mount the platter motor",
         "1 × P03/Deck|1 × R01/Platter motor|4 × M3 × 14/90° countersunk",
         close(deck, "R01", (.32,-1,.64), (70.2,0,-38), 203, shift={"R01":(0,0,-46)},
               hardware=sum([screw((x,y,-1.5), Z, 3, 12.5, True, 1.5) for x,y in screw_pts], []),
               arrows=[((70.2,0,-51),(70.2,0,-21)),((85.7,-15.5,-13),(85.7,-15.5,-18))]),
         ["Work off the base|Support P03 on blocks with its countersinks up. Leave room below the deck for the motor. Power stays off.",
          "Face the connector inward|Seat the second motor from below. Point its lead toward the center. Check the cable bend and keep the lead off the rotating hub.",
          "Fit four screws from above|Tighten the M3 × 14 screws evenly. Check about 4 mm of thread engagement. Each 90° head must sit flush or recessed."],
         d(deck, "R01", (.44,-1,-1.45)),
         "Deck underside", "Check shaft projection and head height before installing the pinion. No fastener may touch the rotating platter.")
    spindle = deck+" R03 R02"
    step(group, "Stack the 608 bearings",
         "2 × 608ZZ/8 × 22 × 7 bearings|1 × flat driver/Outer race only",
         close(spindle, "R03 R02", (.29,-1,.56), (0,0,9), 138, shift={"R02":(0,0,49),"R03":(0,0,32)},
               arrows=[((0,0,22),(0,0,7)),((0,0,-1),(0,0,-18))]),
         ["Inspect the bore|Clear debris from the central Ø22.10 seat. Support the underside of the hub before installing the bearings.",
          "Press in the lower bearing|Insert the first 608ZZ from the top of P03. Keep it square and apply pressure only to the outer race. Seat it against the shoulder.",
          "Stack the second bearing|Feed the other 608ZZ from the same side. Its upper face should sit flush with the deck. Check rotation by hand."],
         close(spindle, "R02", (.4,-.64,1.3), (0,0,-18), 48),
         "Upper bearing flush", "The outer races must hold in the printed seat. Stop if they spin in the housing or require excessive pressure.")
    ready = spindle+" P02"
    step(group, "Set the platter pinion",
         "1 × P02/20 teeth|1 × M3 nut/2.4 mm thick|1 × M3 × 5/Set screw|1.5 mm/Temporary shim",
         close(ready, "P02", (.58,-1,.47), (70.2,0,5), 113, shift={"P02":(0,0,25)},
               hardware=[ring((75.3,0,34),X,2.4,3.18,1.5,6),ring((94,0,13),X,5,1.5)],
               arrows=[((75.3,0,30),(75.3,0,18)),((91,0,13),(81,0,13)),((70.2,0,7),(70.2,0,-6))]),
         ["Insert the M3 nut|Drop the nut on edge into the top slot of P02. Align the thread with the cross hole. Start the set screw from outside.",
          "Slide onto the shaft|Use a temporary 1.5 mm shim between the lower pinion face and the deck. Keep the nut pocket facing up.",
          "Lock the pinion|Tighten against the shaft flat if present. Remove the shim and check that the screw stays below the tooth roots."],
         close(ready, "P02", (1,-.55,.34), (70.2,0,-13), 41),
         "1.5 mm above P03", "The platter gap differs from the arm pinion gap. Keep the deck surface clear before fitting the large gear.")
    platter = ready+" P01"
    step(group, "Mesh the platter",
         "1 × P01/Ø210 platter|1 × P03/Prepared deck|6:1/Platter reduction",
         d(platter, "P01", (.68,-1,.37), shift={"P01":(0,0,66)},
           arrows=[((x,y,48),(x,y,-17)) for x,y in ((-57,-57),(63,-41))]),
         ["Keep the deck supported|Leave the underside accessible. Remove any remaining shims or debris. Inspect the printed teeth and the clearance groove.",
          "Lower the platter gear first|Face the 120-tooth gear down. Center P01 over the bearing pair. Align the hub and lower the platter without forcing the teeth.",
          "Engage the pinion|Turn slightly to seat the teeth. Inspect at the rim for uneven spacing. Hold the parts together until the axle is fitted."],
         close("P01 P02", "P02", (.13,-.41,-1), (61,0,-12), 57),
         "Mesh seen from below", "The two gear centers are 70.2 mm apart. Their teeth should meet without binding.")
    hub = platter+" R04 R05 P04"
    step(group, "Retain the hub",
         "1 × M8 × 45/90° head, Ø18 max|1 × P04/Thrust spacer|1 × M8/Locknut",
         close(hub, "R04 R05 P04", (.2,-1,.24), (0,0,-15), 255,
               shift={"R04":(0,0,54),"P04":(0,0,-16),"R05":(0,0,-39)},
               arrows=[((0,0,9),(0,0,0)), ((0,0,-46),(0,0,-35)),((0,0,-72),(0,0,-53))]),
         ["Insert the axle from above|Feed the M8 × 45 through the platter and both bearings. Prefer a smooth shank across the bearings. Seat the head flush or recessed.",
          "Fit P04 from below|Place the small printed thrust spacer against the lower bearing’s inner race. Hold the platter securely while fitting the locknut.",
          "Adjust end play|Tighten just enough to remove play. Check free rotation without crushing P04 or binding the bearings. Keep the assembly off S01."],
         close(hub, "R05 P04", (.7,-1,-.38), (0,0,-37), 65),
         "Spacer above locknut", "Finish the center nut before closing the base. Check that the nut and shaft cannot reach the wires or HAT.")
    group = "Final assembly"
    closed = sub+" "+hub
    step(group, "Connect the two motors",
         "2 × leads/4 wires per motor|1 × panel jack/Rear opening|Soft clips/Stationary wiring",
         close(sub, "RS03 RE01", (.1,-1,2.15), (-19,0,-56), 358,
               marks=[((-85,0,-70),-55,-27),((18,0,-75),67,-37),((0,100,-76),57,-2)]),
         ["M2 goes to the arm|Isolate all power. Connect the arm motor to M2, preserving the winding pairs checked at step 07. Keep the lead inside the base.",
          "M1 goes to the platter|Support the deck beside the housing. Connect its motor to M1. Leave enough slack to lower the deck without pulling a plug.",
          "Check the DC input|Finish the rear jack connection. Recheck polarity and protection. Keep mains power outside S01. Use soft clips away from vents and heat sinks."],
         close(closed+" RS04", "R05 R01 RS03 RS04", (.06,-1,.01), (27,0,-53), 167, shift={"S01":(0,0,-150)}),
         "Check against real HAT", "Orange blocks show the HAT clearance and motor. Keep wiring clear of the rotating M8 nut, motor and gears.")
    lift = {k:(0,0,83) for k in hub.split()}
    step(group, "Lower the deck",
         "1 × P03/Loaded deck|1 × S01/Prepared base|4 × posts/Check alignment",
         close(closed, hub, (-.91,-1,.5), (-15,0,-4), 472, shift=lift,
               arrows=[((x,y,58),(x,y,-24)) for x,y in [(-v,-v),(v,-v)]]),
         ["Align the flat edges|Bring the complete platter assembly over S01. Match the flat side of P03 with the flat housing face beside the arm motor.",
          "Watch the cables|Lower slowly. Keep leads clear of posts and the center nut. Stop and lift the deck if a wire catches or a connector moves.",
          "Seat all four corners|Check that P03 contacts all four posts and that its four mounting holes align with the M3 inserts. Never pull a warped deck flat with screws."],
         close("P03 S01 E01", "P03", TOP, (-81,0,-23), 237),
         "Flat side by E01", "Before fastening, check the arm bracket clearance. Make sure no loose part remains in the housing.")
    step(group, "Use the service opening",
         "4 × M3 × 10/Head Ø6 max|1 × P05/Removable plug|90°/Between fasteners",
         service_port,
         ["Align the first hole|Keep power off. Rotate the platter slowly until the Ø8 port aligns with a P03 hole and insert below. Start one M3 × 10 screw through the port.",
          "Turn a quarter turn|Turn 90° from A to B. Repeat for C and D. Revisit each screw and tighten evenly. Keep heads below the platter.",
          "Close with P05|Press the plug into its Ø12 recess without glue. To remove later, turn an M3 screw a few turns into the pilot hole and pull gently."],
         close("P05 P01", "P05", (.7,-1,.74), (95,0,6), 47, shift={"P05":(0,0,17)},
               arrows=[((95,0,11),(95,0,0))]),
         "Plug goes in last", "Turn the platter once by hand. Check the 2.7 mm nominal skirt gap over the deck and look for rubbing or wobble.")
    commission(closed+" P05")
    calibration()
    hardware_list()


def wiring():
    page("Control electronics", "07   Check the wiring")
    rect(33, 78, 57, 48, INK)
    rect(33, 78, 4, 48, HOT)
    text(63, 112, "07", 29, BOLD, WHITE, 1)
    text(104, 112, "Check the wiring", 26, BOLD)
    text(33, 154, "Original Waveshare 15669    /    Two DRV8825 drivers    /    1/16 microstepping", 12, BOLD)
    rect(33, 174, W-66, 236, PANEL)
    badge(47, 188, "FUNCTIONAL MAP")
    text(545, 202, "Follow the labels on the board", 10, FONT, SUB, 2)
    rect(212, 232, 171, 146, INK)
    text(297, 255, "STEPPER MOTOR HAT", 12, MONO, WHITE, 1)
    for i, label in enumerate(["M1   Platter", "M2   Arm"]):
        y = 273+i*52
        rect(47, y, 132, 37, WHITE)
        text(113, y+15, label, 11.5, BOLD, INK, 1)
        text(113, y+29, "Coil A   +   Coil B", 10, FONT, SUB, 1)
        line([(179,y+18),(212,y+18)], HOT, 2.2)
        text(226, y+11, "M"+str(i+1), 10, MONO, WHITE)
        for k, state in enumerate(["ON", "ON", "OFF"]):
            x = 274+k*42
            text(x, y+11, f"D{i*3+k}", 10, MONO, WHITE, 1)
            rect(x-17, y+17, 34, 18, WHITE if k==2 else ORANGE)
            text(x, y+29, state, 10, BOLD, INK, 1)
    for y, title, caption in [(249, "DC input", "Panel jack"), (317, "Pi Zero 2 W", "40-pin GPIO")]:
        rect(416,y,130,43,WHITE)
        text(481, y+18, title, 12, BOLD, INK, 1)
        text(481, y+33, caption, 10, FONT, SUB, 1)
        line([(383,y+21),(416,y+21)], HOT, 2.2)
    for i, (head, detail) in enumerate([
        ("Disconnect all power before changing a cable.",
         "Identify each winding pair on both motors. Match each coil to its A or B pair by the HAT labels. Check DC polarity, jack and fuse. Use an external regulated supply matched to your board. Avoid a second 5 V feed when the HAT powers the Pi."),
        ("Check the enable lines and current limits.",
         "Check for 2.2 kOhm pull-ups to 3.3 V on both nENBL lines. Add missing ones. M1 uses BCM 12 (pin 32), M2 uses BCM 4 (pin 7). With motors disconnected, verify both stay high at boot and shutdown. Follow the board manual for each current limit."),
        ("Test both bare motors before fitting the gears.",
         "Set each switch by its D label. Install the Pi kit and follow the staged motor checks in the scan app guide. Secure both motors and keep the shafts clear. Check direction separately. Shut down and disconnect all power before continuing.")]):
        y = 444+i*101
        dot(44, y-4, i+1)
        text(65, y, head, 13, BOLD)
        para(65, y+19, 490, detail, 11.2, 14, MAIN, 4)
    link(33, 762, "https://files.waveshare.com/upload/b/b2/Stepper_Motor_HAT_User_Manual_EN.pdf", "HAT manual")
    link(138, 762, "https://files.waveshare.com/upload/4/4c/Stepper_Motor_HAT_Schematic.pdf", "Schematic")
    link(231, 762, "https://www.ti.com/lit/ds/symlink/drv8825.pdf", "DRV8825")
    link(313, 762, SITE+"docs/raspberry-pi/", "Pi kit")
    link(397, 762, SITE+"docs/scan-app/", "Scan app and motor checks")


    c.showPage()


def commission(scanner):
    step("Commissioning", "Check the complete build",
         "0°/Level start|45°/Maximum arm angle|Ø210/Empty platter",
         diagram(scanner, "P01 RB01", (-1.4,.51,.85),
                 marks=[((95,0,0),0,-34),((-144,0,40),0,-45),((0,-245,40),-36,-36)]),
         ["Inspect before power-up|With the arm supported, check the platter by hand. Recheck all cables, the brake, polarity, motor current limits and clearances.",
          "Test in small increments|Follow the mounted-axis tests in the scan app guide. Confirm the platter direction and upward arm motion. Check the full travel with no object.",
          "Supervise the first scan|Calibrate on the next page. Start with Low and an empty platter. Stop for binding, sag, overheating, cable strain or missed steps."],
         group_view(scanner, "RE07 E04", (-1,-.35,.3), (-125,15,20), 125),
         "No automatic homing", "Before each scan, support the arm, stop the service and return to 0° safely. Avoid forcing gears. Keep a support ready.")


def board(x, y, corners):
    """Illustrate different board orientations, never used as a printable target."""
    a, b, d, e = (np.array(p) for p in corners)

    def xy(i, j):
        u, v = i/10, j/7
        return [x, y]+(a*(1-u)+b*u)*(1-v)+(e*(1-u)+d*u)*v

    for j in range(7):
        for i in range(10):
            p = c.beginPath()
            points = [xy(i,j), xy(i+1,j), xy(i+1,j+1), xy(i,j+1)]
            for k, (px, py) in enumerate(points):
                (p.lineTo if k else p.moveTo)(px, H-py)
            p.close()
            c.setFillColor(HexColor(INK if (i+j)%2==0 else WHITE))
            c.drawPath(p, fill=1, stroke=0)


def calibration():
    page("First use", "Calibrate on the Pi")
    text(33, 107, "Calibrate on the Pi", 32, BOLD)
    para(33, 137, 522, "Open the Vela app on the Pi and choose Calibration. The Pi takes and checks the photos, computes the lens profile and saves it locally. The arm and platter stay still. You move the chessboard.", 12, 16)
    rect(33, 201, W-66, 167, PANEL)
    badge(48, 215, "EXAMPLE VIEWS   /   DO NOT PRINT AS A TARGET")
    for x, name, points in [
        (63, "Center", [(0,0),(110,0),(110,77),(0,77)]),
        (239, "Tilt left", [(0,-9),(99,12),(99,70),(0,87)]),
        (416, "Tilt down", [(11,9),(99,9),(119,82),(-9,82)])]:
        board(x, 248, points)
        text(x+55, 353, name, 11, BOLD, INK, 1)
    for i, (title, info) in enumerate([
        ("Prepare page 2 of the A4 target PDF",
         "Print on matte paper at 100%. Verify the 100 mm line. Mount the sheet flat on a rigid backing. Measure the width of all ten squares, divide by ten and enter the result in millimeters under “Côté d’une case en mm”."),
        ("Select “Lancer la calibration automatique”",
         "Center the complete pattern at your intended scanning distance. Leave a light border on every side. Hold still during each capture, then move the board as prompted. Vary tilt, position and distance."),
        ("Wait for 12 accepted views",
         "The app shows how many views the Pi has kept. Check the last photo and follow any guidance for blurry, missing or repeated patterns. Wait for a valid saved profile. Keep the same focus and resolution for scans."),
        ("Use the disc only for metric reconstruction",
         "Page 1 supplies the scale disc. Measure the distance between markers 00 and 06. A compatible PC node handles mesh reconstruction and the optional cube check. Optical calibration runs on the Pi.")]):
        y = 400+i*85
        dot(44, y-4, i+1)
        text(65, y, title, 13, BOLD)
        para(65, y+18, 491, info, 11.2, 14)
    link(33, 762, SITE+"vela-targets-a4.pdf", "Print targets (A4 PDF)")
    link(215, 762, SITE+"docs/calibration/", "Calibration guide")
    link(W-33, 762, SITE+"docs/scan-app/", "Scan app and motor checks", align=2)
    c.showPage()


def service_port():
    """Show P03 through a ghosted outline of P01, aligned at the first access hole."""
    v = 95/math.sqrt(2)
    span = 388
    scale = (W-66)/span
    cx, cy = W/2, 358
    heads = sum([fix(x,y,-18,DZ,3,10) for x in (-v,v) for y in (-v,v)], [])
    render(group_view("P03 P02 R01 R02", "", (0,-.00001,1), (0,0,-18), span,
                      hardware=heads), (33,204,W-66,308))
    c.saveState()
    c.setDash(4,3)
    c.setStrokeColor(HexColor(SUB))
    c.setLineWidth(1)
    c.circle(cx, H-cy, 105*scale, stroke=1, fill=0)
    c.restoreState()
    for i in range(4):
        angle = math.pi*(i/2-.25)
        def point(a, radius=95):
            return np.array([cx+radius*scale*math.cos(a), cy+radius*scale*math.sin(a)])
        c.setStrokeColor(HexColor(WHITE))
        c.setLineWidth(4)
        c.circle(point(angle)[0], H-point(angle)[1], 8.5, stroke=1, fill=0)
        c.setStrokeColor(HexColor(HOT))
        c.setLineWidth(1.7)
        c.circle(point(angle)[0], H-point(angle)[1], 8.5, stroke=1, fill=0)
        delta = 1 if i < 2 else -1
        end = point(angle)+[62*delta,0]
        line([point(angle)+[11*delta,0], end], INK, .9)
        text(end[0]+delta*6,end[1]+4,"ABCD"[i],12,BOLD,INK,0 if i<2 else 2)
        if i != 3:
            arrow([point(a) for a in np.linspace(angle+.17,angle+math.pi/2-.17,9)])
    text(47, 226, "P01 HIDDEN", 10, MONO, SUB)
    text(47, 242, "TOP VIEW", 10, MONO, SUB)
    badge(W-123, 350, "90° EACH")


def hardware_list():
    """Use the same quantities and names as the web and CSV bill of materials."""
    with (ROOT / "Nomenclature.csv").open(encoding="utf-8-sig", newline="") as src:
        items = list(csv.DictReader(src, delimiter=";"))
    if len(items) != 36:
        raise ValueError("Check the printed parts checklist against the updated BOM")
    page("Reference", "Hardware checklist")
    text(33, 99, "Hardware checklist", 28, BOLD)
    link(W-33, 97, SITE+"#components", "See all specifications", align=2)
    text(33, 123, "Check each line before starting. The quantities below cover one scanner.", 11, FONT, SUB)
    rows = {
        "Control": "Pi Zero 2 W|Waveshare HAT 15669|microSD|Pull-up resistors|Insulating spacers|M2.5 × 7 screws|M2.5 × 4 screws|Anti-slip feet",
        "Power": "External DC supply|Panel jack and cable",
        "Drive": "Short bipolar NEMA 17|Four-wire motor lead|M3 × 5 set screw + nut",
        "Turntable": "608ZZ|M8 × 45 + locknut|M3 × 14 screws|Heat-set inserts|M3 × 10 screws",
        "Elevation": "M4 × 25 + locknuts|M4 × 55 + locknuts|M3 × 10 socket screws|685ZZ|M5 × 50 axle kit|RE04 spacer|RE05 spacer|M8 × 55 pivot kit|RE06 brake washer|RE07 sleeve|M4 × 35 + locknut",
        "Arm": "M4 × 30 low heads|M3 × 16 flange screws",
        "Camera": "IMX519 in ABS|1/4-20 camera screw|CSI ribbon",
        "Wiring": "Soft clips and guides",
        "Printing": "Filament and samples",
    }
    details = [
        "2 × 20 male header", "Original dual DRV8825", "Raspberry Pi OS", "2.2 kOhm to 3.3 V",
        "M2.5, 6 mm tall", "From below", "From above", "At least 4 mm high",
        "Match board and load", "Ø12.6 opening",
        "1.8°, Ø5 shaft", "Check winding pairs", "1 kit per pinion",
        "8 × 22 × 7", "90°, head Ø18 max", "90° countersunk", "M3 for Ø4.1 pilots", "Heads Ø6 max",
        "Upper side plate", "Lower cover", "Arm motor", "5 × 11 × 5",
        "Thin washer + locknut", "Ø7 × 8, Ø5.1 bore", "Ø7 × 2, Ø5.1 bore",
        "2 washers + locknut", "Ø26 × 3, Ø8.5 bore", "Ø6 × 12.5, Ø4.2 bore", "Head Ø8 max",
        "Washers + locknuts", "4 washers + 2 nuts¹",
        "Arducam B0371", "8 mm under head", "22 to 15 contacts", "Fixed wiring only", "PETG proposed",
    ]
    n = 0
    for side, groups in enumerate([["Control","Power","Drive","Turntable"],
                                    ["Elevation","Arm","Camera","Wiring","Printing"]]):
        x, y = 33+side*271, 143
        for group in groups:
            rect(x,y,258,20,PANEL)
            text(x+6,y+13,group.upper(),9.6,MONO,INK)
            y += 36
            for name in rows[group].split("|"):
                row = items[n]
                assert row["Group"] == group
                c.setLineWidth(.7)
                c.setStrokeColor(HexColor(SUB))
                c.rect(x+3,H-y,8,8,stroke=1,fill=0)
                text(x+18,y,row["Qty"]+"×",10.2,BOLD,HOT)
                text(x+36,y,name,9.8,BOLD,INK,limit=113)
                text(x+151,y,details[n],9.5,FONT,SUB,limit=107)
                n += 1
                y += 21
            y += 4
    rect(33, 726, W-66, .7, LINE)
    text(33, 747, "¹ Use two M3 locknuts and four washers total at the elbow joint. Use plain M3 nuts inside the pinions.", 10, FONT, MAIN)
    text(33, 764, "Use a caliper and test pieces to check fits. Keep the hardware separated by step.", 10, FONT, MAIN)
    c.showPage()


def build():
    global c, renderer
    load()
    destination = OUT.with_suffix(".tmp")
    c = Canvas(str(destination), pagesize=A4, invariant=True, pageCompression=1)
    c.setAuthor("Vela contributors")
    c.setTitle("Build Vela | Illustrated assembly manual")
    with subprocess.Popen(["node", "docs/assembly_render.cjs"], cwd=ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as renderer:
        manual()
        renderer.stdin.close()
        if renderer.wait():
            raise RuntimeError("Renderer failed")
    c.save()
    destination.replace(OUT)
    print(f"{OUT.name} · {c.getPageNumber()-1} pages")


if __name__ == "__main__":
    build()
