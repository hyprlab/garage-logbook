"""Cloudflare Turnstile on the sign-in page, set up by an admin in Settings and
kept in app_meta. It turns on only after a check made with the keys passes,
so a wrong key cannot lock everyone out. `flask --app app turnstile-off`
turns it off from the server if the keys stop working."""

import json
import re
import urllib.parse
import urllib.request

from flask import Blueprint, jsonify, request

from .auth import role_required
from .db import get_db
from .web import fail

bp = Blueprint("turnstile", __name__, cli_group=None)

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
TURNSTILE_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{10,100}$")
NOT_PASSED = "The sign-in check did not pass. Try again."


def turnstile_config(conn):
    rows = dict(
        conn.execute(
            "SELECT key,value FROM app_meta WHERE key IN ('turnstile_site_key','turnstile_secret_key','turnstile_on')"
        ).fetchall()
    )
    site, secret = rows.get("turnstile_site_key") or "", rows.get("turnstile_secret_key") or ""
    return {
        "site_key": site,
        "secret_key": secret,
        "on": rows.get("turnstile_on") == "1" and bool(site and secret),
    }


def turnstile_set_on(conn, on):
    conn.execute(
        "INSERT OR REPLACE INTO app_meta (key,value) VALUES ('turnstile_on',?)", ("1" if on else "0",)
    )


@bp.cli.command("turnstile-off")
def turnstile_off_command():
    """Turn off the sign-in check, for when its keys no longer work."""
    conn = get_db()
    turnstile_set_on(conn, False)
    conn.commit()
    conn.close()
    print("Turnstile is off. Sign in, then set it up again in Settings, Sign-in protection.")


def siteverify(token, secret):
    """Cloudflare's answer about a token, as a dict."""
    # Behind Cloudflare the visitor's address arrives in CF-Connecting-IP; it
    # is only a hint to Cloudflare, so a forged one does no harm.
    ip = request.headers.get("CF-Connecting-IP") or request.remote_addr or ""
    body = urllib.parse.urlencode({"secret": secret, "response": token, "remoteip": ip}).encode()
    with urllib.request.urlopen(urllib.request.Request(TURNSTILE_VERIFY_URL, data=body), timeout=10) as r:
        return json.load(r)


def turnstile_check(token, secret, action="login"):
    """None when Cloudflare confirms a Turnstile token, else the message to
    show. Each token passes once, so the page asks for a new one after every
    attempt."""
    token = str(token or "")
    if not token or len(token) > 2048:
        return "Complete the check above Sign in, then try again."
    try:
        result = siteverify(token, secret)
    except Exception as e:
        print(f"Turnstile verification failed: {e!r}")
        return "The sign-in check could not be confirmed with Cloudflare. Try again in a moment."
    if not result.get("success"):
        codes = result.get("error-codes") or []
        return "Cloudflare did not accept the secret key." if "invalid-input-secret" in codes else NOT_PASSED
    if result.get("action") and result["action"] != action:
        return NOT_PASSED
    return None


def turnstile_out(ts):
    # The secret key never leaves the server.
    return jsonify({"on": ts["on"], "site_key": ts["site_key"], "has_secret": bool(ts["secret_key"])})


@bp.route("/api/settings/turnstile", methods=["GET"])
@role_required("admin")
def get_turnstile():
    conn = get_db()
    ts = turnstile_config(conn)
    conn.close()
    return turnstile_out(ts)


@bp.route("/api/settings/turnstile", methods=["PUT"])
@role_required("admin")
def put_turnstile():
    """Save the keys and turn the check on, once a check made in Settings with
    those keys has passed. A blank secret keeps the saved one."""
    d = request.get_json(silent=True) or {}
    site, secret = str(d.get("site_key") or "").strip(), str(d.get("secret_key") or "").strip()
    conn = get_db()
    if not secret:
        secret = turnstile_config(conn)["secret_key"]
    if not TURNSTILE_KEY_RE.match(site):
        fail("Enter the site key from the Cloudflare dashboard.")
    if not TURNSTILE_KEY_RE.match(secret):
        fail("Enter the secret key from the Cloudflare dashboard.")
    if not d.get("token"):
        fail("Complete the check first.")
    err = turnstile_check(d.get("token"), secret, action="settings")
    if err:
        keys_wrong = "secret key" in err or "Cloudflare" in err
        fail(err if keys_wrong else "The check did not pass with these keys. Check them and try again.")
    conn.executemany(
        "INSERT OR REPLACE INTO app_meta (key,value) VALUES (?,?)",
        [("turnstile_site_key", site), ("turnstile_secret_key", secret)],
    )
    turnstile_set_on(conn, True)
    conn.commit()
    conn.close()
    return jsonify({"on": True, "site_key": site, "has_secret": True})


@bp.route("/api/settings/turnstile", methods=["DELETE"])
@role_required("admin")
def delete_turnstile():
    """Turn the check off. With forget, the keys go too."""
    conn = get_db()
    turnstile_set_on(conn, False)
    if request.args.get("forget") == "1":
        conn.execute("DELETE FROM app_meta WHERE key IN ('turnstile_site_key','turnstile_secret_key')")
    conn.commit()
    ts = turnstile_config(conn)
    conn.close()
    return turnstile_out(ts)
