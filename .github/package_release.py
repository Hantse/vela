"""Paquets de publication issus d'une seule exécution de GitHub Actions."""
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import hashlib
import os
import re
import shutil
import sys
import zipfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive(path, files, source):
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as z:
        for name, file in files.items():
            if not file.is_file() or file.is_symlink() or not file.stat().st_size:
                raise ValueError(f"Fichier absent, vide ou indirect {file}")
            z.write(file, name)
        z.writestr("Sources.txt", source + "\n")
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError(f"Archive endommagée {path}")


def package(artifacts, out, repo, tag, sha):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError(f"Version inattendue {tag}")
    base = f"https://github.com/{repo}"
    source = f"{base}/tree/{sha}"
    out.mkdir(exist_ok=False)

    image = "vela-pi-zero-2-w-arm64"
    folder = artifacts / image
    xz = folder / (image + ".img.xz")
    checksum = folder / (xz.name + ".sha256")
    provenance = folder / "provenance.txt"
    if f"Vela {sha}" not in provenance.read_text().splitlines():
        raise ValueError("L’image du Pi provient d’une autre révision")
    if checksum.read_text().split() != [digest(xz), xz.name]:
        raise ValueError("Empreinte de l’image du Pi incorrecte")
    for path in (xz, checksum, provenance):
        shutil.copyfile(path, out / path.name)

    licenses = ["LICENSE.md", "LICENSES/GPL-3.0-only.txt", "LICENSES/CERN-OHL-S-2.0.txt"]
    for platform, ext in (("linux-x64", ""), ("windows-x64", ".exe")):
        name = f"vela-node-{platform}"
        kit = artifacts / name
        bins = ["vela-node" + ext, "vela-reconstruct" + ext]
        if not ext:
            for binary in bins:
                (kit / binary).chmod(0o755)
        files = bins + licenses + ["docs/Noeud.md", "reconstruction/README.md", "reconstruction/Dockerfile"]
        archive(out / (name + ".zip"), {n: kit / n for n in files}, source)

    cad = artifacts / "mecanique"
    pieces = sorted(Path("STL").glob("*.stl"))
    exports = sorted(p.relative_to(cad) for p in (cad / "STL").glob("*.stl"))
    if not pieces or exports != pieces:
        raise ValueError("Les STL régénérés ne correspondent pas à la liste du dépôt")
    files = {p.as_posix(): cad / p for p in pieces}
    for name in licenses + ["Nomenclature.csv", "Scanner.py", "bras.py", "elevation.py",
                            "socle.py", "plateau.py", "marque.py", "impression.py", "requirements.txt"]:
        files[name] = Path(name)
    archive(out / "vela-stl.zip", files, source)

    checksums = "".join(f"{digest(p)}  {p.name}\n" for p in sorted(out.iterdir()))
    (out / "SHA256SUMS.txt").write_text(checksums, encoding="utf-8", newline="\n")
    links = set(re.findall(re.escape(base) + r'/releases/latest/download/([^"]+)',
                           Path("site/index.html").read_text(encoding="utf-8")))
    expected = {p.name for p in out.iterdir()} - {"provenance.txt"}
    if not expected <= links or any(not (out / name).is_file() for name in links):
        raise ValueError(f"Liens de téléchargement incohérents {links ^ expected}")

    notes = f"""**Vela {tag}** · Prototype numérique · [Sources]({source})

- **Raspberry Pi Zero 2 W** · Écris le fichier `.img.xz` sur une microSD dédiée. Le premier démarrage se fait en simulation. [Installation]({base}/blob/{tag}/docs/Raspberry-Pi.md)
- **Reconstruction** · Choisis l’archive Windows ou Linux x64. COLMAP avec CUDA et Tailscale sont à installer séparément. [Connexion au Pi]({base}/blob/{tag}/docs/Noeud.md)
- **Impression** · `vela-stl.zip` regroupe les {len(pieces)} STL, la liste d’achats et les sources mécaniques. [Guide de montage]({base}/blob/{tag}/docs/Montage.md)

Vérifie les téléchargements avec `SHA256SUMS.txt`. La provenance de l’image est dans `provenance.txt`. Le montage physique et le calcul GPU restent à valider.
"""
    (out.parent / "release-notes.md").write_text(notes, encoding="utf-8")


if __name__ == "__main__":
    package(Path(sys.argv[1]), Path(sys.argv[2]), os.environ["GITHUB_REPOSITORY"],
            os.environ["GITHUB_REF_NAME"], os.environ["GITHUB_SHA"])
