# udFile

Minimal self-hosted file transfer server. Stdlib-only Python 3, no dependencies.

## Features

- Web UI to upload, download, and delete files
- Upload queue: pick multiple files, each with a # number, uploaded one after another
- Progress with %, speed, and ETA, plus a Cancel button
- File list with search and sorting (click the Name/Size/Date uploaded headers to sort by that field, their arrow icons show and flip the direction)
- Disk usage next to the Upload button: Free / Used / Disk lines with a color-coded usage bar (green, yellow at 50%+, red at 80%+ full)
- Icon-only Download/Delete actions; downloads use your browser's native download UI
- Checkboxes per file (plus select-all in the header) for bulk deletion

## Quick start with Docker Compose

The repo includes `docker-compose.yaml`:

```yaml
services:
  udfile:
    build: .
    container_name: udfile
    ports:
      - "8000:8000"
    environment:
      - PUID=1000
      - PGID=1000
    volumes:
      - /path/to/data:/data
    restart: unless-stopped
```

1. Set your host folder in `volumes` (the container path is `/data`).
2. Run:

```sh
docker compose up -d --build
```

3. Open `http://<your-host>:8000`. Files are stored in your host folder.

The container starts as root, sets ownership of the data folder to PUID/PGID (default 1000), then runs the app as that user, so host files are owned by your user. If your user has different IDs, check `id -u` and `id -g` and change PUID/PGID.

To keep a custom host path across git pulls, add an untracked `compose.override.yaml` (git ignores it, Compose merges it):

```yaml
services:
  udfile:
    volumes: !override
      - /your/real/path:/data
```

Then run with both files:

```sh
docker compose -f docker-compose.yaml -f compose.override.yaml up -d --build
```

## Run with Python

```sh
python3 server.py --host 0.0.0.0 --port 8000 --dir ./files
```

## CLI client

```sh
python3 cli.py --help
python3 cli.py ls
python3 cli.py put ./myfile.zip
python3 cli.py get myfile.zip -o ./myfile.zip
python3 cli.py rm myfile.zip
```

Transfers show % complete, speed, and ETA. `--url` defaults to `http://127.0.0.1:8000`.

## HTTP API

```sh
curl -X PUT --data-binary @./myfile.zip "http://<host>:8000/upload?name=myfile.zip"
curl -O "http://<host>:8000/files/myfile.zip"
curl -X DELETE "http://<host>:8000/files/myfile.zip"
curl -s http://<host>:8000/api/files
```

- `PUT /upload?name=<filename>` - upload (returns 201)
- `GET /files/<name>` - download
- `DELETE /files/<name>` - delete (returns 204)
- `GET /api/files` - JSON list of files
