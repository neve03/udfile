# udFile

Minimal self-hosted file transfer server. Stdlib-only Python 3, no dependencies.

## Features

- Web UI to **upload**, **download**, and **delete** files
- **Upload queue**: select multiple files at once — they're queued with # numbers
  and uploaded one after another
- Uploads show a **progress bar, % complete, speed, and ETA**, with a **Cancel** button
- Downloads use the **browser's native download flow**: save location, progress,
  and cancel are all handled by the browser's own download UI
- File list with **search**, **sorting** (click the **Name** or **Size** column
  header to pick the field, use the **arrow icon** to flip direction), and
  icon-only Download/Delete buttons
- CLI client (`cli.py`) and plain HTTP API (usable with `curl`)

## Run with Python

```sh
python3 server.py --host 0.0.0.0 --port 8000 --dir ./files
```

Then open `http://<your-host>:8000`.

Options: `--host` (default `127.0.0.1`), `--port` (default `8000`),
`--dir` (default `./files`, or `FILES_DIR` env var).

## Run with Docker

```sh
docker build -t udfile .
docker run -d --name udfile -p 8000:8000 -v /path/to/data:/data udfile
```

Then open `http://<your-host>:8000`. Files are stored in the host folder you bind
(here `/path/to/data`) — change it to your preferred path; Docker creates it
if missing.

## Run with Docker Compose

Edit the `volumes` entry in `compose.yaml` to bind your folder (the placeholder
is `/path/to/data`). To keep your path persistent across git pulls, use an
untracked override file `compose.override.yaml` — Compose loads it automatically
and git ignores it:

```yaml
services:
  udfile:
    volumes: !override
      - /your/real/path:/data
```

Then run:

```sh
docker compose up -d --build
```

Then open `http://<your-host>:8000`. Files are stored in that host folder.

### PUID / PGID

The container starts as root, sets ownership of the data folder to `PUID`/`PGID`
(default `1000` in `compose.yaml`), then runs the app as that user — so files on
the host are owned by your user instead of root. The entrypoint takes care of the
folder ownership automatically. If your user has different IDs, check with
`id -u` and `id -g` and set `PUID`/`PGID` accordingly.

### Migrating from the old named volume

If you already have files in the old `filedrop-data` volume, copy them into your
host folder:

```sh
docker run --rm -v filedrop-data:/old -v /path/to/data:/new \
  alpine sh -c 'cp -a /old/. /new/'
```

## Web UI

- **Upload**: click **Upload**, pick one or more files — they're added to a queue
  (shown with # numbers and status) and uploaded one after another. **Cancel**
  stops the current upload; the next queued file then starts.
- **Download**: click **Download** — the file downloads natively in your browser.
  Choose the save location, track progress, and cancel from your browser's
  downloads UI (e.g. the download bubble in Chrome/Edge).
- **Delete**: click **Delete** and confirm.

## CLI client

`cli.py` is a stdlib-only command-line client for udFile. Run `python3 cli.py --help`
for full usage and examples.

```sh
# list files on the server
python3 cli.py --url http://<host>:8000 ls

# upload a local file
python3 cli.py --url http://<host>:8000 put ./myfile.zip

# download a file (optionally to a different local path)
python3 cli.py --url http://<host>:8000 get myfile.zip -o ./downloads/myfile.zip

# delete a file on the server
python3 cli.py --url http://<host>:8000 rm myfile.zip
```

Uploads and downloads show % complete, speed, and ETA in the terminal.
`--url` defaults to `http://127.0.0.1:8000`.

## HTTP API (curl examples)

```sh
# upload
curl -X PUT --data-binary @./myfile.zip "http://<host>:8000/upload?name=myfile.zip"

# download
curl -O "http://<host>:8000/files/myfile.zip"

# delete
curl -X DELETE "http://<host>:8000/files/myfile.zip"

# list files (JSON)
curl -s http://<host>:8000/api/files
```

Endpoints:

- `GET /` — web UI
- `GET /api/files` — JSON list of `{name, size}`
- `PUT /upload?name=<filename>` — upload raw request body (returns `201`)
- `GET /files/<name>` — download a file
- `DELETE /files/<name>` — delete a file (returns `204`)
