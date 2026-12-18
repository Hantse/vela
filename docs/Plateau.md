# Plateau Ø210 – montage du prototype

La grande roue est intégrée au plateau P01. Le moteur entraîne un pignon P02 remplaçable. Deux roulements 608ZZ superposés guident le moyeu sur la platine P03. Aucune bille libre n’est nécessaire. Le centre de rotation est au milieu de la face supérieure, à Z = 0 mm.

La jupe périphérique de P01 descend jusqu’à Z = −15,3 mm et laisse un joint de 2,7 mm au-dessus de P03. Le bord extérieur de la jupe est arrondi à R2,5. Le chanfrein supérieur de 0,8 mm conserve une face plane de Ø208,4 mm. Vérifier tout autour, avant de motoriser, que la jupe passe librement devant le support du bras. Imprimée face utile contre le lit, la jupe se construit sans support.

| Achat pour le plateau seul | Quantité | Interface à vérifier avant impression |
|---|---:|---|
| Moteur NEMA 17 court | 1 | Enveloppe 42,3 × 42,3 × 23 mm, entraxes 31, pilote Ø22 × 2, axe Ø5 débordant de 20 à 22 mm, connecteur orienté vers le centre |
| 608ZZ | 2 | Ø8 × Ø22 × 7 mm |
| Vis tête fraisée M8 × 45 | 1 | Fraisure de 90°, tête Ø18 maxi. Préférer une portée lisse compatible avec les deux roulements. |
| Écrou frein M8 | 1 | Clé de 13, hauteur modélisée de 8 mm |
| Vis tête fraisée M3 × 14 | 4 | Fraisure de 90°, vérifier 4 mm de prise utile dans le moteur |
| Vis sans tête M3 × 5 et écrou M3 | 1 jeu | Écrou d’épaisseur 2,4 mm, clé de 5,5 mm |
| Fixations M3 du socle | 4 | À compter avec le socle. Quatre passages Ø3,5 sur cercle Ø190. |

**Impression.** Imprimer P01 face utile contre le lit et P03 grande face plane contre le lit, en retournant ces deux pièces par rapport au STEP. Orienter P02 et P04 debout, comme dans l’assemblage. Laisser le logement de l’écrou du pignon ouvert en haut et vérifier le pontage du petit perçage transversal. Éviter les surépaisseurs au pied des dents. Étalonner d’abord les alésages sur une petite chute. Le paramètre ALESAGE_608 vaut 22,10 mm en CAO. Les deux bagues extérieures doivent tenir dans le logement sans tourner librement ni forcer au montage.

1. Monter le moteur par-dessous P03 avec les quatre M3 fraisées. Les têtes doivent être au niveau de la face supérieure ou en retrait. Contrôler que les vis ne talonnent pas.
2. Insérer les deux 608ZZ par le dessus de P03 en appuyant uniquement sur les bagues extérieures. Contrôler que la face du second roulement est alignée avec le dessus de P03.
3. Insérer l’écrou M3 sur chant dans P02 puis engager la vis sans tête par la périphérie. Glisser P02 sur l’arbre. Une cale provisoire de 1,5 mm entre le pignon et P03 donne la hauteur voulue. Serrer la vis contre le méplat, s’il existe, retirer la cale et vérifier que la vis reste sous le fond des dents.
4. Mettre P01 en place en faisant coïncider les dents. Insérer la M8 depuis le dessus, enfiler la bague d’appui imprimée P04 sous le roulement inférieur, puis monter l’écrou frein par-dessous avant de fermer le socle. La tête doit rester affleurante ou en retrait. Régler le serrage au minimum nécessaire pour supprimer le jeu sans freiner les roulements ni écraser P04.
5. Connecter le moteur, présenter la platine P03 sur ses quatre appuis et veiller au passage des câbles. Le trou de service Ø8 situé en bordure de P01 donne accès à chacune des quatre fixations M3 du socle. Aligner le trou avec la première fixation puis tourner lentement le plateau d’un quart de tour entre les vis. Faire ce montage hors tension.
6. Déposer le bouchon P05 dans son épaulement Ø12, sans le coller. Imprimer sa face large contre le lit. Son avant-trou Ø2,6 permet de l’extraire en y engageant une M3 sur quelques tours. Contrôler le faux-rond au bord du plateau, la rotation sur un tour complet et le passage des câbles. Essayer à vide puis avec une petite masse centrée. Le comportement en porte-à-faux et la charge admissible restent à mesurer.

**Contrôles numériques.** Dix solides valides, aucune intersection volumique entre les pièces modélisées à la position de départ. Le rapport est de 120/20 = 6. Les profils de denture ont été contrôlés en 2D sur 361 positions d’un pas complet (3° de plateau, 18° de pignon en sens opposé). L’écart minimal entre flancs au milieu du jeu est de 0,136 mm pour un entraxe de 70,2 mm. Ce jeu théorique sans charge reste à vérifier avec les tolérances de l’imprimante. Les petites vis, connecteurs et câbles ne sont pas modélisés ici.
