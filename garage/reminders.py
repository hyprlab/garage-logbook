"""Service reminders: each vehicle's list, and every vehicle's upcoming ones.
When a reminder is due is worked out in reminder_rules.py."""

from flask import Blueprint, g, jsonify, request

from .auth import car_or_404, login_required, perm_required, row_or_404
from .db import get_db
from .links import parse_links_input, save_links
from .reminder_rules import (
    current_odometer,
    parse_reminder_input,
    reminder_out,
    reminder_sort_key,
    reminder_status,
)
from .web import fail, json_body

bp = Blueprint("reminders", __name__)

FIELDS = (
    "title",
    "interval_type",
    "interval_miles",
    "interval_months",
    "last_done_odometer",
    "last_done_date",
    "notes",
    "estimated_cost",
)


def read_reminder_form(base=None):
    """(fields, links) from the request, JSON or a form; bad input ends it."""
    data = json_body() if request.is_json else request.form
    f, err = parse_reminder_input(data, base)
    if not err:
        links, err = parse_links_input(data.get("links"))
    if err:
        fail(err)
    return f, links


def reminder_or_404(conn, rid):
    return row_or_404(conn, "SELECT * FROM service_reminders WHERE id=?", rid)


def load_reminder(conn, rid):
    return reminder_out(conn, conn.execute("SELECT * FROM service_reminders WHERE id=?", (rid,)).fetchone())


@bp.route("/api/cars/<int:cid>/reminders", methods=["GET"])
@login_required
def get_reminders(cid):
    conn = get_db()
    car_or_404(conn, cid)
    rows = conn.execute("SELECT * FROM service_reminders WHERE car_id=? ORDER BY title", (cid,)).fetchall()
    out = [reminder_out(conn, r) for r in rows]
    conn.close()
    # soonest first, with anything lacking a baseline last
    out.sort(key=reminder_sort_key)
    return jsonify(out)


@bp.route("/api/cars/<int:cid>/reminders", methods=["POST"])
@perm_required("can_add_records")
def add_reminder(cid):
    conn = get_db()
    car_or_404(conn, cid)
    f, links = read_reminder_form()
    cur = conn.execute(
        f"INSERT INTO service_reminders (car_id,{','.join(FIELDS)}) VALUES (?,?,?,?,?,?,?,?,?)",
        (cid, *(f[k] for k in FIELDS)),
    )
    if links:
        save_links(conn, "reminder", cur.lastrowid, links)
    conn.commit()
    out = load_reminder(conn, cur.lastrowid)
    conn.close()
    return jsonify(out), 201


@bp.route("/api/reminders/<int:rid>", methods=["PUT"])
@perm_required("can_edit_records")
def update_reminder(rid):
    conn = get_db()
    rem = reminder_or_404(conn, rid)
    f, links = read_reminder_form(rem)
    if links is not None:
        save_links(conn, "reminder", rid, links)
    assignments = ",".join(f"{k}=?" for k in FIELDS)
    conn.execute(f"UPDATE service_reminders SET {assignments} WHERE id=?", (*(f[k] for k in FIELDS), rid))
    conn.commit()
    out = load_reminder(conn, rid)
    conn.close()
    return jsonify(out)


@bp.route("/api/reminders/<int:rid>", methods=["DELETE"])
@perm_required("can_delete_records")
def delete_reminder(rid):
    conn = get_db()
    reminder_or_404(conn, rid)
    conn.execute("DELETE FROM service_reminders WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@bp.route("/api/reminders/upcoming")
@login_required
def upcoming_reminders():
    """Every reminder across the vehicles this user can see, soonest first."""
    conn = get_db()
    if g.user["role"] == "admin":
        cars = conn.execute("SELECT * FROM cars").fetchall()
    else:
        cars = conn.execute("SELECT * FROM cars WHERE user_id=?", (g.user["id"],)).fetchall()
    out = []
    for car in cars:
        current = current_odometer(conn, car["id"])
        for r in conn.execute("SELECT * FROM service_reminders WHERE car_id=?", (car["id"],)).fetchall():
            d = reminder_status(conn, r, current)
            d["car_name"] = f"{car['year']} {car['make']} {car['model']}"
            out.append(d)
    conn.close()
    out.sort(key=reminder_sort_key)
    return jsonify(
        {
            "reminders": out,
            "overdue": sum(1 for r in out if r["status"] == "overdue"),
            "due_soon": sum(1 for r in out if r["status"] == "due_soon"),
        }
    )
