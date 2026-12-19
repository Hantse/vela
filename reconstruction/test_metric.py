"""Project the actual two-page vector PDF through known cameras and recover scale."""
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import json
import math
import shutil
import subprocess
import sys
import tempfile
import numpy as np
import pymupdf
from plyfile import PlyData, PlyElement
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


def check_pi(folder):
    """Run the same two-file helper as the kit, without a mesh dependency."""
    # Following an instruction to tilt the target around its centre should
    # produce a useful view even though its mean displacement is small.
    grid = np.zeros((54, 3), np.float32)
    grid[:, :2] = np.mgrid[-4:5, -2.5:3.5].T.reshape(-1, 2) * 16
    centre = np.array([0., 0., 335.])
    front = cv.projectPoints(grid, np.zeros(3), centre, K, None)[0].reshape(-1, 1, 2)
    tilted = cv.projectPoints(grid, np.array([.4, 0., 0.]), centre, K, None)[0].reshape(-1, 1, 2)
    assert m.same_pose(front, front[::-1] + .1, W)
    assert not m.same_pose(front, tilted, W)

    app = folder.parent / "pi"
    app.mkdir()
    root = Path(__file__).resolve().parents[1]
    script = shutil.copy(root / "logiciel/calibrate.py", app)
    shutil.copy(root / "reconstruction/metric.py", app)
    (app / "plyfile.py").write_text("raise ImportError('Not installed on the Pi')\n")

    def run(*args, fail=False):
        proc = subprocess.run([sys.executable, "-X", "utf8", script, *map(str, args)], cwd=folder,
                              capture_output=True, encoding="utf-8", timeout=60)
        if fail:
            assert proc.returncode != 0 and not proc.stdout and "Traceback" not in proc.stderr, proc
            return proc.stderr
        assert proc.returncode == 0, proc
        return json.loads(proc.stdout)

    assert run("check") == {"ok": True}
    cues = set()
    for i in range(1, 13):
        result = run("inspect", W, H, f"image_{i:04}.jpg", i - 1)
        assert result["accepted"], result
        cues.add(result["message"])
    assert len(cues) == 12
    assert "déjà" in run("inspect", W, H, "image_0002.jpg", 12)["message"]
    sample = m.gray(folder / "image_0013.jpg", W, H)
    for image in (np.full_like(sample, 255), cv.GaussianBlur(sample, (0, 0), 5)):
        cv.imwrite(str(folder / "candidate.jpg"), image)
        assert not run("inspect", W, H, "candidate.jpg", 12)["accepted"]

    assert "12" in run("solve", W, H, 16, 11, fail=True)
    # Ignore all uncommitted shots, even broken JPEGs. Use only the first 12.
    (folder / "candidate.jpg").write_bytes(b"partial")
    result = run("solve", W, H, 16, 12)
    print("Pi intrinsics", result)
    assert abs(result["params"][0]/F-1) < .02 and result["rms"] < .75 and result["used"] == 12
    cache = folder / "corners.json"
    original = cache.read_bytes()
    cache.write_text("{broken")
    assert run("solve", W, H, 16, 12)["used"] == 12
    cache.write_bytes(original)
    (folder / "image_0004.jpg").write_bytes(b"truncated")
    assert "incompatible" in run("solve", W, H, 16, 12, fail=True)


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


def cube_mesh(path, *, yaw=7, missing=None, offset=(2., -3.), sparse=False):
    """Five noisy faces, uneven sampling, a large table and isolated outliers."""
    rng = np.random.default_rng(42)
    size = np.array([50.45, 49.75, 50.12])
    rot = cv.Rodrigues(np.array([0., 0., math.radians(yaw)]))[0]
    clouds, triangles = [], []
    for axis, sign in ((0, -1), (0, 1), (1, -1), (1, 1), (2, 1), (2, -1)):
        if missing == (axis, sign):
            continue
        n = 41 if axis != 1 else 29
        uv = np.linspace(-.5, .5, n)
        grid = np.column_stack([v.ravel() for v in np.meshgrid(uv, uv)])
        if sparse and axis == 0:
            grid[:, 0] *= .12
        if axis == 2 and sign == -1:
            cloud = np.column_stack((grid * 195, np.zeros(len(grid))))
        else:
            cloud = np.insert(grid, axis, sign / 2, axis=1) * size
            cloud = cloud @ rot.T + [*offset, size[2] / 2]
        cloud += rng.normal(0, .11, cloud.shape)
        ids = np.arange(n*n).reshape(n, n)[:-1, :-1].ravel() + sum(map(len, clouds))
        triangles.extend([np.column_stack((ids, ids+1, ids+n)),
                          np.column_stack((ids+1, ids+n+1, ids+n))])
        clouds.append(cloud)
    clouds.append(rng.uniform([-42, -42, 3], [42, 42, 75], (450, 3)))
    # ring() projects PDF coordinates (+Y down, +Z away from camera).
    xyz = np.vstack(clouds) * [.1, -.1, -.1]
    vertices = np.empty(len(xyz), dtype=[(k, "f4") for k in "xyz"])
    for i, key in enumerate("xyz"):
        vertices[key] = xyz[:, i]
    faces = np.empty(sum(map(len, triangles)), dtype=[("vertex_indices", "i4", (3,))])
    faces["vertex_indices"] = np.vstack(triangles)
    PlyData([PlyElement.describe(vertices, "vertex"), PlyElement.describe(faces, "face")]).write(str(path))
    return size


def check_cube(root, groups, focal):
    for name, params in [("cube", {}), ("turned", dict(yaw=-9)), ("missing", dict(missing=(0, 1))),
                         ("no-top", dict(missing=(2, 1))), ("misaligned", dict(yaw=35)),
                         ("strip", dict(sparse=True)), ("off-center", dict(offset=(12, 0)))]:
        src, dst = root / "cube-src.ply", root / (name + "-mm.ply")
        actual = cube_mesh(src, **params)
        report = m.factor_mm(groups, focal, 140, check_cube=True)
        m.write_mesh(src, dst, report)
        assert dst.exists()
        stored = json.loads(dst.with_suffix(".json").read_text())
        if name in ("cube", "turned"):
            print(name, stored.get("cubeMeasuredMm", stored.get("cubeReason")))
            np.testing.assert_allclose(stored["cubeMeasuredMm"], actual, atol=.06)
            assert "cubeError" not in stored
        else:
            assert stored.get("cubeError") and "cubeMeasuredMm" not in stored, (name, stored)

    # Arbitrary COLMAP pose, with only a subset of visible reference IDs.
    r = cv.Rodrigues(np.array([1.2, -.8, .75]))[0]
    ids = [0, 1, 4, 6, 9]
    a = np.array(ids) * (math.pi / 6)
    centers = np.column_stack((70*np.sin(a), 70*np.cos(a), np.zeros_like(a))) @ r + [75, -129, 10]
    frame = m.disc_frame(ids, centers, 140)
    np.testing.assert_allclose(frame["axes"], r, atol=1e-8)
    np.testing.assert_allclose(frame["originMm"], [75, -129, 10], atol=1e-8)
    weak = m.factor_mm({i: groups[i] for i in [0, 4, 8]}, focal, 140, check_cube=True)
    assert weak["cubeError"] and "discFrame" not in weak


def check(root):
    cal, scan = root / "cal", root / "scan"
    cal.mkdir()
    scan.mkdir()
    boards(cal)
    result = m.solve(cal, W, H, 16)
    print("Estimated intrinsics", result)
    assert abs(result["params"][0]/F-1) < .02 and result["rms"] < .75
    check_pi(cal)
    ring(scan)
    groups, focal = m.observations(scan, scan)
    assert len(groups) == 12
    report = m.factor_mm(groups, focal, 140)
    print("Scale", report)
    assert abs(report["mmPerUnit"]-10) < .05
    assert "discFrame" not in report and "cubeMeasuredMm" not in report
    check_cube(root, groups, focal)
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
            raw = PlyData.read(str(ply))
            raw.text = False
            raw.write(str(ply))
        output = root / (mode + ".ply")
        m.write_mesh(ply, output, report)
        mesh = PlyData.read(str(output))
        assert abs(mesh["vertex"]["x"][1] - 20) < .1 and "Vela units mm" in mesh.comments
        assert list(mesh["face"]["vertex_indices"][0]) == [0,1,2]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
