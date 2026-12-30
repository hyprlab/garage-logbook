"""Cloudflare Turnstile on the sign-in page: set up by an admin, checked at
sign-in, turned off from the server with `flask --app app turnstile-off`.
Cloudflare itself is replaced by a stand-in that answers as told."""

import io
import json
import urllib.parse
import urllib.request

import pytest
from conftest import error

SITE, SECRET = "0x4AAAAAAAsitekey", "0x4AAAAAAAsecretkey"
URL = "/api/settings/turnstile"


@pytest.fixture
def cloudflare(monkeypatch):
    """Answers every siteverify call with .answer; records what was sent."""

    class Fake:
        answer = {"success": True, "action": "settings"}
        sent = []

    def urlopen(req, timeout=None):
        Fake.sent.append(dict(urllib.parse.parse_qsl(req.data.decode())))
        if isinstance(Fake.answer, Exception):
            raise Fake.answer
        return io.BytesIO(json.dumps(Fake.answer).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return Fake


def turn_on(admin):
    r = admin.put(URL, json={"site_key": SITE, "secret_key": SECRET, "token": "tok"})
    assert r.status_code == 200, r.get_json()
    return r.get_json()


def test_only_admins_reach_the_settings(anon, editor):
    assert anon.get(URL).status_code == 401
    r = editor.get(URL)
    assert (r.status_code, error(r)) == (403, "Insufficient permissions")


def test_off_by_default(admin):
    assert admin.get(URL).get_json() == {"on": False, "site_key": "", "has_secret": False}


def test_put_checks_the_keys_and_token(admin, cloudflare):
    r = admin.put(URL, json={"site_key": "short", "secret_key": SECRET, "token": "t"})
    assert error(r) == "Enter the site key from the Cloudflare dashboard."
    r = admin.put(URL, json={"site_key": SITE, "secret_key": "bad key!", "token": "t"})
    assert error(r) == "Enter the secret key from the Cloudflare dashboard."
    r = admin.put(URL, json={"site_key": SITE, "secret_key": SECRET})
    assert (r.status_code, error(r)) == (400, "Complete the check first.")
    assert cloudflare.sent == []


def test_put_turns_it_on_once_the_check_passes(admin, anon, cloudflare):
    assert turn_on(admin) == {"on": True, "site_key": SITE, "has_secret": True}
    assert cloudflare.sent[0]["secret"] == SECRET
    assert cloudflare.sent[0]["response"] == "tok"
    assert admin.get(URL).get_json() == {"on": True, "site_key": SITE, "has_secret": True}
    assert SITE in anon.get("/login").get_data(as_text=True)


def test_put_keeps_the_saved_secret_when_blank(admin, cloudflare):
    turn_on(admin)
    r = admin.put(URL, json={"site_key": SITE, "secret_key": "", "token": "tok"})
    assert r.status_code == 200
    assert cloudflare.sent[-1]["secret"] == SECRET


@pytest.mark.parametrize(
    "answer, message",
    [
        (
            {"success": False, "error-codes": ["invalid-input-secret"]},
            "Cloudflare did not accept the secret key.",
        ),
        ({"success": False}, "The check did not pass with these keys. Check them and try again."),
        (
            {"success": True, "action": "login"},
            "The check did not pass with these keys. Check them and try again.",
        ),
        (OSError("down"), "The sign-in check could not be confirmed with Cloudflare. Try again in a moment."),
    ],
)
def test_put_refuses_a_failed_check(admin, cloudflare, answer, message):
    cloudflare.answer = answer
    r = admin.put(URL, json={"site_key": SITE, "secret_key": SECRET, "token": "tok"})
    assert (r.status_code, error(r)) == (400, message)
    assert admin.get(URL).get_json()["on"] is False


def test_sign_in_needs_the_check_when_on(admin, anon, cloudflare):
    turn_on(admin)
    r = anon.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert r.status_code == 400
    assert r.get_json() == {"error": "Complete the check above Sign in, then try again.", "turnstile": True}
    cloudflare.answer = {"success": True, "action": "settings"}
    r = anon.post("/api/auth/login", json={"username": "admin", "password": "admin", "turnstile": "t"})
    assert error(r) == "The sign-in check did not pass. Try again."
    cloudflare.answer = {"success": True, "action": "login"}
    r = anon.post("/api/auth/login", json={"username": "admin", "password": "admin", "turnstile": "t"})
    assert r.status_code == 200


def test_sign_in_check_comes_before_the_password(admin, anon, cloudflare):
    turn_on(admin)
    cloudflare.answer = {"success": False}
    r = anon.post("/api/auth/login", json={"username": "admin", "password": "wrong", "turnstile": "t"})
    assert (r.status_code, error(r)) == (400, "The sign-in check did not pass. Try again.")


def test_delete_turns_it_off_and_forget_drops_the_keys(admin, cloudflare):
    turn_on(admin)
    assert admin.delete(URL).get_json() == {"on": False, "site_key": SITE, "has_secret": True}
    turn_on(admin)
    assert admin.delete(URL + "?forget=1").get_json() == {"on": False, "site_key": "", "has_secret": False}


def test_cli_turns_it_off(app, admin, cloudflare):
    turn_on(admin)
    result = app.test_cli_runner().invoke(args=["turnstile-off"])
    assert result.exit_code == 0
    assert "Turnstile is off." in result.output
    assert admin.get(URL).get_json()["on"] is False
