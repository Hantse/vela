"""Vela • assemblage source, mm. Utiliser Python 3.12+ et build123d 0.10."""
from pathlib import Path
import sys
import build123d as b

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0,str(DOSSIER))
import socle, plateau, elevation, bras, boitier_pi

def composants():
    return socle.pieces() + plateau.pieces() + elevation.pieces() + bras.pieces() + boitier_pi.pieces()

def gen_step():
    instances = []
    for nom, forme, couleur in composants():
        assert forme.is_valid and len(forme.solids())==1, nom
        forme.label, forme.color = nom, b.Color(couleur)
        instances.append(forme)
    return b.Compound(children=instances, label="Vela")

if __name__=="__main__":
    b.export_step(gen_step(), DOSSIER / "Scanner.step")
