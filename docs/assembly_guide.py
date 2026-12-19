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
# One row per STL. The other IDs are identical copies placed in the assembly.
PRINTS = [
    ("S01", "Housing"), ("E01", "Side plate"), ("E02", "Arm pinion"),
    ("E03", "Compound gear"), ("E04", "Sector"), ("E05", "Gear cover"),
    ("B01", "Arm beam"), ("B02", "Elbow"), ("B03", "Pi backplate"),
    ("B04", "Vented Pi cover"), ("P01", "Platter"),
    ("P02", "Platter pinion"), ("P03", "Deck"), ("P04", "Thrust spacer"),
    ("P05", "Access plug"), ("R02 R03", "Deck bushings"), ("RE02 RE03", "Gear bushings"),
    ("RE04", "8 mm spacer"), ("RE05", "2 mm shim"), ("RE06", "Brake · firm TPU"),
    ("RE07", "Slot guide"), ("RS10 RS11 RS12 RS13", "Pi spacers"), ("RS14 RS15 RS16 RS17", "Feet · TPU"),
]
PRINTED = {key for keys, _ in PRINTS for key in keys.split()}
QUANTITIES = {keys.split()[0]: len(keys.split()) for keys, _ in PRINTS}


def load():
    text = (ROOT / "Visite.html").read_text(encoding="utf-8")
    start = text.index("[", text.index("for(const {name,color,xyz,indices} of "))
    data = json.JSONDecoder().raw_decode(text, start)[0]
    for part in data:
        name = part["name"].split("_")[0]
        MESH[name] = np.frombuffer(base64.b64decode(part["xyz"]), "<f4").reshape(-1, 3)
        COLOR[name] = part["color"]
    quantities = {}
    for file in STLS:
        suffix = re.search(r"_x(\d+)$", file.stem)
        quantities[file.stem.split("_")[0]] = int(suffix[1]) if suffix else 1
    assert quantities == QUANTITIES and len(STLS) == 23
    assert PRINTED <= MESH.keys() and len(PRINTED) == 31 and len(MESH) == 40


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
            hardware=(), arrows=(), marks=(), cable=(), cover=False, context=()):
    return locals()


def render(view, box, bg=PANEL, factor=3):
    x, y, w, h = box
    basis = axis(view["camera"])
    rows, shapes = [], []
    for key in view["keys"].split():
        offset = (view["shift"] or {}).get(key, (0, 0, 0))
        color = COLOR[key] if view["cover"] else (
            ORANGE if key in view["new"].split() else GREY if key in PRINTED else STEEL)
        rows.append((key, list(offset), rgb(color)))
        shapes.append(MESH[key]+offset)
    for layer, color in (("hardware", ORANGE), ("context", GREY)):
        for mesh in view[layer]:
            rows.append((mesh, [0, 0, 0], rgb(color)))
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
    link(W-33, 103, SITE+"#pieces", "Get the 23 STL files", align=2)
    para(33, 131, 524, "Print 31 pieces at 100% in the supplied orientation. Use firm TPU where marked and try PETG elsewhere. Start with four walls and 0.16 or 0.20 mm layers. Inspect bridges, bores and channels in your slicer.", 11, 14)
    for i, (keys, label) in enumerate(PRINTS):
        key = keys.split()[0]
        qty = len(keys.split())
        x, y = 33+i % 3*179, 161+i//3*66
        camera = (-1, -.65, .5) if key.startswith(("E", "RE")) or key in ("B03", "B04", "RS10") else (1, -.6, 1)
        if key == "B02":
            camera = (-.29, -1, 1.2)
        if key == "P01":
            camera = (1, -.6, -1.3)
        rect(x, y, 170, 44, LIGHT)
        render(diagram(key, key, camera), (x+24, y, 146, 44), LIGHT, 2)
        rect(x, y, 25, 16, HOT if qty > 1 else INK)
        text(x+12.5, y+11.5, f"{qty}×", 10, BOLD, WHITE, 1)
        text(x, y+57, key, 10.5, MONO, HOT)
        text(x+32, y+57, label, 10.5, BOLD, limit=138)
    rect(391, 623, 170, 57, PANEL)
    text(401, 639, "31 PRINTS", 10, MONO)
    text(401, 655, "26 rigid parts", 10.5, BOLD)
    text(401, 670, "5 TPU parts · RE06 and feet", 10.5, BOLD)
    rect(33, 698, 12, 12, ORANGE)
    text(51, 708, "Add or adjust now", 10.5, BOLD)
    rect(169, 698, 12, 12, STEEL)
    text(187, 708, "Already fitted", 10.5, BOLD)
    text(287, 708, "Dashed arrows show cable routes.", 10.5)
    para(33, 728, 524, "Each code identifies the STL to print. Copies have separate IDs in the assembly. Check the hardware list on the last page. Fasteners and electronics are schematic. Follow the labels on your boards.", 10.5, 13)
    link(33, 764, SITE+"#components", "Components")
    link(144, 764, SITE+"Vela-arm.zip", "Arm upgrade (ZIP)")
    link(281, 764, SITE+"Vela-bushings.zip", "Bushings (ZIP)")
    link(W-33, 764, SITE+"Nomenclature.csv", "Bill of materials (CSV)", align=2)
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
         "1 × E02/20-tooth pinion|1 × E03/60 + 20 teeth|2 × NEMA 17/Check both motors|RE02 + R02/Test bushings",
         d("E02 E03", "E02 E03", (-1, -.62, .32),
           marks=[((-119, 0, -70.4), -48, -5), ((-119, 0, -60), 62, -6), ((-129, 0, -30.2), -48, -28)]),
         ["Measure both shafts|Check Ø5 shafts projecting 20–22 mm, Ø22 × 2 bosses, 31 × 31 hole spacing and 42.3 × 42.3 × 23 bodies. Check connector clearance.",
          "Try a dry mesh|Print E02 and E03 first. Test on parallel axes 40.2 mm apart. Turn slowly. Clear any flared edges and adjust print flow if the teeth bind.",
          "Check the fit on scrap|Print the bushings with vertical bores. Try RE02 in a Ø11.1 seat and R02 in a Ø22.1 seat. Both should push in snugly by hand."],
         close("RE01", "RE01", (-.6, -1, .6), (-100, 0, -70), 72),
         "Motor envelope", "Check thread depths and M3 nut pockets. If a bushing binds or slips, correct the bore or outer contour in the slicer and reprint it.")
    v = 95/math.sqrt(2)
    feet = "RS14 RS15 RS16 RS17"
    step(group, "Prepare the housing",
         "1 × S01/Housing|4 × RS14/TPU feet, Ø14 × 5|Thin tape/Double-sided",
         d("S01 "+feet, feet, (.4,-1,-1.7), shift={k:(0,0,-29) for k in feet.split()},
           arrows=[((x,y,-127), (x,y,-101)) for x in (-66,66) for y in (-58,58)]),
         ["Check the four posts|The tall posts have Ø2.6 pilots, 7 mm deep. Test an M3 × 10 by hand through the deck or matching scrap. Stop if a post cracks.",
          "Mark the underside|Measure from the center. Mark all four combinations of 66 mm left or right and 58 mm forward or back. Clear the screw holes.",
          "Stick down four feet|Tape the broad face of each foot to the base. Face the chamfers toward the table. Check the base stands level on all four feet."],
         close("S01", "", (.4,-1,1.9), (v,-v,-24), 43),
         "M3 pilot at top of post", "For an earlier S01 with Ø4.1 holes, keep the four matching M3 inserts flush. The new Ø2.6 pilots take screws directly.")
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
    base = "S01 "+feet+" "+motor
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


    group = "Arm and control electronics"
    beam = "B01 B02"
    route = [(-29,-254.9,40),(-115,-254.9,40)]
    route.extend([(-115-22*math.sin(a),-232.9-22*math.cos(a),40) for a in np.linspace(.15, math.pi/2, 10)])
    route += [(-137,-179,40),(-138,-171,40),(-142,-162,40),(-151,-151,40),
              (-154,-144,40),(-155,-136,40),(-155,-122.5,40)]
    step(group, "Thread and join the arm",
         "B01 + B02/Beam and elbow|1 × CSI ribbon/15 to 22 contacts|2 × M3 × 16/Flange screws|4 × M3 washers/+ 2 M3 locknuts",
         d(beam, beam, (-1,-.17,1.8), cable=route),
         ["Try a paper strip first|Clear the 9.5 × 21 channel. Test a ribbon-width strip from the camera through B02 and B01 to the Pi. Check contact orientation.",
          "Feed the narrow end|Start at the camera. Follow the 22 mm bend in B02. Exit the outer window of B01, 133–180 mm from the pivot. Avoid folds.",
          "Join the flanges|Clear the joint. Fit two M3 × 16 screws with one washer on each side and a locknut per screw. Tighten evenly."],
         close(beam, "", (1,.56,.64), (-137,-200,40), 71,
               hardware=sum([fix(x,-194,40,DY,3,16) for x in (-149,-125)], [])),
         "24 mm hole spacing", "Start with a 300 mm ribbon. Verify reach on the actual parts. The entire ribbon stays on the arm. Keep it clear of the flange screws.")
    holes = [(y,z) for y in (-119,-61) for z in (28.5,51.5)]

    def pi_screws(x):
        # The nominal 16 mm length includes the flush 90° head on the beam side.
        return sum([screw((x-1.25,y,z), DX, 2.5, 14.75, True, 1.25) for y,z in holes], [])

    plate = "B01 B03"
    step(group, "Attach the Pi backplate",
         "1 × B03/Flat backplate|4 × M2.5 × 16/90°, Ø5 head max|2 × M3 × 12/Head height 3 mm max",
         close(plate, "B03", (-.53,-1,.54), (-166,-90,24), 199,
               shift={"B03":(-38,0,0)},
               hardware=pi_screws(-182)+sum([fix(-208,y,40,-DX,3,12) for y in (-69,-105)], []),
               arrows=[((-180,y,40),(-145,y,40)) for y in (-69,-105)]),
         ["Insert the four Pi screws first|From the beam side of B03, insert the M2.5 screws into the countersinks. Check all four heads sit flush. Threads point out.",
          "Place B03 outside B01|Keep the cable window toward the camera. The long lower part hangs below the beam. Hold the ribbon clear of the mating faces.",
          "Fasten from outside|Start two M3 × 12 screws through B03 into the Ø2.6 pilots in B01. Snug them by hand. Keep heads clear of the Pi."],
         close("B03", "", (.92,.72,.28), (-144,-119,51.5), 48,
               hardware=screw((-136,-119,51.5),DX,2.5,14.75,True,1.25),
               arrows=[((-130,-113,51.5),(-141,-113,51.5))]),
         "Countersinks face B01", "Print B03 with its countersinks on the bed. Use the updated B01 with two mounting pilots and a new ribbon window. B02 is unchanged.")
    pillars = "RS10 RS11 RS12 RS13"
    pi = "RS01 RS02 "+pillars
    boards = pi+" RS03"
    stack = boards+" RS04"
    nuts = [ring((-189,y,z), X, 3.5, 2.89, 1.3, 6) for y,z in holes]
    step(group, "Fit the Pi and driver",
         "Pi Zero 2 W/Header + microSD|4 × RS10/6 mm spacers|4 × M2.5/Locknuts|HAT 15669/Original Waveshare",
         close("B03 "+boards, boards, (-.28,-1,.28), (-178,-90,29), 190,
               shift={**{k:(-6,0,0) for k in pillars.split()}, "RS01":(-21,0,0),"RS02":(-21,0,0),
                      "RS03":(-45,0,0)},
               hardware=nuts, context=pi_screws(-144),
               arrows=[((-210,-90,10),(-183,-90,10)),((-171,-90,40),(-159,-90,40))]),
         ["Fit the spacers and Pi|With power off, fit the microSD. Slide four spacers and the Pi onto the screws. Point CSI toward the camera. Keep the GPIO header on top.",
          "Fit the nuts and ribbon|Fit all four nuts clear of the pads. Keep the board flat. Open the CSI latch, seat the 22-contact end and close the latch.",
          "Seat the HAT last|Check the pull-ups on the next page. Match pin 1 on the two 40-pin headers. Press straight on. Keep the vents and connectors clear."],
         close(plate+" "+pi, "RS01", (-1,-.2,.25), (-151,-134,40), 98, cable=route[-7:]),
         "CSI toward the camera", "Check nut and HAT clearances on the real boards. Insulate the loose camera end of the ribbon before power tests.")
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
         "1 × E03/60 and 20 teeth|2 × RE02/Ø11 × 5 printed bushings|1 × RE04/8 mm printed spacer",
         d(double, "RE02 RE03 RE04", (-.38,-1,.35), shift={"RE02":(-26,0,0),"RE03":(44,0,0),"RE04":(25,0,0)},
           arrows=[((-98,0,-30.2),(-110,0,-30.2)),((-140,0,-30.2),(-129,0,-30.2))]),
         ["Start on the small face|Push one RE02 into the recess on the 20-tooth side by hand. Keep it square. The Ø5.2 bore must stay round.",
          "Insert the 8 mm spacer|Feed RE04 from the other side. Align its Ø5.3 bore with the first bushing using a smooth Ø5 guide.",
          "Fit the second copy of RE02|Seat it on the 60-tooth side. Both bushings must sit flush and stay in the gear. Check that the guide slides through freely."],
         close(double, "RE02", (-1,-.55,.65), (-128,0,-30.2), 39),
         "Small gear faces out", "The two identical bushings are RE02 and RE03 in the model. RE04 sits between them. Keep the thinner RE05 for step 11.")
    train = gear+" "+double+" RE05"
    step(group, "Install the gear axle",
         "1 × M5 × 50/Smooth Ø5 shank|1 × M5/Thin washer|1 × RE05/2 mm printed shim|1 × M5/Locknut",
         close(train, double+" RE05", (-.44,-1,.54), (-147,0,-37), 192,
               shift={**{k:(-35,0,0) for k in double.split()}, "RE05":(-13,0,0)},
               hardware=fix(-230,0,-30.2,-DX,5,50)+[ring((-172,0,-30.2), X, 1, 4, 2.6)],
               arrows=[((-140,0,-30.2),(-126,0,-30.2)),((-175,0,-30.2),(-164,0,-30.2))]),
         ["Prepare the axle|Check for at least 21 mm of smooth shank. Fit a thin washer under the head. Enter from the small gear side. Keep threads off the bushings.",
          "Add RE05|Place the 2 mm spacer on the axle between E03 and E01. Feed the axle through the plate and housing. Mesh E03 with E02.",
          "Fit the inner locknut|Engage the locknut fully. Leave 0.1–0.2 mm of axial play. Do not preload the plastic. Turn the gear by hand and feel for tight spots."],
         close(train, "E03", SIDE, (-120,0,-51), 133),
         "20 to 60 teeth", "Check the gear for side wobble and play by pushing and pulling it gently. The 60-tooth wheel engages the motor pinion.")
    group = "Camera arm"
    pod = "B03 B04 "+stack
    cover_holes = [(y,z) for y in (-128,-52) for z in (-6,60)]
    step(group, "Close the vented pod",
         "1 × B04/Vented cover|4 × M3 × 10/Head Ø6 × 2.2 max|1 × sleeve/Motor and DC wiring",
         close(plate+" B04 "+stack, "B04", (-.48,1,.48), (-174,-91,29), 242,
               shift={"B04":(-59,0,0)},
               hardware=sum([fix(-111,y,z,DX,3,10,2.2) for y,z in cover_holes], []),
               arrows=[((-213,-90,31),(-198,-90,31)),((-122,-128,60),(-144,-128,60))]),
         ["Separate the two cable paths|Keep power off. Lay the two motor leads and DC pair in the open 39 × 19 slot at the pivot end of B04. Keep the plugs seated at the HAT.",
          "Seat the cover|Check M1, M2 and polarity. Keep the CSI ribbon at the camera end. Leave slack at the plugs. Slide B04 over the boards without pinching.",
          "Secure from behind B03|Pass each M3 × 10 through B03 into B04 from the beam side. Tighten evenly. Do this before attaching the arm to the pivot."],
         close(plate+" B04", "B03", (1,.18,.22), (-145,-90,25), 152,
               hardware=sum([fix(-137,y,z,DX,3,10,2.2) for y,z in cover_holes], [])),
         "Four rear screws", "Print B04 on its closed outer face. Keep vents open. Check plug clearance. Low screw heads must clear the gear cover through 0–45°.")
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
         "Outer nut side", "The pod is hidden for clarity. E04 teeth face E03. Check screws clear B04 and the gear cover through the full 45° travel.")
    pivot = train+" "+arm+" RE06 "+pod
    step(group, "Assemble the pivot",
         "1 × M8 × 55/Smooth pivot seat|2 × M8/Wide washers|1 × RE06/Firm TPU washer|1 × M8/Locknut",
         close(pivot, arm+" RE06", (-.34,1,.48), (-175,0,30), 220,
               shift={**{k:(-44,0,0) for k in (arm+" "+pod).split()}, "RE06":(-23,0,0)},
               hardware=fix(-257,0,40,-DX,8,55)+[ring((-195,0,40), X, 2, 11, 4.3),
                 ring((-95,0,40), X, 2, 11, 4.3),ring((-80,0,40), X, 8, 7.5, 4.2, 6)],
               arrows=[((-161,0,40),(-145,0,40)),((-135,0,40),(-117,0,40))]),
         ["Support the arm horizontally|Block the arm and pod at 0°. From the outside, feed the M8 screw through a wide washer, B01 and E04.",
          "Insert the brake washer|Slip the clean, dry Ø26 × 3 printed RE06 between E04 and E01. Mesh the sector teeth with the small wheel on E03.",
          "Close the stack|Pass the axle through E01. Fit the second wide washer and locknut inside. Keep the support in place while adjusting friction."],
         close(pivot, "RE06", (-.09,1,.05), (-123,0,40), 51),
         "3 mm washer, Ø8.5 bore", "The second drive stage engages the sector at 0°. Combined reduction is 18:1. The gears can be back-driven.")
    guide = pivot+" RE07"
    step(group, "Fit the slot guide",
         "1 × RE07/Ø6 × 12.5 printed guide|1 × M4 × 35/Head Ø8 max|1 × M4/Locknut",
         close(guide, "RE07", (-.58,1,.2), (-153,3,18), 155, shift={"RE07":(-26,0,0)},
               hardware=fix(-211,0,18,-DX,4,35), arrows=[((-143,0,18),(-130,0,18))]),
         ["Locate the slot|Support the arm at 0°. Find the curved slot below the pivot in E04. Line up the lower end with the Ø4.5 hole in E01.",
          "Slide in RE07|Seat the smooth sleeve against E01. Pass the M4 × 35 from outside through the sleeve and side plate. Fit the locknut inside.",
          "Check the slot|Secure RE07 to E01 without crushing the plastic. Leave E04 free to slide around it. Check the screw head clears the sector."],
         close(guide, "RE07", SIDE, (-127,9,22), 52),
         "Guide in the slot", "RE07 cannot support the arm. Keep a separate restraint in place. Vela has no home sensor. Never drive into the stops to set zero.")
    step(group, "Check the brake",
         "1 × safety catch/Independent of RE06|1 × dummy load/Match camera mass|Power off/No motor torque",
         d(guide+" B02", "RE06", (-1,-.37,.36),
           marks=[((-10,-260,40),-9,48),((-144,0,40),19,-32),((-135,-162,40),0,58)]),
         ["Fit an independent restraint|Fit the complete pod and cables. Put a catch under the arm. Attach a dummy load matching the camera at its mount. Clear the drop path.",
          "Adjust friction gradually|With power disconnected, adjust the M8 locknut in small increments. Keep hands away from teeth. Test the hold just above the catch.",
          "Check for creep|Mark the beam height. Watch it for a full scan duration with power off. Stop at any drift or distortion. Repeat with the camera over the catch."],
         close(pivot, "RE06", (-.34,.9,.42), (-130,0,40), 73,
               hardware=fix(-146,0,40,-DX,8,55)+[ring((-145,0,40), X, 2, 11, 4.3)]),
         "Adjust at the pivot", "TPU can creep. Load limits are unverified. Keep an independent catch throughout use, clear of the moving parts. Never rely on RE06 alone.")
    covered = guide+" E05"
    step(group, "Close the gear housing",
         "1 × E05/Gear cover|2 × M4 × 55/Lower screws|2 × M4/Locknuts",
         close(covered+" S01", "E05", (-.65,1,.45), (-150,0,-31), 348, shift={"E05":(-70,0,0)},
               arrows=[((-177,y,-81),(-109,y,-81)) for y in (-31,31)]),
         ["Place the cover|Support the arm. Fit E05 over the gears from outside. Seat both tubular bosses against E01. Keep the wiring outside.",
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
         ["Support the camera end|Remove the dummy load. With power off, seat the 15-contact end at the camera. Point the lens at the platter and cable toward the elbow.",
          "Set the slot position|Center the screw in the adjustment slot. The 8 mm screw projects about 3 mm beyond the plate. Check the actual housing before tightening.",
          "Aim and secure|With the arm level, aim at a point 40 mm above the platter center. Allow ±3 mm of adjustment. Protect the threaded insert from overtightening."],
         close(camera, "RB01", (-.41,1,.31), (-8,-247,40), 85),
         "Lens toward platter", "Mount in portrait orientation. Check the 1/4-20 thread. Repeat the brake test with the camera, pod and cables over the catch.")
    sub = covered+" S01 B02 RB01 "+feet
    # S01 radial opening to the open slot on the pivot edge of B04, at 0°.
    loop = [(-85,-55,-75),(-110,-69,-85),(-141,-79,-80),(-185,-72,-47),
            (-211,-45,-27),(-218,-19,-13),(-209,-8,5),(-185,-11,19),
            (-173,-26,21),(-173,-46,21)]
    # Round off the corners of the free span without moving the two anchors.
    for _ in range(2):
        pairs = zip(np.asarray(loop[:-1]), np.asarray(loop[1:]))
        loop = [loop[0]] + [a+(b-a)*t for a,b in pairs for t in (.25,.75)] + [loop[-1]]
    # Preserve a long straight segment for the arrowhead at the moving anchor.
    loop = [loop[0], *loop[4:-4], loop[-1]]
    step(group, "Shape the pivot loop",
         "2 × motor leads/Four wires each|1 × DC pair/Fixed jack to HAT|Flexible sleeve/Strain relief at both ends",
         close(sub, "B04", (-1,.078,.2), (-139,-40,-20), 335, cable=loop),
         ["Protect the bundle|With power off, sleeve both motor leads and the DC pair. Keep them separate from the CSI ribbon, which stays entirely on the arm.",
          "Secure both ends|Use the lacing holes at the pivot end of B04. Anchor the other end at the S01 opening. Leave a loose loop outside the gear cover.",
          "Check the full travel|Support the arm. Watch the loop during the first 0–45° test. Stop for tension, rubbing or contact with gears, screws or the platter."],
         close("B04 B03 B01", "B04", (-.6,1,.22), (-173,-47,21), 77, cable=[loop[-3],loop[-1]]),
         "Pivot side of B04", "The dashed route is schematic. Protect both openings from abrasion. Recheck the brake with the cables in place before powering up.")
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
    step(group, "Fit the deck bushings",
         "2 × R02/Ø22 × 7 printed bushings|Ø8.2/Bore in each bushing",
         close(spindle, "R03 R02", (.29,-1,.56), (0,0,9), 138, shift={"R02":(0,0,49),"R03":(0,0,32)},
               arrows=[((0,0,22),(0,0,7)),((0,0,-1),(0,0,-18))]),
         ["Inspect the seat|Clear debris from the central Ø22.1 seat. Support the underside of the hub and check both printed bushings for flared edges.",
          "Seat the lower copy first|From the top of P03, push one R02 down to the shoulder. Keep it square. Use light hand pressure. It should fit snugly.",
          "Stack the second copy|Push the other R02 into the same seat. Its top should sit flush with the deck. A smooth Ø8 shank should turn freely through both."],
         close(spindle, "R02", (.4,-.64,1.3), (0,0,-18), 48),
         "Top bushing flush", "R02 and R03 in the model are identical. Reprint if a bushing turns in the seat, distorts on insertion or binds on the shaft.")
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
          "Lower the platter gear first|Face the 120-tooth gear down. Center P01 over the bushings. Align the hub and lower the platter without forcing the teeth.",
          "Engage the pinion|Turn slightly to seat the teeth. Inspect at the rim for uneven spacing. Hold the parts together until the axle is fitted."],
         close("P01 P02", "P02", (.13,-.41,-1), (61,0,-12), 57),
         "Mesh seen from below", "The two gear centers are 70.2 mm apart. Their teeth should meet without binding.")
    hub = platter+" R04 R05 P04"
    step(group, "Retain the hub",
         "1 × M8 × 45/90° head, Ø18 max|1 × P04/Thrust spacer|1 × M8/Locknut",
         close(hub, "R04 R05 P04", (.2,-1,.14), (0,0,-15), 255,
               shift={"R04":(0,0,54),"P04":(0,0,-24),"R05":(0,0,-39)},
               arrows=[((0,0,9),(0,0,0)), ((0,0,-55),(0,0,-40)),((0,0,-73),(0,0,-61))]),
         ["Insert the axle from above|Feed the M8 × 45 through P01 and both bushings. The smooth shank must reach at least 32 mm from the top of the head. Seat it flush.",
          "Fit P04 from below|Place the printed thrust spacer against the lower bushing. Support the platter and fully engage the locknut from below.",
          "Adjust end play|Leave 0.1–0.2 mm axial play. Do not preload the bushings. Rotate by hand and check the rim against a fixed pointer for wobble."],
         close(hub, "R05 P04", (.7,-1,-.38), (0,0,-37), 65),
         "Spacer above locknut", "Finish the center nut before closing the base. Check that the nut and shaft cannot reach the wires inside S01.")
    group = "Final assembly"
    closed = sub+" "+hub
    step(group, "Connect the base wiring",
         "M1/Platter motor|M2/Arm motor|DC jack/Rear Ø12.6 hole|Soft clips/Fixed wiring",
         close("S01 RE01 "+feet, "RE01", (.1,-1,2.15), (-19,0,-64), 377,
               marks=[((62,0,-75),-31,-34),((-85,0,-70),-55,-27),((0,100,-76),57,-2)],
               cable=[(-85,-55,-75),(-55,-35,-82),(-36,-27,-82),(31,-27,-82),(56,-12,-81)]),
         ["M1 goes to the platter|Disconnect all power. Support the deck beside S01. Connect the platter motor to its marked M1 lead. Leave slack to lower the deck.",
          "M2 goes to the arm|Reconnect the arm motor to M2. Preserve the winding pairs checked at step 08. Clip both leads clear of posts and the center nut.",
          "Check the fixed DC jack|Check the DC pair from the rear jack to the HAT in B04. Confirm polarity and protection. Keep mains power outside S01."],
         close("S01 RE01", "RE01", (-.89,-1,.22), (-86,-55,-74), 96, cable=[loop[0],loop[2]]),
         "Side opening in S01", "Use the 16 × 22 side opening. Reuse an older S01 only if its slot clears the bundle without rubbing. Leave old Pi holes empty.")
    lift = {k:(0,0,83) for k in hub.split()}
    step(group, "Lower the deck",
         "1 × P03/Loaded deck|1 × S01/Prepared base|4 × posts/Check alignment",
         close(closed, hub, (-.91,-1,.5), (-15,0,-4), 472, shift=lift,
               arrows=[((x,y,58),(x,y,-24)) for x,y in [(-v,-v),(v,-v)]]),
         ["Align the flat edges|Bring the complete platter assembly over S01. Match the flat side of P03 with the flat housing face beside the arm motor.",
          "Watch the cables|Lower slowly. Keep leads clear of posts and the center nut. Stop and lift the deck if a wire catches or a connector moves.",
          "Seat all four corners|Check that P03 contacts all four posts and that its four mounting holes align with the M3 pilots. Never pull a warped deck flat with screws."],
         close("P03 S01 E01", "P03", TOP, (-81,0,-23), 237),
         "Flat side by E01", "Before fastening, check the arm bracket clearance. Make sure no loose part remains in the housing.")
    step(group, "Use the service opening",
         "4 × M3 × 10/Head Ø6 max|1 × P05/Removable plug|90°/Between fasteners",
         service_port,
         ["Align the first hole|Keep power off. Align the Ø8 port with a P03 hole and the pilot in S01. Start one M3 × 10 screw by hand through the port.",
          "Turn a quarter turn|Turn 90° from A to B. Repeat for C and D. Snug the screws evenly by hand. Avoid stripping the posts. Keep heads below the platter.",
          "Close with P05|Press the plug into its Ø12 recess without glue. To remove later, turn an M3 screw a few turns into the pilot hole and pull gently."],
         close("P05 P01", "P05", (.7,-1,.74), (95,0,6), 47, shift={"P05":(0,0,17)},
               arrows=[((95,0,11),(95,0,0))]),
         "Plug goes in last", "Turn the platter once by hand. Check the 2.7 mm nominal skirt gap over the deck and look for rubbing or wobble.")
    commission(closed+" P05")
    calibration()
    hardware_list()


def wiring():
    page("Control electronics", "08   Check the wiring")
    rect(33, 78, 57, 48, INK)
    rect(33, 78, 4, 48, HOT)
    text(63, 112, "08", 29, BOLD, WHITE, 1)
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
        ("Disconnect power and route the leads before plugging in.",
         "Pass both motor leads and the DC pair through the side opening in S01 first. Fit the rear jack. Label M1 and M2. Match each coil to A or B on the HAT. Check polarity and fuse. Use a regulated supply. Avoid a second 5 V feed when the HAT powers the Pi."),
        ("Check the enable lines and current limits.",
         "Check for 2.2 kOhm pull-ups to 3.3 V on both nENBL lines. Add missing ones. M1 uses BCM 12 (pin 32), M2 uses BCM 4 (pin 7). With motors disconnected, verify both stay high at boot and shutdown. Follow the board manual for each current limit."),
        ("Test both bare motors before fitting the gears.",
         "Support the arm beside S01. Set each D switch as shown. Secure both motors and keep shafts clear. Install the Pi kit. Follow the scan app motor tests. Check direction. Shut down, disconnect power and unplug the motors at their motor ends.")]):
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
          "Test in small increments|Follow the mounted-axis tests. Verify direction. Watch B04 clear E05 and S01 over 0–45°. Power down and repeat the brake test.",
          "Supervise the first scan|Calibrate next. Run Low with an empty platter. Monitor motor and HAT temperatures with B04 closed. Stop for heat, sag or missed steps."],
         group_view(scanner, "RE07 E04", (-1,.4,.3), (-125,15,20), 125),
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
    if len(items) != 37:
        raise ValueError("Check the printed parts checklist against the updated BOM")
    page("Reference", "Hardware checklist")
    text(33, 99, "Hardware checklist", 28, BOLD)
    link(W-33, 97, SITE+"#components", "See all specifications", align=2)
    text(33, 123, "Entries marked PRINT are part of the 31 pieces on page 2. Count them only once.", 11, FONT, SUB)
    rows = {
        "Control": "Pi Zero 2 W|Waveshare HAT 15669|microSD|Pull-up resistors|RS10 Pi spacers|M2.5 × 16 screws|M2.5 locknuts|M3 × 12 screws|M3 × 10 screws|RS14 TPU feet",
        "Power": "External DC supply|Panel jack and cable",
        "Drive": "Short bipolar NEMA 17|Four-wire motor lead|M3 × 5 set screw + nut",
        "Turntable": "R02 bushings|M8 × 45 + locknut|M3 × 14 screws|M3 × 10 screws",
        "Elevation": "M4 × 25 + locknuts|M4 × 55 + locknuts|M3 × 10 socket screws|RE02 bushings|M5 × 50 axle kit|RE04 spacer|RE05 shim|M8 × 55 pivot kit|RE06 brake|RE07 guide|M4 × 35 + locknut",
        "Arm": "M4 × 30 low heads|M3 × 16 flange screws",
        "Camera": "IMX519 in ABS|1/4-20 camera screw|CSI ribbon",
        "Wiring": "Sleeve and clips",
        "Printing": "Filament and samples",
    }
    details = [
        "2 × 20 male header", "Original dual DRV8825", "Raspberry Pi OS", "2.2 kOhm to 3.3 V",
        "Ø5.5 × 6, Ø2.9 bore", "90°, head Ø5 max", "Above Pi, below HAT", "B03 to B01", "B04, Ø6 × 2.2 max", "Ø14 × 5 + thin tape",
        "Match board and load", "Ø12.6 opening",
        "1.8°, Ø5 shaft", "Check winding pairs", "1 kit per pinion",
        "Ø22 × 7, Ø8.2 bore", "90°, head Ø18 max", "90° countersunk", "Heads Ø6 max",
        "Upper side plate", "Lower cover", "Arm motor", "Ø11 × 5, Ø5.2 bore",
        "Thin washer + locknut", "Ø7.5 × 8, Ø5.3 bore", "Ø9 × 2, Ø5.3 bore",
        "2 washers + locknut", "Firm TPU, Ø26 × 3", "Ø6 × 12.5, Ø4.2 bore", "Head Ø8 max",
        "Washers + locknuts", "4 washers + 2 nuts¹",
        "Arducam B0371", "8 mm under head", "300 mm, 15 to 22 pins", "Anchor both ends", "PETG + firm TPU",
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
                printed = row["Part"].startswith("Printed ")
                if printed:
                    key = name.split()[0]
                    assert row["Dimensions or reference"].startswith(key+" ")
                    assert int(row["Qty"]) == QUANTITIES[key]
                    rect(x+117,y-9.5,30,12,HOT)
                    text(x+132,y-.5,"PRINT",8,MONO,WHITE,1)
                text(x+36,y,name,9.8,BOLD,INK,limit=80 if printed else 113)
                text(x+151,y,details[n],9.5,FONT,SUB,limit=107)
                n += 1
                y += 21
            y += 4
    rect(33, 726, W-66, .7, LINE)
    text(33, 747, "¹ Use two M3 locknuts and four washers total at the elbow joint. Use plain M3 nuts inside the pinions.", 10, FONT, MAIN)
    text(33, 764, "Prepare a separate arm restraint, a test load and thin double-sided tape for the feet.", 10, FONT, MAIN)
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
