#!/usr/bin/env python3
"""CLI client for the udFile server. Stdlib only."""
import argparse
import base64
import http.client
import json
import os
import sys
import time
from urllib.parse import quote, urlparse


def fmt_bytes(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            if unit == "B":
                return f"{int(n)} B"
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.2f} TB"


class Progress:
    def __init__(self, total):
        self.total = total
        self.last_t = time.monotonic()
        self.last_n = 0
        self.speed = 0.0

    def update(self, n):
        now = time.monotonic()
        dt = now - self.last_t
        if dt > 0 and (dt >= 0.5 or self.speed == 0):
            instant = (n - self.last_n) / dt
            self.speed = instant if self.speed == 0 else self.speed * 0.7 + instant * 0.3
            self.last_t = now
            self.last_n = n
        pct = n / self.total * 100 if self.total else 0.0
        eta = (self.total - n) / self.speed if self.speed > 0 and self.total else 0.0
        sys.stderr.write(
            f"\r{pct:5.1f}% of {fmt_bytes(self.total)} at {fmt_bytes(self.speed)}/s, ETA {eta:.0f}s   "
        )
        sys.stderr.flush()

    def done(self):
        sys.stderr.write("\n")


def cmd_put(args, conn):
    name = args.name or os.path.basename(args.file)
    size = os.path.getsize(args.file)
    conn.putrequest("PUT", "/upload?name=" + quote(name))
    conn.putheader("Content-Type", "application/octet-stream")
    conn.putheader("Content-Length", str(size))
    if args.auth:
        conn.putheader("Authorization", args.auth)
    conn.endheaders()
    progress = Progress(size)
    n = 0
    try:
        with open(args.file, "rb") as f:
            while chunk := f.read(65536):
                conn.send(chunk)
                n += len(chunk)
                progress.update(n)
    except (BrokenPipeError, ConnectionResetError):
        pass
    progress.done()
    try:
        resp = conn.getresponse()
        resp.read()
    except (http.client.HTTPException, OSError):
        sys.exit("Upload failed: connection closed by server before responding")
    if resp.status == 201:
        print(f"Uploaded {name} ({fmt_bytes(size)})")
    elif resp.status == 401:
        sys.exit("Upload failed: 401 - authentication required (use --username/--password)")
    elif resp.status == 413:
        sys.exit("Upload failed: 413 - file larger than 80% of free space")
    else:
        sys.exit(f"Upload failed: {resp.status} {resp.reason}")


def cmd_get(args, conn):
    headers = {"Authorization": args.auth} if args.auth else {}
    conn.request("GET", "/files/" + quote(args.name), headers=headers)
    resp = conn.getresponse()
    if resp.status != 200:
        sys.exit(f"Download failed: {resp.status}")
    total = int(resp.getheader("Content-Length") or 0)
    out = args.output or args.name
    progress = Progress(total)
    n = 0
    with open(out, "wb") as f:
        while chunk := resp.read(65536):
            f.write(chunk)
            n += len(chunk)
            progress.update(n)
    progress.done()
    print(f"Saved {out} ({fmt_bytes(n)})")


def cmd_ls(args, conn):
    headers = {"Authorization": args.auth} if args.auth else {}
    conn.request("GET", "/api/files", headers=headers)
    resp = conn.getresponse()
    if resp.status != 200:
        sys.exit(f"List failed: {resp.status}")
    files = json.loads(resp.read())
    if not files:
        print("No files")
    for f in files:
        print(f"{f['name']}\t{fmt_bytes(f['size'])}")


def cmd_rm(args, conn):
    headers = {"Authorization": args.auth} if args.auth else {}
    conn.request("DELETE", "/files/" + quote(args.name), headers=headers)
    resp = conn.getresponse()
    resp.read()
    if resp.status == 204:
        print(f"Deleted {args.name}")
    else:
        sys.exit(f"Delete failed: {resp.status}")


def main():
    ap = argparse.ArgumentParser(
        prog="cli.py",
        description="CLI client for the udFile file transfer server.",
        epilog="""examples:
  python3 cli.py --url http://localhost:8000 ls
  python3 cli.py put ./myfile.zip
  python3 cli.py get myfile.zip -o ./downloads/myfile.zip
  python3 cli.py rm myfile.zip""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--url", default="http://127.0.0.1:8000",
                    help="udFile server URL (default: %(default)s)")
    ap.add_argument("--username", default=os.environ.get("UDFILE_USER", ""),
                    help="username for server auth (or UDFILE_USER env)")
    ap.add_argument("--password", default=os.environ.get("UDFILE_PASSWORD", ""),
                    help="password for server auth (or UDFILE_PASSWORD env)")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("put", help="upload a local file")
    p.add_argument("file", help="path to the local file")
    p.add_argument("--name", help="remote file name (default: local file name)")
    p.set_defaults(func=cmd_put)

    p = sub.add_parser("get", help="download a remote file")
    p.add_argument("name", help="remote file name")
    p.add_argument("-o", "--output", help="local output path (default: remote name)")
    p.set_defaults(func=cmd_get)

    sub.add_parser("ls", help="list remote files").set_defaults(func=cmd_ls)

    p = sub.add_parser("rm", help="delete a remote file")
    p.add_argument("name", help="remote file name")
    p.set_defaults(func=cmd_rm)

    args = ap.parse_args()
    args.auth = None
    if args.username or args.password:
        token = base64.b64encode(f"{args.username}:{args.password}".encode()).decode()
        args.auth = "Basic " + token
    u = urlparse(args.url)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=60)
    args.func(args, conn)


if __name__ == "__main__":
    main()
