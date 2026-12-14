"""The two pages, the version, and the sign-in API behind the login page."""

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session, url_for

from .auth import get_user_perms, hash_password, login_required, session_epoch, verify_password
from .db import get_db
from .turnstile import turnstile_check, turnstile_config
from .units import CURRENCIES, saved_settings
from .web import fail

bp = Blueprint("pages", __name__)


def version():
    return current_app.config["APP_VERSION"]


@bp.route("/login")
def login_page():
    if g.user:
        return redirect(url_for("pages.index"))
    conn = get_db()
    ts = turnstile_config(conn)
    conn.close()
    return render_template(
        "login.html", version=version(), turnstile_site_key=ts["site_key"] if ts["on"] else ""
    )


@bp.route("/")
@login_required
def index():
    perms = get_user_perms(g.user)
    # The saved theme, so the page paints in it before the settings load.
    conn = get_db()
    theme = saved_settings(conn, g.user["id"]).get("theme", "dark")
    conn.close()
    if theme not in ("dark", "light", "system"):
        theme = "dark"
    return render_template(
        "index.html", user=g.user, version=version(), perms=perms, theme_pref=theme, currencies=CURRENCIES
    )


@bp.route("/api/version")
def api_version():
    return jsonify({"version": version()})


@bp.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    u, p = data.get("username", "").strip(), data.get("password", "")
    if not u or not p:
        fail("Username and password required")
    conn = get_db()
    ts = turnstile_config(conn)
    if ts["on"]:  # before the password, so it also slows guessing
        err = turnstile_check(data.get("turnstile"), ts["secret_key"])
        if err:
            fail(err, turnstile=True)
    user = conn.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
    conn.close()
    if not user or not verify_password(p, user["password"]):
        fail("Invalid credentials", 401)
    session.clear()
    session["user_id"] = user["id"]
    session.permanent = True
    ep = get_db()
    session["epoch"] = session_epoch(ep)
    ep.close()
    return jsonify(
        {
            "id": user["id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
            "must_change_password": bool(dict(user).get("must_change_password", 0)),
        }
    )


@bp.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"success": True})


@bp.route("/api/auth/me")
@login_required
def api_me():
    perms = get_user_perms(g.user)
    return jsonify({**g.user, "effective_permissions": perms})


@bp.route("/api/auth/change-password", methods=["POST"])
@login_required
def api_change_password():
    data = request.get_json() or {}
    cur, new = data.get("current_password", ""), data.get("new_password", "")
    if not cur or not new:
        fail("Both passwords required")
    if len(new) < 4:
        fail("Min 4 characters")
    conn = get_db()
    u = conn.execute("SELECT password FROM users WHERE id=?", (g.user["id"],)).fetchone()
    if not verify_password(cur, u["password"]):
        fail("Current password incorrect", 401)
    conn.execute(
        "UPDATE users SET password=?, must_change_password=0 WHERE id=?", (hash_password(new), g.user["id"])
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True})
