"""Reconstruit scanner.bin avec Python 3, sans fichier CAO ni bibliothèque externe.

Repère de la scène en millimètres, Y vertical. À 0° le centre optique
est sur +Z et regarde vers le pivot (0, 40, 0). Ces formes simplifiées
sont exclusivement destinées à l'affichage.
"""
import argparse
import json
import math
import struct
from pathlib import Path

OUTPUT = Path(__file__).parent / "ui" / "wwwroot" / "scanner.bin"


def circle(radius, steps):
    for i in range(steps):
        a = math.tau * i / steps
        yield radius * math.cos(a), radius * math.sin(a)


def housing(width, height, radius):
    # Portrait, sortie CSI à gauche vue du dos. Le centre de l'optique
    # est décalé de 0,1391 mm à droite par rapport à celui du boîtier.
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for j in range(7):
            a = (i + j / 6) * math.pi / 2
            yield (sx * (width / 2 - radius) + radius * math.cos(a) - 0.1391,
                   sy * (height / 2 - radius) + radius * math.sin(a))


def prism(name, group, sections):
    # Les sections sont parcourues dans le sens trigonométrique.
    vertices, indices = [], []
    for z, section in sections:
        start = len(vertices)
        for x, y in section:
            vertices.append((x, z, -y) if group == "table" else (x, y + 40, z))
        count = len(vertices) - start
        if start:
            assert count == n
            for i in range(n):
                a, b = start + i, start + (i + 1) % n
                indices.extend((a - n, b - n, b, a - n, b, a))
        n = count
    for i in range(1, n - 1):
        indices.extend((0, i + 1, i, start, start + i, start + i + 1))
    header = dict(name=name, group=group, vertices=len(vertices), indices=len(indices))
    body = b"".join(struct.pack("<fff", *v) for v in vertices)
    return header, body + struct.pack(f"<{len(indices)}I", *indices)


def generate():
    parts = [
        prism("Platter", "table", [(-6, circle(104, 144)), (-5, circle(105, 144)),
                                   (-0.5, circle(105, 144)), (0, circle(104.5, 144))]),
        prism("abs", "arm", [(252.4, housing(35.12, 40.12, 3)),
                             (259.2, housing(35.12, 40.12, 3)),
                             (259.9, housing(33.72, 38.72, 2.3))]),
        prism("lid", "arm", [(246.3, housing(29, 34, 3.2)),
                             (247.4, housing(31, 36, 4.2)),
                             (252.4, housing(31, 36, 4.2))]),
        prism("abs", "arm", [(245.6, circle(6, 48)), (246.3, circle(6.7, 48))]),
        prism("lens", "arm", [(245, circle(3.2, 48)), (245.6, circle(4.4, 48))]),
    ]
    header = json.dumps([p[0] for p in parts], separators=(",", ":")).encode("ascii")
    header += b" " * (-len(header) % 4)  # Alignement des Float32Array WebGL.
    return struct.pack("<I", len(header)) + header + b"".join(p[1] for p in parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Vérifier sans réécrire")
    if parser.parse_args().check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != generate():
            raise SystemExit("Relance generate_scene.py pour mettre à jour scanner.bin.")
    else:
        OUTPUT.write_bytes(generate())
