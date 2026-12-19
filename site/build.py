"""Build the static site after installing site/requirements.txt. No CAD tools required."""
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import base64
import csv
import json
import re
import shutil
import sys
import zipfile

from guides import build_guides

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
VENDOR = ROOT / "logiciel/ui/wwwroot/vendor"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "_site").resolve()
if OUT in (ROOT, SITE) or ROOT.is_relative_to(OUT):
    raise ValueError("Choisir un dossier de publication distinct")
ASSETS = OUT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
shutil.copytree(SITE / "assets", ASSETS, dirs_exist_ok=True)
logos = [ROOT / "docs" / "logo" / name for name in ("vela-gravure.svg", "vela-symbole.svg")]
for logo in logos:
    shutil.copyfile(logo, ASSETS / logo.name)
for path in ("index.html", "style.css", "site.js", "scene.js", "wiring.js", "docs.css", "docs.js"):
    shutil.copyfile(SITE / path, OUT / path)
for path in ("three.module.min.js", "three.core.min.js", "OrbitControls.js", "three-LICENSE.txt"):
    shutil.copyfile(VENDOR / path, ASSETS / path)
for path in ("vela-targets-a4.pdf", "vela-check-cube-50mm.stl", "vela-assembly.pdf"):
    shutil.copyfile(ROOT / "docs" / path, OUT / path)
for path in ("Visite.html", "Nomenclature.csv", "Scanner.step", "LICENSE.md"):
    shutil.copyfile(ROOT / path, OUT / path)
shutil.copytree(ROOT / "LICENSES", OUT / "LICENSES", dirs_exist_ok=True)
for path in (ROOT / "docs").glob("*.png"):
    shutil.copyfile(path, ASSETS / path.name)
(OUT / "STL").mkdir(exist_ok=True)
stls = sorted((ROOT / "STL").glob("*.stl"))
extras = [p for p in stls if p.stem.startswith("R")]
arm = [p for p in stls if p.stem.split("_")[0] in {"B01", "B03", "B04", "RS10"}]
assert len(extras) == 8 and len(arm) == 4
for name, kit in {
    "Vela-bushings.zip": [*extras, ROOT / "docs/Print-upgrade.txt", ROOT / "docs/gear-bushings.png"],
    "Vela-arm.zip": [*arm, ROOT / "docs/Arm-upgrade.txt", ROOT / "bras.py", ROOT / "boitier_pi.py"],
}.items():
    with zipfile.ZipFile(OUT / name, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in [*kit, ROOT / "paliers.py", ROOT / "LICENSE.md", ROOT / "LICENSES/CERN-OHL-S-2.0.txt"]:
            archive.write(path, path.relative_to(ROOT))
        archive.writestr("Sources.txt", "https://github.com/Hantse/vela\n")

with zipfile.ZipFile(OUT / "Vela.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for source in stls:
        shutil.copyfile(source, OUT / "STL" / source.name)
    files = [*stls, *logos, SITE / 'assets/targets.svg', ROOT / "docs/vela-targets-a4.pdf",
             ROOT / "docs/vela-assembly.pdf", ROOT / "docs/assembly_guide.py",
             ROOT / "docs/assembly_render.cjs", ROOT / "Visite.html",
             ROOT / "docs/vela-check-cube-50mm.stl", ROOT / "Nomenclature.csv", ROOT / "LICENSE.md",
             *sorted((ROOT / "LICENSES").glob("*.txt")),
             *(ROOT / n for n in ("plateau.py", "bras.py", "socle.py", "Scanner.py", "marque.py",
                       "elevation.py", "paliers.py", "controle_paliers.py", "impression.py",
                       "docs/Print-upgrade.txt", "docs/Arm-upgrade.txt", "boitier_pi.py", "requirements.txt")),
             *sorted((ROOT / "docs").glob("*.md")), *sorted((ROOT / "docs").glob("*.png"))]
    for path in files:
        target = path.relative_to(ROOT)
        if path.suffix == ".md":
            # Les guides du kit restent consultables une fois le ZIP extrait.
            # Renvoyer vers le dépôt pour les fichiers extérieurs au kit.
            def link(match):
                ref = match[1]
                source = (path.parent / ref.split("#")[0]).resolve()
                if source in files or source == ROOT / "STL":
                    return match[0]
                return "](https://github.com/Hantse/vela/blob/master/" + source.relative_to(ROOT).as_posix() + ")"
            content = re.sub(r"\]\(((?:\.\./)?[a-zA-Z0-9_][^():]*?)\)", link, path.read_text(encoding="utf-8"))
            archive.writestr(target.as_posix(), content)
        else:
            archive.write(path, target)
    archive.writestr("Sources.txt", "https://github.com/Hantse/vela\n")

# Réutiliser uniquement la géométrie de la visite sans charger ses modules sur la page.
page = (ROOT / "Visite.html").read_text(encoding="utf-8")
axes = json.loads(re.search(r"const \[pivot,middle,low,motor\]=(\[.*?\]);", page)[1])
start = page.index("[", page.index("for(const {name,color,xyz,indices} of "))
model, _ = json.JSONDecoder().raw_decode(page, start)
with (ASSETS / "scene.bin").open("wb") as stream:
    for item in model:
        for field in ("xyz", "indices"):
            data = base64.b64decode(item[field], validate=True)
            assert len(data) % 4 == 0
            item[field] = [stream.tell(), len(data) // 4]
            stream.write(data)
with (ROOT / "Nomenclature.csv").open(encoding="utf-8-sig", newline="") as file:
    rows = list(csv.reader(file, delimiter=";"))[1:]
assert {s.stem for s in stls} <= {item["name"] for item in model}
data = dict(axes=axes, model=model, parts=[s.name for s in stls], hardware=rows)
(ASSETS / "data.js").write_text("window.VELA=" + json.dumps(data) + ";\n", encoding="utf-8")
build_guides(ROOT, OUT)
print(f"{OUT} · {len(stls)} STL · {len(model)} solides · {len(rows)} fournitures")
