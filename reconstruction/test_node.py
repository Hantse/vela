"""Essai de bout en bout sur loopback sans matériel. Arguments scanner-pi et vela-node."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib import request, error

FAKE = r'''
use std::{path::PathBuf,fs,env};
fn main() {
    assert!(env::var_os("VELA_NODE_TOKEN").is_none());
    let args:Vec<_>=env::args().skip(1).collect();
    let get=|key:&str| PathBuf::from(&args[args.iter().position(|v| v==key).unwrap()+1]);
    match args[0].as_str(){
        "feature_extractor" => {
            let paths=fs::read_to_string(get("--image_list_path")).unwrap();
            assert_eq!(paths.lines().count(),16);
            for name in paths.lines() {assert!(get("--image_path").join(name).is_file());}
            if env::var_os("VELA_EXPECT_PROFILE").is_some(){
                assert_eq!(get("--ImageReader.camera_model").to_str(),Some("OPENCV"));
                assert_eq!(get("--ImageReader.camera_params").to_str(),Some("1400,1401,1164,874,0.01,-0.01,0,0"));
            }else{
                assert!(!args.iter().any(|a|a=="--ImageReader.camera_params"));
            }
        },
        "mapper"=> {
            if env::var_os("VELA_EXPECT_PROFILE").is_some(){
                for key in ["focal_length","principal_point","extra_params"]{
                    assert_eq!(get(&format!("--Mapper.ba_refine_{key}")).to_str(),Some("0"));
                }
            }
            for (i,n) in [5u64,16].into_iter().enumerate() {
                let dir=get("--output_path").join(i.to_string());
                fs::create_dir(&dir).unwrap();
                fs::write(dir.join("images.bin"),n.to_le_bytes()).unwrap();
            }
        },
        "model_converter" => {
            assert!(get("--input_path").ends_with("sparse/1"));
            assert_eq!(get("--output_type").to_str(),Some("TXT"));
            for name in ["images.txt","cameras.txt"] {
                fs::write(get("--output_path").join(name),"test").unwrap();
            }
        },
        "image_undistorter"=>assert!(get("--input_path").ends_with("1")),
        "poisson_mesher"=> {
            let mut mesh=b"ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n0 1 0\n0 0 1\n3 0 1 2\n".to_vec();
            mesh.resize(65536, b' ');
            fs::write(get("--output_path"),mesh).unwrap();
        },
        _=>()
    }
}
'''

PROFILE = dict(width=2328, height=1748, params=[1400, 1401, 1164, 874, .01, -.01, 0, 0],
               used=12, rms=.4)
# En-tête JPEG synthétique avec un marqueur APP puis un SOF 2328 × 1748.
JPG = b"\xff\xd8\xff\xe0\x00\x04xx\xff\xc0\x00\x0b\x08\x06\xd4\x09\x18\x01" + bytes(2048) + b"\xff\xd9"

METRIC = r'''
import json
import os
from pathlib import Path
import sys

assert "VELA_NODE_TOKEN" not in os.environ
flags = sys.argv[2:]
check_cube = "--check-cube" in flags
cube_mode = os.getenv("VELA_TEST_CUBE", "")
assert check_cube == bool(cube_mode)
if check_cube:
    flags.remove("--check-cube")
args = dict(zip(flags[::2], flags[1::2]))
files = list(Path(args["--images"]).glob("*.jpg"))
out = Path(args["--output"])
assert not out.exists()
if os.getenv("VELA_TEST_FAIL"):
    sys.exit(int(os.environ["VELA_TEST_FAIL"]))
if sys.argv[1] == "calibrate":
    assert len(files) == 12 and float(args["--square-mm"]) == 16
    assert args["--width"] == "2328" and args["--height"] == "1748"
    out.write_text(os.environ["VELA_EXPECT_PROFILE"], encoding="utf-8")
else:
    assert sys.argv[1] == "scale" and float(args["--reference-mm"]) == 140
    assert set(args) == {"--images", "--model", "--reference-mm", "--mesh", "--output"}
    assert len(files) == 16 and (Path(args["--model"]) / "cameras.txt").is_file()
    mesh = Path(args["--mesh"])
    assert mesh.name == "mesh.ply" and out.name == "mesh-mm.ply"
    data = mesh.read_bytes()
    out.write_bytes(data.replace(b"0 1 0\n", b"0 140 0\n"))
    if cube_mode and cube_mode != "missing":
        reports = {
            "measured": {"cubeMeasuredMm": [49.94, 50.02, 50.12]},
            "unreliable": {"cubeError": True},
            "malformed": {"cubeMeasuredMm": [50, 50, 100]},
        }
        out.with_suffix(".json").write_text(json.dumps(reports[cube_mode]), encoding="utf-8")
'''


def metrics(base, node, env):
    """Test the wire protocol on any OS without driving the physical Pi camera."""
    (base / "metric.py").write_text(METRIC, encoding="utf-8")
    state = {}

    class Broker(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, body=b"", content_type="application/json"):
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Type", content_type)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            item = state["job"]
            route = "calibration" if item["kind"] == "calibration" else "scans"
            assert self.path.startswith(f"/api/{route}/{item['scanId']}/image_")
            self.reply(JPG, "image/jpeg")

        def do_POST(self):
            assert self.headers["Authorization"] == "Bearer " + env["VELA_NODE_TOKEN"]
            assert self.headers["X-Scanner"] == "1"
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path == "/api/node/claim":
                assert self.headers["X-Vela-Protocol"] == "2"
                assert self.headers["X-Vela-Cube"] == "1"
                self.reply(json.dumps(state["job"]).encode())
                return
            assert self.headers["X-Vela-Job"] == state["job"]["job"]
            if self.path == "/api/node/calibration":
                state["received"] = json.loads(body)
            elif self.path == "/api/node/progress":
                state["stages"].append(json.loads(body)["stage"])
            elif self.path == "/api/node/mesh":
                state["units"] = self.headers.get("X-Vela-Units")
                state["cube"] = self.headers.get("X-Vela-Cube-Mm")
                state["received"] = body
            else:
                raise AssertionError(self.path)
            self.reply()

    with ThreadingHTTPServer(("127.0.0.1", 0), Broker) as broker:
        worker = threading.Thread(target=broker.serve_forever, daemon=True)
        worker.start()
        config = dict(env, VELA_PI_URL=f"http://127.0.0.1:{broker.server_port}",
                      VELA_METRIC_SCRIPT=str(base / "metric.py"), VELA_PYTHON=sys.executable,
                      VELA_EXPECT_PROFILE=json.dumps(PROFILE))

        def run(job, failure=None, script_exit=0, cube=""):
            state.clear()
            state.update(job=dict(job, job=secrets.token_hex(16)), stages=[])
            runenv = dict(config, VELA_TEST_FAIL=str(script_exit) if script_exit else "",
                          VELA_TEST_CUBE=cube)
            proc = subprocess.run([str(node), "--once"], env=runenv, timeout=60, capture_output=True)
            assert (proc.returncode == 0) == (failure is None), proc.stderr
            if failure:
                assert state["stages"][-1] == failure and "received" not in state, state["stages"]

        calibration = dict(kind="calibration", scanId="cal-42", count=12, squareMm=16,
                           width=2328, height=1748)
        metric = dict(kind="scan", scanId="scan-42", count=16, referenceMm=140, calibration=PROFILE)
        try:
            cli = node.with_name("vela-reconstruct" + node.suffix)
            if cli.is_file():
                images = base / "calibration"
                images.mkdir()
                for n in range(12):
                    (images / f"image_{n+1:04}.jpg").write_bytes(JPG)
                profile = base / "profile.json"
                command = [str(cli), "calibrate", str(images), str(profile), "--square-mm", "16",
                           "--width", "2328", "--height", "1748"]
                subprocess.run(command, env=config, check=True, timeout=30)
                assert json.loads(profile.read_text()) == PROFILE
                assert subprocess.run(command, env=config, timeout=30).returncode != 0
                result = base / "dry-run"
                report = subprocess.run([str(cli), str(images), str(result), "--calibration",
                                         str(profile), "--reference-mm", "140", "--dry-run"],
                                        env=config, timeout=15, check=True, capture_output=True)
                assert not result.exists() and b"mesh-mm.ply" in report.stdout
                assert b"--check-cube" not in report.stdout
                command = [str(cli), str(images), str(result), "--calibration",
                           str(profile), "--check-cube", "--dry-run"]
                assert subprocess.run(command, env=config, timeout=15).returncode != 0
                report = subprocess.run(command + ["--reference-mm", "140"], env=config,
                                        timeout=15, check=True, capture_output=True)
                assert not result.exists() and report.stdout.count(b"--check-cube") == 1
            run(calibration)
            assert state["received"] == PROFILE and "calibration" in state["stages"]
            run(calibration, "dependency_error", 3)
            run(calibration, "calibration_error", 1)
            run(dict(metric, calibration=None), "calibration_error")
            run(dict(metric, calibration=dict(PROFILE, width=4656)), "calibration_error")
            run(dict(metric, referenceMm=180), "scale_error")
            run(metric, "scale_error", 1)
            run(metric)
            assert state["units"] == "mm" and b"0 140 0\n" in state["received"]
            assert state["cube"] is None
            assert "scale" in state["stages"]
            run(dict(metric, referenceMm=None))
            assert state["units"] is None and b"0 140 0\n" not in state["received"]
            assert state["cube"] is None
            assert "scale" not in state["stages"]
            cube_job = dict(metric, checkCube=True)
            run(dict(cube_job, calibration=None), "calibration_error")
            run(dict(cube_job, referenceMm=None), "scale_error")
            run(cube_job, "scale_error", cube="missing")
            run(cube_job, "scale_error", cube="malformed")
            run(cube_job, cube="measured")
            assert state["units"] == "mm" and b"0 140 0\n" in state["received"]
            assert json.loads(state["cube"]) == [49.94, 50.02, 50.12]
            run(cube_job, cube="unreliable")
            assert state["units"] == "mm" and b"0 140 0\n" in state["received"]
            assert state["cube"] == "invalid"
            print("OK : calibration, OPENCV fixe, échelle mm et erreurs sans publication.")
        finally:
            broker.shutdown()
            worker.join()


def redirects(node, env):
    seen = []

    class Redirect(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(self.path)
            self.send_response(307)
            self.send_header("Location", destination)
            self.end_headers()

        do_GET = do_POST

    with ThreadingHTTPServer(("127.0.0.1", 0), Redirect) as server:
        destination = f"http://localhost:{server.server_port}/unexpected"
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            config = dict(env, VELA_PI_URL=f"http://127.0.0.1:{server.server_port}")
            assert subprocess.run([str(node), "--once"], env=config, timeout=15).returncode != 0
            assert seen == ["/api/node/claim"]
        finally:
            server.shutdown()
            worker.join()


def test(base):
    pi, node = map(Path, sys.argv[1:])
    fake = base / ("double.exe" if os.name == "nt" else "double")
    (base / "double.rs").write_text(FAKE, encoding="utf-8")
    subprocess.run(["rustc", "--edition", "2021", str(base / "double.rs"), "-o", str(fake)], check=True)
    (base / "web").mkdir()
    (base / "web/index.html").write_bytes(b"<title>Vela</title>")
    for i in [1, 2, 3, 4]:
        folder = base / f"scans/scan-{i}"
        folder.mkdir(parents=True)
        meta = dict(id=folder.name, startedAt=1, simulation=i == 2, state="completed",
                    profile="low", taken=16, total=16)
        if i == 4:
            meta.update(referenceMm=140, calibrated=True, fullRes=False)
            (folder / "calibration.json").write_text(json.dumps(PROFILE))
        (folder / "manifest.json").write_text(json.dumps(meta))
        if i in (1, 4):
            for k in range(1, 17):
                (folder / f"image_{k:04}.jpg").write_bytes(JPG)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    token = secrets.token_hex(32)
    env = dict(os.environ, SCANNER_PORT=str(port), SCANNER_WEB=str(base / "web"),
               SCANNER_DATA=str(base / "scans"), VELA_NODE_TOKEN=token, VELA_PI_URL=url,
               VELA_WORK=str(base / "work"), VELA_COLMAP=str(fake))

    def api(path, body=None, auth="", job="", code=200):
        h = {"X-Scanner": "1", "Content-Type": "application/json"}
        if auth:
            h["Authorization"] = "Bearer " + auth
        if job:
            h["X-Vela-Job"] = job
        req = request.Request(url + "/api/" + path, headers=h, data=body)
        try:
            response = request.urlopen(req, timeout=5)
        except error.HTTPError as ex:
            assert ex.code == code, (path, ex.code, ex.read())
            return
        with response:
            data = response.read()
            assert response.status == code, (path, response.status)
            assert token.encode() not in data
            return data if path.endswith(".ply") else json.loads(data) if data else None

    redirects(node, env)
    metrics(base, node, env)
    proc = subprocess.Popen([str(pi), "serve"], env=env)
    try:
        for _ in range(100):
            try:
                status = api("reconstruction")
                assert status["enabled"] and not status["online"]
                break
            except error.URLError:
                time.sleep(.1)
        for path in ("/", "/calibration", "/calibration/"):
            with request.urlopen(url + path, timeout=5) as response:
                assert response.headers.get_content_type() == "text/html"
                assert response.read() == b"<title>Vela</title>"
        assert not api("calibration")["cameraAvailable"]
        assert not api("status")["motorsAvailable"]
        assert "simulation" not in api("status")
        api("scans", b'{"profile":"low","settleMs":1000,"confirmed":true}', code=409)
        api("calibration/capture", b"", code=409)
        api("calibration/solve", b'{"squareMm":16}', code=409)
        api("calibration/unknown", code=404)
        api("node/claim", b"", code=401)
        api("node/claim", b"", "0" * 64, code=401)
        api("reconstruction/scan-2", b"", code=404)
        api("reconstruction/scan-999", b"", code=404)
        start = "reconstruction/scan-1"
        assert api(start, b"")["state"] == "queued"
        api(start, b"", code=409)
        lease = api("node/claim", b"", token)["job"]
        assert api("node/claim", b"", token) is None
        api("node/mesh", b"invalid", token, lease, 400)
        assert not list((base / "scans/scan-1").glob("*.part"))
        assert api(start + "/cancel", b"")["state"] == "cancelled"
        api("node/mesh", b"invalid", token, lease, 409)
        api("reconstruction/scan-3", b"")
        assert subprocess.run([str(node), "--once"], env=env, timeout=30).returncode != 0
        assert api("reconstruction")["state"] == "error"
        api(start, b"")
        subprocess.run([str(node), "--once"], env=env, timeout=60, check=True)
        status = api("reconstruction")
        assert status["state"] == "completed" and status["progress"] == 100
        assert any(e["mesh"] == status["download"] and e["mesh"] for e in api("scans"))
        mesh = api("scans/scan-1/mesh.ply")
        assert mesh.startswith(b"ply\n") and len(mesh) == 65536
        api(start, b"", code=409)
        api("reconstruction/scan-4", b"")
        # Un nœud d'ancienne génération ne peut pas commencer un travail métrique.
        assert api("node/claim", b"", token) is None
        metric_env = dict(env, VELA_METRIC_SCRIPT=str(base / "metric.py"), VELA_PYTHON=sys.executable,
                          VELA_EXPECT_PROFILE=json.dumps(PROFILE))
        subprocess.run([str(node), "--once"], env=metric_env, timeout=60, check=True)
        assert api("reconstruction")["metric"] is True
        assert any(e["id"] == "scan-4" and e["metric"] for e in api("scans"))
        assert b"0 140 0\n" in api("scans/scan-4/mesh.ply")
        print("OK : authentification, refus, annulation, erreur, 16 JPG, deux modèles, PLY et PLY mm.")
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        test(Path(root))
