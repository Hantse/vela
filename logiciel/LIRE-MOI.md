# Vela · Acquisition sur Raspberry Pi Zero 2 W

Le Raspberry Pi Zero 2 W héberge l’API Rust et les fichiers Blazor WebAssembly. Le téléphone ou le PC exécute l’interface dans son navigateur. Une fois lancé, le scan continue sur le Pi même si la page se ferme ou si Tailscale se déconnecte. Pour le calcul 3D, [connecte le nœud de reconstruction](../docs/Noeud.md) sur ton PC ou exporte les photos.

**La simulation est activée par défaut.** Le matériel visé est le Stepper Motor HAT Waveshare original à deux DRV8825. Un montage avec deux A4988 séparés a un brochage différent. Vérifie la carte avant tout essai.

Les commandes réelles ne sont activées que dans le fichier de configuration du Pi. Aucun démarrage automatique de scan au redémarrage du service.

## Choisir un profil

| Profil | Positions du bras depuis l’horizontale | Pas du plateau | Vues par tour | Photos | Durée indicative |
| --- | --- | ---: | ---: | ---: | ---: |
| Low | 15°, 30° | 45° | 8 | 16 | 3 min 12 s |
| Medium | 15°, 30° | 30° | 12 | 24 | 3 min 42 s |
| High | 10°, 20°, 30°, 40°, 45° | 15° | 24 | 120 | 12 min 44 s |
| Very High | 5°, 10°, 15°, 20°, 25°, 30°, 35°, 40°, 45° | 5° | 72 | 648 | 49 min 41 s |

- **Low** sert à régler l’éclairage, le cadrage et le mouvement. **Medium** permet un essai rapide sur une forme simple et texturée.
- **High** est sélectionné au départ. C’est le premier profil que je testerais pour reconstruire une pièce.
- **Very High** fournit 5,4 fois plus d’images. Il densifie les vues autour de l’objet et près de l’horizontale. Les surfaces cachées à 45° et le dessous resteront à traiter séparément. Un objet mat, texturé et bien éclairé facilite la correspondance entre vues. [Conseils de prise de vue d’Epic Games](https://dev.epicgames.com/community/learning/courses/blA/unreal-engine-realityscan-photogrammetry-basics-by-quixel/GXLq/unreal-engine-realityscan-principles-of-camera-scanning).

Chaque série commence par une photo à 0° après montée du bras. Le dernier déplacement referme le tour sans doubler la première photo. Un cliché de contrôle hors série est pris puis effacé **avant le premier mouvement**. Le délai de stabilisation par défaut est de 1 s. La progression suit les photos enregistrées. Les angles affichés sont des consignes, aucun capteur ne mesure la position.

## Explorer la scène 3D

Autour de l’objet, la vue 3D affiche uniquement le plateau et la caméra, à leurs positions de conception. Le plan du plateau est le plan XZ, Y pointe vers le haut et chaque carreau de la grille au sol représente 25 mm. Le plateau mesure 210 mm de diamètre et 6 mm d’épaisseur. Le centre optique décrit un arc de 245 mm de rayon autour du point situé 40 mm au-dessus du centre du plateau. La caméra B0371 est en portrait, nappe à gauche vue du dos. Le boîtier affiché occupe 35,12 × 40,12 × 14,9 mm. Le cône reprend le [champ indicatif de l’IMX519](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/), soit 49,5° horizontalement et 66° verticalement dans cette orientation. Les mouvements et le cône de visée représentent les consignes du Pi. La position mécanique réelle et le champ optique exact demandent une vérification sur le scanner.

| Action | Commande |
| --- | --- |
| Tourner autour du scanner | Glisser dans la vue Perspective |
| Déplacer le point de vue | Clic droit et glisser, ou deux doigts |
| Zoomer | Molette ou pincement |
| Cadrer l’objet | Double-clic ou touche F quand la vue a le focus |
| Revenir au cadrage initial | Bouton de recentrage ou touche Début |
| Vues de côté, du dessus et de face | Cliquer sur X, Y, Z ou choisir dans le menu |
| Regarder depuis le bras | Choisir **Caméra du bras** pour la vue virtuelle. Le lien **Dernière photo** ouvre le vrai JPEG pendant le scan réel. |
| Afficher les triangles | Bouton de maillage à côté du recentrage |
| Agrandir | Bouton en bas à droite. Le bouton d’arrêt reste disponible pendant le scan. |

La scène fonctionne avec WebGL 2. Les fichiers de Three.js et le modèle 3D sont servis localement. Les manipulations de la vue ne commandent jamais les moteurs.

## Preview après le premier tour

1. Coche **Preview** sous la scène. L’option peut être activée avant le lancement, en cours de scan ou après le premier tour du scan affiché. Le navigateur mémorise ce choix.
2. Le cylindre de départ reste visible pendant le premier tour. À la fin du dernier déplacement, le navigateur traite les silhouettes du premier tour en arrière-plan. Le Pi peut poursuivre la prise de vues. En simulation, les silhouettes de démonstration génèrent un maillage signalé comme simulé.
3. En mode réel, le navigateur télécharge une image à la fois sur le Pi. Il utilise 8 vues en Low, 12 en Medium, 24 en High et une vue sur trois en Very High, soit 24 sur 72. Pour le calcul, il réduit les images et redresse les miniatures paysage d’un quart de tour horaire. Les JPEG exportés conservent l’orientation brute de la caméra. Vérifie le sens de l’image avec un objet asymétrique avant de lancer une série. Une connexion lente peut retarder l’apparition du maillage.
4. Si les contours concordent, le premier maillage remplace le cylindre. Décoche **Preview** pour revoir le cylindre. Le calcul s’arrête quand la page est fermée et peut être relancé en la rouvrant sur le même scan. L’aperçu reste en mémoire dans le navigateur. Le ZIP contient toujours les captures et les positions.

**Pour de bons contours**, centre l’objet et garde-le entier dans le cadre. Utilise un fond et un plateau mats, unis et bien contrastés avec l’objet. Laisse les bords de l’image libres et évite les ombres marquées. En cas d’échec, le cylindre reste visible avec un message. Décoche puis recoche pour réessayer après une coupure réseau.

**Limites** — le calcul estime le volume commun aux silhouettes en projection parallèle. L’aperçu est remis à une taille pratique pour l’affichage. Il ne permet pas de prendre des cotes et ne restitue pas fidèlement les creux cachés, le dessous ou la texture. Pour une reconstruction détaillée, conserve les photos et traite-les sur PC.

## Comment lire les durées

L’estimation avant lancement correspond au temps de prise de vue sur le Pi. Elle varie immédiatement avec le profil et la stabilisation. Les valeurs du tableau supposent 1 s de stabilisation, 2,5 s par photo y compris le démarrage de la caméra, un cliché de contrôle, 3 ms par micro-pas et 260 ms par déplacement. Ce sont des valeurs de départ, à confirmer sur ta machine. Par exemple, ajouter 0,5 s de stabilisation ajoute 1 minute à High et 5 min 24 s à Very High.

Pendant le scan, la page indique le temps écoulé et une estimation du temps restant. Le Pi tient compte des vues, des déplacements et des pauses qui restent, et réévalue le temps de prise de vue et la vitesse des moteurs en cours de route. Il garde ces mesures pour les scans suivants dans un fichier par résolution. Une simulation accélérée a son propre décompte et ne modifie pas les estimations de la machine. Le temps affiché exclut le téléchargement et la reconstruction sur PC.

## Compiler depuis les sources

Ce dossier contient les sources Rust, Blazor et les ressources de la vue. Les exécutables et les archives d’installation sont à produire localement. Les commandes ci-dessous partent de ce dossier. Utilise Rust stable récent avec Cargo et le SDK .NET 10 sur le PC.

### Essai sous Windows

Dans PowerShell, exécute ces commandes et ouvre [Vela local](http://127.0.0.1:8787/). Arrête le serveur avec Ctrl+C. La simulation enregistre uniquement les positions et le manifeste dans `scans`.

```powershell
cargo test --locked
dotnet publish ui/Vela.csproj -c Release -o publication
$env:SCANNER_WEB = (Resolve-Path publication/wwwroot).Path
$env:SCANNER_REAL = "0"
cargo run --locked -- serve
```

### Vue 3D reproductible

Le script `generate_scene.py` construit le plateau et la caméra avec des formes géométriques simples. Aucun fichier de CAO externe n’est nécessaire. Depuis Python 3, exécute `python generate_scene.py` pour reconstruire `ui/wwwroot/scanner.bin` ou ajoute `--check` pour le vérifier. Ce modèle est réservé à l’affichage. Avec Node.js 22, la commande `node --experimental-default-type=module test-scene.mjs` contrôle les dimensions, cinq positions et la création du maillage simulé après un tour Low. Three.js et OrbitControls sont fournis avec leur [licence MIT](ui/wwwroot/vendor/three-LICENSE.txt).

### Kit pour le Pi depuis Linux

Sur le Pi, relève le résultat de `dpkg --print-architecture`. Sur un PC Debian ou Ubuntu, installe Python 3, le SDK .NET 10 et Rust avec rustup. Choisis la ligne correspondant à l’architecture du Pi.

| Architecture | Compilateur système | Cible Rust | Construction |
| --- | --- | --- | --- |
| arm64 | `sudo apt install gcc-aarch64-linux-gnu` | `rustup target add aarch64-unknown-linux-gnu` | `sh build-kit.sh arm64` |
| armhf | `sudo apt install gcc-arm-linux-gnueabihf` | `rustup target add armv7-unknown-linux-gnueabihf` | `sh build-kit.sh armhf` |

Le script vérifie la scène, exécute les tests Rust, compile le binaire pour le Pi et publie le site Blazor. Il regroupe ces fichiers et le service systemd dans une archive par architecture. Les commandes ci-dessous utilisent `arm64`. Pour un Pi sous OS 32 bits, remplace `arm64` par `armhf` dans le nom de l’archive.

## Installer sur le Pi

Utilise Raspberry Pi OS Bookworm ou plus récent avec SSH actif. Si tu as déjà installé une autre version de scanner-pi, sauvegarde ses fichiers avant de remplacer le site et le programme. L’installateur conserve les captures et la configuration existante. Mets `SCANNER_REAL=0` dans `/etc/scanner-pi.env` et arrête le service hors scan avant une mise à jour.

1. Installe Tailscale sur le Pi, connecte-le à ton réseau privé et relève son nom. Depuis le PC de compilation, remplace `utilisateur@nom-du-pi` par ton compte SSH et le nom du Pi.

    ```sh
    scp scanner-pi-arm64.tar.gz utilisateur@nom-du-pi:~/
    ssh utilisateur@nom-du-pi
    ```

2. Sur le Pi, extrais le kit dans un dossier neuf puis installe le service.

    ```sh
    cd "$(mktemp -d)"
    tar -xzf "$HOME/scanner-pi-arm64.tar.gz"
    cd scanner-pi
    sudo sh install.sh
    systemctl is-active scanner-pi
    curl -fsS http://127.0.0.1:8787/api/status
    ```

    Vérifie que le service est actif et que `simulation` vaut `true`. Il écoute uniquement sur `127.0.0.1:8787`.

3. Vérifie que l’adresse HTTPS de Tailscale Serve sur le Pi est libre.

    ```sh
    sudo tailscale serve status
    ```

    Si le port HTTPS 443 sert déjà un autre site, conserve sa configuration et utilise un port HTTPS disponible avec l’option `--https=8443`. Sinon lance la commande suivante.

    ```sh
    sudo tailscale serve --bg http://127.0.0.1:8787
    sudo tailscale serve status
    ```

    Suis le lien d’activation HTTPS si Tailscale le demande. Ouvre l’adresse `https://…ts.net` indiquée depuis un appareil autorisé. Le site et l’API partagent la même adresse. [Documentation Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve).

    **Accès aux moteurs et aux photos** — l’application s’appuie sur le contrôle d’accès de Tailscale. Elle n’a pas de mot de passe supplémentaire. Restreins l’accès HTTPS du Pi aux personnes autorisées avant de passer au réel. Évite Funnel et toute redirection Internet. Reste devant la machine pendant les mouvements.

4. Lance un Low en simulation. Contrôle les deux séries et le fichier ZIP dans l’historique. Lance ensuite un High et teste l’arrêt. Fermer le navigateur ne fait pas office d’arrêt.

## Passer au matériel

**Prévois une retenue mécanique indépendante du moteur.** Les deux axes sont désactivés à la fin, à l’arrêt ou en cas d’erreur. Le bras peut retomber. Il n’y a ni référencement automatique ni détection de collision. Conserve une coupure physique de l’alimentation moteur à portée de main. Un bouton web dépend du réseau. Coupe les alimentations avant de câbler, de brancher un moteur ou de changer les interrupteurs.

### Configuration du HAT

Le [schéma Waveshare](https://files.waveshare.com/upload/4/4c/Stepper_Motor_HAT_Schematic.pdf) donne les numéros BCM du connecteur GPIO. Les valeurs entre parenthèses sont les numéros physiques sur le connecteur 40 broches.

| Sortie | STEP | DIR | nENBL | MODE0 | MODE1 | MODE2 |
| --- | --- | --- | --- | --- | --- | --- |
| M1 • plateau | 19 (35) | 13 (33) | 12 (32) | D0 ON | D1 ON | D2 OFF |
| M2 • bras | 18 (12) | 24 (18) | 4 (7) | D3 ON | D4 ON | D5 OFF |

- Règle les interrupteurs dans l’ordre des **étiquettes D0 à D5**. Sur ce schéma, ON ferme le contact vers la masse et vaut 0. OFF vaut 1. Pour chaque axe, MODE0, MODE1, MODE2 valent donc 0, 0, 1 pour le 1/16. Le programme ne pilote et ne lit aucune ligne MODE. Contrôle le déplacement réel avant de monter les pignons.
- Le [DRV8825](https://www.ti.com/lit/ds/symlink/drv8825.pdf) active ses sorties à nENBL bas. Son rappel interne tire cette entrée vers le bas. Sur chaque ligne nENBL, prévois une résistance externe de 2,2 kΩ vers le 3,3 V du Pi pour que les deux moteurs restent désactivés lorsque les GPIO sont libres. Vérifie ces niveaux à la mise sous tension et à l’arrêt du service, moteurs débranchés. N’applique jamais 5 V à une entrée du Pi. Vérifie aussi qu’aucune fonction concurrente, notamment 1-Wire sur BCM 4, ne réserve ces broches.
- Identifie les deux enroulements de chaque moteur avant de les associer aux sorties A et B de son canal. Contrôle la limite de courant de chaque canal en suivant le [manuel du HAT, pages 15 à 17](https://files.waveshare.com/upload/b/b2/Stepper_Motor_HAT_User_Manual_EN.pdf). La relation entre VREF et le courant dépend des résistances de mesure montées sur ta révision.

### Essais progressifs

1. Vérifie l’[Arducam IMX519](https://docs.arducam.com/Raspberry-Pi-Camera/Native-camera/16MP-IMX519/) avec le compte du service, hors scan. Si besoin, installe d’abord `rpicam-apps` et suis les instructions du fabricant adaptées à la version du système. La caméra doit être reconnue et produire une photo nette.

    ```sh
    sudo -u scanner-pi rpicam-still --list-cameras
    sudo -u scanner-pi rpicam-still -n -t 1500 --width 2328 --height 1748 -q 94 -o /var/lib/scanner-pi/controle.jpg
    ```

    Les réglages de départ produisent des JPEG de 2 328 × 1 748 pixels. Pour essayer les 16 Mpx, refais le test avec `--width 4656 --height 3496` puis règle `SCANNER_FULL_RES=1` si la capture réussit de manière répétée. Surveille la mémoire, la netteté, le temps et la place disponible. [Options de rpicam-still](https://www.raspberrypi.com/documentation/accessories/camera-software.html).

2. Avant les essais moteurs, termine le scan éventuel, soutiens le bras, puis arrête le service.

    ```sh
    sudo systemctl stop scanner-pi
    cd /opt/scanner-pi
    ./scanner-pi plateau
    ./scanner-pi bras --monte
    ```

    Sans `--tester`, la commande n’accède à aucun GPIO. Pour un essai réel du moteur **sans pignon**, après vérification de la limite de courant et du câblage, exécute `sudo -u scanner-pi ./scanner-pi plateau --tester` ou l’équivalent avec `bras`. Le programme attend la saisie de `OUI` avant un mouvement unique de 45° à l’arbre. Coupe les alimentations avant toute modification du câblage.

3. Avec les réducteurs montés, plateau à vide et bras sécurisé sans caméra, contrôle le sens et l’amplitude d’un seul petit déplacement à la fois.

    ```sh
    sudo -u scanner-pi ./scanner-pi plateau --monte --tester
    sudo -u scanner-pi ./scanner-pi bras --monte --tester
    ```

    Le plateau doit tourner de 15° et le bras monter de 1°. L’option `--inverse` inverse un essai. Si elle est nécessaire, reporte ce choix avec `SCANNER_REVERSE_BRAS=1` ou `SCANNER_REVERSE_PLATEAU=1` dans le fichier de configuration. Le test en ligne de commande utilise ses propres options.

4. Vérifie à la main, alimentation moteur coupée, que la trajectoire, la nappe et la retenue permettent tout le mouvement du profil choisi. Remonte la caméra et place le bras horizontal à 0°. Règle `SCANNER_REAL=1` uniquement après ces contrôles.

    ```sh
    sudo nano /etc/scanner-pi.env
    sudo systemctl start scanner-pi
    ```

    Après toute autre modification du fichier, sécurise le bras et utilise `sudo systemctl restart scanner-pi` hors scan. Reviens à `SCANNER_REAL=0` pour retrouver la simulation.

5. Commence en Low. Avant **chaque** nouveau scan, remets manuellement le bras horizontal à 0° en sécurité. Il ne redescend pas automatiquement. Si le bras s’affaisse, si les moteurs sautent des pas ou si le mécanisme force, arrête les essais et corrige le problème avant de continuer.

## Reconstruire depuis l’historique

Une fois le [nœud du PC configuré](../docs/Noeud.md), vérifie son état dans l’historique, puis choisis **Reconstruire** sur une série réelle terminée. Le PC télécharge les images, lance COLMAP et renvoie le modèle au Pi. La page affiche la progression et permet de demander l’annulation ou de récupérer le fichier PLY. Un scan simulé ne génère pas les JPEG nécessaires.

## Récupérer les données

Depuis l’historique, télécharge le ZIP sur ton PC. Chaque série réelle contient ses JPEG numérotés et l’archive inclut `manifest.json` et `positions.csv`. Les positions sont celles du plateau et du bras commandés. En cas d’interruption, les vues déjà enregistrées restent récupérables. Le service ne reprend pas un mouvement interrompu. Les données restent dans `/var/lib/scanner-pi/scan-…` jusqu’à leur suppression manuelle sur le Pi.

L’export ZIP se fait en flux, sans dupliquer les images sur la carte SD. Le contrôle initial demande 3 Mio par vue en résolution standard ou 12 Mio à pleine résolution, plus 128 Mio de réserve. Ce budget est une estimation. Vérifie l’espace avec `df -h /var/lib/scanner-pi`. Le journal se consulte avec `sudo journalctl -u scanner-pi -n 60 --no-pager`.

Pour mettre à jour le programme, termine tout scan, sécurise le bras, arrête le service puis installe le nouveau kit depuis un dossier fraîchement extrait. L’installateur conserve le fichier de configuration existant et les captures.

## Repères techniques

- DRV8825 au 1/16, moteurs de 200 pas par tour, réduction de 6:1 sur le plateau et de 18:1 sur le bras. La commande réelle vérifie le modèle de Pi et le contrôleur GPIO avant de demander les six lignes.
- Plateau de 19 200 impulsions par tour et bras de 160 impulsions par degré. À 5°, les déplacements alternent selon la séquence 267, 266, 267. L’arrondi des positions absolues évite une dérive cumulative. Le jeu mécanique et les pas perdus restent à contrôler sur le montage réel.
- L’API accepte `GET /api/status`, `GET /api/scans`, `POST /api/scans` et `POST /api/stop`. Les commandes requièrent l’en-tête `X-Scanner: 1`. Le lancement reçoit un JSON comme `{"profile":"high","settleMs":1000,"confirmed":true,"simulation":true}`. Le mode doit correspondre à la configuration du serveur. Aucun angle libre n’est accepté.
