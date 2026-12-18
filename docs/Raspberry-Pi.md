# Installer Vela sur un Raspberry Pi existant

Le kit installe l’API Rust et l’application Blazor sur Raspberry Pi OS avec systemd. Il conserve le système, les réglages existants et les scans. La première installation démarre en simulation. Laisse les moteurs hors tension pendant les essais logiciels.

Sur le Pi, lance `dpkg --print-architecture` pour identifier ton système.

| Résultat | Kit à télécharger |
|---|---|
| `arm64` | [Raspberry Pi OS 64 bits](https://github.com/Hantse/vela/releases/latest/download/scanner-pi-arm64.tar.gz) |
| `armhf` | [Raspberry Pi OS 32 bits](https://github.com/Hantse/vela/releases/latest/download/scanner-pi-armhf.tar.gz) |

Prends le nœud PC et le kit du Pi dans [la même version](https://github.com/Hantse/vela/releases). Avant une mise à jour, sauvegarde les scans, termine toute capture, sécurise le bras et remets `SCANNER_REAL=0` dans `/etc/scanner-pi.env`. Redémarre le service hors scan. Privilégie la procédure SSH ci-dessous pour les mises à jour.

## Première installation directement sur le Pi

Exécute ces commandes dans un terminal du Pi avec un compte disposant de `sudo`. Elles téléchargent le bon kit et vérifient son empreinte avant installation. Si tu as déjà le fichier sur ton PC, passe à la méthode SSH.

```sh
(
  set -eu
  arch=$(dpkg --print-architecture)
  case "$arch" in arm64|armhf) ;; *) echo "Architecture incompatible" >&2; exit 1 ;; esac
  kit="scanner-pi-$arch.tar.gz"
  url=https://github.com/Hantse/vela/releases/latest/download
  cd "$(mktemp -d)"
  curl -fsSLO "$url/$kit"
  curl -fsSLO "$url/SHA256SUMS.txt"
  awk -v file="$kit" '$2 == file' SHA256SUMS.txt | sha256sum --check -
  tar -xzf "$kit"
  cd scanner-pi
  sudo sh install.sh
)
```

## Installer ou mettre à jour par SSH

Le PC doit disposer de Python 3.10+ et des commandes OpenSSH `ssh` et `scp`. Le Pi nécessite Raspberry Pi OS, systemd, Python 3, SSH et un compte avec accès `sudo`. Seuls les kits construits à partir d’un commit de confiance doivent être installés. L’installation exécute le script du kit avec les droits administrateur.

1. Vérifie l’architecture avec `ssh utilisateur@vela.local "dpkg --print-architecture"`. Télécharge directement le kit correspondant dans le dossier `logiciel/` du dépôt sur le PC. Vérifie son empreinte dans [SHA256SUMS.txt](https://github.com/Hantse/vela/releases/latest/download/SHA256SUMS.txt), par exemple avec `Get-FileHash logiciel/scanner-pi-arm64.tar.gz -Algorithm SHA256` dans PowerShell.
2. Termine les scans, sécurise le bras et coupe la puissance des moteurs. Sur une installation déjà en mode réel, remets `SCANNER_REAL=0` dans `/etc/scanner-pi.env` et relance `sudo systemctl restart scanner-pi` hors scan. Sauvegarde tes captures et conserve ton précédent kit si tu veux pouvoir le réinstaller.
3. Depuis la racine du dépôt, exécute les commandes suivantes. La première contrôle l’archive localement. La seconde contacte le Pi, compare l’architecture et l’empreinte du transfert, puis vérifie l’API après installation.

    ```powershell
    python pi/deploy.py --check logiciel/scanner-pi-arm64.tar.gz
    python pi/deploy.py logiciel/scanner-pi-arm64.tar.gz utilisateur@vela.local
    ```

   Pour le système 32 bits, remplace `arm64` par `armhf` dans les noms de fichier et ajoute `--arch armhf` aux deux commandes. Un alias défini dans ta configuration OpenSSH peut remplacer `utilisateur@vela.local`. Utilise `python3` sur les systèmes où `python` est absent.

Le déploiement refuse d’arrêter une capture ou un service encore en mode réel. Il remplace l’application dans `/opt/scanner-pi` et l’unité systemd, conserve `/etc/scanner-pi.env` et laisse les scans dans `/var/lib/scanner-pi`. En cas d’échec, consulte `sudo journalctl -u scanner-pi -n 60 --no-pager`. Le retour à une version précédente se fait en redéployant le kit conservé.

## Ouvrir l’interface

Depuis le PC, remplace `utilisateur` par ton compte. Vérifie l’empreinte de la clé SSH du Pi lors de la première connexion. Tu peux la comparer à `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` sur le Pi.

    ssh -L 8787:127.0.0.1:8787 utilisateur@vela.local

Dans cette session sur le Pi, vérifie le service.

    systemctl is-active scanner-pi
    curl -fsS http://127.0.0.1:8787/api/status

Le service doit répondre `active`, l’API doit indiquer `"simulation":true` et `"state":"idle"`. Laisse le tunnel SSH ouvert et consulte [Vela local](http://127.0.0.1:8787/) sur le PC. Si le port local est occupé, remplace le premier `8787` par `8788` et utilise le port 8788 dans le navigateur. Lance **Low** et vérifie les 16 positions simulées.

L’API Rust et le site Blazor partagent le même accès local. Pour un téléphone ou une connexion distante, installe et authentifie Tailscale séparément sur le Pi. Suis ensuite les instructions de [Tailscale Serve et de calibration](../logiciel/LIRE-MOI.md). Aucun jeton Tailscale, mot de passe Wi-Fi ou clé SSH privée ne doit être ajouté au dépôt ou à l’artefact.

## Compiler depuis les sources

Le [guide du logiciel](../logiciel/LIRE-MOI.md#kit-pour-le-pi-depuis-linux) détaille les dépendances et la compilation croisée des deux kits. L’installation utilise ensuite la même procédure.
