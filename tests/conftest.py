"""Shared fixtures: a fresh install in a temporary folder for every test, an
admin, two editors, and helpers that add vehicles, records and reminders
through the API the page uses."""

import importlib
import io
import json
import os
import sqlite3
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
PASSWORD = "secret"


def load_app(monkeypatch, data_dir: Path, secret_key="test-secret"):
    """A fresh import of the app against data_dir, the way a container starts
    it: environment first, then `import app`. Every module of the app is
    imported again, so nothing carries over from another test. A secret_key of
    None leaves SECRET_KEY unset."""
    monkeypatch.setenv("DATABASE_PATH", str(data_dir / "garage_logbook.db"))
    monkeypatch.setenv("UPLOAD_FOLDER", str(data_dir / "uploads"))
    if secret_key is None:
        monkeypatch.delenv("SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("SECRET_KEY", secret_key)
    for name in list(sys.modules):
        if name in ("app", "garage") or name.startswith("garage."):
            del sys.modules[name]
    return importlib.import_module("app")


@pytest.fixture
def garage(monkeypatch, tmp_path):
    """The app module, freshly imported against tmp_path."""
    return load_app(monkeypatch, tmp_path)


@pytest.fixture
def app(garage):
    return garage.app


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path


def login(app, username, password=PASSWORD):
    client = app.test_client()
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.get_json()
    return client


def make_user(admin, username, role="editor", **fields):
    r = admin.post("/api/users", json={"username": username, "password": PASSWORD, "role": role, **fields})
    assert r.status_code == 201, r.get_json()
    return r.get_json()


@pytest.fixture
def admin(app):
    return login(app, "admin", "admin")


@pytest.fixture
def editor(app, admin):
    make_user(admin, "ed", display_name="Ed")
    return login(app, "ed")


@pytest.fixture
def other(app, admin):
    """A second editor, whose vehicles the first must never reach."""
    make_user(admin, "bob", display_name="Bob")
    return login(app, "bob")


@pytest.fixture
def anon(app):
    return app.test_client()


# ———— data ————


def png(color="red"):
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), color).save(buf, "PNG")
    return buf.getvalue()


PDF = b"%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"


def upload(data, name):
    return (io.BytesIO(data), name)


def add_car(client, year=2015, make="Mazda", model="MX-5", **fields):
    r = client.post("/api/cars", data={"year": str(year), "make": make, "model": model, **fields})
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def add_record(client, cid, title="Oil change", **fields):
    form = {"title": title, "maintenance_type": "Maintenance", "service_date": "2024-03-01", **fields}
    for key in ("parts", "links"):
        if key in form and not isinstance(form[key], str):
            form[key] = json.dumps(form[key])
    r = client.post(f"/api/cars/{cid}/maintenance", data=form)
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def add_reminder(client, cid, title="Oil change", **fields):
    body = {"title": title, "interval_type": "miles", "interval_miles": 5000, **fields}
    r = client.post(f"/api/cars/{cid}/reminders", json=body)
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def error(r):
    return (r.get_json() or {}).get("error")


def db():
    """A direct connection to the test install's database."""
    conn = sqlite3.connect(os.environ["DATABASE_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def sql(query, *args):
    """Run one statement against the test install's database and commit."""
    conn = db()
    rows = [dict(r) for r in conn.execute(query, args).fetchall()]
    conn.commit()
    conn.close()
    return rows
