"""Linux end-to-end Pi calibration. Only the rpicam-still executable is a fixture."""
# SPDX-License-Identifier: GPL-3.0-only
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "reconstruction"))
from test_metric import boards, cv, np, W, F


CAMERA = r'''#!/usr/bin/env python3
from pathlib import Path
import shutil
import sys

root = Path(__file__).parent
args = sys.argv[1:]
if "--list-cameras" in args:
    print("Available cameras\n-----------------\n0 : imx519 [4656x3496 10-bit RGGB] (/test/imx519)")
    sys.exit(0)

def option(name):
    return args[args.index(name) + 1]

assert option("--width") == "2328" and option("--height") == "1748"
if "--metadata" in args:
    assert "--autofocus-on-capture" in args
    with (root / "focus.log").open("a") as log:
        log.write("autofocus\n")
    Path(option("--metadata")).write_text("LensPosition=4.125\n")
    index = 1
else:
    assert option("--autofocus-mode") == "manual" and float(option("--lens-position")) == 4.125
    counter = root / "captures"
    count = int(counter.read_text()) + 1 if counter.exists() else 1
    counter.write_text(str(count))
    # Repeat the first frame once to exercise rejection and automatic retry.
    index = max(1, count - 1)
shutil.copyfile(root / f"image_{index:04}.jpg", option("--output"))
'''


def fixtures(folder, binary):
    shutil.copy(binary, folder / "scanner-pi")
    shutil.copy(ROOT / "logiciel/calibrate.py", folder)
    shutil.copy(ROOT / "reconstruction/metric.py", folder)
    camera = folder / "rpicam-still"
    camera.write_text(CAMERA, encoding="utf-8", newline="\n")
    camera.chmod(0o755)
    (folder / "wwwroot").mkdir()
    (folder / "wwwroot/index.html").write_text("<title>Vela</title>")
    # Use the same printable checkerboard and camera poses as the optical tests.
    boards(folder)
    for path in folder.glob("image_*.jpg"):
        frame = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
        assert cv.imwrite(str(path), cv.resize(frame, (2328, 1748)))


@contextmanager
def server(folder):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SCANNER_", "VELA_"))}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env.update(PATH=f"{folder}:{env['PATH']}", SCANNER_PORT=str(port))
    base = f"http://127.0.0.1:{port}/api/"

    def api(route="calibration", body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = request.Request(base + route, data, {"X-Scanner": "1", "Content-Type": "application/json"})
        with request.urlopen(req, timeout=5) as response:
            return json.loads(response.read() or b"null")

    proc = subprocess.Popen([folder / "scanner-pi", "serve"], cwd=folder, env=env)
    try:
        for _ in range(100):
            assert proc.poll() is None, "scanner-pi stopped during startup"
            try:
                status = api("status")
                break
            except error.URLError:
                time.sleep(.1)
        else:
            raise TimeoutError("scanner-pi failed to listen")
        assert status["cameraAvailable"] and not status["motorsAvailable"], status
        yield api
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def wait(api, ready):
    until = time.monotonic() + 240
    while time.monotonic() < until:
        data = api()
        assert data["state"] != "error", data
        if ready(data):
            return data
        time.sleep(.15)
    raise TimeoutError(f"Calibration stalled at {data}")


def check(folder):
    with server(folder) as api:
        initial = api()
        assert initial["cameraAvailable"] and initial["local"] and not initial["enabled"], initial
        assert not initial["profile"] and initial["state"] == "idle"
        api("calibration/auto", {"squareMm": 16})
        first = wait(api, lambda data: data["count"] >= 1)
        assert first["automatic"] and first["focus"] == 4.125, first
        api("calibration/pause", {})
        paused = wait(api, lambda data: data["state"] == "paused")
        assert not paused["automatic"] and paused["id"] == first["id"]
    with server(folder) as api:
        restored = api()
        assert restored["state"] == "paused" and restored["count"] == paused["count"], restored
        api("calibration/auto", {"squareMm": 16})
        done = wait(api, lambda data: data["state"] == "completed")
        assert done["id"] == first["id"] and not done["automatic"], done
        assert done["attempts"] > done["count"] >= 12, done
        model = done["profile"]
        assert (model["width"], model["height"]) == (2328, 1748)
        assert abs(model["params"][0] / (F * 2328 / W) - 1) < .02 and model["rms"] < .75, model
    with server(folder) as api:
        restored = api()
        assert restored["state"] == "completed" and restored["focus"] == 4.125, restored
        profile = restored["profile"]
        for key in ("width", "height", "used"):
            assert profile[key] == model[key], restored
        np.testing.assert_allclose([*profile["params"], profile["rms"]],
                                   [*model["params"], model["rms"]], rtol=1e-12)
    assert (folder / "focus.log").read_text().splitlines() == ["autofocus"]
    print(f"Automatic Pi calibration retained {done['count']} of {done['attempts']} shots, "
          f"RMS {model['rms']:.3f} px. Pause, resume and profile persistence passed.")


if __name__ == "__main__":
    if sys.platform != "linux" or len(sys.argv) != 2:
        sys.exit("Run python logiciel/test_calibration.py /path/to/scanner-pi on Linux")
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        fixtures(directory, Path(sys.argv[1]).resolve())
        check(directory)
