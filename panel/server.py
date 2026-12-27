#!/usr/bin/env python3
"""Geçit paneli — canlı mod sunucusu.

Arayüzü sunar ve düğmeleri gerçek laboratuvara bağlar (düğüm silme, ACL testi,
kural aç/kapat). Laboratuvar çalışmıyorsa önce onu başlatır.

  python3 panel/server.py            # http://localhost:8080
  python3 panel/server.py --port 9000 --host 127.0.0.1
"""
import argparse
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "lab"))
import gecit  # noqa: E402

POST_ROUTES = {
    "/api/probe": "probe",
    "/api/remove": "remove",
    "/api/join": "join",
    "/api/policy": "policy",
    "/api/bad_policy": "bad_policy",
    "/api/test": "test",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "GecitPanel/1.0"

    def log_message(self, fmt, *args):
        if "/api/state" not in str(args[0]):
            super().log_message(fmt, *args)

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/state":
            self.forward({"cmd": "status"})
        else:
            self.send(404, {"ok": False, "error": "bulunamadı"})

    def do_HEAD(self):
        # Sağlık kontrolleri için: gövdesiz başlık yanıtı (varsayılan 501 yerine).
        if self.path.split("?")[0] in ("/", "/index.html"):
            data = (HERE / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def do_POST(self):
        cmd = POST_ROUTES.get(self.path.split("?")[0])
        # Başka bir siteden gelen isteklerin lab'ı değiştirmesini engelle (CSRF)
        if not cmd or self.headers.get("X-Gecit") != "1":
            self.send(403, {"ok": False, "error": "izin yok"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self.send(400, {"ok": False, "error": "geçersiz Content-Length"})
            return
        if length < 0:
            self.send(400, {"ok": False, "error": "geçersiz Content-Length"})
            return
        if length > 10_000:
            self.send(413, {"ok": False, "error": "istek gövdesi çok büyük"})
            return
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            self.send(400, {"ok": False, "error": "geçersiz JSON"})
            return
        self.forward({**body, "cmd": cmd})

    def forward(self, req):
        try:
            self.send(200, gecit.rpc(req, timeout=400))
        except (OSError, ValueError) as e:
            self.send(503, {"ok": False, "error": f"laboratuvara ulaşılamıyor: {e}"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    if not (HERE / "index.html").exists():
        subprocess.run([sys.executable, str(HERE / "build.py")], check=True)
    if not gecit.is_running():
        print("Laboratuvar çalışmıyor, başlatılıyor…")
        subprocess.run([sys.executable, str(ROOT / "lab/gecit.py"), "up"], check=True)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"Geçit paneli: http://localhost:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
