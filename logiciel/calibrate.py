"""Local optical calibration helper. The Rust service owns capture and session state."""
# SPDX-License-Identifier: GPL-3.0-only
import argparse
import json
import os
from pathlib import Path
import sys
import zlib

# Load the installed helper beside this script, or the same source in a checkout.
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here if (here / "metric.py").is_file() else here.parent / "reconstruction"))
os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
try:
    import metric
    from metric import cv, np, require
except ImportError:
    sys.exit("OpenCV ou NumPy manque sur le Pi. Réinstalle le kit Vela.")

cv.setNumThreads(1)
CACHE = Path("corners.json")
# Suggestions only. Detection still accepts any useful pose. Alternating the
# near edge introduces changes of perspective even without moving the arm.
NEXT_POSES = (
    "Rapproche un peu le bord gauche du damier de la caméra.",
    "Rapproche maintenant le bord droit.",
    "Incline le haut du damier vers la caméra.",
    "Incline le bas du damier vers la caméra.",
    "Décale le damier vers la gauche du cadre.",
    "Décale-le vers la droite en gardant toutes les cases visibles.",
    "Remonte le damier vers le haut du cadre.",
    "Descends le damier vers le bas du cadre.",
    "Recule un peu le damier en l’inclinant.",
    "Rapproche le coin supérieur gauche de la caméra.",
    "Rapproche le coin inférieur droit de la caméra.",
    "Recentre le damier et rapproche-le un peu de la caméra.",
)
MESSAGES = {
    "Board not found": "Damier non détecté. Montre les 10 × 7 cases en entier, avec une marge claire.",
    "Blurred board": "Image floue ou peu contrastée. Stabilise le damier et vérifie la lumière et la netteté.",
    "Board too small": "Rapproche le damier en gardant toutes les cases visibles.",
    "Duplicate board": "Vue déjà prise. Incline le damier ou déplace-le vers un autre bord.",
    "Invalid corners": "Détection incertaine. Éloigne le damier du bord de l’image.",
    "Vary board tilt and cover more of the frame":
        "Varie davantage les inclinaisons et les positions du damier, y compris vers les bords.",
    "Fewer than 10 usable, distinct board views": "Il faut au moins dix vues nettes et différentes.",
    "Too many poor corner detections": "Trop de détections incertaines. Vérifie la netteté et la planéité du damier.",
    "Unreliable camera calibration": "Profil optique incertain. Reprends la série avec un damier plat et bien net.",
}


def load_cache():
    # This disposable index only saves redetecting corners in the same JPEG.
    # Keep the accepted shot count and the order authoritative on the Rust side.
    try:
        if CACHE.stat().st_size <= 128 * 1024:
            checksum, data = json.loads(CACHE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and zlib.crc32(json.dumps(data).encode()) == checksum:
                return data
    except (OSError, ValueError, TypeError, RecursionError):
        pass
    return {}


def save_cache(data):
    checksum = zlib.crc32(json.dumps(data, allow_nan=False).encode())
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps([checksum, data]), encoding="utf-8")
    tmp.replace(CACHE)


def detect(path, width, height):
    # A 16 MP sensor only needs one grayscale frame at a time. Limit the
    # detector's image pyramid to 864 px and refine on the original sensor.
    return metric.board_corners(metric.gray(path, width, height), 864, check_sharpness=True)


def stamp(path, width, height):
    stat = path.stat()
    return [1, width, height, stat.st_ino, stat.st_size, stat.st_mtime_ns]


def previous_views(width, height, count):
    cache = load_cache()
    points = []
    for number in range(1, count + 1):
        path = Path(f"image_{number:04}.jpg")
        key = str(number)
        expected = stamp(path, width, height)
        entry = cache.get(key)
        if isinstance(entry, list) and len(entry) == 2 and entry[0] == expected:
            try:
                corners = np.asarray(entry[1], dtype=np.float32)
                metric.validate_view(corners, points, width, height)
                points.append(corners)
                continue
            except (TypeError, ValueError, OverflowError):
                pass  # Recompute any invalid cache entry from the actual photo.
        try:
            corners = detect(path, width, height)
            metric.validate_view(corners, points, width, height)
        except ValueError as exc:
            # A series started in manual mode can include unusable views.
            if str(exc) not in MESSAGES:
                raise
            continue
        cache[key] = [expected, corners.tolist()]
        points.append(corners)
    return points, cache


def inspect(width, height, candidate, count):
    require(0 <= count < 24 and candidate.name == str(candidate) and candidate.suffix.lower() == ".jpg",
            "Cliché de calibration invalide.")
    points, cache = previous_views(width, height, count)
    try:
        corners = detect(candidate, width, height)
        metric.validate_view(corners, points, width, height)
    except ValueError as exc:
        if str(exc) not in MESSAGES:
            raise
        return dict(accepted=False, message=MESSAGES[str(exc)])
    cache[str(count + 1)] = [stamp(candidate, width, height), corners.tolist()]
    save_cache(cache)
    return dict(accepted=True, message="Vue validée. " + NEXT_POSES[count % len(NEXT_POSES)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("check")
    for name in ("inspect", "solve"):
        command = commands.add_parser(name)
        command.add_argument("width", type=int)
        command.add_argument("height", type=int)
        if name == "inspect":
            command.add_argument("candidate", type=Path)
        else:
            command.add_argument("square", type=float)
        command.add_argument("count", type=int)
    args = parser.parse_args()
    require(all(hasattr(cv, f) for f in ("findChessboardCornersSB", "estimateChessboardSharpness",
                                         "calibrateCameraExtended")), "Version d’OpenCV incompatible sur le Pi.")
    if args.action == "check":
        return dict(ok=True)
    require(min(args.width, args.height) >= 240, "Résolution de la caméra incorrecte.")
    if args.action == "inspect":
        return inspect(args.width, args.height, args.candidate, args.count)
    require(12 <= args.count <= 24, "Prends entre 12 et 24 photos du damier.")
    require(1 <= args.square <= 100, "Une case doit mesurer de 1 à 100 mm.")
    points, _ = previous_views(args.width, args.height, args.count)
    return metric.solve_points(points, args.width, args.height, args.square)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), allow_nan=False, ensure_ascii=False))
    except ValueError as exc:
        reason = str(exc)
        if reason.startswith("Missing or incompatible frame"):
            sys.exit("Photo absente ou incompatible. Recommence la série.")
        sys.exit(MESSAGES.get(reason, reason))
    except OSError:
        sys.exit("Impossible de lire ou enregistrer la série. Vérifie les photos et l’espace libre.")
    except (cv.error, np.linalg.LinAlgError, MemoryError):
        sys.exit("Échec du calcul optique. Vérifie le damier et les ressources du Pi.")
