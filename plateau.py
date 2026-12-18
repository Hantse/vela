"""Vela • plateau indépendant à engrenages. Coordonnées en mm, dessus à Z = 0.

Tous les éléments sont construits ici, y compris les enveloppes d'achat.
Les cotes de l'arbre et du pilote moteur restent à vérifier sur l'exemplaire.
"""
from math import acos, cos, pi, radians, sin, sqrt, tan
import build123d as b

DIAMETRE = 210.0
EPAISSEUR = 6.0
JUPE_BAS = -15.3                     # 2,7 mm au-dessus de la platine
JUPE_PAROI = 3.4
R_BORD = 2.5
CHANFREIN = 0.8
DENTS_ROUE, DENTS_PIGNON = 120, 20
MODULE = 1.0
PRESSION = radians(20)
AMINCISSEMENT = 0.07                # par dent, sur la circonférence primitive
X_MOTEUR = MODULE * (DENTS_ROUE + DENTS_PIGNON) / 2 + 0.20
FACE_MOTEUR = -28.0
ARBRE = 22.0                        # dépassement maximal modélisé
TAILLE_MOTEUR = 42.3
PROFONDEUR = 23.0
ENTRAXE_M3 = 31.0
CHASSIS_BAS, CHASSIS_HAUT = -24.0, -18.0
R_VIS = 95.0
ALESAGE_608 = 22.10                 # adapter après impression d'un témoin
ROUE_BAS = -16.5
PIGNON_BAS, PIGNON_HAUT = -16.5, -7.5
Z_VIS = (PIGNON_BAS + PIGNON_HAUT) / 2
ACIER = "#a3afb9"


def cyl(d, bas, haut, x=0, y=0):
    return b.Solid.make_cylinder(d / 2, haut - bas, b.Plane(origin=(x, y, bas)))


def bloc(x, y, largeur, profondeur, bas, haut):
    return b.Solid.make_box(largeur, profondeur, haut - bas,
                            b.Plane(origin=(x - largeur / 2, y - profondeur / 2, bas)))


def cone(d1, d2, bas, haut, x=0, y=0):
    return b.Solid.make_cone(d1 / 2, d2 / 2, haut - bas,
                            b.Plane(origin=(x, y, bas)))


def profil(n, phase=0):
    """Développante de cercle discrétisée. Pied radial sous le cercle de base."""
    r = MODULE * n / 2
    base = r * cos(PRESSION)
    pied, tete = r - 1.25 * MODULE, r + MODULE
    debut = max(pied, base)
    demi_dent = (pi * MODULE / 2 - AMINCISSEMENT) / (2 * r)
    segments = 3 if n >= 80 else 7
    flanc = []
    for j in range(segments + 1):
        rho = debut + (tete - debut) * j / segments
        alpha = acos(base / rho)
        angle = demi_dent + tan(PRESSION) - PRESSION - (tan(alpha) - alpha)
        flanc.append((rho, angle))
    if pied < base:
        flanc.insert(0, (pied, flanc[0][1]))
    dent = [(rho, -a) for rho, a in flanc] + flanc[::-1]
    return [(rho * cos(phase + 2 * pi * k / n + a),
             rho * sin(phase + 2 * pi * k / n + a))
            for k in range(n) for rho, a in dent]


def roue(n, bas, haut, phase=0):
    contour = b.Wire.make_polygon([(x, y, bas) for x, y in profil(n, phase)])
    return b.Solid.extrude(b.Face(contour), (0, 0, haut - bas))


def plateau():
    # Dégagement annulaire de 1,5 mm pour la pointe de l'arbre du moteur.
    gorge = cyl(2 * X_MOTEUR + 9, -8, -EPAISSEUR + 1.5).cut(
        cyl(2 * X_MOTEUR - 9, -9, -EPAISSEUR + 2))
    # Un seul accès permet de serrer les 4 fixations de P03 après pose de l'axe.
    passage_outil = cyl(8, -EPAISSEUR - 1, 1, R_VIS)
    epaulement = cyl(12, -2, 1, R_VIS)
    # La lèvre masque la mécanique. Impression face utile posée à plat.
    disque = cyl(DIAMETRE, JUPE_BAS, 0)
    disque = disque.fillet(R_BORD, disque.edges().group_by(b.Axis.Z)[0])
    disque = disque.chamfer(CHANFREIN, None, disque.edges().group_by(b.Axis.Z)[-1])
    vide = cyl(DIAMETRE - 2 * JUPE_PAROI, JUPE_BAS - 1, -EPAISSEUR)
    disque = disque.cut(vide, gorge, passage_outil, epaulement)
    # Une petite portée centrale appuie seulement sur la bague intérieure.
    disque = disque.fuse(roue(DENTS_ROUE, ROUE_BAS, -EPAISSEUR),
                         cyl(11.8, CHASSIS_HAUT, ROUE_BAS))
    return disque.cut(cyl(8.3, CHASSIS_HAUT - 1, 1),
                       cone(8.3, 20.2, -4.95, 1))


def bouchon():
    # Bouchon affleurant amovible. Avant-trou pour extraction par vis M3.
    jupe = cyl(7.7, -5.5, -2, R_VIS)
    tete = cyl(11.7, -2, 0, R_VIS)
    return jupe.fuse(tete).cut(cyl(2.6, -4.2, 1, R_VIS))


def pignon():
    # Un creux en regard de la première dent de la grande roue.
    corps = roue(DENTS_PIGNON, PIGNON_BAS, PIGNON_HAUT, pi / DENTS_PIGNON)
    # Écrou M3 sur chant introduit par le dessus. Vis sans tête M3×5.
    canal = b.Solid.make_cylinder(1.7, 12, b.Plane(origin=(0, 0, Z_VIS), z_dir=(1, 0, 0)))
    puits = bloc(5.1, 0, 2.7, 5.8, Z_VIS - 3.3, PIGNON_HAUT + 1)
    corps = corps.cut(cyl(5.2, PIGNON_BAS - 1, PIGNON_HAUT + 1), puits, canal)
    return b.Pos(X_MOTEUR, 0, 0) * corps


def trous_moteur():
    for dx in (-ENTRAXE_M3 / 2, ENTRAXE_M3 / 2):
        for dy in (-ENTRAXE_M3 / 2, ENTRAXE_M3 / 2):
            yield X_MOTEUR + dx, dy


def platine():
    plaque = cyl(204, CHASSIS_BAS, CHASSIS_HAUT)
    plaque = plaque.fillet(1.0, plaque.edges().group_by(b.Axis.Z)[0])
    plaque = plaque.chamfer(CHANFREIN, None, plaque.edges().group_by(b.Axis.Z)[-1])
    plaque = plaque.cut(bloc(-143, 0, 100, 220, CHASSIS_BAS - 1, CHASSIS_HAUT + 1))
    plaque = plaque.fuse(cyl(32, -34, CHASSIS_BAS),
                         bloc(X_MOTEUR, 0, TAILLE_MOTEUR, TAILLE_MOTEUR,
                              FACE_MOTEUR, CHASSIS_BAS))
    # Deux 608 juxtaposés par le haut, butée sur la bague extérieure du bas.
    outils = [cyl(ALESAGE_608, -32, CHASSIS_HAUT + 1), cyl(18, -35, -31),
              cyl(22.5, FACE_MOTEUR - 1, CHASSIS_HAUT + 1, X_MOTEUR)]
    for x, y in trous_moteur():
        outils.extend([cyl(3.5, FACE_MOTEUR - 1, CHASSIS_HAUT + 1, x, y),
                       cone(3.5, 9.0, CHASSIS_HAUT - 1.75, CHASSIS_HAUT + 1, x, y)])
    v = R_VIS / sqrt(2)
    outils.extend(cyl(3.5, CHASSIS_BAS - 1, CHASSIS_HAUT + 1, x, y)
                  for x in (-v, v) for y in (-v, v))
    return plaque.cut(*outils)


def moteur():
    face = FACE_MOTEUR
    corps = bloc(X_MOTEUR, 0, TAILLE_MOTEUR, TAILLE_MOTEUR, face - PROFONDEUR, face)
    corps = corps.cut(*(cyl(3, face - 5, face + 1, x, y) for x, y in trous_moteur()))
    return corps.fuse(cyl(22, face, face + 2, X_MOTEUR),
                      cyl(5, face + 2, face + ARBRE, X_MOTEUR))


def axe():
    # Enveloppe tête fraisée Ø18 à 90°, sans empreinte ni filetage.
    return cyl(8, -45.1, -5.1).fuse(cone(8, 18, -5.1, -0.1))


def ecrou_frein():
    ray = 13 / sqrt(3)
    bord = [(ray * cos(i * pi / 3), ray * sin(i * pi / 3), -43) for i in range(6)]
    corps = b.Solid.extrude(b.Face(b.Wire.make_polygon(bord)), (0, 0, 8))
    return corps.cut(cyl(8, -44, -34))


def pieces():
    return [
        ("P01_Plateau_120D", plateau(), "#ede9df"),
        ("P02_Pignon_20D", pignon(), "#ed9045"),
        ("P03_Platine", platine(), "#344149"),
        ("P04_Bague_appui", cyl(11.8, -35, -32).cut(cyl(8.3, -36, -31)), "#ed9045"),
        ("P05_Bouchon", bouchon(), "#ede9df"),
        ("R01_Moteur_plateau", moteur(), "#303946"),
        ("R02_608_haut", cyl(22, -25, -18).cut(cyl(8, -26, -17)), ACIER),
        ("R03_608_bas", cyl(22, -32, -25).cut(cyl(8, -33, -24)), ACIER),
        ("R04_Axe_M8", axe(), ACIER),
        ("R05_Ecrou_M8", ecrou_frein(), ACIER),
    ]
