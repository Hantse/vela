#!/bin/sh
set -eu
cd "$(dirname "$0")"

fail() { printf '%s\n' "$*" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || fail "Lance sudo sh install.sh sur le Raspberry Pi."
arch=$(dpkg --print-architecture)
case "$arch" in
    armhf|arm64) ;;
    *) fail "Architecture $arch incompatible. Utilise Raspberry Pi OS armhf ou arm64." ;;
esac
for file in "bin/$arch/scanner-pi" wwwroot/index.html scanner-pi.service scanner-pi.env; do
    [ -s "$file" ] || fail "Le fichier $file manque ou est vide dans le kit."
done
if systemctl is-active --quiet scanner-pi.service; then
    fail "Attends la fin du scan et sécurise le bras. Lance sudo systemctl stop scanner-pi puis relance l’installation."
fi
if [ -e /etc/scanner-pi.env ] && ! grep -qx 'SCANNER_REAL=0' /etc/scanner-pi.env; then
    fail "Le câblage de cette version utilise le HAT Waveshare. Remets SCANNER_REAL=0 dans /etc/scanner-pi.env avant l’installation."
fi

if ! id scanner-pi >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --home-dir /var/lib/scanner-pi \
        --shell /usr/sbin/nologin scanner-pi
fi
[ "$(id -gn scanner-pi)" = scanner-pi ] || fail "Le compte scanner-pi existe avec un autre groupe principal."
for group in video gpio render; do
    if getent group "$group" >/dev/null; then
        usermod --append --groups "$group" scanner-pi
    fi
done

app=/opt/scanner-pi
install -d -m 0755 "$app"
stage=$(mktemp -d "$app/.install-XXXXXXXX")
install -m 0755 "bin/$arch/scanner-pi" "$stage/scanner-pi"
cp -R wwwroot "$stage/wwwroot"
chmod -R u=rwX,go=rX "$stage/wwwroot"
# Remplacer le site complet pour éviter de mélanger les versions de Blazor.
if [ -d "$app/wwwroot" ]; then
    mv "$app/wwwroot" "$stage/ancien-site"
fi
mv "$stage/wwwroot" "$app/wwwroot"
mv "$stage/scanner-pi" "$app/scanner-pi"
rm -rf "$stage"

if [ ! -e /etc/scanner-pi.env ]; then
    install -m 0600 scanner-pi.env /etc/scanner-pi.env
    echo "Première installation en simulation."
else
    echo "Configuration existante conservée dans /etc/scanner-pi.env."
fi
install -m 0644 scanner-pi.service /etc/systemd/system/scanner-pi.service
systemctl daemon-reload
systemctl enable --now scanner-pi.service
echo "Vela installé ($arch). Accès local sur http://127.0.0.1:8787/"
if ! command -v rpicam-still >/dev/null; then
    echo "rpicam-still absent. Installe rpicam-apps avant le premier scan réel."
fi
