"""Bras creux en deux pièces. Cotes en mm dans le repère du scanner à 0°.

L’axe X passe par (0, 0, Z). Rotation négative autour de X pour lever le bras.
Le centre de l’ouverture optique est en (0, Y_OPT, Z) et vise +Y.
Le boîtier B0371 est en portrait pour acheminer la nappe sans la plier à 90°.
"""
from build123d import Axis, Box, Cylinder, Pos, Rot, fillet

Z = 40.0
X = -137.0               # axe longitudinal du tube
Y_JOINT = -200.0
Y_OPT = -245.0
TUBE = 14.0, 26.0         # largeur, hauteur
GAINE = 9.5, 21.0
RAYON = 22.0             # rayon médian du passage de la nappe
BRIDE = 5.0              # épaisseur de chaque demi-bride
VIS_BRIDE = 24.0         # entraxe M3
E_BOITIER = 14.9         # hors nappe
Y_DOS = Y_OPT - E_BOITIER
Y_NAPPE = Y_DOS + 5.0
X_SORTIE = -29.0
X_VIS = 2.3609           # excentration de la vis par rapport à l’optique
E_SEMELLE = 5.0          # vis 1/4-20 de 8 mm sous tête, prise de 3 mm
AJUSTEMENT = 3.0
GRIS, ANTHRACITE = "#37434a", "#222b30"
R_EXTERIEUR = 4.5
R_INTERIEUR = 2.1        # rayon conservant la paroi dans les quatre angles


def _bloc(x0, x1, y0, y1, z0, z1):
    return Pos((x0+x1)/2, (y0+y1)/2, (z0+z1)/2) * Box(x1-x0, y1-y0, z1-z0)


def _axe_x(x, y, d, longueur):
    return Pos(x, y, Z) * Rot(0, 90, 0) * Cylinder(d/2, longueur)


def _axe_y(x, y, d, longueur):
    return Pos(x, y, Z) * Rot(90, 0, 0) * Cylinder(d/2, longueur)


def _bride(sens):
    """Deux oreilles portant sur la même face Y, à l’écart du passage CSI."""
    plan = Y_JOINT + sens * BRIDE/2
    bride = Pos(X, plan, Z) * Box(VIS_BRIDE+9, BRIDE, TUBE[1])
    bride = fillet(bride.edges().filter_by(Axis.Y), 8)
    # Le joint des deux demi-brides reste plat. Un rayon sur le pourtour
    # dégage les rondelles et conserve leur portée autour des perçages.
    bride = fillet([e for e in bride.edges().filter_by(Axis.Z)
                    if abs(e.center().Y-Y_JOINT) > 1], 1.0)
    for dx in (-VIS_BRIDE/2, VIS_BRIDE/2):
        bride -= _axe_y(X+dx, plan, 3.4, BRIDE+2)
    return bride


def _droit(section, y0, y1):
    w, h = section
    return _bloc(X-w/2, X+w/2, y0, y1, Z-h/2, Z+h/2)


def _longeron():
    largeur, hauteur = TUBE
    piece = _droit(TUBE, Y_JOINT, 0)
    piece += _axe_x(X, 0, hauteur, largeur)
    piece = fillet(piece.edges().filter_by(Axis.Y), R_EXTERIEUR)
    # Portées locales pour les rondelles de pivot et le contour de sortie CSI.
    pivot = _axe_x(X, 0, hauteur-0.8, largeur)
    pivot = fillet([e for e in pivot.edges() if e.length > 30], 0.55)
    piece += pivot
    bouche_appui = Pos(X-4, -70.5, Z) * Box(6, 53, 25)
    bouche_appui = fillet(bouche_appui.edges().filter_by(Axis.X), 9)
    bouche_appui = fillet(bouche_appui.edges().filter_by(Axis.Y), 1.1)
    piece += bouche_appui
    piece += _bride(+1)
    for y, diametre in ((0, 8.6), (-21, 4.5), (-40, 4.5)):
        piece -= _axe_x(X, y, diametre, largeur+2)
    # La sortie s'ouvre côté extérieur, avant les fixations du secteur.
    canal = _droit(GAINE, Y_JOINT-1, -55)
    piece -= fillet(canal.edges().filter_by(Axis.Y), R_INTERIEUR)
    bouche = _bloc(X-largeur/2-1, X, -86, -55, Z-GAINE[1]/2, Z+GAINE[1]/2)
    bouche = fillet(bouche.edges().filter_by(Axis.X), 3)
    return piece - bouche


def _coude(section, depassement):
    """Deux tronçons tangents à un secteur annulaire de 90°."""
    dx, dz = section[0]/2, section[1]/2
    cx, cy = X + RAYON, Y_NAPPE + RAYON
    rayon_ext = RAYON+dx
    courbe = Cylinder(rayon_ext, 2*dz) - Cylinder(RAYON-dx, 2*dz+2)
    courbe &= _bloc(-rayon_ext-1, 0, -rayon_ext-1, 0, -dz-1, dz+1)
    courbe = Pos(cx, cy, Z) * courbe
    courbe += _droit(section, cy, Y_JOINT+depassement)
    courbe += _bloc(cx, X_SORTIE+depassement, Y_NAPPE-dx, Y_NAPPE+dx, Z-dz, Z+dz)
    # Une seule opération suit les tangences des raccordements circulaires.
    r = R_EXTERIEUR if section == TUBE else R_INTERIEUR
    return fillet([e for e in courbe.edges().filter_by(Axis.Y)
                   if e.length > TUBE[0]], r)


def _support():
    h = TUBE[1]/2
    piece = _coude(TUBE, 0) + _bride(-1)
    # Platine intégrée au coude. Extension vers la gauche pour rigidifier
    # la jonction avec le conduit et garder le libre accès à la nappe.
    plat = _bloc(X_SORTIE-16, 20, Y_DOS-E_SEMELLE, Y_DOS, Z-h, Z+h)
    plat = fillet(plat.edges().filter_by(Axis.Y), 8)
    plat = fillet(plat.edges().filter_by(Axis.X), 1.25)
    piece += plat
    piece -= _coude(GAINE, 1)
    # Lumière oblongue de largeur 6,9, course totale 6.
    milieu = Y_DOS-E_SEMELLE/2
    fente = Pos(X_VIS, milieu, Z) * Box(2*AJUSTEMENT, E_SEMELLE+2, 6.9)
    for dx in (-AJUSTEMENT, AJUSTEMENT):
        fente += _axe_y(X_VIS+dx, milieu, 6.9, E_SEMELLE+2)
    return piece - fente


def _camera():
    """Enveloppe fonctionnelle simplifiée, sans reproduction du modèle fabricant."""
    x0 = X_VIS-2.5
    volume = Pos(x0, Y_DOS+E_BOITIER/2, Z) * Box(35.1222, E_BOITIER, 40.1222)
    volume = fillet(volume.edges().filter_by(Axis.Y), 4)
    volume = fillet(volume.edges().filter_by(Axis.Z), 1.6)
    volume -= _axe_y(X_VIS, Y_DOS+1.5, 6.5, 5)
    # Logement de l’objectif figuré par une gorge sur la face avant.
    bague = _axe_y(0, Y_OPT, 13, 3) - _axe_y(0, Y_OPT, 9.5, 4)
    return volume - bague


def pieces():
    return [
        ("B01_Longeron", _longeron(), GRIS),
        ("B02_Coude_camera", _support(), GRIS),
        ("RB01_Arducam_B0371", _camera(), ANTHRACITE),
    ]
