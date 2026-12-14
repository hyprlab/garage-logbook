"""Restoring a backup: checked, unpacked beside the live data, then swapped in.
It runs in a background thread and leaves its result in a status file the
page reads (restore_upload.py receives the backup)."""

import json
import os
import secrets
import shutil
import sqlite3
import time
import zipfile

from flask import current_app

from .backup import BACKUP_DB_NAME, BACKUP_FILE_RE, BACKUP_FOLDERS, version_tuple
from .db import data_dir, fcntl, get_db
from .schema import init_db
from .turnstile import turnstile_set_on

RESTORE_KEEP = 24 * 3600  # abandoned uploads and old results go after a day
SPARE_DISK = 64 * 1024**2
NOT_A_BACKUP = "This file is not a Garage Logbook backup."
BUSY = "Another restore is running. Try again when it has finished."


class RestoreError(Exception):
    pass


def restore_paths(rid):
    base = os.path.join(data_dir(), f".restore-{rid}")
    return base, base + ".json"  # the work folder, and the status the page reads


def restore_status(rid, **status):
    _, path = restore_paths(rid)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(status, fh)
    os.replace(tmp, path)


def restore_read_status(rid):
    try:
        with open(restore_paths(rid)[1]) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def restore_cleanup():
    folder = data_dir()
    for name in os.listdir(folder):
        if not name.startswith(".restore-"):
            continue
        path = os.path.join(folder, name)
        try:
            if time.time() - os.path.getmtime(path) < RESTORE_KEEP:
                continue
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
            else:
                os.remove(path)
        except OSError:
            pass


def check_backup_db(path):
    """An error message, or None when the file is a Garage Logbook database
    that is intact and has an admin to sign in with."""
    try:
        c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                return "The database in this backup is damaged."
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"users", "cars", "maintenance"} <= tables:
                return "This backup does not hold a Garage Logbook database."
            if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
                return "This backup has no admin user to sign in with."
        finally:
            c.close()
    except sqlite3.DatabaseError:
        return "The database in this backup could not be read."
    return None


def read_manifest(z, names):
    """The backup's manifest, once the zip is known to be a backup this
    install can take."""
    if "manifest.json" not in names or BACKUP_DB_NAME not in names:
        raise RestoreError(NOT_A_BACKUP)
    try:
        manifest = json.loads(z.read("manifest.json"))
    except ValueError:
        manifest = {}
    if not isinstance(manifest, dict) or manifest.get("app") != "garage-logbook":
        raise RestoreError(NOT_A_BACKUP)
    ours = current_app.config["APP_VERSION"]
    theirs = version_tuple(manifest.get("version"))
    if theirs is None:
        raise RestoreError("This backup does not say which version made it.")
    if theirs > version_tuple(ours):
        raise RestoreError(
            f"This backup is from Garage Logbook {manifest['version']}, newer than this install ({ours})."
            " Update this install first."
        )
    return manifest


def unpack(z, entries, work):
    """Unpack beside the live data. Names were checked already, and each is
    written to a path built here, never to the name in the zip. Returns the
    database's path and the folder holding the uploads."""
    db_new = os.path.join(work, BACKUP_DB_NAME)
    with z.open(BACKUP_DB_NAME) as src, open(db_new, "wb") as dst:
        shutil.copyfileobj(src, dst)
    err = check_backup_db(db_new)
    if err:
        raise RestoreError(err)
    staged = os.path.join(work, "uploads")
    for sub in BACKUP_FOLDERS:
        os.makedirs(os.path.join(staged, sub))
    for i in entries:
        m = BACKUP_FILE_RE.match(i.filename)
        if not m:
            continue
        with z.open(i) as src, open(os.path.join(staged, m.group(1), m.group(2)), "wb") as dst:
            shutil.copyfileobj(src, dst)
    return db_new, staged


def open_backup(zpath, work):
    """Check the backup at zpath and unpack it into work: (manifest, database, uploads)."""
    if not zipfile.is_zipfile(zpath):
        raise RestoreError(NOT_A_BACKUP)
    with zipfile.ZipFile(zpath) as z:
        entries = [i for i in z.infolist() if not i.is_dir()]
        names = {i.filename for i in entries}
        manifest = read_manifest(z, names)
        bad = [n for n in names if n not in ("manifest.json", BACKUP_DB_NAME) and not BACKUP_FILE_RE.match(n)]
        if bad:
            raise RestoreError(f"This backup holds a file it should not: {bad[0][:120]}")
        if sum(i.file_size for i in entries) > shutil.disk_usage(data_dir()).free - SPARE_DISK:
            raise RestoreError("There is not enough free disk space to restore this backup.")
        return (manifest, *unpack(z, entries, work))


def swap_in(db_new, staged, work):
    # The database: copied page by page into the live one under SQLite's
    # locks, so requests in other workers wait rather than read a torn file.
    src, live = sqlite3.connect(db_new), get_db()
    try:
        src.backup(live)
    except sqlite3.Error as e:
        raise RestoreError(f"The database could not be restored: {e}") from e
    finally:
        src.close()
        live.close()
    # Photos and receipts: each folder swapped for the backup's.
    uploads = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(uploads, exist_ok=True)
    for sub in BACKUP_FOLDERS:
        cur, old = os.path.join(uploads, sub), os.path.join(work, f"old-{sub}")
        if os.path.exists(cur):
            os.replace(cur, old)
        os.replace(os.path.join(staged, sub), cur)


def restore_from_zip(zpath, work):
    """Replace this install with the backup at zpath. Raises RestoreError with
    a message for the person restoring; returns the backup's manifest."""
    manifest, db_new, staged = open_backup(zpath, work)
    os.remove(zpath)
    swap_in(db_new, staged, work)
    init_db()  # brings a backup from an older version up to this one
    conn = get_db()
    conn.execute(
        "INSERT OR REPLACE INTO app_meta (key,value) VALUES ('session_epoch',?)", (secrets.token_hex(16),)
    )
    # The backup's sign-in check may be for another domain, where its site key
    # would stop everyone signing in. Its keys stay, to turn on again in Settings.
    turnstile_set_on(conn, False)
    conn.commit()
    conn.close()
    return manifest


def restore_and_report(rid, work):
    try:
        manifest = restore_from_zip(os.path.join(work, "backup.zip"), work)
        restore_status(rid, state="done", version=manifest.get("version"), created=manifest.get("created"))
    except RestoreError as e:
        restore_status(rid, state="failed", error=str(e))
    except Exception as e:
        print(f"Restore {rid} failed: {e!r}")
        restore_status(
            rid, state="failed", error="The backup could not be restored. The server log has the details."
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_restore(app, rid):
    """In a background thread: one restore at a time, its result left in the
    status file for the page to read."""
    with app.app_context():
        work, _ = restore_paths(rid)
        with open(os.path.join(os.path.dirname(work), ".restore.lock"), "w") as lock:
            if fcntl is not None:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    restore_status(rid, state="failed", error=BUSY)
                    return
            restore_and_report(rid, work)
