#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Vérifie un kit Vela et l'installe sur un Pi par OpenSSH, sans mot de passe embarqué."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import shlex
import struct
import subprocess
import sys
import tarfile


def check(archive, arch):
    with tarfile.open(archive, "r:gz") as kit:
        files = {}
        for member in kit:
            path = PurePosixPath(member.name)
            if (not path.parts or path.parts[0] != "scanner-pi" or ".." in path.parts
                    or not (member.isfile() or member.isdir()) or path in files):
                raise ValueError(f"Chemin inattendu dans le kit : {path}")
            files[path] = member

        def read(name, size):
            item = files.get(PurePosixPath("scanner-pi") / name)
            if not item or not item.isfile() or item.size <= 0:
                raise ValueError(f"Fichier manquant ou vide : {name}")
            return kit.extractfile(item).read(size)

        for name in ("install.sh", "scanner-pi.service", "wwwroot/index.html", "wwwroot/scanner.bin"):
            read(name, 1)
        env = read("scanner-pi.env", 65537)
        assignments = [line.strip() for line in env.splitlines()
                       if line.strip() and not line.lstrip().startswith(b"#")]
        if (len(env) > 65536 or assignments.count(b"SCANNER_REAL=0") != 1
                or any(not re.fullmatch(rb"SCANNER_(REAL=0|FULL_RES=[01]|REVERSE_(BRAS|PLATEAU)=[01])",
                                        line) for line in assignments)):
            raise ValueError("Le fichier de configuration doit démarrer en simulation.")
        elf = read(f"bin/{arch}/scanner-pi", 20)
        bits, machine = {"armhf": (1, 40), "arm64": (2, 183)}[arch]
        if (len(elf) < 20 or elf[:6] != b"\x7fELF" + bytes([bits, 1])
                or struct.unpack_from("<H", elf, 18)[0] != machine):
            raise ValueError(f"Le binaire du kit ne correspond pas à {arch}.")
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# L'ancienne configuration est conservée. Ne jamais arrêter une capture.
INSTALL = r"""set -eu
if [ -e /etc/scanner-pi.env ]; then
    [ "$(grep -E '^[[:space:]]*SCANNER_REAL[[:space:]]*=' /etc/scanner-pi.env)" = 'SCANNER_REAL=0' ] || {
        echo 'Remets SCANNER_REAL=0 dans /etc/scanner-pi.env avant la mise à jour.' >&2
        exit 1
    }
fi
if systemctl is-active --quiet scanner-pi.service; then
    python3 - <<'PY'
import json, urllib.request
s = json.load(urllib.request.urlopen('http://127.0.0.1:8787/api/status', timeout=5))
if not s.get('simulation') or s.get('state') not in ('idle','completed','cancelled','error'):
    raise SystemExit('Mise à jour refusée. Termine le scan et redémarre le service en simulation.')
PY
    systemctl stop scanner-pi.service
fi
sh install.sh
python3 - <<'PY'
import json, time, urllib.request
for _ in range(30):
    try:
        s = json.load(urllib.request.urlopen('http://127.0.0.1:8787/api/status', timeout=2))
    except OSError:
        time.sleep(1)
        continue
    if s.get('simulation') and s.get('state') == 'idle':
        print('Vela est prêt en simulation.')
        break
    raise SystemExit('État inattendu après installation. Vérifie le service.')
else:
    raise SystemExit('API inaccessible. Consulter sudo journalctl -u scanner-pi -n 60.')
PY
"""


def deploy(host, archive, arch, digest):
    if not re.fullmatch(r"(?:[a-zA-Z0-9_][\w.-]*@)?[a-zA-Z0-9_][\w.-]*", host):
        raise ValueError("Utilise un alias SSH ou utilisateur@nom-du-pi.")

    def ssh(command):
        return subprocess.check_output(["ssh", "-T", host, command], text=True).strip()

    if ssh("dpkg --print-architecture") != arch:
        raise ValueError(f"Le système distant ne correspond pas à {arch}.")
    temp = ssh("umask 077; mktemp -d /tmp/vela.XXXXXXXXXX")
    if not re.fullmatch(r"/tmp/vela\.[A-Za-z0-9]{10}", temp):
        raise ValueError("Répertoire SSH temporaire inattendu.")
    try:
        subprocess.run(["scp", "./" + archive.name, f"{host}:{temp}/kit.tar.gz"],
                       cwd=archive.parent, check=True)
        cmd = (f"set -eu; cd {temp}; echo '{digest}  kit.tar.gz' | sha256sum -c -; "
               "tar --no-same-owner -xzf kit.tar.gz; cd scanner-pi; "
               "sudo sh -c " + shlex.quote(INSTALL))
        subprocess.run(["ssh", "-tt", host, cmd], check=True)
    finally:
        subprocess.run(["ssh", "-T", host, "rm -rf -- " + temp], check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("host", nargs="?", help="utilisateur@nom-du-pi ou alias OpenSSH")
    parser.add_argument("--arch", choices=("arm64", "armhf"), default="arm64")
    parser.add_argument("--check", action="store_true", help="Contrôle local, sans connexion")
    args = parser.parse_args()
    if not args.check and not args.host:
        parser.error("Indique la destination SSH ou ajoute --check.")
    digest = check(args.archive, args.arch)
    print(f"Kit {args.arch} vérifié. SHA-256 {digest}", flush=True)
    if not args.check:
        deploy(args.host, args.archive.resolve(), args.arch, digest)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as e:
        sys.exit(f"Échec du déploiement : {e}")
