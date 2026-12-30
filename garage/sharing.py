"""Owning and sharing vehicles, for admins: who owns a vehicle, and the
editors besides its owner who reach it and log its service. Sharing is set
from either side: a vehicle's users, or a user's vehicles. Admins reach every
vehicle already, so they are not listed."""

from flask import Blueprint, jsonify, request

from .auth import car_or_404, role_required
from .db import get_db
from .users import user_or_404
from .web import fail, json_body

bp = Blueprint("sharing", __name__)


def ids_sent(key, allowed):
    """The ids the request body lists under key, each one of allowed."""
    ids = json_body().get(key)
    if not isinstance(ids, list) or not all(type(i) is int for i in ids):
        fail(f"{key} must be a list of ids.")
    if not set(ids) <= allowed:
        fail("That cannot be shared there.")
    return set(ids)


def replace_access(conn, column, key, ids):
    """Make the car_access rows whose column is key exactly one per id. The
    caller commits."""
    other = "user_id" if column == "car_id" else "car_id"
    conn.execute(f"DELETE FROM car_access WHERE {column}=?", (key,))
    conn.executemany(f"INSERT INTO car_access ({column},{other}) VALUES (?,?)", [(key, i) for i in ids])


def shared(conn, column, key):
    """The ids on the other side of the car_access rows whose column is key."""
    other = "user_id" if column == "car_id" else "car_id"
    return sorted(r[0] for r in conn.execute(f"SELECT {other} FROM car_access WHERE {column}=?", (key,)))


def editors_for(conn, car):
    """The editors a vehicle can be shared with: all but its owner."""
    return conn.execute(
        "SELECT id, username, display_name FROM users WHERE role='editor' AND id!=?"
        " ORDER BY COALESCE(display_name, username) COLLATE NOCASE",
        (car["user_id"],),
    ).fetchall()


def cars_for(conn, uid):
    """The vehicles a user can be given: all but their own."""
    return conn.execute(
        "SELECT c.id, c.year, c.make, c.model, u.display_name AS owner_name"
        " FROM cars c JOIN users u ON c.user_id=u.id WHERE c.user_id!=?"
        " ORDER BY c.year, c.make COLLATE NOCASE, c.model COLLATE NOCASE",
        (uid,),
    ).fetchall()


def change_owner(conn, car):
    """Give the vehicle, records and all, to the owner_id sent, when one is;
    the vehicle as it now is. The previous owner keeps it only if they are
    among the users it is shared with."""
    owner = json_body().get("owner_id")
    if owner is None or owner == car["user_id"]:
        return car
    if type(owner) is not int or not conn.execute("SELECT 1 FROM users WHERE id=?", (owner,)).fetchone():
        fail("That user does not exist.")
    conn.execute("UPDATE cars SET user_id=? WHERE id=?", (owner, car["id"]))
    return conn.execute("SELECT * FROM cars WHERE id=?", (car["id"],)).fetchone()


@bp.route("/api/cars/<int:cid>/access", methods=["GET", "PUT"])
@role_required("admin")
def car_access(cid):
    """Its owner, every user who could own it, and who it is shared with. A
    PUT changes the owner first, so the share list is checked against the new
    one; a share list that fails leaves the owner unchanged too."""
    conn = get_db()
    car = car_or_404(conn, cid)
    if request.method == "PUT":
        car = change_owner(conn, car)
    owners = conn.execute(
        "SELECT id, username, display_name, role FROM users ORDER BY COALESCE(display_name, username) COLLATE NOCASE"
    ).fetchall()
    out = access_reply(conn, "car_id", cid, "user_ids", editors_for(conn, car))
    conn.close()
    return jsonify({**out, "owner_id": car["user_id"], "owners": [dict(u) for u in owners]})


@bp.route("/api/users/<int:uid>/vehicles", methods=["GET", "PUT"])
@role_required("admin")
def user_vehicles(uid):
    conn = get_db()
    user_or_404(conn, uid)
    out = access_reply(conn, "user_id", uid, "car_ids", cars_for(conn, uid))
    conn.close()
    return jsonify(out)


def access_reply(conn, column, key, ids_key, choices):
    """Save the ids sent on a PUT, then reply with the choices and which of
    them are shared."""
    if request.method == "PUT":
        replace_access(conn, column, key, ids_sent(ids_key, {r["id"] for r in choices}))
        conn.commit()
    return {"choices": [dict(r) for r in choices], ids_key: shared(conn, column, key)}
