"""Vela optical calibration (Pi and PC) and metric reconstruction (PC only)."""
# SPDX-License-Identifier: GPL-3.0-only
import argparse
from collections import defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import sys

try:
    import cv2 as cv
    import numpy as np
except ImportError as exc:
    if __name__ != "__main__":
        raise
    print(f"{exc}. Install requirements-metric.txt in the node's Python environment.", file=sys.stderr)
    sys.exit(3)

cv.setNumThreads(2)
PATTERN = (9, 6)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def gray(path, width, height):
    # The scanner and COLMAP both use the original, unrotated sensor coordinates.
    image = cv.imdecode(np.fromfile(path, dtype=np.uint8),
                        cv.IMREAD_GRAYSCALE | cv.IMREAD_IGNORE_ORIENTATION)
    require(image is not None and image.shape == (height, width),
            f"Missing or incompatible frame {path.name}")
    return image


def board_corners(frame, max_side=1600, *, check_sharpness=False):
    """Detect on a reduced image, then refine in full-resolution sensor coordinates."""
    height, width = frame.shape
    factor = min(1., max_side / max(width, height))
    small = cv.resize(frame, None, fx=factor, fy=factor, interpolation=cv.INTER_AREA)
    found, corners = cv.findChessboardCornersSB(small, PATTERN)
    require(found, "Board not found")
    if check_sharpness:
        # Width in pixels of the 10–90% transition across light/dark boundaries.
        for vertical in (False, True):
            edge, black, white, _ = cv.estimateChessboardSharpness(
                small, PATTERN, corners, vertical=vertical)[0]
            require(0 < edge <= 3.5 and white - black >= 35, "Blurred board")
    corners = ((corners + .5) * np.array([width/small.shape[1], height/small.shape[0]]) - .5).astype(np.float32)
    return cv.cornerSubPix(frame, corners, (5, 5), (-1, -1),
                           (cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 25, .02)).reshape(-1, 1, 2)


def same_pose(corners, ref, width):
    # Numbering can run in either direction. A board tilted around its centre
    # moves very little on average, yet its opposite edges change length.
    def taper(view):
        quad = view[[0, 8, 53, 45], 0]
        edges = np.linalg.norm(np.roll(quad, -1, axis=0) - quad, axis=1)
        return (edges[:2] - edges[2:]) / np.maximum(edges[:2] + edges[2:], 1)

    for candidate in (corners, corners[::-1]):
        if np.linalg.norm(candidate - ref, axis=2).mean() < .012 * width:
            return np.max(np.abs(taper(candidate) - taper(ref))) < .025
    return False


def validate_view(corners, points, width, height):
    require(corners.shape == (54, 1, 2) and np.isfinite(corners).all()
            and (corners >= 0).all() and (corners < [width, height]).all(), "Invalid corners")
    require(cv.contourArea(cv.convexHull(corners)) >= .025 * width * height, "Board too small")
    require(not any(same_pose(corners, ref, width) for ref in points), "Duplicate board")


def solve(images, width, height, square):
    paths = sorted(p for p in images.iterdir() if p.suffix.lower() in (".jpg", ".jpeg"))
    require(12 <= len(paths) <= 24, "Take 12 to 24 different photographs")
    points = []
    for path in paths:
        frame = gray(path, width, height)
        try:
            corners = board_corners(frame)
            validate_view(corners, points, width, height)
        except ValueError:
            continue
        points.append(corners)
    return solve_points(points, width, height, square)


def solve_points(points, width, height, square):
    require(1 <= square <= 100 and min(width, height) >= 240, "Invalid board or camera dimensions")
    require(len(points) >= 10, "Fewer than 10 usable, distinct board views")
    grid = np.zeros((54, 3), np.float32)
    grid[:, :2] = np.mgrid[0:9, 0:6].T.reshape(-1, 2) * square
    for attempt in range(2):
        rms, k, dist, rotations, _, _, _, errors = cv.calibrateCameraExtended(
            [grid] * len(points), points, (width, height), None, None, flags=cv.CALIB_FIX_K3)
        keep = [p for p, e in zip(points, errors.ravel()) if e <= max(1.25, 2.5 * np.median(errors))]
        if len(keep) == len(points) or attempt:
            break
        require(len(keep) >= 10, "Too many poor corner detections")
        points = keep
    fx, fy, cx, cy = k[0, 0], k[1, 1], k[0, 2], k[1, 2]
    all_xy = np.vstack(points).reshape(-1, 2)
    normals = np.array([cv.Rodrigues(r)[0][:, 2] for r in rotations])
    require(np.min(np.abs(normals @ normals.T)) < math.cos(math.radians(15))
            and np.all(np.ptp(all_xy, axis=0) > np.array([width, height]) * .52),
            "Vary board tilt and cover more of the frame")
    require(0 <= rms <= 1.5 and np.max(errors) <= 3.0 and .3 * width < fx < 4 * width
            and .85 < fx / fy < 1.15 and .25 < cx / width < .75 and .25 < cy / height < .75
            and np.all(np.abs(dist.ravel()[:4]) < [2., 4., .1, .1]), "Unreliable camera calibration")
    # OpenCV labels the top-left pixel centre (0,0), COLMAP labels it (0.5,0.5).
    return dict(width=width, height=height, params=[float(v) for v in
                (fx, fy, cx + .5, cy + .5, *dist.ravel()[:4])], rms=float(rms), used=len(points))


def poses(model):
    with (model / "images.txt").open(encoding="utf-8") as lines:
        for line in lines:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.strip().split(maxsplit=9)
            next(lines)  # POINTS2D, possibly empty
            require(len(fields) == 10, "Invalid COLMAP pose")
            name = fields[9]
            require(Path(name).name == name and name.lower().endswith((".jpg", ".jpeg"))
                    and "\\" not in name, "Unexpected image name")
            q = np.array(fields[1:5], dtype=float)
            require(abs(np.linalg.norm(q) - 1.) < .001, "Invalid rotation")
            w, x, y, z = q / np.linalg.norm(q)
            r = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                          [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                          [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
            yield name, fields[8], r, np.array(fields[5:8], dtype=float)


def observations(images, model):
    cameras = [line.split() for line in (model / "cameras.txt").read_text().splitlines()
               if line.strip() and not line.startswith("#")]
    require(len(cameras) == 1 and len(cameras[0]) == 12 and cameras[0][1] == "OPENCV",
            "A single OPENCV camera is required")
    camera = cameras[0]
    width, height = map(int, camera[2:4])
    fx, fy, cx, cy, *dist = map(float, camera[4:])
    k = np.array([[fx, 0, cx - .5], [0, fy, cy - .5], [0, 0, 1.]])
    params = cv.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv.aruco.CORNER_REFINE_SUBPIX
    dictionary = cv.aruco.getPredefinedDictionary(cv.aruco.DICT_4X4_50)
    detector = cv.aruco.ArucoDetector(dictionary, params)
    groups = defaultdict(list)
    for name, camera_id, r, t in poses(model):
        require(camera_id == camera[0], "Unknown camera")
        frame = gray(images / name, width, height)
        corners, ids, _ = detector.detectMarkers(frame)
        if ids is None:
            continue
        for marker, quad in zip(ids.ravel(), corners):
            if marker >= 12 or np.count_nonzero(ids == marker) != 1 or cv.contourArea(quad) < 225:
                continue
            xy = cv.undistortPoints(quad.reshape(4, 1, 2), k, np.array(dist)).reshape(4, 2)
            groups[int(marker)].append((np.column_stack((r, t)), xy))
    return groups, max(fx, fy)


def triangulate(observations, focal):
    """Triangulate each corner from the registered poses with outlier rejection."""
    ps = np.stack([p for p, _ in observations])
    corners = np.stack([xy for _, xy in observations])
    result = []
    for xy in corners.transpose(1, 0, 2):
        a = ps[:, :2, :] - xy[:, :, None] * ps[:, 2:3, :]
        rays = np.einsum("ni,nij->nj", np.column_stack((xy, np.ones(len(xy)))), ps[:, :, :3])
        rays /= np.linalg.norm(rays, axis=1, keepdims=True)

        def fit(indices):
            m = a[indices].reshape(-1, 4)
            v = np.linalg.svd(m, full_matrices=False)[2][-1]
            if abs(v[3]) < 1e-10:
                return None, np.zeros(len(xy), bool)
            projected = ps @ (v / v[3])
            depth = projected[:, 2]
            residual = np.linalg.norm(projected[:, :2] / np.maximum(depth[:, None], 1e-10) - xy, axis=1)
            return v[:3] / v[3], (depth > 0) & (residual * focal < 3.0)

        valid = np.ones(len(xy), bool)
        point, best = fit(valid)
        if not best.all():
            rng = np.random.default_rng(42)
            for _ in range(48):
                pair = rng.choice(len(xy), 2, replace=False)
                _, inliers = fit(pair)
                if inliers.sum() > best.sum():
                    best = inliers
        if best.sum() < max(3, .6 * len(xy)):
            return None
        point, valid = fit(best)
        if valid.sum() < max(3, .6 * len(xy)) or np.min(np.abs(rays[valid] @ rays[valid].T)) > .985:
            return None
        result.append(point)
    return np.array(result)


def factor_mm(groups, focal, reference, *, check_cube=False):
    require(130 <= reference <= 150, "Measure markers 00 to 06 in millimetres")
    markers = {}
    for key, obs in groups.items():
        if len(obs) >= 3:
            corners = triangulate(obs, focal)
            if corners is not None:
                markers[key] = corners
    require(len(markers) >= 3, "At least three markers must survive triangulation")
    # Compare chords of the known regular 12-gon across the entire visible disc.
    chords = []
    for a, b in combinations(sorted(markers), 2):
        fraction = math.sin((b - a) * math.pi / 12)
        length = np.linalg.norm(markers[a].mean(axis=0) - markers[b].mean(axis=0))
        if fraction > .45 and length > 1e-9:
            chords.append((a, b, fraction, reference * fraction / length))
    require(len(chords) >= 3, "Markers cover too little of the disc")
    estimate = np.median([e[3] for e in chords])
    good = [e for e in chords if abs(e[3]/estimate - 1) < .025]
    require(len(good) >= max(3, .90 * len(chords)) and max(e[2] for e in good) > .85,
            "Inconsistent target geometry or insufficient coverage")
    scale = float(np.median([e[3] for e in good]))
    ids = sorted({i for a,b,_,_ in good for i in [a,b]})
    edges = [np.linalg.norm(c - np.roll(c, 1, axis=0), axis=1) for c in (markers[i] for i in ids)]
    require(np.quantile(np.abs(np.array(edges) * scale / (18 * reference/140) - 1), .8) < .08,
            "Marker sizes disagree with disc diameter")
    report = dict(mmPerUnit=scale, referenceMm=reference, markers=ids, chords=len(good))
    if check_cube:
        centers = np.array([markers[i].mean(axis=0) for i in ids]) * scale
        try:
            report["discFrame"] = disc_frame(ids, centers, reference)
        except (ValueError, np.linalg.LinAlgError) as exc:
            report.update(cubeError=True, cubeReason=str(exc))
    return report


def disc_frame(ids, centers, reference):
    """Rigid fit of the disc in the scaled COLMAP frame. No second scale fit."""
    angle = np.array(ids) * (math.pi / 6)
    target = np.column_stack((np.sin(angle), np.cos(angle))) * (reference / 2)
    # X points from 09 to 03, Y from 06 to 00. X cross Y points above the paper.
    u, spread, vt = np.linalg.svd((target - target.mean(axis=0)).T @
                                  (centers - centers.mean(axis=0)), full_matrices=False)
    require(len(ids) >= 4 and spread[1] > (.3 * reference)**2,
            "Too few distributed markers for the cube coordinate frame")
    xy = u @ vt
    offsets = centers - target @ xy
    origin = offsets.mean(axis=0)
    residual = np.linalg.norm(offsets - origin, axis=1)
    require(np.max(residual) < 1.2 and np.mean(residual**2) < .6**2,
            "Inconsistent marker positions for the cube coordinate frame")
    axes = np.vstack((xy, np.cross(xy[0], xy[1])))
    return dict(originMm=origin.tolist(), axes=axes.tolist())


def face_patch(points, axis, sign):
    """Fit one planar patch away from the rounded edges and the table."""
    # Top patch: central 30 × 30 mm. Side patches: 6–36 mm above the disc.
    indices = [i for i in range(3) if i != axis]
    uv = points[:, indices]
    if axis != 2:
        uv[:, 1] -= 21
    mask = (np.abs(uv) < 15).all(axis=1) & (points[:, axis] * sign > (25 if axis == 2 else 10))
    patch, uv = points[mask], uv[mask]
    label = ("+" if sign == 1 else "-") + "XYZ"[axis]
    require(len(patch) >= 80, f"Insufficient data on {label}")

    # Cap the influence of densely tessellated areas. Reject a narrow strip
    # even if it contains thousands of perfectly coplanar vertices.
    _, keep = np.unique(np.floor(uv * 2).astype(int), axis=0, return_index=True)
    patch, uv = patch[keep], uv[keep]
    require(len(patch) >= 80, f"Sparse surface on {label}")
    depth = patch[:, axis]
    design = np.column_stack((uv, np.ones(len(uv))))
    # Consensus over random triples, then least squares on the inliers.
    rng = np.random.default_rng(42)
    triples = np.column_stack((uv, depth))[rng.integers(len(uv), size=(128, 3))]
    normal = np.cross(triples[:, 1] - triples[:, 0], triples[:, 2] - triples[:, 0])
    valid = np.abs(normal[:, 2]) > 1e-6
    normal = normal[valid]
    slopes = -normal[:, :2] / normal[:, 2, None]
    anchor = triples[valid, 0]
    hypotheses = np.column_stack((slopes, anchor[:, 2] - np.sum(slopes * anchor[:, :2], axis=1)))
    require(len(hypotheses) > 0, f"Degenerate surface on {label}")
    votes = np.abs(design @ hypotheses.T - depth[:, None]) < .65
    inliers = votes[:, votes.sum(axis=0).argmax()]
    for _ in range(3):
        require(inliers.mean() >= .65, f"Unreliable plane on {label}")
        plane = np.linalg.lstsq(design[inliers], depth[inliers], rcond=None)[0]
        residual = np.abs(design @ plane - depth)
        inliers = residual < .65
    require(np.quantile(residual, .7) < .5, f"Rough or curved surface on {label}")
    cells = np.floor((uv[inliers] + 15) / 6).astype(int)
    coverage = np.bincount(cells[:, 0] * 5 + cells[:, 1], minlength=25)
    require(np.count_nonzero(coverage >= 2) >= 17, f"Incomplete coverage of {label}")
    require(abs(plane[1]) < .05 and abs(plane[0]) < (.05 if axis == 2 else .25),
            f"Cube tilted or misaligned on {label}")
    return patch[inliers], plane


def measure_cube(vertices, frame):
    """Measure five visible faces. Caliper dimensions never enter the estimator."""
    axes, origin = np.array(frame["axes"]), np.array(frame["originMm"])
    batches = []
    for start in range(0, vertices.count, 100000):
        cloud = np.column_stack([vertices[k][start:start+100000] for k in "xyz"])
        local = (cloud - origin) @ axes.T
        x, y, z = local.T
        batches.append(local[(np.abs(x) < 42) & (np.abs(y) < 42) & (z > 3) & (z < 75)])
    points = np.concatenate(batches)
    _, top = face_patch(points, 2, 1)
    sides, yaw = [], []
    for axis in (0, 1):
        for sign in (-1, 1):
            patch, plane = face_patch(points, axis, sign)
            sides.append(patch)
            yaw.append(math.atan(plane[0] * (-1 if axis == 0 else 1)))
    angle = float(np.median(yaw))
    require(max(abs(a-angle) for a in yaw) < math.radians(2),
            "Side planes are not mutually square")
    # Correct small placement errors without sorting or swapping the axes.
    c, s = math.cos(angle), math.sin(angle)
    xy = np.array([[c, s], [-s, c]])
    limits = np.array([np.median(p[:, :2] @ xy[i//2]) for i, p in enumerate(sides)]).reshape(2, 2)
    center = limits.mean(axis=1) @ xy
    require(np.max(np.abs(center)) <= 8, "Center the cube on the disc")
    height = top[2] + center @ top[:2]  # Paper plane is Z = 0. The underside is hidden.
    sizes = np.r_[limits[:, 1] - limits[:, 0], height]
    require(np.all((sizes >= 25) & (sizes <= 75)), "Unexpected size for the 50 mm test cube")
    return sizes.tolist()


def write_mesh(src, dst, report):
    from plyfile import PlyData

    mesh = PlyData.read(str(src), mmap=False)
    require(mesh["vertex"].count and mesh["face"].count, "Empty surface")
    for axis in "xyz":
        field = mesh["vertex"][axis]
        require(field.dtype.kind == "f", "Non-floating point PLY coordinates")
        field *= report["mmPerUnit"]
        require(np.all(np.isfinite(field)), "Non-finite mesh")
    if "discFrame" in report:
        try:
            report["cubeMeasuredMm"] = measure_cube(mesh["vertex"], report["discFrame"])
        except (ValueError, np.linalg.LinAlgError) as exc:
            # A valid metric mesh remains useful even with an incomplete cube.
            report.update(cubeError=True, cubeReason=str(exc))
    mesh.comments = [*mesh.comments, "Vela units mm"]
    with dst.open("xb") as stream:
        mesh.write(stream)
    dst.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = parser.add_subparsers(dest="task", required=True)
    calibrate = tasks.add_parser("calibrate")
    scale = tasks.add_parser("scale")
    for cmd in (calibrate, scale):
        cmd.add_argument("--images", type=Path, required=True)
        cmd.add_argument("--output", type=Path, required=True)
    calibrate.add_argument("--square-mm", type=float, required=True)
    calibrate.add_argument("--width", type=int, required=True)
    calibrate.add_argument("--height", type=int, required=True)
    scale.add_argument("--model", type=Path, required=True)
    scale.add_argument("--reference-mm", type=float, required=True)
    scale.add_argument("--mesh", type=Path, required=True)
    scale.add_argument("--check-cube", action="store_true", help="Measure the centered test cube")
    args = parser.parse_args()
    if args.task == "calibrate":
        result = solve(args.images, args.width, args.height, args.square_mm)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, allow_nan=False)
    else:
        groups, focal = observations(args.images, args.model)
        report = factor_mm(groups, focal, args.reference_mm, check_cube=args.check_cube)
        write_mesh(args.mesh, args.output, report)
        print(json.dumps(report, allow_nan=False), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"Vela metric worker: {exc}")
