# Nœud de reconstruction Vela

Le PC interroge le Pi toutes les cinq secondes. Quand tu choisis un scan dans Blazor, le PC récupère les JPEG, pilote COLMAP et renvoie le maillage au Pi. Le PC n'ouvre aucun port. Le Pi garde les photos et le PLY final. Le PC garde une copie des photos et les fichiers intermédiaires.

## 1. Configurer le Pi

Installer le kit Vela et réserver l'interface au réseau privé avec [Tailscale Serve](https://tailscale.com/kb/1312/serve). Restreindre l'accès au scanner aux personnes autorisées à commander les moteurs et à lire les photos. L'interface et les routes de téléchargement sont accessibles à tout utilisateur admis sur ce service. Éviter Funnel et toute exposition publique.

Créer un secret aléatoire sur le Pi avec `openssl rand -hex 32`. L'enregistrer dans un gestionnaire de mots de passe et dans `/etc/scanner-pi.env` à l'aide de `sudoedit`. Renseigner une seule ligne `VELA_NODE_TOKEN=` suivie immédiatement des 64 caractères générés. Protéger ce fichier, puis relancer le service.

```sh
sudo chown root:root /etc/scanner-pi.env
sudo chmod 600 /etc/scanner-pi.env
sudo systemctl restart scanner-pi
sudo tailscale serve --bg http://127.0.0.1:8787
```

Utiliser le nom HTTPS complet affiché par Tailscale. Le port local vaut 8787 par défaut et peut être réglé par `SCANNER_PORT`. L'absence de `VELA_NODE_TOKEN` désactive la reconstruction. Une valeur vide ou mal formée bloque le démarrage pour signaler l'erreur. Ne jamais placer le secret dans le code, le dossier web, Git, l'image Docker, une URL ou les arguments d'une commande.

## 2. Démarrer le PC

Installer Tailscale et une version NVIDIA/CUDA de [COLMAP](https://colmap.github.io/install.html) incluant `patch_match_stereo` et `poisson_mesher`. Vérifier `colmap -h`. Télécharger le nœud pour [Windows x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-windows-x64.zip) ou [Linux x64](https://github.com/Hantse/vela/releases/latest/download/vela-node-linux-x64.zip). Utiliser la [même version](https://github.com/Hantse/vela/releases) que sur le Pi. Extraire les deux exécutables dans le même dossier. Sous Linux, exécuter `chmod +x vela-node vela-reconstruct` dans ce dossier. Pour le compiler depuis la racine du dépôt, utiliser `cargo build --locked --release --manifest-path reconstruction/Cargo.toml --bins`. Les deux binaires sont dans `reconstruction/target/release` avec la configuration Cargo standard. Le [CLI manuel](../reconstruction/README.md) reste disponible.

Sous Windows, ouvrir PowerShell dans le dossier du binaire. Adapter le nom de machine et le chemin de COLMAP. Choisir un disque disposant de plusieurs dizaines de Go libres.

```powershell
$env:VELA_PI_URL = "https://scanner.exemple.ts.net"
$env:VELA_WORK = "D:\Vela"
$env:VELA_COLMAP = "D:\COLMAP\bin\colmap.exe"
$key = Read-Host "Secret du nœud" -AsSecureString
$env:VELA_NODE_TOKEN = [System.Net.NetworkCredential]::new("", $key).Password
try { .\vela-node.exe } finally { Remove-Item Env:VELA_NODE_TOKEN }
```

Sous Linux, dans Bash avec `colmap` disponible dans le PATH, utiliser le même secret.

```bash
export VELA_PI_URL=https://scanner.exemple.ts.net
export VELA_WORK="$HOME/Vela"
read -rs -p "Secret du nœud " VELA_NODE_TOKEN
export VELA_NODE_TOKEN
./vela-node
unset VELA_NODE_TOKEN
```

`VELA_COLMAP` est facultatif. Pour un essai à travers un tunnel local, le client accepte aussi `http://127.0.0.1:8787`. Les autres origines HTTP et les redirections sont refusées. Le secret doit rester privé sur les deux hôtes. Le nœud retire cette variable du processus COLMAP.

## 3. Lancer et suivre un calcul

1. Attendre le signal de présence du nœud dans l'interface. Le bouton de reconstruction cible les scans réels terminés. Les simulations n'ont aucun JPEG.
2. Pour un fond fixe, préparer les [masques PNG](../reconstruction/README.md) avant de demander le calcul. Les placer sous `VELA_WORK/masques/scan-123/image_0001.jpg.png` en remplaçant l'identifiant et le numéro de chaque image. Si ce dossier existe, tous les masques sont requis.
3. Demander la reconstruction. Un seul travail peut être en attente ou en cours. Un nœud qui démarre plus tard peut prendre la demande en attente. L'indicateur avance par étapes, avec une progression proportionnelle au nombre d'images pendant le transfert. Il ne prédit pas la durée restante.
4. Télécharger `mesh.ply` depuis l'historique. Vérifier la géométrie et l'échelle dans un éditeur 3D. Sur le PC, le sous-dossier `scan-<id>-<travail>/resultat` conserve le maillage, le nuage de points et les fichiers COLMAP. Les originaux et un maillage déjà publié ne sont jamais remplacés par le protocole.

Le Pi accepte un PLY de 256 Mio maximum avec un en-tête déclarant des sommets et des faces. Le contrôle porte sur l'en-tête. Le transfert s'effectue en continu et nécessite 128 Mio de réserve sur le disque du Pi. La publication utilise un lien physique sur le même système de fichiers, par exemple ext4. Un fichier dépassant la limite reste disponible sur le PC.

La file est en mémoire. Après redémarrage du Pi, relancer une demande interrompue. Le signal de présence expire après 45 secondes et la réservation d'un nœud après 120 secondes sans progression ni rappel. L'annulation invalide immédiatement la réservation et arrête le calcul au prochain échange du client. Vérifier le terminal du PC en cas d'erreur. Les fichiers intermédiaires sont conservés pour diagnostic. `vela-node --once` limite l'exécution à une interrogation et au plus un travail.

## Option Docker avec NVIDIA

L'image du [Dockerfile](../reconstruction/Dockerfile) contient les deux binaires. Pour le nœud, le conteneur doit pouvoir résoudre et joindre le nom Tailscale du Pi. Le volume monté sous `/travail` doit être accessible en écriture. Exemple Bash après export du secret et de l'URL comme ci-dessus, depuis la racine du dépôt.

```bash
mkdir -p "$VELA_WORK"
docker build -t vela-reconstruct:local reconstruction
docker run --rm --gpus all --user "$(id -u):$(id -g)" \
  --env VELA_PI_URL --env VELA_NODE_TOKEN --env VELA_WORK=/travail \
  --mount "type=bind,src=$VELA_WORK,dst=/travail" \
  --entrypoint /usr/local/bin/vela-node vela-reconstruct:local
```

Réserver l'accès au démon Docker aux administrateurs de confiance. Pour une instance de calcul tierce, préférer le CLI manuel avec un seul scan et sans le secret du Pi.

## Contrôle local sans matériel

Après compilation de débogage des deux projets avec Cargo, depuis la racine du dépôt, lancer `python reconstruction/test_node.py logiciel/target/debug/scanner-pi reconstruction/target/debug/vela-node` en ajoutant les extensions `.exe` sur Windows. Ce test requiert Python et rustc. Il utilise un port local temporaire, un manifeste fictif, des données JPEG simulées et une doublure de COLMAP. Il ne mesure pas la qualité du calcul GPU.
