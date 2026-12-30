"""Who is signed in and what they may do: passwords, sessions, roles, the
per-editor permissions, and the rule that a vehicle and everything on it
belongs to its owner, the users an admin shares it with, and admins."""

import hashlib
import json
import secrets
from functools import wraps

from flask import g, jsonify, redirect, request, session, url_for

from .db import get_db
from .web import fail

ROLES = {"admin", "editor"}

# Default editor permissions
DEFAULT_PERMS = {
    "can_add_cars": True,
    "can_edit_cars": True,
    "can_delete_cars": True,
    "can_add_records": True,
    "can_edit_records": True,
    "can_delete_records": True,
    "can_import": False,
    "can_export": True,
    "can_edit_shared_cars": False,
}


def hash_password(pw, salt=None):
    if not salt:
        salt = secrets.token_hex(16)
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), 260000).hex()}"


def verify_password(pw, stored):
    return hash_password(pw, stored.split("$", 1)[0]) == stored


def get_user_perms(user):
    """Get effective permissions for a user."""
    if user["role"] == "admin":
        return {k: True for k in DEFAULT_PERMS}
    try:
        perms = json.loads(user.get("permissions", "{}") or "{}")
        return {k: perms.get(k, v) for k, v in DEFAULT_PERMS.items()}
    except Exception:
        return dict(DEFAULT_PERMS)


def session_epoch(conn):
    """Changes at every restore, which signs out every session made before it."""
    row = conn.execute("SELECT value FROM app_meta WHERE key='session_epoch'").fetchone()
    return row["value"] if row else None


def load_user():
    """Before each request: g.user is the signed-in user, or None."""
    g.user = None
    uid = session.get("user_id")
    if uid:
        conn = get_db()
        if session.get("epoch") != session_epoch(conn):  # signed in before a restore
            conn.close()
            session.clear()
            return
        u = conn.execute(
            "SELECT id,username,display_name,role,permissions,must_change_password FROM users WHERE id=?",
            (uid,),
        ).fetchone()
        conn.close()
        if u:
            g.user = dict(u)


def login_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if not g.user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("pages.login_page"))
        return f(*a, **kw)

    return dec


def role_required(*roles):
    def decorator(f):
        @wraps(f)
        @login_required
        def dec(*a, **kw):
            if g.user["role"] not in roles:
                return jsonify({"error": "Insufficient permissions"}), 403
            return f(*a, **kw)

        return dec

    return decorator


def perm_required(perm):
    """Check a specific granular permission."""

    def decorator(f):
        @wraps(f)
        @login_required
        def dec(*a, **kw):
            perms = get_user_perms(g.user)
            if not perms.get(perm, False):
                return jsonify({"error": "Permission denied"}), 403
            return f(*a, **kw)

        return dec

    return decorator


def visible_cars(user, alias="c"):
    """(SQL condition on the cars table under alias, its arguments): the
    vehicles user can reach. An admin reaches every one."""
    if user["role"] == "admin":
        return "1=1", ()
    shared = "SELECT car_id FROM car_access WHERE user_id=?"
    return f"({alias}.user_id=? OR {alias}.id IN ({shared}))", (user["id"], user["id"])


def can_access_car(conn, cid, user):
    """The vehicle, when user owns it, it is shared with them, or they are an
    admin; otherwise None."""
    where, args = visible_cars(user)
    return conn.execute(f"SELECT c.* FROM cars c WHERE c.id=? AND {where}", (cid, *args)).fetchone()


def car_rights(car, user):
    """What user may do to the vehicle itself: (edit, delete). Owners and
    admins both, within their permissions; a user it is shared with may only
    edit it, and only with the permission to edit shared vehicles."""
    perms = get_user_perms(user)
    if user["role"] == "admin" or car["user_id"] == user["id"]:
        return perms["can_edit_cars"], perms["can_delete_cars"]
    return perms["can_edit_cars"] and perms["can_edit_shared_cars"], False


def car_or_404(conn, cid):
    """The vehicle, when the signed-in user may reach it; otherwise the
    request ends with 404, as if it did not exist."""
    car = can_access_car(conn, cid, g.user)
    if not car:
        fail("Not found", 404)
    return car


def row_or_404(conn, query, key):
    """A record or reminder (query selects it, with its car_id, by key), when
    the signed-in user may reach its vehicle; otherwise 404."""
    row = conn.execute(query, (key,)).fetchone()
    if not row or not can_access_car(conn, row["car_id"], g.user):
        fail("Not found", 404)
    return row
