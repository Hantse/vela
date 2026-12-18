# Monter le prototype Vela

Télécharge [les STL de la version publiée](https://github.com/Hantse/vela/releases/latest/download/vela-stl.zip). Pour une version antérieure, choisis son archive et son guide dans [les notes de version](https://github.com/Hantse/vela/releases).

Le [modèle interactif](../Visite.html) se consulte après téléchargement dans un navigateur. Les repères correspondent aux fichiers [STL](../STL/) et aux corps du [STEP](../Scanner.step). Les références R, RE, RB et RS sont des composants ou des enveloppes de contrôle. Les câbles et la majeure partie de la visserie ne sont pas représentés.

## 1. Valider les composants avant la grande impression

- Sur le NEMA 17 court, relever l’entraxe des trous 31 × 31, le pilote Ø22 × 2, l’arbre Ø5, la saillie 20 à 22 mm depuis la face et la position du connecteur. La référence du lot WOOWAIR ne suffit pas à confirmer ces dimensions. Le calcul à 22 mm réserve une gorge de passage sous le plateau. Pour un arbre plus court, vérifier la hauteur des vis pointeau et modifier la platine si nécessaire.
- Mesurer la longueur des vis qui entrent dans le moteur, le filet 1/4-20 du boîtier de caméra et le montage des prises du HAT. Vérifier la révision [Waveshare Stepper Motor HAT 15669 à deux DRV8825](https://www.waveshare.com/product/raspberry-pi/stepper-motor-hat.htm).
- Commencer par E02 et E03. Tester l’écrou sur chant, l’arbre, les roulements 685ZZ et l’engrènement à entraxe 40,2 mm. Mesurer aussi la tenue d’un insert et d’un 608 dans une chute. Le jeu théorique entre les flancs des dentures ne vaut qu’environ 0,136 mm au milieu du battement. Vérifier la compensation de patte d’éléphant.
- Matériau de départ proposé pour les essais, PETG à 0,16 ou 0,20 mm par couche et 4 périmètres. Contrôler le débit, les ponts, la tenue à la chaleur et le voile des grandes surfaces. Imprimer chaque STL une fois à 100 % en millimètres. Les fichiers sont posés sur le lit. Vérifier les surplombs locaux de E01, E03, E05 et des trous transversaux dans le trancheur. Garder les canaux du bras libres.

## 2. Cuve et flasque

La [gravure Vela](Logo.md) est déjà intégrée au fichier S01. Une cuve Vela lisse reste compatible.

1. Poser les quatre inserts M3 dans les montants de S01 sans déformer le dessus. Les avant-trous Ø4,1 × 7 mm doivent correspondre aux inserts utilisés. Ajouter les patins sous le fond.
2. Présenter le moteur du bras dans E01, arbre dirigé vers l’extérieur du socle. Monter ses quatre vis M3 × 10 dans les lamages. Contrôler leur engagement, environ 4,7 mm, et raccourcir si nécessaire. Vérifier que les têtes sont affleurantes ou en retrait.
3. Passer le moteur dans le pan de la cuve et maintenir E01 avec les **deux vis hautes** M4 × 25 et leurs écrous frein à l’intérieur. Les deux fixations basses attendent E05. Vérifier la sortie du faisceau moteur avant de serrer.
4. Si les essais individuels des moteurs n’ont pas été faits, les effectuer sans pignons, selon le [guide du logiciel](../logiciel/LIRE-MOI.md). Couper les alimentations avant chaque modification.

## 3. Réducteur latéral

1. Monter le pignon E02 comme le pignon P02 décrit dans le [guide du plateau](Plateau.md). Depuis la face extérieure de E01, laisser 1 mm de jeu avant la face du pignon. La vis pointeau doit porter sur l’arbre, sans dépasser du pied des dents.
2. Introduire les 685ZZ par les deux faces de E03 et placer entre les bagues intérieures la douille RE04 de 8 mm. La petite roue de 20 dents regarde vers l’extérieur. Du dehors vers le dedans, empiler la tête M5, la rondelle étroite, E03 avec ses deux roulements, la cale RE05 de 2 mm, E01 et la paroi de S01. Poser l’écrou frein à l’intérieur. Vérifier la rotation sans jeu excessif.
3. L’étage 20/60 puis l’étage 20/120 donnent une réduction totale de 18. E04 n’utilise qu’un secteur de la seconde roue. Vérifier progressivement le déplacement en tenant le bras. Ne pas utiliser les butées comme capteurs d’origine.

## 4. Bras et frein

1. Préparer B01 et B02 selon le [guide du bras](Bras.md). Avant la pose de la caméra, faire passer une bande témoin puis la nappe dans le coude et le longeron. Faire ressortir la nappe par la fenêtre latérale. Fixer le longeron à E04 par les deux M4 × 30. Placer les têtes basses, de hauteur maximale 2,2 mm, vers E01 et les écrous du côté visible.
2. En appuyant le bras, assembler le pivot. De l’extérieur vers le socle, placer la tête M8, la rondelle, B01, E04, la rondelle de friction RE06 de 3 mm puis E01, la seconde rondelle et l’écrou frein. Faire coïncider les dents à l’horizontale.
3. Introduire RE07 dans la lumière courbe. La vis M4 × 35 et son écrou immobilisent la douille sur E01. Laisser le secteur libre de glisser. La tête passe du côté extérieur, au-dessus de la douille. Vérifier qu’aucun filetage ni aucune tête ne touche le bras, le carter ou le plateau.
4. Régler la friction avec une masse factice et un appui qui retient le bras en cas de glissement. La transmission à engrenages droits est réversible. **Ne pas compter sur le moteur pour tenir le bras hors tension.** Si le bras descend seul ou si la friction fait perdre des pas, interrompre les essais et revoir le frein. Le couple de maintien et la stabilité avec la caméra restent à mesurer.
5. Poser E05 par l’extérieur. Les deux plots appuient sur E01. Utiliser les M4 × 55 du bas jusque dans la cuve. Vérifier la garde des têtes de vis et celle du secteur aux deux extrémités. Le passage supérieur reste ouvert. Garder les doigts, cheveux et câbles à l’écart du mécanisme.

## 5. Électronique et câbles

1. Préparer hors tension le Pi Zero 2 W avec son connecteur 2 × 20. Fixer les quatre entretoises de 6 mm depuis le dessous de S01. Orienter le connecteur CSI vers le moteur du bras. Les 4 trous du Pi suivent le [plan du fabricant](https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-mechanical-drawing.pdf).
2. Passer la nappe par la fente de la cuve vers la caméra, avec une boucle libre à l’extérieur du mécanisme. Mesurer la longueur réelle sur toute la course, éviter toute torsion ou pli marqué et vérifier le sens des contacts. Immobiliser les parties fixes par des retenues souples. Monter la caméra en portrait après validation du frein et du passage de la nappe.
3. Enficher le HAT. Les deux pilotes sont sur la carte. Vérifier l’orientation du connecteur 40 broches et dégager les ports, les dissipateurs et les évents. La CAO réserve un volume pour les composants. Leur forme exacte, les connecteurs et le rayon de courbure des fils sont à contrôler sur la carte reçue.
4. Relier le plateau à M1 et le bras à M2. Repérer les deux bobines de chaque moteur avant connexion. Raccorder l’entrée d’alimentation CC à la prise de panneau arrière après contrôle de la polarité et des protections. Si le régulateur du HAT alimente le Pi, éviter une seconde alimentation 5 V en parallèle. Respecter les [instructions Waveshare](https://www.waveshare.com/wiki/Stepper_Motor_HAT), le réglage de courant et les rappels de nENBL décrits dans [le guide du logiciel](../logiciel/LIRE-MOI.md). Ne jamais brancher ou débrancher les moteurs sous tension.
5. Par axe, les trois interrupteurs du modèle 15669 sont réglés ON, ON, OFF pour le 1/16 selon les étiquettes D0 à D5. Vérifier la révision réelle. Maintenir les câbles sous la platine, loin de l’écrou du centre en rotation. L’alimentation secteur reste externe.

## 6. Fermer et mettre en service

Monter P01 à P05 selon le [guide du plateau](Plateau.md). L’ouverture de service permet de déposer tout l’étage sans déposer le bras. Vérifier la libre rotation et le jeu de la jupe avant le premier essai.

1. Démarrer en simulation. Vérifier l’arrêt logiciel et le nombre de prises annoncé.
2. Vérifier le sens de chaque axe puis le frein, hors charge et en soutenant le bras. Confirmer l’origine horizontale 0° avant chaque série. Aucun capteur d’origine ni détection d’obstacle n’est prévu.
3. Tester la course par petits déplacements à vide. Vérifier les câbles au pivot, la température des moteurs et du HAT, les pertes de pas, le faux-rond du plateau et la tenue hors tension. Arrêter au moindre frottement.
4. Commencer par un essai Low sous surveillance. Utiliser ensuite High avec un objet mat et texturé pour la reconstruction. Avant de remettre le bras à zéro, le soutenir, arrêter le service et éviter d’entraîner rapidement les moteurs à la main. Ne pas forcer une transmission engagée.
