# Building

How to build the Docker image from source, or run Garage Logbook without
Docker. To install the published image, see [INSTALLING.md](INSTALLING.md).

**Contents**

- [Building the image](#building-the-image)
- [Running without Docker](#running-without-docker)
- [What is where](#what-is-where)

## Building the image

```sh
git clone https://github.com/hyprlab/garage-logbook.git
cd garage-logbook
cp .env.example .env          # then set SECRET_KEY, as in INSTALLING.md
```

Create a `docker-compose.override.yml` beside the compose file. Compose merges
it in automatically, so you get a local build without editing the tracked
`docker-compose.yml`:

```yaml
services:
  garage-logbook:
    build: .
    image: garage-logbook-dev:latest
```

The separate `image:` name keeps your build from replacing the published
`hyprlab/garage-logbook:latest` in your image cache. The file is ignored by
git, so it never ends up in a commit. Then:

```sh
docker compose up -d --build
```

Run the same command after every change to rebuild and restart it.

## Running without Docker

Garage Logbook also runs directly on Linux with Python 3.10 or later. The PDF
export needs Pango, which WeasyPrint uses to lay out text (`libpango-1.0-0`
and `libpangoft2-1.0-0` on Debian and Ubuntu).

```sh
git clone https://github.com/hyprlab/garage-logbook.git
cd garage-logbook
python3 -m venv venv
. venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
python app.py
```

It listens on `http://localhost:5000`, and keeps the database and uploads in
the project directory.

## What is where

```
garage-logbook/
├── app.py                 # the whole server: Flask, SQLite, the PDF export
├── requirements.txt       # Python dependencies
├── Dockerfile             # the image
├── docker-compose.yml     # runs the published image
├── .env.example           # the environment template
├── CHANGELOG.md           # every release
├── templates/
│   ├── index.html         # the app
│   ├── login.html         # the sign-in page
│   └── pdf.html           # the PDF export, rendered by WeasyPrint
├── static/
│   ├── js/app.js          # the client
│   ├── css/style.css      # light and dark themes
│   └── fonts/             # Inter, and its license
├── tools/                 # release scripts, git hooks, the docs checker
├── docs/                  # the documentation
└── data/repo/             # artwork for the README
```
