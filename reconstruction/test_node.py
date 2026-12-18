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
        },
        "mapper"=> for (i,n) in [5u64,16].into_iter().enumerate() {
            let dir=get("--output_path").join(i.to_string());
            fs::create_dir(&dir).unwrap();
            fs::write(dir.join("images.bin"),n.to_le_bytes()).unwrap();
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
    (base / "web/index.html").touch()
    for i in [1, 2, 3]:
        folder = base / f"scans/scan-{i}"
        folder.mkdir(parents=True)
        meta = dict(id=folder.name, startedAt=1, simulation=i == 2, state="completed",
                    profile="low", taken=16, total=16)
        (folder / "manifest.json").write_text(json.dumps(meta))
        if i == 1:
            for k in range(1, 17):
                (folder / f"image_{k:04}.jpg").write_bytes(b"\xff\xd8" + bytes(2048) + b"\xff\xd9")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    token = secrets.token_hex(32)
    env = dict(os.environ, SCANNER_PORT=str(port), SCANNER_WEB=str(base / "web"), SCANNER_REAL="0",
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
    proc = subprocess.Popen([str(pi), "serve"], env=env)
    try:
        for _ in range(100):
            try:
                status = api("reconstruction")
                assert status["enabled"] and not status["online"]
                break
            except error.URLError:
                time.sleep(.1)
        api("node/claim", b"", code=401)
        api("node/claim", b"", "0" * 64, code=401)
        api("reconstruction/scan-2", b"", code=409)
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
        print("OK : authentification, refus, annulation, erreur, 16 JPG, deux modèles, PLY 64 Kio.")
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        test(Path(root))
