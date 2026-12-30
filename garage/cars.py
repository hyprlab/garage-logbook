"""Vehicles. Each belongs to one user, who sees it with the users an admin
shares it with; admins see every one, with its owner."""

from flask import Blueprint, g, jsonify, request

from .auth import car_or_404, car_rights, login_required, perm_required, visible_cars
from .db import get_db
from .reminder_rules import reminder_sort_key, reminder_status
from .uploads import remove_upload, save_upload
from .web import fail

bp = Blueprint("cars", __name__)


def read_year(raw):
    raw = str(raw).strip()
    if not raw.isdigit():
        fail("Year must be a whole number.")
    return int(raw)


def search_clause(prefix=""):
    """Year, make, model or VIN containing the search."""
    return "(" + " OR ".join(f"{prefix}{col} LIKE ?" for col in ("year", "make", "model", "vin")) + ")"


def find_cars(conn, q):
    """The vehicles the user sees, newest first, matching q when given."""
    where, args = visible_cars(g.user)
    like = (f"%{q}%",) * 4 if q else ()
    search = f" AND {search_clause('c.')}" if q else ""
    return conn.execute(
        "SELECT c.*, u.display_name AS owner_name FROM cars c JOIN users u ON c.user_id=u.id"
        f" WHERE {where}{search} ORDER BY c.created_at DESC",
        (*args, *like),
    ).fetchall()


def car_out(conn, car):
    """A vehicle as the API returns it: what the user may do to it, and its
    owner's name for an admin or when it is shared with the user."""
    c = dict(car)
    shared = g.user["role"] != "admin" and c["user_id"] != g.user["id"]
    if g.user["role"] == "admin" or shared:
        if "owner_name" not in c:
            owner = conn.execute("SELECT display_name FROM users WHERE id=?", (c["user_id"],)).fetchone()
            c["owner_name"] = owner["display_name"] if owner else None
    else:
        c.pop("owner_name", None)
    c["shared"] = shared
    c["can_edit"], c["can_delete"] = car_rights(c, g.user)
    return c


def car_card(conn, car):
    """A vehicle as its card shows it: record count, total cost, latest
    odometer, and its upcoming reminders."""
    c = car_out(conn, car)
    s = conn.execute(
        "SELECT COUNT(*) as count, COALESCE(SUM(cost),0) as total_cost, MAX(odometer) as max_odo"
        " FROM maintenance WHERE car_id=?",
        (c["id"],),
    ).fetchone()
    c["maintenance_count"], c["total_cost"], c["latest_odometer"] = s["count"], s["total_cost"], s["max_odo"]
    # Upcoming service reminders for the card: soonest first, skipping any
    # that have no baseline to count down from.
    rows = conn.execute("SELECT * FROM service_reminders WHERE car_id=?", (c["id"],)).fetchall()
    rems = [reminder_status(conn, r, s["max_odo"]) for r in rows]
    rems = [r for r in rems if r["status"] != "no_baseline"]
    rems.sort(key=reminder_sort_key)
    c["reminders"] = rems[:3]
    c["reminders_total"] = len(rems)
    c["reminders_due"] = sum(1 for r in rems if r["status"] in ("overdue", "due_soon"))
    return c


@bp.route("/api/cars", methods=["GET"])
@login_required
def get_cars():
    conn = get_db()
    result = [car_card(conn, car) for car in find_cars(conn, request.args.get("q", "").strip())]
    conn.close()
    return jsonify(result)


@bp.route("/api/cars", methods=["POST"])
@perm_required("can_add_cars")
def add_car():
    f = request.form
    year, make, model = f.get("year"), f.get("make", "").strip(), f.get("model", "").strip()
    vin, pd = f.get("vin", "").strip(), f.get("purchase_date", "").strip()
    if not year or not make or not model:
        fail("Year, make, model required")
    image = save_upload(request.files.get("image"), "cars") if "image" in request.files else None
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO cars (user_id,year,make,model,vin,image,purchase_date) VALUES (?,?,?,?,?,?,?)",
        (g.user["id"], read_year(year), make, model, vin or None, image, pd or None),
    )
    conn.commit()
    car = dict(conn.execute("SELECT * FROM cars WHERE id=?", (cur.lastrowid,)).fetchone())
    conn.close()
    return jsonify(car), 201


@bp.route("/api/cars/<int:cid>", methods=["GET"])
@login_required
def get_car(cid):
    conn = get_db()
    car = car_out(conn, car_or_404(conn, cid))
    conn.close()
    return jsonify(car)


@bp.route("/api/cars/<int:cid>", methods=["PUT"])
@perm_required("can_edit_cars")
def update_car(cid):
    conn = get_db()
    car = car_or_404(conn, cid)
    if not car_rights(car, g.user)[0]:
        fail("Permission denied", 403)
    f = request.form
    year, make, model = (
        f.get("year", car["year"]),
        f.get("make", car["make"]).strip(),
        f.get("model", car["model"]).strip(),
    )
    vin, pd = (
        f.get("vin", car["vin"] or "").strip(),
        f.get("purchase_date", car["purchase_date"] or "").strip(),
    )
    image = car["image"]
    if "image" in request.files and request.files["image"].filename:
        if car["image"]:
            remove_upload("cars", car["image"])
        image = save_upload(request.files["image"], "cars")
    conn.execute(
        "UPDATE cars SET year=?,make=?,model=?,vin=?,image=?,purchase_date=? WHERE id=?",
        (read_year(year), make, model, vin or None, image, pd or None, cid),
    )
    conn.commit()
    updated = car_out(conn, conn.execute("SELECT * FROM cars WHERE id=?", (cid,)).fetchone())
    conn.close()
    return jsonify(updated)


@bp.route("/api/cars/<int:cid>", methods=["DELETE"])
@perm_required("can_delete_cars")
def delete_car(cid):
    conn = get_db()
    car = car_or_404(conn, cid)
    if not car_rights(car, g.user)[1]:
        fail("Permission denied", 403)
    if car["image"]:
        remove_upload("cars", car["image"])
    for img in conn.execute(
        "SELECT mi.filename FROM maintenance_images mi JOIN maintenance m ON mi.maintenance_id=m.id WHERE m.car_id=?",
        (cid,),
    ).fetchall():
        remove_upload("maintenance", img["filename"])
    conn.execute("DELETE FROM cars WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})
