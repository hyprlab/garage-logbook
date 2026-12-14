"""The database the app makes at start, and the one it makes of an older
install's: the same tables, columns and keys before and after any rework of
the code. The expected schemas are in tests/schema/; WRITE_SCHEMA=1 rewrites
them from the code as it is."""

import hashlib
import os
from pathlib import Path

from conftest import add_record, load_app, login, png, sql, upload
from olddb import build_old_db, schema

EXPECTED = Path(__file__).parent / "schema"


def password_hash(password, salt="00112233445566778899aabbccddeeff"):
    """How the app has always stored a password, so an old install's still work."""
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 260000).hex()}"


def assert_schema(name, data_dir):
    got = schema(data_dir / "garage_logbook.db")
    path = EXPECTED / f"{name}.txt"
    if os.environ.get("WRITE_SCHEMA"):
        path.write_text("\n".join(got) + "\n")
    assert got == path.read_text().splitlines()


def test_fresh_schema(garage, data_dir):
    assert_schema("fresh", data_dir)


def test_starting_again_changes_nothing(monkeypatch, garage, admin, data_dir):
    vid = admin.post("/api/vendors", json={"name": "Napa"}).get_json()["id"]
    admin.delete(f"/api/vendors/{vid}")
    load_app(monkeypatch, data_dir)
    assert_schema("fresh", data_dir)
    assert [u["username"] for u in sql("SELECT username FROM users")] == ["admin"]
    assert sql("SELECT * FROM vendors") == []


def test_an_old_database_is_brought_up_to_date(monkeypatch, data_dir):
    build_old_db(data_dir / "garage_logbook.db", password_hash("secret"))
    load_app(monkeypatch, data_dir)
    assert_schema("migrated-once", data_dir)
    # Every gunicorn worker runs the migrations at start, one after another.
    garage = load_app(monkeypatch, data_dir)
    assert_schema("migrated", data_dir)
    users = sql("SELECT username, role, permissions, must_change_password FROM users ORDER BY id")
    assert users == [
        {"username": "boss", "role": "admin", "permissions": "{}", "must_change_password": 0},
        {"username": "watcher", "role": "editor", "permissions": "{}", "must_change_password": 0},
    ]
    assert {r["user_id"] for r in sql("SELECT user_id FROM cars")} == {1}
    assert sql("SELECT file_type FROM maintenance_images") == [{"file_type": "image"}]
    rem = sql("SELECT interval_type, interval_months, last_done_date, estimated_cost FROM service_reminders")
    assert rem == [
        {"interval_type": "miles", "interval_months": None, "last_done_date": None, "estimated_cost": None}
    ]
    extras = sql("SELECT labor, shipping, tax FROM maintenance WHERE id=1")
    assert extras == [{"labor": None, "shipping": None, "tax": None}]
    vendors = sql("SELECT user_id, name, match_key FROM vendors ORDER BY match_key")
    assert vendors == [
        {"user_id": 1, "name": "AutoZone", "match_key": "autozone"},
        {"user_id": 1, "name": "napa", "match_key": "napa"},
    ]
    assert sql("SELECT key FROM app_meta") == [{"key": "vendors_seeded"}]
    boss = login(garage.app, "boss")
    cars = boss.get("/api/cars").get_json()
    assert sorted(c["make"] for c in cars) == ["Honda", "Mazda"]
    honda = next(c for c in cars if c["make"] == "Honda")
    assert (honda["reminders"][0]["status"], honda["reminders"][0]["next_due_odometer"]) == ("ok", 10000)
    assert login(garage.app, "watcher").get("/api/cars").get_json() == []


def test_an_old_database_takes_parts_links_and_photos_at_once(monkeypatch, data_dir):
    """The Inspection step's rename left these tables pointing at its dropped
    temporary table; the repair step puts them back on the first start."""
    build_old_db(data_dir / "garage_logbook.db", password_hash("secret"))
    garage = load_app(monkeypatch, data_dir)
    assert not [r for r in schema(data_dir / "garage_logbook.db") if "_m_old" in r or "_maint_old" in r]
    boss = login(garage.app, "boss")
    cid = boss.get("/api/cars").get_json()[0]["id"]
    rec = add_record(boss, cid, parts=[{"name": "Filter", "cost": "9"}], links=[{"url": "https://a.io"}])
    assert [p["name"] for p in rec["parts"]] == ["Filter"]
    assert [lk["url"] for lk in rec["links"]] == ["https://a.io"]
    r = boss.post(f"/api/maintenance/{rec['id']}/images", data={"files": upload(png(), "a.png")})
    assert r.status_code == 201, r.get_json()
