# Self-hosting

Run Tableauteur Libre on a machine that stays on, such as a home server, a NAS, a single-board computer or a
spare PC, and use it from the other machines of your network.

## Before you start: security model

The page has **no password and no HTTPS**. Anyone who can reach it can install and delete resources and clear the
history. It is meant for your own network. To reach it from elsewhere, put it behind a reverse proxy that asks for
a password ([below](#behind-a-reverse-proxy)).

The server only answers the host names you list in `TABLEAUTEUR_LIBRE_ALLOWED_HOSTS` (a defence against DNS
rebinding). Every other name gets **"Hôte refusé"**. `localhost` and `127.0.0.1` always work.

## With Docker Compose

The image is `ghcr.io/ankhsquirrel/tableauteur-libre`, for amd64, arm64 and arm/v7. It holds the code only. The
data goes in the `/data` volume and stays there across updates. The server runs as user 1000, on a read-only root
filesystem, with no Linux capabilities.

Put [`compose.yaml`](../compose.yaml) in a folder, with a `.env` file beside it for your settings (every line is
optional):

```sh
# The names or addresses typed in the browser, without the port, separated by commas.
TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=myserver.local,192.168.1.10
# The port on this machine (8000). 127.0.0.1:8000: reachable from this machine only, for a reverse proxy.
TABLEAUTEUR_LIBRE_PORT=8000
# The image (see "Image tags" below).
TABLEAUTEUR_LIBRE_IMAGE=ghcr.io/ankhsquirrel/tableauteur-libre:latest
# Where the data goes: the volume `data`, or a folder of this machine, made beforehand and owned by user 1000.
#TABLEAUTEUR_LIBRE_VOLUME=/mnt/disk/tableauteur-libre
```

Keep your settings in `.env` (and `compose.override.yaml`, if you need one). That way you can replace
`compose.yaml` with a newer version as it is.

```sh
docker compose up -d                          # start; it starts again with the machine
docker compose pull && docker compose up -d   # update
docker compose logs -f                        # what the server says
docker compose down                           # stop; the data stays
```

The page is then at `http://myserver.local:8000/`. `docker compose ps` shows `healthy` once it answers.

## With Docker alone

```sh
docker run -d --name tableauteur-libre --restart unless-stopped -p 8000:8000 -v tableauteur-libre:/data \
  -e TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=myserver.local ghcr.io/ankhsquirrel/tableauteur-libre
```

## Image tags

| Tag | What it is |
|---|---|
| `latest` | The latest release. |
| `0.1.0`, `0.1` | A given release, or the latest patch of a minor version. |
| `main` | The `main` branch, rebuilt on every push: the newest changes, not yet released. |
| `sha-<commit>` | One commit. |

To build the image yourself: `docker build -t tableauteur-libre .`, then set
`TABLEAUTEUR_LIBRE_IMAGE=tableauteur-libre` in `.env`.

## Without Docker

Python 3.8+ is all the server needs:

```sh
TABLEAUTEUR_LIBRE_HOST=0.0.0.0 TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=myserver.local \
  python3 -m tableauteur_libre --no-browser
```

To start it with the machine on Linux, a systemd service such as
`/etc/systemd/system/tableauteur-libre.service`:

```ini
[Unit]
Description=Tableauteur Libre
After=network-online.target
Wants=network-online.target

[Service]
User=tableauteur
WorkingDirectory=/opt/tableauteur-libre
Environment=TABLEAUTEUR_LIBRE_HOST=0.0.0.0
Environment=TABLEAUTEUR_LIBRE_ALLOWED_HOSTS=myserver.local
ExecStart=/usr/bin/python3 -m tableauteur_libre --no-browser
# Ctrl+C: a job that was running shows as interrupted, and resumes on request.
KillSignal=SIGINT
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Then `sudo systemctl enable --now tableauteur-libre`. The data goes in the user's `~/.local/share/tableauteur-libre`,
or wherever `TABLEAUTEUR_LIBRE_DATA` points.

## Behind a reverse proxy

The page uses relative URLs only. It works behind nginx, Caddy or Traefik, at the root of a domain or under a
path. The proxy must pass the `Host` header, and that name must be in `TABLEAUTEUR_LIBRE_ALLOWED_HOSTS`. With
nginx, under `/tableauteur-libre/`, with a password:

```nginx
location /tableauteur-libre/ {
    auth_basic "Tableauteur Libre";
    auth_basic_user_file /etc/nginx/tableauteur-libre.htpasswd;
    proxy_pass http://127.0.0.1:8000/;
    proxy_set_header Host $host;
}
```

When the proxy runs in a container, put Tableauteur Libre on the proxy's Docker network (`proxy`, say) with a
`compose.override.yaml` beside `compose.yaml` (Compose reads both). Then point the proxy to
`http://tableauteur-libre:8000`:

```yaml
services:
  tableauteur-libre:
    network_mode: proxy
```

## Small boards (Raspberry Pi and others)

Any board with 1 GB of memory or more works: the builds read their input as a stream and write in batches. The
image covers 64-bit and 32-bit ARM systems.

- **Disk space.** The recommended set takes 2.0 GB, and Ngram needs 1.2 GB more while it reads its largest file.
- **Speed.** An SD card is slow to write, so resources build faster on a USB disk (`TABLEAUTEUR_LIBRE_VOLUME`).
- **Logs.** `compose.yaml` caps them at 3 MB.
