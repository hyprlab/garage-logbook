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
├── app.py                 # the entry point, and the version
├── garage/                # the server, one module per concern (below)
├── tests/                 # the server's tests (pytest)
├── requirements.txt       # Python dependencies
├── Dockerfile             # the image
├── docker-compose.yml     # runs the published image
├── .env.example           # the environment template
├── CHANGELOG.md           # every release
├── templates/
│   ├── index.html         # the app, assembled from partials/
│   ├── login.html         # the sign-in page
│   ├── pdf.html           # the PDF export, rendered by WeasyPrint
│   ├── partials/          # the parts of the app and the PDF: views, panels, dialogs
│   └── ui/                # the UI kit's templates, synced from Hyprapp
├── static/
│   ├── js/                # the client, one script per concern
│   ├── css/               # the app's own styles, one file per part, over the UI kit's
│   ├── ui/                # the Hyprlab UI kit, synced from Hyprapp: never edited here
│   └── fonts/             # the license of Inter, which the kit carries
├── tools/                 # release scripts, git hooks, the docs checker
├── docs/                  # the documentation
└── data/repo/             # artwork for the README
```

The server, `garage/`: `create_app()` in `__init__.py` builds the Flask app,
and each module that answers requests is a blueprint.

| Concern | Module |
|---|---|
| Database: connection, tables, migrations | `db.py`, `schema.py`, `migrations.py` |
| Passwords, sessions, roles, permissions, ownership | `auth.py` |
| The pages, sign-in and the version | `pages.py` |
| Cloudflare Turnstile on sign-in | `turnstile.py` |
| Settings, and converting units | `settings.py`, `units.py` |
| Vendors, users, vehicles, and sharing vehicles | `vendors.py`, `users.py`, `cars.py`, `sharing.py` |
| Records, their parts and links | `records.py`, `parts.py`, `links.py` |
| Uploaded photos and documents | `uploads.py` |
| Reminders: routes, and when one is due | `reminders.py`, `reminder_rules.py` |
| CSV export, and importing records and vehicles | `csv_export.py`, `importer.py`, `vehicle_import.py` |
| PDF export: rendering, routes, template filters | `pdf.py`, `pdf_export.py`, `filters.py` |
| Backup, and restoring one | `backup.py`, `restore.py`, `restore_upload.py` |
| The dashboard's figures | `stats.py` |
| Error pages, and small reply helpers | `errors.py`, `web.py` |
