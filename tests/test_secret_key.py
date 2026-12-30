"""The key that signs the sessions (GHSA-c5f2-7457-r75p): a cookie signed with
a key the repository has published never signs anyone in, and an install
without a key of its own generates one and keeps it."""

import hashlib
import os
import stat
import subprocess
import sys

import pytest
from conftest import ROOT, load_app, login
from flask import Flask
from flask.sessions import SecureCookieSessionInterface

from garage.secret_key import PUBLISHED_KEYS

PUBLISHED = sorted(PUBLISHED_KEYS)
PLACEHOLDER = "CHANGE-ME-replace-with-a-random-string"  # .env.example, up to 1.9.0


def forged_client(app, key):
    """A browser holding a cookie for the first admin, signed with key."""
    signer = Flask("forger")
    signer.secret_key = key
    value = SecureCookieSessionInterface().get_signing_serializer(signer).dumps({"user_id": 1, "epoch": None})
    client = app.test_client()
    client.set_cookie("garage_session_" + hashlib.blake2b(key.encode(), digest_size=4).hexdigest(), value)
    client.set_cookie(app.config["SESSION_COOKIE_NAME"], value)
    return client


def key_file(data_dir):
    return data_dir / ".secret_key"


def test_the_forgery_works_with_the_real_key(app):
    """Or the refusals below would prove nothing."""
    assert forged_client(app, "test-secret").get("/api/users").status_code == 200


@pytest.mark.parametrize("configured", [None, "", "  ", *PUBLISHED])
def test_a_published_key_signs_nobody_in(monkeypatch, tmp_path, configured):
    app = load_app(monkeypatch, tmp_path, configured).app
    for key in PUBLISHED:
        assert forged_client(app, key).get("/api/users").status_code == 401
    assert app.config["SECRET_KEY"] == key_file(tmp_path).read_text()
    assert len(app.config["SECRET_KEY"]) == 64


def test_the_reported_keys_are_known():
    assert {
        "change-me-in-docker-compose",
        "change-this-to-a-random-secret-key-in-production",
        PLACEHOLDER,
    } <= PUBLISHED_KEYS


def test_a_placeholder_with_stray_spaces_is_still_one(monkeypatch, tmp_path):
    app = load_app(monkeypatch, tmp_path, f" {PLACEHOLDER} ").app
    assert app.config["SECRET_KEY"] == key_file(tmp_path).read_text()


def test_a_key_of_ones_own_is_kept(app, data_dir):
    assert app.config["SECRET_KEY"] == "test-secret"
    assert not key_file(data_dir).exists()


def test_a_restart_keeps_everyone_signed_in(monkeypatch, tmp_path):
    first = load_app(monkeypatch, tmp_path, None).app
    cookie = login(first, "admin", "admin").get_cookie(first.config["SESSION_COOKIE_NAME"])
    second = load_app(monkeypatch, tmp_path, None).app
    client = second.test_client()
    client.set_cookie(cookie.key, cookie.value)
    assert client.get("/api/auth/me").status_code == 200


def test_each_install_has_its_own_key(monkeypatch, tmp_path):
    keys = {load_app(monkeypatch, tmp_path / n, None).app.config["SECRET_KEY"] for n in ("a", "b")}
    assert len(keys) == 2


def test_only_the_owner_can_read_the_key(monkeypatch, tmp_path):
    load_app(monkeypatch, tmp_path, None)
    assert stat.S_IMODE(key_file(tmp_path).stat().st_mode) == 0o600


def test_an_empty_key_file_is_replaced(monkeypatch, tmp_path):
    key_file(tmp_path).touch()
    assert len(load_app(monkeypatch, tmp_path, None).app.config["SECRET_KEY"]) == 64


@pytest.mark.parametrize(("configured", "warned"), [(PLACEHOLDER, True), (None, False), ("my-own", False)])
def test_only_a_placeholder_is_warned_about(monkeypatch, tmp_path, caplog, configured, warned):
    load_app(monkeypatch, tmp_path, configured)
    assert ("SECRET_KEY is a placeholder" in caplog.text) is warned


def test_workers_starting_together_agree_on_the_key(tmp_path):
    env = {**os.environ, "DATABASE_PATH": str(tmp_path / "garage_logbook.db"), "SECRET_KEY": ""}
    script = "from garage.secret_key import generated_key; print(generated_key())"
    workers = [
        subprocess.Popen([sys.executable, "-c", script], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True)
        for _ in range(8)
    ]
    keys = {w.communicate(timeout=60)[0].strip() for w in workers}
    assert keys == {key_file(tmp_path).read_text()}


def test_neither_the_image_nor_the_template_carries_a_key():
    assert "SECRET_KEY" not in (ROOT / "Dockerfile").read_text()
    assert "SECRET_KEY=\n" in (ROOT / ".env.example").read_text()
