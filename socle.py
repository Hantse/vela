"""Vela. Corps fixe et enveloppes d'électronique, mm, Z vers le haut."""
from math import sqrt
import build123d as b
from paliers import FEET, PAD, foot
from marque import graver
from plateau import bloc, cyl, R_VIS

GRIS, ANTHRACITE, ORANGE = "#37434a", "#273238", "#e47b45"
R_EXTERIEUR, R_INTERIEUR = 102, 99
BAS, FOND, DESSUS = -100, -96, -24
PAN = -93
PILOT_M3 = 2.6  # Direct M3 thread. Use 4.1 only with the original heat-set inserts.
Z_MOTEUR = 40 - 70.2 - 40.2
FIXATIONS = [(y, z) for y in (-31,31) for z in (-37,-81)]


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
    # Fixed DC jack and radial opening for both motor leads and DC pair.
    port = bloc(100,0,14,16,-86,-64)
    port = port.fillet(2.5,port.edges().filter_by(b.Axis.X))
    trous += [b.Solid.make_cylinder(6.3,18,b.Plane(origin=(0,92,-76),z_dir=(0,1,0))),
              b.Rot(0,0,212.75)*port]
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
            trous.append(cyl(PILOT_M3,DESSUS-7,DESSUS+1,x,y))
    return graver(corps.cut(*trous),R_EXTERIEUR)


def pieces():
    retour = [('S01_Cuve',boitier(),ANTHRACITE)]
    for i,(x,y) in enumerate(FEET):
        nom=f'RS{14+i}_Pied'+('_x4' if i==0 else '')
        retour.append((nom,foot(x,y,BAS),PAD))
    return retour
