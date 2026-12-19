"""Reconstruit Visite.html depuis les solides du scanner et les modules Three.js locaux."""
# SPDX-License-Identifier: GPL-3.0-only
# Géométrie du scanner : CERN-OHL-S-2.0
import base64
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from Scanner import composants
from marque import svg
from elevation import PIVOT, MILIEU, Z_MOTEUR
from plateau import X_MOTEUR

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "logiciel/ui/wwwroot/vendor"


def b64(data):
    return base64.b64encode(data).decode("ascii")


def modules():
    names = {"three-core": "three.core.min.js", "three": "three.module.min.js",
             "orbit": "OrbitControls.js"}
    imports = {}
    for key, name in names.items():
        code = (VENDOR / name).read_text(encoding="utf-8")
        for alias, file in names.items():
            code = code.replace("./" + file, alias)
        imports[key] = "data:text/javascript;base64," + b64(code.encode("utf-8"))
    return json.dumps({"imports": imports})


def parts():
    for name, solid, color in composants():
        points, triangles = solid.tessellate(0.035, 0.12)
        xyz = np.asarray([tuple(v) for v in points], dtype="<f4")
        indices = np.asarray(triangles, dtype="<u4")
        assert len(indices) and indices.max() < len(xyz) and np.isfinite(xyz).all(), name
        yield dict(name=name, color=color, xyz=b64(xyz), indices=b64(indices))


def main():
    shapes = list(parts())
    page = (ROOT / "docs/visite.html.in").read_text(encoding="utf-8")
    values = {"LOGO": svg("#f7f5ef", accent="#e47b45").replace('<svg ', '<svg width="117" height="36" '),
              "LICENSE": (VENDOR / "three-LICENSE.txt").read_text(encoding="utf-8"),
              "MODULES": modules(), "SHAPES": json.dumps(shapes, separators=(",", ":")),
              "AXES": json.dumps([PIVOT, MILIEU, Z_MOTEUR, X_MOTEUR])}
    values["WIRING"] = (ROOT / "site/wiring.js").read_text(encoding="utf-8").replace("export function wiring", "function wiring")
    for key, data in values.items():
        assert page.count("@@" + key + "@@") == 1
        page = page.replace("@@" + key + "@@", data)
    target = ROOT / "Visite.html"
    target.write_text(page, encoding="utf-8")
    print(f"{target.name} : {len(shapes)} solides, {target.stat().st_size/1e6:.2f} Mo")


if __name__ == "__main__":
    main()
