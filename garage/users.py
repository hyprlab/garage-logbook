"""User management, for admins."""

import json

from flask import Blueprint, g, jsonify

from .auth import ROLES, get_user_perms, hash_password, role_required
from .db import get_db
from .web import fail, json_body, text

bp = Blueprint("users", __name__)

USER_COLUMNS = "id,username,display_name,role,permissions,created_at"


def user_out(row):
    d = dict(row)
    d["effective_permissions"] = get_user_perms(d)
    return d


def is_last_admin(conn):
    return conn.execute("SELECT COUNT(*) as c FROM users WHERE role='admin'").fetchone()["c"] <= 1


def user_or_404(conn, uid):
    user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        fail("Not found", 404)
    return user


@bp.route("/api/users", methods=["GET"])
@role_required("admin")
def get_users():
    conn = get_db()
    users = conn.execute(f"SELECT {USER_COLUMNS} FROM users ORDER BY created_at").fetchall()
    conn.close()
    return jsonify([user_out(u) for u in users])


def permissions_in(data):
    """The permissions object sent, None when left out."""
    perms = data.get("permissions")
    if perms is not None and not isinstance(perms, dict):
        fail("permissions must be an object.")
    return perms


@bp.route("/api/users", methods=["POST"])
@role_required("admin")
def create_user():
    data = json_body()
    un, pw = text(data, "username").strip().lower(), text(data, "password")
    dn, role = text(data, "display_name").strip(), text(data, "role", "editor").strip()
    perms = permissions_in(data) or {}
    if not un or not pw:
        fail("Username and password required")
    if role not in ROLES:
        fail("Invalid role")
    if len(pw) < 4:
        fail("Min 4 chars")
    conn = get_db()
    if conn.execute("SELECT id FROM users WHERE username=?", (un,)).fetchone():
        fail("Username exists", 409)
    conn.execute(
        "INSERT INTO users (username,password,display_name,role,permissions) VALUES (?,?,?,?,?)",
        (un, hash_password(pw), dn or un, role, json.dumps(perms)),
    )
    conn.commit()
    u = conn.execute(f"SELECT {USER_COLUMNS} FROM users WHERE username=?", (un,)).fetchone()
    conn.close()
    return jsonify(user_out(u)), 201


@bp.route("/api/users/<int:uid>", methods=["PUT"])
@role_required("admin")
def update_user(uid):
    data = json_body()
    conn = get_db()
    user = user_or_404(conn, uid)
    dn = text(data, "display_name", user["display_name"]).strip()
    role = text(data, "role", user["role"]).strip()
    perms = permissions_in(data)
    npw = text(data, "password").strip()
    if role not in ROLES:
        fail("Invalid role")
    if user["role"] == "admin" and role != "admin" and is_last_admin(conn):
        fail("Cannot remove last admin")
    perm_str = json.dumps(perms) if perms is not None else user["permissions"]
    if npw:
        if len(npw) < 4:
            fail("Min 4 chars")
        conn.execute(
            "UPDATE users SET display_name=?,role=?,permissions=?,password=? WHERE id=?",
            (dn, role, perm_str, hash_password(npw), uid),
        )
    else:
        conn.execute(
            "UPDATE users SET display_name=?,role=?,permissions=? WHERE id=?", (dn, role, perm_str, uid)
        )
    conn.commit()
    u = conn.execute(f"SELECT {USER_COLUMNS} FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return jsonify(user_out(u))


@bp.route("/api/users/<int:uid>", methods=["DELETE"])
@role_required("admin")
def delete_user(uid):
    conn = get_db()
    user_or_404(conn, uid)
    # Only an admin gets here and never for their own account, so the last
    # admin can't be deleted: there is always the one asking.
    if uid == g.user["id"]:
        fail("Cannot delete yourself")
    conn.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})
