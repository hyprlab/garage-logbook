"""Backups: one zip of the database and every upload. Restoring one arrives in
pieces, runs in the background, replaces everything and signs everyone out."""

import io
import json
import time
import zipfile
from datetime import date

import pytest
from conftest import add_car, add_record, error, login, png, sql, upload


def backup(client):
    r = client.get("/api/backup")
    assert r.status_code == 200, r.get_json()
    return r.data


def wait(client, rid):
    for _ in range(300):
        st = client.get(f"/api/backup/restore/{rid}").get_json()
        if st["state"] != "restoring":
            return st
        time.sleep(0.05)
    raise AssertionError("the restore did not finish")


def start(client, size):
    r = client.post("/api/backup/restore", json={"size": size})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["id"]


def restore(client, data, piece=None):
    """Send data the way the page does, then wait for the result."""
    rid = start(client, len(data))
    piece = piece or len(data)
    for offset in range(0, len(data), piece):
        r = client.put(f"/api/backup/restore/{rid}/chunk?offset={offset}", data=data[offset : offset + piece])
        assert r.get_json() == {"received": min(offset + piece, len(data))}
    r = client.post(f"/api/backup/restore/{rid}/finish")
    assert (r.status_code, r.get_json()) == (202, {"state": "restoring"})
    return wait(client.application.test_client(), rid)


def test_backup_is_for_admins(anon, editor):
    for path in ("/api/backup", "/api/backup/summary"):
        assert anon.get(path).status_code == 401
        assert editor.get(path).status_code == 403
    assert editor.post("/api/backup/restore", json={"size": 1}).status_code == 403


def test_summary(garage, admin, editor):
    cid = add_car(editor, image=upload(png(), "c.png"))["id"]
    add_record(editor, cid, gallery=upload(png(), "p.png"))
    s = admin.get("/api/backup/summary").get_json()
    assert (s["users"], s["vehicles"], s["records"], s["reminders"], s["files"]) == (2, 1, 1, 0, 2)
    assert s["version"] == garage.APP_VERSION and s["bytes"] > 0


def test_download(garage, admin):
    car = add_car(admin, image=upload(png(), "c.png"))
    r = admin.get("/api/backup")
    assert r.mimetype == "application/zip"
    want = f"garage-logbook-backup-{date.today().isoformat()}.zip"
    assert want in r.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(r.data)) as z:
        assert sorted(z.namelist()) == ["garage_logbook.db", "manifest.json", f"uploads/cars/{car['image']}"]
        manifest = json.loads(z.read("manifest.json"))
        assert (manifest["app"], manifest["version"]) == ("garage-logbook", garage.APP_VERSION)
        assert manifest["created"].endswith("+00:00")


def test_restore_replaces_everything_and_signs_everyone_out(garage, app, admin, data_dir):
    kept = add_car(admin, make="Kept", image=upload(png(), "k.png"))
    sql("INSERT INTO app_meta (key,value) VALUES ('turnstile_site_key','sitekey12345'),('turnstile_on','1')")
    sql("INSERT INTO app_meta (key,value) VALUES ('turnstile_secret_key','secretkey12345')")
    data = backup(admin)
    lost = add_car(admin, make="Lost", image=upload(png(), "l.png"))
    st = restore(admin, data, piece=len(data) // 3 + 1)
    assert (st["state"], st["version"]) == ("done", garage.APP_VERSION)
    assert st["created"]
    assert admin.get("/api/auth/me").status_code == 401
    fresh = login(app, "admin", "admin")
    assert [c["make"] for c in fresh.get("/api/cars").get_json()] == ["Kept"]
    assert (data_dir / "uploads" / "cars" / kept["image"]).is_file()
    assert not (data_dir / "uploads" / "cars" / lost["image"]).exists()
    assert fresh.get("/api/settings/turnstile").get_json() == {
        "on": False,
        "site_key": "sitekey12345",
        "has_secret": True,
    }
    assert not list(data_dir.glob(".restore-*/"))


def test_restore_from_an_older_version_migrates_it(app, admin, tmp_path):
    from olddb import build_old_db
    from test_schema import password_hash

    build_old_db(tmp_path / "old.db", password_hash("secret"))
    st = restore(admin, backup_zip(db=(tmp_path / "old.db").read_bytes(), version="0.1.0"))
    assert (st["state"], st["version"]) == ("done", "0.1.0")
    boss = login(app, "boss")
    assert len(boss.get("/api/cars").get_json()) == 2
    assert boss.post("/api/vendors", json={"name": "autozone"}).status_code == 200


def backup_zip(db=b"", version="1.0.0", manifest=None, extra=()):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("manifest.json", json.dumps(manifest or {"app": "garage-logbook", "version": version}))
        z.writestr("garage_logbook.db", db)
        for name in extra:
            z.writestr(name, b"x")
    return buf.getvalue()


def db_bytes(tmp_path, script):
    import sqlite3

    path = tmp_path / "made.db"
    conn = sqlite3.connect(path)
    conn.executescript(script)
    conn.close()
    return path.read_bytes()


TABLES = "CREATE TABLE users (id, role); CREATE TABLE cars (id); CREATE TABLE maintenance (id);"


@pytest.mark.parametrize(
    "make, message",
    [
        (lambda t: b"not a zip", "This file is not a Garage Logbook backup."),
        (
            lambda t: backup_zip(manifest={"app": "other", "version": "1.0.0"}),
            "This file is not a Garage Logbook backup.",
        ),
        (
            lambda t: backup_zip(manifest={"app": "garage-logbook"}),
            "This backup does not say which version made it.",
        ),
        (
            lambda t: backup_zip(version="99.0.0"),
            "This backup is from Garage Logbook 99.0.0, newer than this install",
        ),
        (lambda t: backup_zip(extra=["evil.sh"]), "This backup holds a file it should not: evil.sh"),
        (
            lambda t: backup_zip(extra=["uploads/cars/../x"]),
            "This backup holds a file it should not: uploads/cars/../x",
        ),
        (lambda t: backup_zip(db=b"garbage" * 200), "The database in this backup could not be read."),
        (
            lambda t: backup_zip(db=db_bytes(t, "CREATE TABLE x (a);")),
            "This backup does not hold a Garage Logbook database.",
        ),
        (lambda t: backup_zip(db=db_bytes(t, TABLES)), "This backup has no admin user to sign in with."),
    ],
)
def test_restore_refuses_a_bad_backup(admin, tmp_path, make, message):
    add_car(admin, make="Still here")
    st = restore(admin, make(tmp_path))
    assert st["state"] == "failed"
    assert st["error"].startswith(message)
    assert [c["make"] for c in admin.get("/api/cars").get_json()] == ["Still here"]


def test_a_zip_without_a_manifest_is_refused(admin):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("garage_logbook.db", b"")
    assert restore(admin, buf.getvalue())["error"] == "This file is not a Garage Logbook backup."


@pytest.mark.parametrize(
    "body, message",
    [
        ({}, "The backup file size is missing."),
        ({"size": "x"}, "The backup file size is missing."),
        ({"size": 0}, "The backup file is empty."),
        ({"size": 8 * 1024**3 + 1}, "This backup is too large to restore."),
    ],
)
def test_restore_start_checks_the_size(admin, body, message):
    r = admin.post("/api/backup/restore", json=body)
    assert (r.status_code, error(r)) == (400, message)


def test_restore_start_clears_old_uploads(admin, data_dir):
    import os

    stale = data_dir / ".restore-0123"
    stale.mkdir()
    os.utime(stale, (time.time() - 2 * 86400,) * 2)
    r = admin.post("/api/backup/restore", json={"size": 10})
    assert r.get_json()["chunk_size"] == 90 * 1024 * 1024
    assert not stale.exists()


def test_restore_pieces_are_checked(admin):
    rid = start(admin, 10)
    url = f"/api/backup/restore/{rid}/chunk"
    r = admin.put(url, data=b"x")
    assert (r.status_code, error(r)) == (400, "The piece has no offset.")
    assert admin.put(url + "?offset=0", data=b"12345").get_json() == {"received": 5}
    assert admin.put(url + "?offset=0", data=b"12345").get_json() == {"received": 5}
    r = admin.put(url + "?offset=7", data=b"1")
    assert (r.status_code, r.get_json()) == (409, {"error": "A piece arrived out of order.", "received": 5})
    r = admin.put(url + "?offset=5", data=b"123456")
    assert (r.status_code, error(r)) == (400, "The upload is larger than the backup file.")
    r = admin.post(f"/api/backup/restore/{rid}/finish")
    assert (r.status_code, r.get_json()) == (409, {"error": "The upload is not complete.", "received": 5})


def test_unknown_restores_are_not_found(admin, anon):
    for rid in ("nothex", "0" * 32):
        assert admin.put(f"/api/backup/restore/{rid}/chunk?offset=0", data=b"x").status_code in (404, 409)
        assert admin.post(f"/api/backup/restore/{rid}/finish").status_code in (404, 409)
        assert anon.get(f"/api/backup/restore/{rid}").status_code == 404
    r = admin.put(f"/api/backup/restore/{'0' * 32}/chunk?offset=0", data=b"x")
    assert (r.status_code, error(r)) == (409, "This upload is no longer open. Start the restore again.")
    assert error(admin.post("/api/backup/restore/nothex/finish")) == "Not found"


def test_progress_needs_no_session(admin, anon):
    rid = start(admin, 10)
    assert anon.get(f"/api/backup/restore/{rid}").get_json() == {"state": "uploading"}
