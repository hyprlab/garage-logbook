# Installing

Garage Logbook ships as a Docker image,
[`hyprlab/garage-logbook`](https://hub.docker.com/r/hyprlab/garage-logbook).
All it needs is Docker with Docker Compose; everything else is in the
container. To build the image yourself, see [BUILDING.md](BUILDING.md).

**Contents**

- [Step by step](#step-by-step)
- [The compose file and the environment template](#the-compose-file-and-the-environment-template)
- [Updating](#updating)
- [Release channels](#release-channels)

## Step by step

1. Make a directory for it:

   ```sh
   mkdir ~/garage-logbook && cd ~/garage-logbook
   ```

2. Download the compose file and the environment template:

   ```sh
   curl -O https://raw.githubusercontent.com/hyprlab/garage-logbook/main/docker-compose.yml
   curl -O https://raw.githubusercontent.com/hyprlab/garage-logbook/main/.env.example
   cp .env.example .env
   ```

3. Generate a secret key, which signs the sign-in sessions:

   ```sh
   openssl rand -hex 32
   ```

   Open `.env` and put it in place of the `SECRET_KEY` placeholder. If port
   5000 is taken, change `APP_PORT` there too. Keep `.env` to yourself: it
   holds the key, and does not belong in version control.

4. Start it:

   ```sh
   docker compose up -d
   ```

5. Open `http://localhost:5000`, or the port you chose, and sign in as
   `admin` with the password `admin`. You are asked to choose a new password
   straight away.

Every setting in `.env` is described in
[DOCUMENTATION.md](DOCUMENTATION.md#configuration), and putting it behind a
reverse proxy in [the same page](DOCUMENTATION.md#behind-a-reverse-proxy).

## The compose file and the environment template

To write the two files by hand instead of downloading them:

<details>
<summary><code>docker-compose.yml</code></summary>

```yaml
services:
  garage-logbook:
    image: hyprlab/garage-logbook:${IMAGE_TAG:-latest}
    container_name: garage-logbook
    restart: unless-stopped
    ports:
      - "${APP_PORT:-5000}:5000"
    volumes:
      - garage-data:/data
    env_file:
      - .env
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:5000/login')"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s

volumes:
  garage-data:
    driver: local
```

</details>

<details>
<summary><code>.env</code></summary>

```sh
# Session encryption key. Generate one with: openssl rand -hex 32
SECRET_KEY=CHANGE-ME-replace-with-a-random-string

# Port the app is accessible on (default: 5000)
APP_PORT=5000

# Release channel or version to run (default: latest)
IMAGE_TAG=latest

# Database path and upload folder inside the container
DATABASE_PATH=/data/garage_logbook.db
UPLOAD_FOLDER=/data/uploads
```

</details>

## Updating

```sh
docker compose pull
docker compose up -d
```

The database, photos and receipts are in the `garage-data` volume, so an
update does not touch them, and `.env` is left as it is. Any change the
database needs is made on the first start of the new version. A backup first
does no harm: [Backup and restore](DOCUMENTATION.md#backup-and-restore).

## Release channels

`IMAGE_TAG` in `.env` picks which releases you get:

- `latest`, the default: stable releases.
- `beta`: previews of the next stable, published more often and tested less.
- A version such as `1.6.0`: stay on that release until you change it.

After changing it, run `docker compose pull && docker compose up -d`. How
releases are made is in [RELEASING.md](RELEASING.md).
