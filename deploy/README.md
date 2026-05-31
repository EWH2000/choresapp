# Deploying choresapp (rootless Podman + systemd)

Runs choresapp as an always-on, rootless container managed by systemd
(Quadlet), with data on a persistent volume and daily backups. Same pattern
as `~/pantryapp/deploy/`. Tested on Fedora with Podman and Python 3.14.

## What's here

| File | Purpose |
|------|---------|
| `../Containerfile` | Builds the image (`python:3.14-slim`, non-root, prod uvicorn) |
| `choresapp.container` | Quadlet unit → systemd service for the container |
| `backup.sh` | Consistent SQLite snapshot to a host folder |
| `choresapp-backup.service` / `.timer` | Daily backup via systemd (03:15) |

## One-time setup

### 1. Build the image

```bash
cd ..                       # repo root (where the Containerfile is)
podman build -t choresapp:latest .
```

### 2. Install & start the service

```bash
mkdir -p ~/.config/containers/systemd
cp deploy/choresapp.container ~/.config/containers/systemd/
systemctl --user daemon-reload
systemctl --user start choresapp.service
systemctl --user status choresapp.service   # should be active (running)
```

The app is now on `http://127.0.0.1:8001`. A named volume `choresdata`
holds the SQLite database at `/data/chores.db` inside the container.

### 3. Keep it running headless

Linger is already enabled for this user, so user services start at boot.
Mark this one wanted so `WantedBy=default.target` takes effect:

```bash
systemctl --user enable choresapp.service
```

### 4. Open the firewall (requires sudo — run in your root SSH session)

```bash
firewall-cmd --permanent --add-port=8001/tcp
firewall-cmd --reload
```

Now reachable on the LAN at `http://<server-ip>:8001`.

### 5. Enable daily backups

```bash
cp deploy/backup.sh ~/.local/bin/choresapp-backup.sh
chmod +x ~/.local/bin/choresapp-backup.sh
cp deploy/choresapp-backup.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now choresapp-backup.timer
systemctl --user list-timers choresapp-backup.timer   # confirm next run
```

Snapshots land in `~/.local/share/choresapp/backups/` (newest 14 kept).
Copy that folder offsite for a real backup.

## Day-to-day

```bash
# Logs
journalctl --user -u choresapp.service -f

# Health / status
podman ps
systemctl --user status choresapp.service

# Manual backup right now
~/.local/bin/choresapp-backup.sh
```

## Updating to a new version

```bash
podman build -t choresapp:latest ~/choresapp
systemctl --user restart choresapp.service   # data is on the volume, safe
```

## Restoring from a backup

```bash
systemctl --user stop choresapp.service
podman run --rm -v choresdata:/data -v ~/.local/share/choresapp/backups:/b:ro,Z \
    docker.io/library/python:3.14-slim \
    cp /b/chores-YYYYMMDD-HHMMSS.db /data/chores.db
systemctl --user start choresapp.service
```

## Notes

- **Rootless:** the container runs as your user (mapped via subuid/subgid),
  so a container compromise can't reach the host as root.
- **Port 8001** is published to the LAN only; the app never reaches the
  internet and nothing inbound is exposed beyond this port.
- The dev loop is unaffected: `uvicorn app.main:app --reload` from the repo
  root uses a local `./chores.db` (the container sets `CHORES_DB_PATH`).
