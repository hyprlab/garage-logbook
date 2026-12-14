"""Backups, for admins. A backup is one zip of the whole install: the database
and every uploaded photo and receipt, so an install can move to another
machine. Restoring one (restore.py) replaces everything here and signs
everyone out."""

import json
import os
import re
import sqlite3
import tempfile
import zipfile
from datetime import UTC, date, datetime

from flask import Blueprint, current_app, jsonify, send_file

from .auth import role_required
from .db import DATABASE, get_db

bp = Blueprint("backup", __name__)

BACKUP_DB_NAME = "garage_logbook.db"
BACKUP_FOLDERS = ("cars", "maintenance")
BACKUP_MAX = 8 * 1024**3  # the largest backup a restore accepts
BACKUP_FILE_RE = re.compile(r"^uploads/(cars|maintenance)/([A-Za-z0-9][A-Za-z0-9._-]{0,200})$")
COUNTED = (
    ("users", "users"),
    ("vehicles", "cars"),
    ("records", "maintenance"),
    ("reminders", "service_reminders"),
)


def version_tuple(v):
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", str(v or ""))
    return tuple(int(x) for x in m.groups()) if m else None


def backup_files():
    """(subfolder, name, path) of every uploaded file."""
    out = []
    for sub in BACKUP_FOLDERS:
        folder = os.path.join(current_app.config["UPLOAD_FOLDER"], sub)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if (
                os.path.isfile(path)
                and not os.path.islink(path)
                and BACKUP_FILE_RE.match(f"uploads/{sub}/{name}")
            ):
                out.append((sub, name, path))
    return out


@bp.route("/api/backup/summary")
@role_required("admin")
def backup_summary():
    conn = get_db()
    counts = {k: conn.execute(f"SELECT COUNT(*) AS c FROM {t}").fetchone()["c"] for k, t in COUNTED}
    conn.close()
    files = backup_files()
    size = os.path.getsize(DATABASE) + sum(os.path.getsize(p) for _, _, p in files)
    return jsonify(
        {**counts, "files": len(files), "bytes": size, "version": current_app.config["APP_VERSION"]}
    )


def write_backup(zip_path, db_tmp):
    # A consistent copy of the live database, taken with SQLite's backup
    # API so writes in progress cannot tear it, then made self-contained.
    live, copy = get_db(), sqlite3.connect(db_tmp)
    live.backup(copy)
    copy.execute("PRAGMA journal_mode=DELETE")
    copy.close()
    live.close()
    manifest = {
        "app": "garage-logbook",
        "version": current_app.config["APP_VERSION"],
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    with zipfile.ZipFile(zip_path, "w") as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2), zipfile.ZIP_DEFLATED)
        z.write(db_tmp, BACKUP_DB_NAME, zipfile.ZIP_DEFLATED)
        for sub, name, path in backup_files():  # photos and PDFs are compressed already
            z.write(path, f"uploads/{sub}/{name}", zipfile.ZIP_STORED)


@bp.route("/api/backup")
@role_required("admin")
def download_backup():
    with tempfile.NamedTemporaryFile(prefix="garage-logbook-backup-", suffix=".zip", delete=False) as tmp:
        pass
    db_tmp = tmp.name + ".db"
    try:
        write_backup(tmp.name, db_tmp)
    except Exception:
        for p in (tmp.name, db_tmp):
            if os.path.exists(p):
                os.remove(p)
        raise
    finally:
        if os.path.exists(db_tmp):
            os.remove(db_tmp)
    # Opened, then unlinked: the open file stays readable until the download
    # ends, and its space is freed then, however the response is sent.
    fh = open(tmp.name, "rb")  # noqa: SIM115
    os.remove(tmp.name)
    return send_file(
        fh,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"garage-logbook-backup-{date.today().isoformat()}.zip",
    )
