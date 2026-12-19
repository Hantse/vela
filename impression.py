"""Extrait les pièces plastiques du STEP en les plaçant sur le lit, en mm."""
from pathlib import Path
import build123d as b
from paliers import GROUPS, OWNER

ici = Path(__file__).resolve().parent
cible = ici/"STL"
cible.mkdir(exist_ok=True)
modele = b.import_step(ici/"Scanner.step")
sorties = []
instances = set()
for forme in modele.children:
    nom = forme.label
    k = nom.split("_")[0]
    if k.startswith("R"):
        if k not in OWNER:
            continue
        instances.add(k)
        if OWNER[k] != k:
            continue
        n = len(GROUPS[k])
        assert n == 1 or nom.endswith(f"_x{n}")
    else:
        assert k[0] in "SBEP" and k[1:].isdigit(),nom
    assert forme.is_valid and len(forme.solids())==1, nom
    if k in ("P01","P03","P05","RS14"):
        forme = forme.rotate(b.Axis.X,180)
    elif k in ("E01","E02","E03","B03","RS10") or k.startswith("RE"):
        forme = forme.rotate(b.Axis.Y,90)
    elif k in ("E04","E05","B04"):
        forme = forme.rotate(b.Axis.Y,-90)
    bb = forme.bounding_box()
    forme = b.Pos(-bb.center().X,-bb.center().Y,-bb.min.Z)*forme
    print(nom,[round(c,3) for c in bb.size],flush=True)
    assert max(bb.size.X,bb.size.Y)<=256.0
    assert b.export_stl(forme,cible/(nom+".stl"),tolerance=0.025,angular_tolerance=0.12)
    sorties.append(nom)
assert instances == set(OWNER)
assert len(set(sorties)) == len(sorties) == 15 + len(GROUPS)
assert set(sorties) == {p.stem for p in cible.glob("*.stl")}
print(len(sorties), "STL,", 15 + len(instances), "printed parts")
