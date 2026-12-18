# Vela sur Raspberry Pi Zero 2 W

**Carte microSD neuve ou à réinitialiser** · Utilise l’[image de la dernière version de Vela](https://github.com/Hantse/vela/releases/latest/download/vela-pi-zero-2-w-arm64.img.xz). L’écriture efface le support sélectionné.

**Pi déjà configuré** · Utilise [la mise à jour par SSH](#installer-ou-mettre-à-jour-par-ssh) pour conserver le système et les scans.

Dans les deux cas, Vela démarre en simulation. Fais le premier essai sans alimenter les moteurs. Aucun scan ne démarre seul au démarrage du Pi.

## Écrire l’image sur une carte

1. Télécharge [l’image compressée](https://github.com/Hantse/vela/releases/latest/download/vela-pi-zero-2-w-arm64.img.xz) et [son empreinte SHA-256](https://github.com/Hantse/vela/releases/latest/download/vela-pi-zero-2-w-arm64.img.xz.sha256) dans le même dossier. Garde les noms d’origine et conserve le fichier XZ compressé. Les [versions précédentes](https://github.com/Hantse/vela/releases) donnent accès aux fichiers de chaque révision.
2. Vérifie l’empreinte dans le dossier de téléchargement. Sous PowerShell, exécute les commandes ci-dessous. Sous Linux, utilise `sha256sum -c vela-pi-zero-2-w-arm64.img.xz.sha256`.

    ```powershell
    $image = 'vela-pi-zero-2-w-arm64.img.xz'
    $expected = ((Get-Content "$image.sha256" -Raw) -split '\s+')[0]
    if ((Get-FileHash $image -Algorithm SHA256).Hash -ne $expected) { throw 'Image corrompue' }
    ```

3. Dans [Raspberry Pi Imager](https://www.raspberrypi.com/documentation/computers/imager.html), sélectionne le Zero 2 W puis l’option **Utiliser une image personnalisée**. Choisis le `.img.xz` et vérifie le lecteur microSD avant d’écrire. Une carte de 16 Go ou plus laisse de la place pour les séries de photos.
4. Si Imager propose la personnalisation, indique le nom `vela`, ton utilisateur, le pays et ton Wi-Fi 2,4 GHz. Active SSH avec ta clé publique. Ces renseignements restent propres à ta carte. Si Imager saute cette étape, branche un écran mini-HDMI et un clavier via adaptateur micro-USB OTG pour la configuration initiale. Après création du compte, lance `sudo raspi-config` pour régler le réseau et activer SSH. Aucun compte de connexion Vela ni mot de passe commun n’est fourni.
5. Termine la vérification d’écriture, insère la carte et démarre le Pi. Laisse la première initialisation et l’éventuel redémarrage se terminer. En cas de problème avec `vela.local`, utilise l’adresse IP attribuée par ton routeur.

## Ouvrir l’interface

Depuis le PC, remplace `utilisateur` par ton compte. Vérifie l’empreinte de la clé SSH du Pi lors de la première connexion. Tu peux la comparer à `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` sur le Pi.

    ssh -L 8787:127.0.0.1:8787 utilisateur@vela.local

Dans cette session sur le Pi, vérifie le service.

    systemctl is-active scanner-pi
    curl -fsS http://127.0.0.1:8787/api/status

Le service doit répondre `active`, l’API doit indiquer `"simulation":true` et `"state":"idle"`. Laisse le tunnel SSH ouvert et consulte [Vela local](http://127.0.0.1:8787/) sur le PC. Si le port local est occupé, remplace le premier `8787` par `8788` et utilise le port 8788 dans le navigateur. Lance **Low** et vérifie les 16 positions simulées.

L’API Rust et le site Blazor partagent le même accès local. Pour un téléphone ou une connexion distante, installe et authentifie Tailscale séparément sur le Pi. Suis ensuite les instructions de [Tailscale Serve et de calibration](../logiciel/LIRE-MOI.md). Aucun jeton Tailscale, mot de passe Wi-Fi ou clé SSH privée ne doit être ajouté au dépôt ou à l’artefact.

## Installer ou mettre à jour par SSH

Le PC doit disposer de Python 3.10+ et des commandes OpenSSH `ssh` et `scp`. Le Pi nécessite Raspberry Pi OS, systemd, Python 3, SSH et un compte avec accès `sudo`. Seuls les kits construits à partir d’un commit de confiance doivent être installés. L’installation exécute le script du kit avec les droits administrateur.

1. Vérifie l’architecture avec `ssh utilisateur@vela.local "dpkg --print-architecture"`. Télécharge l’artefact du kit correspondant depuis le workflow de compilation Vela ou utilise le kit construit ci-dessous. Extrais le ZIP GitHub pour récupérer `scanner-pi-arm64.tar.gz`. Les commandes supposent que cette archive se trouve dans `logiciel/`.
2. Termine les scans, sécurise le bras et coupe la puissance des moteurs. Sur une installation déjà en mode réel, remets `SCANNER_REAL=0` dans `/etc/scanner-pi.env` et relance `sudo systemctl restart scanner-pi` hors scan. Sauvegarde tes captures et conserve ton précédent kit si tu veux pouvoir le réinstaller.
3. Depuis la racine du dépôt, exécute les commandes suivantes. La première contrôle l’archive localement. La seconde contacte le Pi, compare l’architecture et l’empreinte du transfert, puis vérifie l’API après installation.

    ```powershell
    python pi/deploy.py --check logiciel/scanner-pi-arm64.tar.gz
    python pi/deploy.py logiciel/scanner-pi-arm64.tar.gz utilisateur@vela.local
    ```

   Pour le système 32 bits, remplace `arm64` par `armhf` dans les noms de fichier et ajoute `--arch armhf` aux deux commandes. Un alias défini dans ta configuration OpenSSH peut remplacer `utilisateur@vela.local`. Utilise `python3` sur les systèmes où `python` est absent.

Le déploiement refuse d’arrêter une capture ou un service encore en mode réel. Il remplace l’application dans `/opt/scanner-pi` et l’unité systemd, conserve `/etc/scanner-pi.env` et laisse les scans dans `/var/lib/scanner-pi`. En cas d’échec, consulte `sudo journalctl -u scanner-pi -n 60 --no-pager`. Le retour à une version précédente se fait en redéployant le kit conservé.

## Construire sa propre image

Le workflow [pi-image.yml](../.github/workflows/pi-image.yml) s’exécute à chaque envoi sur `master` ou manuellement avec **Run workflow**. Le fichier de test dans Actions est conservé sept jours. Les [images publiées avec les versions](https://github.com/Hantse/vela/releases) restent disponibles indépendamment de ce délai. Le temps dépend du réseau et de la compilation. Prévoir environ 10 à 25 minutes comme estimation initiale. Le délai maximal du job est de 45 minutes.

Pour reproduire la construction sur un PC Ubuntu 24.04 x86-64, prévoir 10 Go libres, Python 3, Git, Rust stable avec rustup, le SDK .NET 10, un noyau avec loop et ext4 et les droits `sudo`. Depuis la racine du dépôt, sur un système de fichiers Linux, exécute les commandes suivantes.

    sudo apt-get update
    sudo apt-get install -y gcc-aarch64-linux-gnu qemu-user-static xz-utils curl util-linux systemd
    rustup target add aarch64-unknown-linux-gnu
    sh logiciel/build-kit.sh arm64
    bash pi/build-image.sh
    (cd pi/dist && sha256sum -c vela-pi-zero-2-w-arm64.img.xz.sha256)

La base est [Raspberry Pi OS Lite 64 bits](https://www.raspberrypi.com/software/operating-systems/), Debian 13 Trixie du 16 décembre 2026. Ses [métadonnées officielles](https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-12-16/2026-12-16-raspios-trixie-arm64-lite.os.json) fournissent les deux empreintes SHA-256 vérifiées par [le constructeur d’image](../pi/build-image.sh). Pour réutiliser le téléchargement de 560 Mo, définis `VELA_BASE_XZ` avec le chemin absolu de cette même image officielle compressée.

Le script modifie seulement la partition Linux d’une copie locale. Il laisse la partition de démarrage et l’initialisation constructeur intactes. Il installe le kit, crée le compte système verrouillé `scanner-pi` et active le service au démarrage. Sous QEMU, le contrôle lance le binaire ARM64 en simulation et lit l’API et les ressources web. Ce test ne couvre ni le démarrage physique, ni les pilotes de l’IMX519, ni les GPIO et les moteurs. Vérifie la caméra et chaque axe avec le [guide matériel et logiciel](../logiciel/LIRE-MOI.md) avant de passer au mode réel.

L’image embarque Raspberry Pi OS et ses dépendances, qui conservent leurs licences propres. Les notices du système sont disponibles dans `/usr/share/doc`. Consulte [les licences de Vela](../LICENSE.md) et les conditions du système et des dépendances avant toute redistribution publique.
