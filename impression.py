"""Extrait les pièces plastiques du STEP en les plaçant sur le lit, en mm."""
from pathlib import Path
import build123d as b

ici = Path(__file__).resolve().parent
cible = ici/"STL"
cible.mkdir(exist_ok=True)
modele = b.import_step(ici/"Scanner.step")
sorties = []
for forme in modele.children:
    nom = forme.label
    if nom.startswith("R"):
        continue
    k = nom[:3]
    assert k[0] in "SBEP" and k[1:].isdigit(),nom
    assert forme.is_valid and len(forme.solids())==1, nom
    if k in ("P01","P03","P05"):
        forme = forme.rotate(b.Axis.X,180)
    elif k in ("E01","E02","E03"):
        forme = forme.rotate(b.Axis.Y,90)
    elif k in ("E04","E05"):
        forme = forme.rotate(b.Axis.Y,-90)
    bb = forme.bounding_box()
    forme = b.Pos(-bb.center().X,-bb.center().Y,-bb.min.Z)*forme
    print(nom,[round(c,3) for c in bb.size],flush=True)
    assert max(bb.size.X,bb.size.Y)<=256.0
    assert b.export_stl(forme,cible/(nom+".stl"),tolerance=0.025,angular_tolerance=0.12)
    sorties.append(nom)
assert len(set(sorties))==13
