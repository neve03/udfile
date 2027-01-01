# udFile

Minimal docker file transfer server.

## Features

- Web UI and CLI to upload, download, and delete files
- Pick multiple files, uploaded one after another
- Progress with %, speed, and ETA, plus a Cancel button
- File list with search and sorting
- Disk usage
- Multiple selection for bulk deletion

## Quick start with docker-compose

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

1. Set your host folder.
2. Run:

```sh
docker compose up -d --build
```

3. Open `http://<your-host>:8000`.

To keep a custom host path across git pulls, add an untracked `compose.override.yaml` (git ignores it, compose merges it):

```yaml
services:
  udfile:
    volumes: !override
      - /your/real/path:/data
```

Then run as normal (docker sees both files automatically):

## Run with Python

Before running, specify your real path.

```sh
python3 server.py --host 0.0.0.0 --port 8000 --dir ./files
```

## CLI usage

```sh
python3 cli.py --help
python3 cli.py ls
python3 cli.py put ./myfile.zip
python3 cli.py get myfile.zip -o ./myfile.zip
python3 cli.py rm myfile.zip
```

Transfers show % complete, speed, and ETA. `--url` defaults to `http://127.0.0.1:8000`.

Screenshots:
<img width="737" height="655" alt="image" src="https://github.com/user-attachments/assets/281da2eb-f5d9-4119-be48-f4b85ade8132" />
<img width="737" height="655" alt="image" src="https://github.com/user-attachments/assets/13b54c16-8dc4-4c31-92c4-6a6a58bebcc5" />

