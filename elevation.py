"""Réducteur à deux étages sur la face gauche du scanner, module 1, 20°."""
from math import cos,sin,pi,atan2,radians
import build123d as b
from paliers import FILAMENT, FLEX, ring
from socle import cx, FIXATIONS, GRIS, ANTHRACITE, ORANGE, Z_MOTEUR
from plateau import profil, pignon, X_MOTEUR, Z_VIS, bloc, ARBRE

PIVOT, MILIEU = 40, 40-70.2
FACE = -100.5
COURSE = 45
R_GUIDE = 22

def prisme(points, direction):
    return b.Solid.extrude(b.Face(b.Wire.make_polygon(points)),direction)


def flasque():
    # Deux nervures latérales et un col étroit passent à l'extérieur du disque.
    plaque = bloc(-101,0,16,75,-96,-24)
    haut = [(-109,-28),(-93,-28),(-93,-24),(-105.8,-16.2),(-105.8,53),
            (-118,53),(-118,4),(-109,1)]
    tete = prisme([(x,-13,z) for x,z in haut],(0,26,0))
    plaque = plaque.fillet(6,plaque.edges().filter_by(b.Axis.X))
    tete = tete.fillet(10,[e for e in tete.edges().filter_by(b.Axis.X) if e.center().Z>52])
    corps = plaque.fuse(tete)
    # Pan dégagé au niveau de la platine P03, tube moteur traversant la cuve.
    trous = [bloc(-90,0,21,44,Z_MOTEUR-22,Z_MOTEUR+22),
             cx(22.6,-112,-99,0,Z_MOTEUR),cx(5.3,-112,-91,0,MILIEU),
             cx(8.5,-120,-104,0,PIVOT),cx(4.5,-120,-104,0,PIVOT-R_GUIDE)]
    for y,z in FIXATIONS:
        trous += [cx(4.5,-111,-91,y,z),cx(8.8,-111,-104,y,z)]
    for y in (-15.5,15.5):
        for dz in (-15.5,15.5):
            z = Z_MOTEUR+dz
            trous += [cx(3.5,-111,-99,y,z),cx(6.7,-110,-105.8,y,z)]
    return corps.cut(*trous)


def moteur():
    haut = FACE+23
    moteur = bloc(FACE+11.5,0,23,42.3,Z_MOTEUR-21.15,Z_MOTEUR+21.15)
    trous = [cx(3,FACE-1,FACE+5,y,Z_MOTEUR+dz)
             for y in (-15.5,15.5) for dz in (-15.5,15.5)]
    return moteur.cut(*trous).fuse(cx(22,FACE-2,FACE,0,Z_MOTEUR),
                                  cx(5,FACE-ARBRE,FACE-2,0,Z_MOTEUR))


def pignon_entree():
    # La pièce P02 tourne avec sa face d'insertion d'écrou accessible.
    p = b.Pos(-X_MOTEUR,0,-Z_VIS)*pignon()
    # X local devient Y, Y devient Z et Z devient X.
    return b.Pos(-114.5,0,Z_MOTEUR)*b.Rot(81,0,0)*b.Plane.YZ.location*p


def double_roue():
    def denture(n,phase,x0,x1):
        return prisme([(x0,y,z+MILIEU) for y,z in profil(n,phase)],(x1-x0,0,0))
    grand = denture(60,-pi/2+pi/60,-119,-111)
    petit = denture(20,pi/2,-129,-121)
    moyeu = cx(16,-121,-119,0,MILIEU)
    return grand.fuse(moyeu,petit).cut(cx(8,-130,-110,0,MILIEU),
        cx(11.1,-130,-123.95,0,MILIEU),cx(11.1,-116.05,-110,0,MILIEU))


def secteur():
    # 29 dents prises sur une roue virtuelle de 120, les deux extrémités ont
    # de la marge par rapport aux points de contact à 0° et 45°.
    arc = [(y,z) for y,z in profil(120,pi/120)
           if radians(-111) < atan2(z,y) < radians(-24)]
    arc.sort(key=lambda p:atan2(p[1],p[0]))
    contour = [(-51,10),(-51,-9),(-32,-26)] + arc + [(12,10)]
    piece = prisme([(-130,y,PIVOT+z) for y,z in contour],(9,0,0))
    piece = piece.fillet(7,[e for e in piece.edges().filter_by(b.Axis.X) if e.center().Z>49])
    piece = piece.fuse(cx(26,-130,-121,0,PIVOT))
    # Lumière d'une butée mécanique M4 avec douille lisse Ø6.
    def pt(r,j):
        a = radians(-90+j)
        return (r*cos(a),PIVOT+r*sin(a))
    q = [pt(R_GUIDE+3.2,j) for j in range(COURSE+1)]
    q += [pt(R_GUIDE-3.2,j) for j in range(COURSE,-1,-1)]
    fenetre = prisme([(-132,y,z) for y,z in q],(13,0,0))
    fenetre = fenetre.fuse(*(cx(6.4,-132,-119,*pt(R_GUIDE,j)) for j in (0,COURSE)))
    return piece.cut(fenetre,cx(8.5,-132,-118,0,PIVOT),
                     *(cx(4.5,-132,-118,y,PIVOT) for y in (-21,-40)))


def capot():
    """Capot ouvert au passage du secteur. Deux vis traversantes M4 inférieures."""
    def coque(x,xfin,points,rayon):
        g=prisme([(x,y,z) for y,z in points],(xfin-x,0,0))
        g=g.fillet(rayon,g.edges().filter_by(b.Axis.X))
        return g
    # Largeur accrue uniquement à hauteur des dents mobiles.
    pts=[(-42,-97),(42,-97),(42,-17),(64,12),(64,23),
         (-64,23),(-64,12),(-42,-17)]
    peau=coque(-141,-109,pts,5)
    bords=[e for e in peau.edges() if abs(e.center().X+141)<.01]
    peau=peau.fillet(4.5,bords)
    vide=coque(-137.5,-108,[(-39,-94),(39,-94),(39,-16),(61,13),(61,35),
                           (-61,35),(-61,13),(-39,-16)],5)
    piece=peau.cut(vide)
    # Les plots portent sur le flasque et reprennent les deux perçages existants.
    for y in (-31,31):
        piece=piece.fuse(cx(15,-139,-109,y,-81))
        piece=piece.cut(cx(4.6,-143,-108,y,-81),cx(8.7,-142,-136.6,y,-81))
    return piece


def pieces():
    return [
        ('E01_Flasque',flasque(),GRIS),
        ('E02_Pignon_20D',pignon_entree(),ORANGE),
        ('E03_Double_60_20D',double_roue(),'#d7e1e2'),
        ('E04_Secteur_120D',secteur(),ORANGE),
        ('E05_Capot',capot(),'#344149'),
        ('RE01_Moteur_bras',moteur(),ANTHRACITE),
        ('RE02_Palier_M5_x2',ring('RE02',-129,-124,z=MILIEU,horizontal=True),FILAMENT),
        ('RE03_Palier_M5_int',ring('RE03',-116,-111,z=MILIEU,horizontal=True),FILAMENT),
        ('RE04_Entretoise_8',ring('RE04',-124,-116,z=MILIEU,horizontal=True),FILAMENT),
        ('RE05_Cale_2',ring('RE05',-111,-109,z=MILIEU,horizontal=True),FILAMENT),
        ('RE06_Frein',ring('RE06',-121,-118,z=PIVOT,horizontal=True),FLEX),
        ('RE07_Butee',ring('RE07',-130.5,-118,z=PIVOT-R_GUIDE,horizontal=True),FILAMENT),
    ]
