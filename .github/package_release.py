"""Package a single GitHub Actions run."""
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive(path, files, source):
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as z:
        for name, file in files.items():
            if not file.is_file() or file.is_symlink() or not file.stat().st_size:
                raise ValueError(f"Invalid release file {file}")
            z.write(file, name)
        z.writestr("Sources.txt", source + "\n")
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError(f"Damaged archive {path}")


def package(artifacts, out, repo, tag, sha):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError(f"Unexpected version {tag}")
    base = f"https://github.com/{repo}"
    source = f"{base}/tree/{sha}"
    out.mkdir(exist_ok=False)

    for arch in ("arm64", "armhf"):
        name = f"scanner-pi-{arch}"
        kit = artifacts / name / (name + ".tar.gz")
        subprocess.run([sys.executable, "pi/deploy.py", "--check", str(kit), "--arch", arch],
                       check=True)
        shutil.copyfile(kit, out / kit.name)

    licenses = ["LICENSE.md", "LICENSES/GPL-3.0-only.txt", "LICENSES/CERN-OHL-S-2.0.txt"]
    for platform, ext in (("linux-x64", ""), ("windows-x64", ".exe")):
        name = f"vela-node-{platform}"
        kit = artifacts / name
        bins = ["vela-node" + ext, "vela-reconstruct" + ext]
        if not ext:
            for binary in bins:
                (kit / binary).chmod(0o755)
        files = bins + licenses + ["metric.py", "requirements-metric.txt", "docs/Noeud.md",
                                   "docs/Calibration.md", "docs/vela-targets-a4.pdf",
                                   "reconstruction/README.md", "reconstruction/Dockerfile"]
        contents = {n: kit / n for n in files}
        for path in ["docs/Raspberry-Pi.md", "docs/vela-check-cube-50mm.stl",
                     "site/assets/targets.svg", "logiciel/LIRE-MOI.md"]:
            contents[path] = Path(path)
        archive(out / (name + ".zip"), contents, source)

    cad = artifacts / "mechanics"
    pieces = sorted(Path("STL").glob("*.stl"))
    exports = sorted(p.relative_to(cad) for p in (cad / "STL").glob("*.stl"))
    if not pieces or exports != pieces:
        raise ValueError("Generated and checked-in STL filenames differ")
    files = {p.as_posix(): cad / p for p in pieces}
    files["docs/vela-assembly.pdf"] = cad / "docs/vela-assembly.pdf"
    shutil.copyfile(files["docs/vela-assembly.pdf"], out / "vela-assembly.pdf")
    files["docs/assembly_guide.py"] = Path("docs/assembly_guide.py")
    files["docs/assembly_render.cjs"] = Path("docs/assembly_render.cjs")
    files["docs/logo/vela-gravure.svg"] = cad / "docs/logo/vela-gravure.svg"
    files["Visite.html"] = cad / "Visite.html"
    files["docs/vela-targets-a4.pdf"] = Path("docs/vela-targets-a4.pdf")
    files["docs/targets.py"] = Path("docs/targets.py")
    for name in licenses + ["Nomenclature.csv", "Scanner.py", "bras.py", "elevation.py",
                            "boitier_pi.py", "docs/Arm-upgrade.txt", "docs/gear-bushings.png",
                            "paliers.py", "controle_paliers.py", "docs/Print-upgrade.txt",
                            "socle.py", "plateau.py", "marque.py", "impression.py", "requirements.txt"]:
        files[name] = Path(name)
    archive(out / "vela-stl.zip", files, source)
    extras = {k: v for k, v in files.items() if k.startswith("STL/R")}
    arm = {p.as_posix(): cad / p for p in pieces if p.stem.split("_")[0] in {"B01", "B03", "B04", "RS10"}}
    if len(extras) != 8 or len(arm) != 4:
        raise ValueError("Missing printed hardware or arm parts")
    for kit, name, notes in [
        (extras, "Vela-bushings.zip", ["docs/Print-upgrade.txt", "docs/gear-bushings.png"]),
        (arm, "Vela-arm.zip", ["docs/Arm-upgrade.txt", "bras.py", "boitier_pi.py"]),
    ]:
        for part in notes + ["paliers.py", "LICENSE.md", "LICENSES/CERN-OHL-S-2.0.txt"]:
            kit[part] = files[part]
        archive(out / name, kit, source)

    checksums = "".join(f"{digest(p)}  {p.name}\n" for p in sorted(out.iterdir()))
    (out / "SHA256SUMS.txt").write_text(checksums, encoding="utf-8", newline="\n")
    links = set(re.findall(re.escape(base) + r'/releases/latest/download/([^"]+)',
                           Path("site/index.html").read_text(encoding="utf-8")))
    # Pi installers live in the Pi guide. Pages hosts the manual and both upgrade kits.
    expected = {p.name for p in out.iterdir()} - {
        "scanner-pi-arm64.tar.gz", "scanner-pi-armhf.tar.gz", "vela-assembly.pdf", "Vela-bushings.zip", "Vela-arm.zip"
    }
    if links != expected:
        raise ValueError(f"Unexpected site download links {links ^ expected}")

    notes = f"""**Vela {tag}** · Digital prototype · [Source code]({source})

- **Raspberry Pi Zero 2 W** · Install the matching arm64 or armhf kit on your Pi. Vela checks the camera and GPIO controller at startup. Scans require confirmation. [Installation]({base}/blob/{tag}/docs/Raspberry-Pi.md)
- **Reconstruction** · Choose the Windows or Linux x64 package. Install Tailscale and CUDA-enabled COLMAP separately. [Connect the node]({base}/blob/{tag}/docs/Noeud.md)
- **Calibration** · Print page 2 of the [A4 targets]({base}/raw/{tag}/docs/vela-targets-a4.pdf) and launch automatic calibration on the Pi. Move the board as prompted. The Pi saves the camera profile locally. [Set up metric scans]({base}/blob/{tag}/docs/Calibration.md)
- **Cube verification** · Enter your caliper readings in the scan app. Vela reconstructs the [50 mm cube]({base}/raw/{tag}/docs/vela-check-cube-50mm.stl) and reports the signed difference on each axis. [Placement and measurements]({base}/blob/{tag}/docs/Calibration.md#5-run-an-automatic-cube-check)
- **Printing** · `vela-stl.zip` contains {len(pieces)} STLs for 31 printed parts, the targets, assembly manual, bill of materials and mechanical sources. [Illustrated PDF]({base}/releases/download/{tag}/vela-assembly.pdf)
- **Moving the Pi to the arm** · The [conversion kit]({base}/releases/download/{tag}/Vela-arm.zip) adds a vented Pi and HAT enclosure near the pivot for a 300 mm camera ribbon. Replace B01, keep B02 and check cable slack before applying power.
- **Printed hardware** · Use the [small parts kit]({base}/releases/download/{tag}/Vela-bushings.zip) for the plain bushings, spacers, brake washer, stop sleeve and feet. Follow the enclosed fit checks and secure the arm independently during testing.

Use `SHA256SUMS.txt` to check your downloads. Physical assembly, full GPU reconstruction and real-world dimensional accuracy still need testing.
"""
    (out.parent / "release-notes.md").write_text(notes, encoding="utf-8")


if __name__ == "__main__":
    package(Path(sys.argv[1]), Path(sys.argv[2]), os.environ["GITHUB_REPOSITORY"],
            os.environ["GITHUB_REF_NAME"], os.environ["GITHUB_SHA"])
