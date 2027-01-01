# filedrop

Minimal HTTP file upload/download server with a web UI. Stdlib-only Python, no dependencies.
The page shows per-transfer speed, % complete, and ETA for uploads and downloads.

## Run with Python

```sh
python3 server.py --host 0.0.0.0 --port 8000 --dir ./files
```

Then open `http://<your-host>:8000`.

Options: `--host` (default `127.0.0.1`), `--port` (default `8000`),
`--dir` (default `./files`, or `FILES_DIR` env var).

## Run with Docker

```sh
docker build -t filedrop .
docker run -d --name filedrop -p 8000:8000 -v filedrop-data:/data filedrop
```

Then open `http://<your-host>:8000`. Files are stored in the `filedrop-data` volume.

## Run with Docker Compose

```sh
docker compose up -d --build
```

Then open `http://<your-host>:8000`. Data persists in the `filedrop-data` volume.

## API

- `GET /` — web UI
- `GET /api/files` — JSON list of `{name, size}`
- `PUT /upload?name=<filename>` — upload raw request body (returns `201`)
- `GET /files/<name>` — download a file
- `DELETE /files/<name>` — delete a file (returns `204`)

## CLI examples

```sh
# upload
curl -X PUT --data-binary @./myfile.zip "http://<host>:8000/upload?name=myfile.zip"
# download
curl -O "http://<host>:8000/files/myfile.zip"
# delete
curl -X DELETE "http://<host>:8000/files/myfile.zip"
```

## CLI client

`cli.py` is a stdlib-only command-line client. Run `python3 cli.py --help` for full usage and examples.

```sh
python3 cli.py --url http://<host>:8000 ls
python3 cli.py --url http://<host>:8000 put ./myfile.zip
python3 cli.py --url http://<host>:8000 get myfile.zip -o ./myfile.zip
python3 cli.py --url http://<host>:8000 rm myfile.zip
```

Uploads and downloads show % complete, speed, and ETA.
