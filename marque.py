"""Marque Vela. Le même dessin fournit les SVG et les outils de gravure du socle."""
from pathlib import Path

RACINE = Path(__file__).resolve().parent
ECHELLE = .165  # mm par unité du dessin
LARGEUR = 324
ETOILES = [(7, 21, 6.7), (93, 7, 6.7), (46, 93, 6.7)]
VOILES = [
    [(18, 16.4), (81, 6.1), (82, 11.6), (19, 21.9)],
    [(11, 32), (16, 29), (41, 47), (43, 81), (39, 84)],
    [(85, 15), (90, 19), (54, 85), (49, 81), (51, 51)],
]
LETTRES = [
    [(107, 26), (122, 26), (137, 59), (152, 26), (167, 26),
     (143, 78), (131, 78)],
    [(172, 26), (214, 26), (214, 38), (186, 38), (186, 46),
     (210, 46), (210, 57), (186, 57), (186, 66), (214, 66),
     (214, 78), (172, 78)],
    [(222, 26), (236, 26), (236, 66), (260, 66), (260, 78), (222, 78)],
    [(263, 78), (293.5, 23), (324, 78)],
]
AJOUR = [(284.5, 66), (293.5, 49), (302.5, 66)]


def svg(couleur, icone=False, physique=False, accent=None):
    def chemin(points):
        return "M" + " ".join(f"{x:g} {y:g}" for x, y in points) + "Z"

    largeur = 100 if icone else LARGEUR
    taille = f' width="{largeur*ECHELLE:g}mm" height="{100*ECHELLE:g}mm"' if physique else ''
    marque = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largeur} 100"{taille} fill="{couleur}" role="img" aria-label="Vela">',
              f'<g fill="{accent or couleur}">']
    for x, y, r in ETOILES:
        marque.append(f'  <circle cx="{x}" cy="{y}" r="{r}"/>')
    marque += [f'  <path d="{chemin(p)}"/>' for p in VOILES]
    marque.append('</g>')
    if not icone:
        tracé = ''.join(chemin(p) for p in LETTRES + [AJOUR])
        marque.append(f'<path fill-rule="evenodd" d="{tracé}"/>')
    return '\n'.join(marque + ['</svg>', ''])


def graver(cuve, rayon, profondeur=.6, centre_z=-62):
    """Creux à fond cylindrique, profondeur radiale constante sur la face −Y."""
    import build123d as b
    from plateau import cyl
    if profondeur == 0:
        return cuve
    if not 0 < profondeur <= .8:
        raise ValueError("Profondeur de gravure hors plage")
    def point(x, y):
        return ((x - LARGEUR/2)*ECHELLE, -rayon-1, centre_z + (50-y)*ECHELLE)
    def prisme(points):
        bord = b.Wire.make_polygon([point(*p) for p in points])
        return b.Solid.extrude(b.Face(bord), (0, 10, 0))

    noyau = cyl(2*(rayon-profondeur), centre_z-12, centre_z+12)
    outils = [prisme(p) for p in VOILES + LETTRES]
    outils[-1] = outils[-1].cut(prisme(AJOUR))
    for x, y, r in ETOILES:
        axe = b.Plane(origin=point(x, y), z_dir=(0, 1, 0))
        outils.append(b.Solid.make_cylinder(r*ECHELLE, 10, axe))
    return cuve.cut(*(outil.cut(noyau) for outil in outils))


def exporter():
    site = RACINE / "site/assets"
    ui = RACINE / "logiciel/ui/wwwroot"
    plan = RACINE / "docs/logo"
    for dossier in (site, plan, ui):
        dossier.mkdir(exist_ok=True, parents=True)
    for variante, couleur in (("", "#172126"), ("-light", "#f7f5ef")):
        for icone in [True, False]:
            nom = f"vela{'-icon' if icone else ''}{variante}.svg"
            (site / nom).write_text(svg(couleur, icone), encoding='utf-8')
    (ui / 'vela.svg').write_text(svg('#58e3c4', True), encoding='utf-8')
    (ui / 'vela-logo.svg').write_text(svg('#f0f5fa', accent='#58e3c4'), encoding='utf-8')
    (plan / 'vela-gravure.svg').write_text(svg('#000', physique=True), encoding='utf-8')
    (plan / 'vela-symbole.svg').write_text(svg('#000', True, True), encoding='utf-8')


if __name__ == "__main__":
    exporter()
