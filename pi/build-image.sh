#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Ubuntu 24.04, noyau avec loop et ext4. Ne touche à aucun disque physique.
set -euo pipefail
cd "$(dirname "$0")/.."
project=$PWD
kit=$project/logiciel/scanner-pi-arm64.tar.gz
output=$project/pi/dist
name=vela-pi-zero-2-w-arm64.img.xz
base=https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-12-16/2026-12-16-raspios-trixie-arm64-lite.img.xz
sha=2e140981dbf6fd89b1eaae434229b35cd263a25347a95d7bd87021fcf7da970f
rawsha=ec68062d92a7ec9ed1a794badb3ce4d1a7723245de4dc07ea89cd5fdaba3bb08
test -s "$kit" || { echo "Lancer d’abord sh logiciel/build-kit.sh arm64." >&2; exit 1; }
python3 pi/deploy.py --check "$kit" --arch arm64
for tool in systemd-sysusers mount mountpoint umount xz curl sudo; do
  command -v "$tool" >/dev/null || { echo "Commande manquante : $tool" >&2; exit 1; }
done
mkdir -p "$output"
work=$(mktemp -d "$project/pi/.image-XXXXXXXX")
root=$work/root
mkdir "$root"
cleanup() {
  if mountpoint -q "$root"; then
    sudo umount "$root" || { echo "Démontage manuel requis : $root" >&2; return 1; }
  fi
  # rmdir refuse toute racine encore montée ou non vide.
  rmdir "$root" || return 1
  rm -rf -- "$work"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
tar --no-same-owner -xzf "$kit" -C "$work"
src=$work/scanner-pi
if [[ -n ${VELA_BASE_XZ:-} ]]; then
  compressed=$(realpath "$VELA_BASE_XZ")
else
  compressed=$work/os.img.xz
  curl -fL --retry 4 --retry-all-errors --proto '=https' --proto-redir '=https' \
       --output "$compressed" "$base"
fi
printf '%s  %s\n' "$sha" "$compressed" | sha256sum --check
xz -dc "$compressed" > "$work/os.img"
printf '%s  %s\n' "$rawsha" "$work/os.img" | sha256sum --check

# L'image officielle vérifiée par SHA-256 contient une table DOS.
# On limite strictement le loop à la deuxième partition, sans monter bootfs.
read -r offset length < <(python3 - "$work/os.img" <<'PY'
from pathlib import Path
import struct
import sys
p = Path(sys.argv[1])
with p.open("rb") as f:
    mbr = f.read(512)
start, size = struct.unpack_from("<II", mbr, 446 + 16 + 8)
if (mbr[510:] != b"\x55\xaa" or mbr[446+16+4] != 0x83 or not start or not size
        or (start+size)*512 > p.stat().st_size):
    sys.exit("Table de partitions Raspberry Pi OS inattendue")
print(start*512, size*512)
PY
)
sudo mount -t ext4 -o "loop,nodev,nosuid,offset=$offset,sizelimit=$length" "$work/os.img" "$root"
mountpoint -q "$root"
grep -q '^VERSION_CODENAME=trixie$' "$root/usr/lib/os-release"
test -e "$root/usr/bin/rpicam-still"
test -e "$root/usr/bin/cloud-init"
test -e "$root/usr/bin/ssh"
# Aucune exécution de code ARM en tant que root. Compte système verrouillé.
sudo systemd-sysusers --root="$root" --inline \
  'u scanner-pi - "Vela" /var/lib/scanner-pi /usr/sbin/nologin' \
  'm scanner-pi video' 'm scanner-pi gpio' 'm scanner-pi render'
sudo install -D -m 0755 "$src/bin/arm64/scanner-pi" "$root/opt/scanner-pi/scanner-pi"
sudo cp -R "$src/wwwroot" "$root/opt/scanner-pi/wwwroot"
sudo chmod -R u=rwX,go=rX "$root/opt/scanner-pi/wwwroot"
sudo install -m 0600 "$src/scanner-pi.env" "$root/etc/scanner-pi.env"
sudo install -m 0644 "$src/scanner-pi.service" "$root/etc/systemd/system/scanner-pi.service"
sudo install -d "$root/etc/systemd/system/multi-user.target.wants"
sudo ln -s ../scanner-pi.service "$root/etc/systemd/system/multi-user.target.wants/scanner-pi.service"
sudo install -D -m 0644 LICENSES/GPL-3.0-only.txt "$root/usr/share/doc/vela/COPYING"
sudo install -m 0644 logiciel/LIRE-MOI.md "$root/usr/share/doc/vela/"
sudo cmp "$src/scanner-pi.env" "$root/etc/scanner-pi.env"
sudo grep -Eq '^scanner-pi:(!|\*)' "$root/etc/shadow"
grep -Eq '^scanner-pi:.*:/usr/sbin/nologin$' "$root/etc/passwd"
test -f "$root/etc/systemd/system/multi-user.target.wants/scanner-pi.service"
test -s "$root/opt/scanner-pi/wwwroot/index.html"
cmp "$src/bin/arm64/scanner-pi" "$root/opt/scanner-pi/scanner-pi"
if command -v qemu-aarch64-static >/dev/null; then
  python3 pi/check-api.py "$root"
elif [[ ${CI:-false} == true ]]; then
  echo 'qemu-aarch64-static requis pour le contrôle en CI.' >&2
  exit 1
fi
sudo umount "$root"
xz -T2 -3 -c "$work/os.img" > "$work/$name"
xz -t "$work/$name"
mv "$work/$name" "$output/$name"
(cd "$output" && sha256sum "$name" > "$name.sha256")
printf 'Raspberry Pi OS Lite arm64\n%s\nSHA256 %s\nVela %s\nKit SHA256 %s\n' \
  "$base" "$sha" "${GITHUB_SHA:-$(git rev-parse HEAD 2>/dev/null || echo local)}" \
  "$(sha256sum "$kit" | cut -d' ' -f1)" > "$output/provenance.txt"
echo "Image prête : $output/$name"
