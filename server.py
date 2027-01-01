#!/usr/bin/env python3
"""udFile - minimal HTTP file upload/download server with a web UI.

Stdlib only. Serves index.html, app.js and style.css from this directory.
"""
import argparse
import base64
import hmac
import json
import os
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Handler(BaseHTTPRequestHandler):
    server_version = "udFile/1.0"
    root = "files"

    def log_message(self, *args):
        pass

    def _send(self, code, body=b"", ctype="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _serve_static(self, filename, ctype):
        try:
            with open(os.path.join(BASE_DIR, filename), "rb") as f:
                self._send(200, f.read(), ctype)
        except OSError:
            self._send(404, b"not found")

    def _check_auth(self):
        username = os.environ.get("USERNAME", "")
        password = os.environ.get("PASSWORD", "")
        if not username and not password:
            return True
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            try:
                decoded = base64.b64decode(auth[6:]).decode()
                user, _, pw = decoded.partition(":")
                if hmac.compare_digest(user, username) and hmac.compare_digest(pw, password):
                    return True
            except Exception:
                pass
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="udFile"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    @staticmethod
    def _name(raw):
        name = unquote(raw).strip()
        if not name or name in (".", "..") or "/" in name or "\\" in name:
            return None
        return name

    def do_GET(self):
        if not self._check_auth():
            return
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            self._serve_static("index.html", "text/html; charset=utf-8")
        elif u.path == "/app.js":
            self._serve_static("app.js", "application/javascript")
        elif u.path == "/style.css":
            self._serve_static("style.css", "text/css")
        elif u.path == "/api/files":
            files = []
            for n in sorted(os.listdir(self.root)):
                p = os.path.join(self.root, n)
                if os.path.isfile(p):
                    files.append({"name": n, "size": os.path.getsize(p), "uploaded": os.path.getmtime(p)})
            self._send(200, json.dumps(files).encode(), "application/json")
        elif u.path == "/api/disk":
            usage = shutil.disk_usage(self.root)
            data = {"total": usage.total, "used": usage.used, "free": usage.free}
            self._send(200, json.dumps(data).encode(), "application/json")
        elif u.path.startswith("/files/"):
            name = self._name(u.path[len("/files/"):])
            path = os.path.join(self.root, name) if name else ""
            if not name:
                self._send(400, b"bad name")
            elif not os.path.isfile(path):
                self._send(404, b"not found")
            else:
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(os.path.getsize(path)))
                self.send_header("Content-Disposition", f'attachment; filename="{name}"')
                self.end_headers()
                with open(path, "rb") as f:
                    while chunk := f.read(65536):
                        self.wfile.write(chunk)
        else:
            self._send(404, b"not found")

    def do_PUT(self):
        if not self._check_auth():
            return
        u = urlparse(self.path)
        if u.path != "/upload":
            self._send(404, b"not found")
            return
        name = self._name(parse_qs(u.query).get("name", [""])[0])
        if not name:
            self._send(400, b"bad name")
            return
        path = os.path.join(self.root, name)
        remaining = int(self.headers.get("Content-Length", 0))
        if remaining > shutil.disk_usage(self.root).free * 0.8:
            self._send(413, b"file larger than 80% of free space")
            return
        complete = False
        try:
            with open(path, "wb") as f:
                while remaining > 0:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)
                complete = remaining == 0
        except OSError:
            pass
        if not complete:
            try:
                os.remove(path)
            except OSError:
                pass
            try:
                self._send(400, b"incomplete upload")
            except OSError:
                pass
            return
        try:
            self._send(201, b"ok")
        except OSError:
            pass

    def do_DELETE(self):
        if not self._check_auth():
            return
        u = urlparse(self.path)
        if not u.path.startswith("/files/"):
            self._send(404, b"not found")
            return
        name = self._name(u.path[len("/files/"):])
        path = os.path.join(self.root, name) if name else ""
        if not name:
            self._send(400, b"bad name")
        elif not os.path.isfile(path):
            self._send(404, b"not found")
        else:
            os.remove(path)
            self._send(204)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--dir", default=os.environ.get("FILES_DIR", "files"))
    args = ap.parse_args()
    Handler.root = args.dir
    os.makedirs(args.dir, exist_ok=True)
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"udFile on http://{args.host}:{args.port} (files: {os.path.abspath(args.dir)})")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
