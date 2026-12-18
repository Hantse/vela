"""Project the actual two-page vector PDF through known cameras and recover scale."""
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import math
import tempfile
import numpy as np
import pymupdf
import metric as m
from metric import cv

W, H, F = 1280, 960, 1200
K = np.array([[F, 0., W/2-.5], [0., F, H/2-.5], [0., 0., 1.]])
PDF = Path(__file__).resolve().parents[1] / "docs" / "vela-targets-a4.pdf"


def target(page, y, w, h):
    # Sample the printable artwork at eight pixels per millimetre.
    with pymupdf.open(PDF) as doc:
        pix = doc[page].get_pixmap(matrix=pymupdf.Matrix(8 * 25.4 / 72, 8 * 25.4 / 72),
                                   colorspace=pymupdf.csGRAY)
        img = np.frombuffer(pix.samples, np.uint8).reshape((pix.height, pix.width))
        return img[(y-h//2)*8:(y+h//2)*8, (105-w//2)*8:(105+w//2)*8].copy()


def picture(img, rot, t):
    h, w = img.shape
    to_plane = np.array([[.125, 0, (.5-w/2)/8], [0, .125, (.5-h/2)/8], [0, 0, 1]])
    projection = K @ np.column_stack((rot[:, :2], t)) @ to_plane
    return cv.warpPerspective(img, projection, (W, H), borderValue=255)


def boards(folder):
    img = target(1, 131, 194, 146)
    rng = np.random.default_rng(42)
    for i in range(16):
        rot = cv.Rodrigues(rng.uniform(-.45, .45, size=3))[0]
        t = [rng.uniform(-52, 52), rng.uniform(-41, 41), rng.uniform(328, 365)]
        cv.imwrite(str(folder / f"image_{i+1:04}.jpg"), picture(img, rot, t))


def ring(folder):
    img = target(0, 136, 176, 176)
    (folder / "cameras.txt").write_text(f"1 OPENCV {W} {H} {F} {F} {W/2} {H/2} 0 0 0 0\n")
    with (folder / "images.txt").open("w") as stream:
        for i in range(12):
            angle = 2*math.pi*i/12
            vec = np.array([.63*math.cos(angle), .63*math.sin(angle), .12])
            rot = cv.Rodrigues(vec)[0]
            rad = np.linalg.norm(vec)
            q = [math.cos(rad/2), *(vec/rad*math.sin(rad/2))]
            name = f"image_{i+1:04}.jpg"
            cv.imwrite(str(folder / name), picture(img, rot, [0, 0, 310]))
            # Camera coordinates are in arbitrary reconstruction units, here 10 mm per unit.
            stream.write(f"{i+1} " + " ".join(map(str, q)) + f" 0 0 31 1 {name}\n\n")


def check(root):
    cal, scan = root / "cal", root / "scan"
    cal.mkdir()
    scan.mkdir()
    boards(cal)
    result = m.solve(cal, W, H, 16)
    print("Estimated intrinsics", result)
    assert abs(result["params"][0]/F-1) < .02 and result["rms"] < .75
    ring(scan)
    groups, focal = m.observations(scan, scan)
    assert len(groups) == 12
    report = m.factor_mm(groups, focal, 140)
    print("Scale", report)
    assert abs(report["mmPerUnit"]-10) < .05
    for bad in [{0: groups[0]}, {i: groups[i] for i in (0,1,2)},
                {i: groups[(5*i) % 12] for i in range(12)}]:
        try:
            m.factor_mm(bad, focal, 140)
        except ValueError:
            pass
        else:
            raise AssertionError("Inconsistent scale accepted")
    ply = root / "sample.ply"
    ply.write_text("ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\n"
                   "property float z\nelement face 1\nproperty list uchar int vertex_indices\n"
                   "end_header\n0 0 0\n2 0 0\n0 1 0\n3 0 1 2\n")
    for mode in ("ascii", "binary"):
        if mode == "binary":
            raw = m.PlyData.read(str(ply))
            raw.text = False
            raw.write(str(ply))
        output = root / (mode + ".ply")
        m.write_mesh(ply, output, report)
        mesh = m.PlyData.read(str(output))
        assert abs(mesh["vertex"]["x"][1] - 20) < .1 and "Vela units mm" in mesh.comments
        assert list(mesh["face"]["vertex_indices"][0]) == [0,1,2]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
