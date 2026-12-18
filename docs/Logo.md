# Le logo Vela

![Vela](logo/vela-gravure.svg)

Deux voiles forment le V et trois étoiles en marquent les extrémités. Le motif évoque la constellation des Voiles. La position des étoiles est stylisée.

- [Logo et lettrage](logo/vela-gravure.svg) dans un cadre de 53,46 × 16,50 mm.
- [Symbole seul](logo/vela-symbole.svg) dans un cadre de 16,50 × 16,50 mm.

Les deux SVG utilisent des contours fermés et ne demandent aucune police. Pour une impression 3D, la [cuve S01](../STL/S01_Cuve.stl) intègre déjà la gravure. Si tu as une cuve Vela lisse de même géométrie, tu peux la conserver. Seule S01 est à réimprimer pour obtenir le motif.

![Logo sur la face avant du socle](gravure.png)

Le dessin est projeté sur la face avant de la cuve, côté −Y, à 62 mm sous le dessus du plateau. La gravure suit le rayon du socle à 0,60 mm de profondeur, avec 2,40 mm de paroi résiduelle nominale. Contrôle les détails dans l’aperçu du trancheur avant impression.

Le dessin source se trouve dans [marque.py](../marque.py). Exécuter `python marque.py` pour produire les SVG de fabrication, de l’application et du site. Pour régénérer le modèle, suivre le [guide des exports](../README.md#régénérer-les-fichiers). Pour une version lisse, passer `profondeur=0` à l’appel de `graver` dans [socle.py](../socle.py) avant de refaire les exports.
