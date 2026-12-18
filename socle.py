"""Vela. Corps fixe et enveloppes d'électronique, mm, Z vers le haut."""
from math import sqrt
import build123d as b
from marque import graver
from plateau import bloc, cyl, R_VIS

GRIS, ANTHRACITE, ORANGE = "#37434a", "#273238", "#e47b45"
R_EXTERIEUR, R_INTERIEUR = 102, 99
BAS, FOND, DESSUS = -100, -96, -24
PAN = -93
Z_MOTEUR = 40 - 70.2 - 40.2
FIXATIONS = [(y, z) for y in (-31,31) for z in (-37,-81)]
# Pi et HAT tête-bêche par rapport au dessin du constructeur, CSI vers -X.
TROUS_PI = [(x,y) for x in (-29,29) for y in (-24.5,-1.5)]
TROUS_HAT = [(x,y) for x in (-29,29) for y in (-24.5,24.5)]


def cx(d,a,c,y,z):
    return b.Solid.make_cylinder(d/2,c-a,b.Plane(origin=(a,y,z),z_dir=(1,0,0)))


def tronque(r,pan,bas,haut):
    return cyl(2*r,bas,haut).cut(bloc(pan-20,0,40,220,bas-1,haut+1))


def boitier():
    exterieur = tronque(R_EXTERIEUR,PAN,BAS,DESSUS)
    exterieur = exterieur.fillet(3.2, [e for e in exterieur.edges() if abs(e.center().Z - BAS)<.01])
    corps = exterieur.cut(
        tronque(R_INTERIEUR,PAN+4,FOND,DESSUS+1))
    v = R_VIS/sqrt(2)
    trous = [cx(4.5,-96,-85,y,z) for y,z in FIXATIONS]
    trous += [cx(5.5,-95,-86,0,40-70.2)]
    trous += [bloc(PAN,0,22,45,Z_MOTEUR-22.5,Z_MOTEUR+22.5)]
    # Entrée CC sur la face arrière et fenêtre de la nappe côté bras.
    trous += [b.Solid.make_cylinder(6.3,18,b.Plane(origin=(0,92,-76),z_dir=(0,1,0))),
              bloc(-82,-54,29,6,-85,-65)]
    # Joint creux au couvercle et une seule bande d'évents oblongs.
    trous.append(cyl(208,-29,-26.8).cut(cyl(202,-30,-26)))
    event=bloc(101,0,12,3.8,-73,-50)
    event=event.fillet(1.89,event.edges().filter_by(b.Axis.X))
    for a in range(-72,73,6):
        trous.append(b.Rot(0,0,a)*event)
    # Les colonnes de la platine sont liées à la paroi sur toute la hauteur.
    for x in (-v,v):
        for y in (-v,v):
            corps = corps.fuse(cyl(12,FOND,DESSUS,x,y))
            trous.append(cyl(4.1,-31,DESSUS+1,x,y))
    # Entretoises métalliques du Pi vissées depuis le dessous.
    trous.extend(cyl(2.9,BAS-1,FOND+1,x,y) for x,y in TROUS_PI)
    return graver(corps.cut(*trous),R_EXTERIEUR)


def electronique():
    carte = bloc(0,-13,65,30,-90,-88.4).cut(
        *(cyl(2.75,-91,-88,x,y) for x,y in TROUS_PI))
    hat = bloc(0,0,65,56,-76,-74.4).cut(
        *(cyl(3,-77,-74,x,y) for x,y in TROUS_HAT))
    # Enveloppe indicative des connecteurs et composants, hors fils.
    retour = [
        ('RS01_Pi_Zero_2_W',carte,'#347761'),
        ('RS02_GPIO_2x20',bloc(0,-24.5,51,5.1,-88.4,-76),ANTHRACITE),
        ('RS03_Waveshare_HAT',hat,'#315989'),
        ('RS04_Reserve_composants',bloc(0,0,55,49,-74.4,-56),'#66859b'),
    ]
    for i,(x,y) in enumerate(TROUS_PI):
        t = cyl(5,FOND,-90,x,y).cut(cyl(2.5,FOND-1,-89,x,y))
        retour.append((f'RS1{i}_Entretoise_Pi',t,'#b09f7d'))
    return retour


def pieces():
    return [('S01_Cuve',boitier(),ANTHRACITE)] + electronique()
