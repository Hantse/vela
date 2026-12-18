# Reconstruction optionnelle sur GPU NVIDIA

Le Pi capture les photos. Sur le PC ou une machine Linux distante, le programme Rust `vela-reconstruct` pilote [COLMAP](https://colmap.github.io/cli.html) à partir d'un dossier local. Il se compile avec rustc seul. Ce guide concerne le traitement manuel.

Pour demander un calcul depuis Blazor, suivre le [guide du nœud PC](../docs/Noeud.md). Le second programme `vela-node`, compilé avec Cargo, interroge le Pi et transfère uniquement les photos des travaux demandés. Il renvoie le PLY à l'interface.

## Préparer un scan

1. Télécharger le ZIP d'un scan réel du Pi puis l'extraire. Le dossier d'entrée doit contenir directement les JPG ou JPEG d'un seul scan. Les fichiers cachés, sous-dossiers et autres extensions sont ignorés.
2. Pour un premier essai, utiliser le profil High et un objet mat à surface texturée. Garder la même résolution et si possible le même réglage de mise au point. Le programme suppose un étalonnage commun. Contrôler que les vues successives se recouvrent.
3. Sur un plateau tournant, le décor fixe peut être plus facile à reconnaître que l'objet. Préparer en dehors du scan un [masque par photo](https://colmap.github.io/faq.html), de même taille, noir sur le fond et blanc sur l'objet. Pour `image_0001.jpg`, utiliser `image_0001.jpg.png`. Les masques écartent des points lors de l'extraction des caractéristiques. Des éléments du plateau ou du fond peuvent encore apparaître dans le résultat dense. L'outil ne fabrique pas ces masques.

## Vérification légère sans Docker ni GPU

Depuis ce dossier, avec Rust installé, par exemple sous PowerShell, en adaptant les chemins. Le mode à blanc vérifie la liste de fichiers et les destinations puis affiche les commandes prévues. Il ne valide ni le contenu des images ni l'installation de COLMAP.

```powershell
rustc --edition 2021 -D warnings main.rs -o "$env:TEMP\vela-reconstruct.exe"
& "$env:TEMP\vela-reconstruct.exe" --help
& "$env:TEMP\vela-reconstruct.exe" D:\Scans\objet D:\Scans\resultat-01 --masks D:\Scans\masques --dry-run
```

## Essai local sous Windows avec une RTX 3060 de 12 Go

Utiliser des conteneurs Linux dans [Docker Desktop avec WSL 2 et les pilotes NVIDIA compatibles](https://docs.docker.com/desktop/features/gpu/). Vérifier au préalable que le disque des images Docker dispose de suffisamment d'espace. Un répertoire de résultats sur D ne déplace pas le stockage interne de Docker. L'[image COLMAP officielle](https://hub.docker.com/r/colmap/colmap/tags) épinglée à `20261109.9263` cible Linux amd64 et représente déjà plusieurs Go compressés. Les fichiers intermédiaires peuvent demander bien davantage d'espace.

Préparer `D:\Scans\objet`, `D:\Scans\masques` et un répertoire de sortie parent `D:\Scans\resultats` accessible en écriture. Lancer ces commandes depuis le dossier contenant le Dockerfile.

```powershell
docker build --platform linux/amd64 -t vela-reconstruct:local .
docker run --rm --gpus all --entrypoint nvidia-smi vela-reconstruct:local
docker run --rm --gpus all --network none `
  --mount "type=bind,src=D:\Scans\objet,dst=/scan,readonly" `
  --mount "type=bind,src=D:\Scans\masques,dst=/masques,readonly" `
  --mount "type=bind,src=D:\Scans\resultats,dst=/sortie" `
  vela-reconstruct:local /scan /sortie/essai-01 --masks /masques --dry-run
```

Retirer `--dry-run` pour calculer. Sans masques, retirer à la fois le montage des masques et `--masks /masques`. Chaque essai doit porter un nom neuf, y compris après un échec. Les fichiers intermédiaires sont conservés pour diagnostic. Sous Linux, donner au compte UID 10001 l'accès au dossier des résultats ou ajouter `--user "$(id -u):$(id -g)"` à la commande Docker.

COLMAP compare toutes les paires de vues. Le coût augmente vite avec 648 images. Rust retient le modèle avec le plus de vues enregistrées et limite le grand côté à 2 000 pixels pour la partie dense. Surveiller le nombre de vues effectivement retenues. Une forte perte de vues justifie de revoir le scan et les masques.

- `fused.ply` contient le nuage de points dense.
- `mesh.ply` contient le maillage de Poisson. Contrôler fond, trous, surfaces inventées et échelle dans un éditeur 3D. Une longueur de référence dans le scan est nécessaire pour retrouver des dimensions métriques.

## Utilisation distante envisagée

La même image Linux peut être distribuée via un registre comme GHCR. Le contexte de construction se limite aux fichiers du programme. Garder les images, masques, reconstructions et secrets hors du dépôt et du registre. Vérifier les licences de redistribution des dépendances GPU avant toute publication.

Sur [Vast.ai](https://docs.vast.ai/guides/templates/advanced-setup), choisir une machine NVIDIA compatible et un modèle de lancement acceptant l'image personnalisée. Prévoir un volume inscriptible et une méthode privée pour transférer le scan. Vérifier comment le modèle gère le point d'entrée de l'image. Depuis un environnement interactif où les données sont déjà accessibles, exécuter par exemple la commande suivante.

```sh
/usr/local/bin/vela-reconstruct /workspace/scan /workspace/resultats/essai-01 --masks /workspace/masques
```

Récupérer les résultats avant de libérer l'instance et contrôler les éventuels frais de stockage. Le calcul à distance expose les données à un opérateur tiers. Privilégier l'exécution locale pour les scans sensibles.

**État du prototype.** Compilation et orchestration testées avec des fichiers factices et une doublure locale de COLMAP. La construction de l'image, le traitement GPU de photos réelles et le lancement distant restent à tester.
