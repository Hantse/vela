<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/assets/vela-light.svg">
  <img src="site/assets/vela.svg" alt="Vela" width="220">
</picture>

# Vela · Scanner 3D à imprimer

[Découvrir Vela en 3D](https://hantse.github.io/vela/) · [Guide de montage](docs/Montage.md) · [Documentation](docs/README.md) · [Téléchargements](https://hantse.github.io/vela/#telechargements)

Pose l’objet sur le plateau, règle le bras à l’horizontale puis lance un scan depuis ton navigateur. Le Raspberry Pi Zero 2 W commande les deux axes et enregistre les photos. Un PC peut ensuite les récupérer sur le réseau privé, reconstruire le maillage et le renvoyer au Pi.

![Gravure Vela sur la face du socle](docs/gravure.png)

**Prototype numérique.** Le montage réel, la tenue du bras, la durée de vie des engrenages et la qualité de reconstruction n’ont pas encore été mesurés. Commencer par vérifier les composants et les ajustements sur de petites pièces.

## Télécharger la dernière version

[Image Pi Zero 2 W](https://github.com/Hantse/vela/releases/latest/download/vela-pi-zero-2-w-arm64.img.xz) · [Nœud Windows x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-windows-x64.zip) · [Nœud Linux x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-linux-x64.zip) · [13 STL](https://github.com/Hantse/vela/releases/latest/download/vela-stl.zip) · [SHA-256](https://github.com/Hantse/vela/releases/latest/download/SHA256SUMS.txt)

Pour conserver la même version du Pi et du nœud, choisis les deux fichiers sur [la même fiche de version](https://github.com/Hantse/vela/releases).

## Explorer le modèle

Télécharger et ouvrir [Visite.html](Visite.html) dans un navigateur avec WebGL. Tout est intégré au fichier. Choisir la vue d’ensemble, les engrenages ou le dessous du plateau. Les curseurs animent les deux axes. Sélectionner une pièce pour lire son repère.

[Vue assemblée](docs/Visite.png) · [Transmission](docs/Transmission.png) · [Implantation des moteurs et du Pi](docs/Implantation.png) · [Éclaté](docs/demontage.png) · [Plan](docs/plan.png) · [Face](docs/face.png) · [Dessous](docs/dessous.png)

## Fabrication

| Ensemble | Choix de conception |
|---|---|
| Plateau | Ø210 mm, transmission imprimée 20/120, deux roulements 608ZZ |
| Socle | Cuve Ø204 mm tronquée sur un côté, plateau à 100 mm du fond hors patins |
| Élévation | 0 à 45°, deux étages 20/60 et 20/120, butée, frein à friction |
| Caméra | Arducam IMX519 en boîtier ABS B0371, portrait, bras creux, pivot à 40 mm au-dessus du plateau |
| Commande | Pi Zero 2 W et [Waveshare Stepper Motor HAT 15669](https://www.waveshare.com/product/raspberry-pi/stepper-motor-hat.htm) à deux DRV8825 |
| Impression | 13 pièces, chacune tient sur un lit de 256 × 256 mm. Dimension maximale nominale 213 mm |

- [Modèle STEP complet](Scanner.step), [STL individuels](STL/), [liste d’achats](Nomenclature.csv) et [montage pas à pas](docs/Montage.md).
- [Détails du plateau](docs/Plateau.md) et [montage de la caméra](docs/Bras.md).
- Le plateau et les engrenages ont été dessinés ensemble. Les anciennes pièces d’un autre scanner ne sont pas interchangeables. Les enveloppes des composants du commerce sont simplifiées. Les vis, le chemin du câble et les connecteurs doivent être contrôlés sur le montage.

## Prise de vues et reconstruction

1. **Installer le Pi** avec [l’image microSD ou le déploiement SSH](docs/Raspberry-Pi.md). Le service démarre en simulation. Vérifier la caméra, le sens de rotation et la retenue du bras avant le premier essai réel.
2. **Lancer un scan** dans [l’application Blazor](logiciel/LIRE-MOI.md) servie par l’API Rust. Les quatre profils génèrent 16, 24, 120 ou 648 images. L’application affiche la progression et le temps restant. Le premier tour peut fournir un aperçu approximatif par silhouettes.
3. **Reconstruire sur PC** avec le [nœud Rust pour Windows ou Linux](docs/Noeud.md) et COLMAP avec CUDA. Une fois le nœud connecté au Pi via Tailscale, choisis **Reconstruire** dans l’historique d’un scan réel. Suis le calcul puis télécharge le PLY. Pour travailler hors ligne, utilise l’export ZIP et [l’outil en ligne de commande](reconstruction/README.md).

![Interface de scan en simulation](docs/Application.png)

Le [site public](https://hantse.github.io/vela/) présente les pièces et le montage. Seul le Pi héberge l’interface de commande, les photos et les résultats des scans.

## Régénérer les fichiers

Utiliser un environnement Python isolé, par exemple Python 3.12 ou 3.13. Exécuter les commandes depuis la racine du dossier.

```sh
python -m pip install -r requirements.txt
python marque.py
python Scanner.py
python controle.py
python controle_plateau.py
python controle_bras.py
python impression.py
python visite.py
```

Le [logo des Voiles](docs/Logo.md) est gravé dans S01. Seule cette pièce change par rapport à la cuve Vela lisse.

Les paramètres de fabrication se trouvent dans plateau.py, socle.py, elevation.py et bras.py. Les cotes sont en millimètres avec Z vers le haut et origine au centre du dessus du plateau. Les éléments préfixés R représentent du matériel acheté. Les STL proviennent du STEP et sont orientés pour l’impression. Vérifier les supports dans le trancheur. Après toute modification, contrôler les interfaces, notamment les entraxes, jeux, fixations et longueurs d’arbre.

## Ce qui a été vérifié sur cette révision

- 34 solides dans le STEP. Aucun chevauchement de volume supérieur à 0,001 mm³ au repos parmi les pièces modélisées. Vérification des 58 paires dont les boîtes englobantes se recouvrent. Les 13 STL produisent chacun un volume fermé.
- 361 positions sur un pas de dent du plateau et 1 801 positions du bras sur 45°. Écart minimal observé aux flancs en position théorique centrée d’environ 0,136 mm. La tolérance de l’impression doit être mesurée. Jeu minimal du volume balayé des dentures au carter de 2,44 mm.
- Essais Rust sur PC, publication locale de l’interface Blazor, aperçu 3D et scan Low simulé. Le logiciel démarre en simulation. Les tests de commandes de reconstruction utilisent un substitut de COLMAP. Aucun essai physique, de calcul GPU complet ou de location distante.
- Le frein doit retenir le bras hors tension. La butée ne remplace pas le frein. Un volet couvre les engrenages et une ouverture reste nécessaire au passage du secteur. Ne pas laisser fonctionner le prototype sans surveillance.

## Construction sur GitHub

Chaque envoi sur `master` déclenche trois workflows.

| Exécution | Fichiers ou résultat |
|---|---|
| [Vela](https://github.com/Hantse/vela/actions/workflows/build.yml) | Géométrie, kits du Pi arm64 et armhf, nœud et outil de reconstruction Windows et Linux |
| [Vela Raspberry Pi OS](https://github.com/Hantse/vela/actions/workflows/pi-image.yml) | Image microSD arm64 compressée, contrôle sous QEMU et empreinte SHA-256 |
| [Présentation de Vela](https://github.com/Hantse/vela/actions/workflows/pages.yml) | Site statique et téléchargements sur GitHub Pages |

Pour essayer le site en local, exécuter `python site/build.py _site` puis `python -m http.server 8000 --bind 127.0.0.1 --directory _site`. Ouvrir [localhost](http://127.0.0.1:8000/). Le site utilise les exports de la révision courante et ne nécessite aucun accès au Pi.

La construction du conteneur de reconstruction est disponible sur déclenchement manuel du workflow Vela. La publication sur GHCR reste facultative. Garder les scans et les secrets hors du dépôt.

### Publier une version

Après les essais sur `master`, créer un tag Git de la forme `vX.Y.Z` sur le commit retenu et pousser ce tag. Exemple pour une future version 0.1.1.

```sh
git tag -a v0.1.1 -m "Vela 0.1.1"
git push origin v0.1.1
```

Le [workflow Vela](.github/workflows/build.yml) reconstruit les pièces, le logiciel et l’image du Pi à partir du même tag. Il vérifie l’empreinte de l’image, la liste des STL et les liens du site avant de publier les fichiers sur GitHub Releases. Les liens du site suivent la dernière version publique. Un push de branche seul ne publie aucune release.

Si un transfert échoue, vérifier les journaux et les brouillons dans GitHub Releases avant de relancer les tâches en échec. Conserver les tags déjà publiés et choisir un nouveau numéro pour une correction.

## Licences

Les [conditions de diffusion](LICENSE.md) distinguent la conception mécanique sous CERN-OHL-S-2.0 et le logiciel original sous GPL-3.0-only. Les bibliothèques et logiciels tiers gardent leurs propres licences.
