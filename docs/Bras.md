## Bras et caméra

Le bras comprend deux pièces creuses. Le rayon extérieur de 4,5 mm se prolonge sur le coude. Le canal intérieur a des angles arrondis de rayon 2,1 mm. Les deux demi-brides restent planes au niveau de leur joint. La caméra est en portrait pour orienter sa nappe vers l’intérieur du coude. Vérifier la rotation des images dans le logiciel de capture et conserver la même orientation sur toute une série.

| Repère | Quantité | Fonction | Encombrement X × Y × Z en mm |
|---|---|---|---|
| B01_Longeron | 1 | Bras et liaison au secteur | 33 × 213 × 26 |
| B02_Coude_camera | 1 | Coude, conduit et platine de réglage | 173,5 × 64,9 × 26 |
| RB01_Arducam_B0371 | 1 | Caméra IMX519 en boîtier ABS, enveloppe de contrôle | 35,12 × 14,9 × 40,12 |

Le modèle représente l'encombrement du [module B0371](https://www.arducam.com/imx519-autofocus-camera-module-for-raspberry-pi-arducam-b0371.html). Vérifier que le boîtier reçu possède le filetage arrière 1/4-20. Les cotes d'interface proviennent du STEP du fabricant. L'enveloppe simplifiée a été dessinée pour ce projet.

### Montage

1. Imprimer B01 et B02 à plat comme dans l’assemblage à 0°. Les deux pièces font 26 mm d’épaisseur. Laisser le canal de 9,5 × 21 mm sans supports internes. Contrôler les ponts au niveau du coude, la bouche latérale et les trous horizontaux dans le trancheur. Ébavurer l'intérieur avant le passage de la nappe.
2. À blanc, vérifier le passage d'un ruban de largeur identique à la nappe. Faire suivre au ruban la courbe de rayon médian 22 mm. Engager la petite extrémité de la nappe CSI côté caméra dans B02, puis dans B01. La sortir par la lumière extérieure du longeron entre 55 et 86 mm du pivot. Prévoir environ 300 mm du connecteur de caméra à cette sortie, puis la longueur mesurée jusqu’au Pi avec une boucle libre pour toute la course. Vérifier le sens des contacts, les rayons de courbure et la stabilité de la capture avant l’assemblage définitif.
3. Réunir les brides avec deux vis M3 × 16, quatre rondelles plates M3 et deux écrous frein M3. Les trous Ø3,4 ont un entraxe de 24 mm. Serrer progressivement sans écraser les oreilles et vérifier que le filetage traverse la bague de freinage.
4. Mettre le longeron sur le pivot M8, alésage de passage Ø8,6. Le fixer au secteur par deux vis M4 aux rayons 21 et 40 mm. Le longeron prend 14 mm sur l’axe et sur chaque vis. Vérifier la retenue mécanique avant de poser la caméra.
5. Placer l’Arducam dos contre la platine, sortie de nappe vers le coude. Utiliser une vis photo 1/4-20 UNC de 8 mm sous tête, tête large. La platine de 5 mm laisse 3 mm de filetage saillant. Vérifier cette prise sur le boîtier réel avant serrage et adapter avec une rondelle si nécessaire. Centrer la vis dans la lumière de réglage ±3 mm. Ajuster sur une mire placée 40 mm au-dessus du centre du plateau, puis immobiliser la caméra sans forcer sur l’insert.
6. Maintenir le bras et contrôler la course lente de 0 à 45° avant de lancer un scan. Guider la boucle de nappe du côté extérieur, à l’écart des dents, des têtes de vis et du plateau. Vérifier qu’aucune traction n’atteint le connecteur. La nappe et la visserie du bras ne sont pas représentées dans le modèle.

Pour la finition, les deux demi-brides peuvent recevoir un liseré peint cuivre orangé (#e47b45) sur leur chant extérieur. Laisser les faces de contact et les portées des rondelles libres.

### Contrôles et limites

L’ouverture optique nominale est centrée en (0, −245, 40) mm à l’horizontale et regarde vers +Y. Le bras s’élève par rotation négative autour de X passant par (0, 0, 40). À 45°, l’ouverture se trouve en (0, −173,2, 213,2) mm. L’axe de vis du boîtier se trouve 2,36 mm à droite de l’axe optique dans ce repère. La mise au point et le champ utile restent à tester sur la caméra réelle.

Les trois volumes sont valides et séparés, sans recouvrement volumique. Le contrôle par rapport à un disque Ø210 de 20 mm centré sur Z = 0 est passé à 0°, 15°, 30° et 45°. Il ne couvre ni les déformations ni le mouvement de la nappe.

À titre indicatif, avec une densité supposée de 1,27 g/cm³ et des pièces pleines, B01 représente 56 g et B02 41 g. Avec une caméra estimée à 25 g, le couple statique à l’horizontale vaut environ 0,21 N·m. Si l’on ajoute 20 g de visserie et de câble vers l’extrémité, il atteint environ 0,26 N·m. Ces valeurs excluent le secteur, les frottements, les efforts dynamiques et toute marge de sécurité. Peser l’assemblage réel et tester la retenue hors tension avant usage.
