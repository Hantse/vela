#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Essai du binaire ARM64 et du site montés dans la future image, sans démarrer le Pi."""
from pathlib import Path
import json
import os
import select
import subprocess
import sys
import tempfile
import time
import urllib.request

root = Path(sys.argv[1]).resolve()
app = root / "opt/scanner-pi"
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def read(path):
    with http.open("http://127.0.0.1:8787/" + path, timeout=5) as response:
        return response.read()


with tempfile.TemporaryDirectory() as scans:
    env = dict(os.environ, SCANNER_REAL="0", SCANNER_PORT="8787",
               SCANNER_WEB=str(app / "wwwroot"), SCANNER_DATA=scans)
    p = subprocess.Popen(["qemu-aarch64-static", "-L", str(root), str(app/"scanner-pi"), "serve"],
                         env=env, stdout=subprocess.PIPE)
    try:
        # Le message de démarrage suit le bind réussi. Aucun appel vers un autre service.
        if not select.select([p.stdout], [], [], 30)[0] or b"simulation" not in p.stdout.readline():
            raise SystemExit("Vela ne démarre pas en simulation sous QEMU.")
        for _ in range(10):
            try:
                state = json.loads(read("api/status"))
                break
            except OSError:
                time.sleep(1)
        else:
            raise SystemExit("API indisponible.")
        if not state["simulation"] or state["state"] != "idle":
            raise SystemExit("État inattendu de l’API.")
        if read("scanner.bin") != (app / "wwwroot/scanner.bin").read_bytes() or not read("index.html"):
            raise SystemExit("Ressources Blazor incorrectes.")
        print("API ARM64 et ressources web vérifiées en simulation sous QEMU.")
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
