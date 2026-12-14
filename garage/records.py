"""Service records: what was done to a vehicle, when, at what mileage and
cost, with its parts, links and files."""

from flask import Blueprint, jsonify, request

from .auth import car_or_404, login_required, perm_required, row_or_404
from .db import get_db
from .links import load_links, parse_links_input, save_links
from .parts import COST_PARTS, NO_EXTRAS, itemized, load_parts, parse_parts_input, parts_total, save_parts
from .reminder_rules import reset_reminder_baselines
from .units import parse_money
from .uploads import remove_upload, save_record_files
from .web import fail

bp = Blueprint("records", __name__)

TYPES = ("Repair", "Maintenance", "Upgrade", "Inspection")
SORTS = {
    "date_asc": "service_date ASC",
    "cost_desc": "cost DESC",
    "cost_asc": "cost ASC",
    "odo_desc": "odometer DESC",
}
TEXT_FIELDS = ("title", "maintenance_type", "service_date", "parts_vendor", "notes")
COLUMNS = "car_id,title,maintenance_type,service_date,odometer,parts_vendor,cost,notes,labor,shipping,tax"
RECORD_SEARCH = (
    "title LIKE ? OR maintenance_type LIKE ? OR parts_vendor LIKE ? OR notes LIKE ?"
    " OR EXISTS (SELECT 1 FROM maintenance_parts p WHERE p.maintenance_id=m.id AND (p.name LIKE ? OR p.vendor LIKE ?))"
    " OR EXISTS (SELECT 1 FROM maintenance_links l WHERE l.maintenance_id=m.id AND (l.label LIKE ? OR l.url LIKE ?))"
)


def record_out(conn, row):
    """A record as the API returns it: with its files, parts and links."""
    d = dict(row)
    d["images"] = [
        dict(i)
        for i in conn.execute(
            "SELECT * FROM maintenance_images WHERE maintenance_id=? ORDER BY created_at", (d["id"],)
        ).fetchall()
    ]
    d["parts"] = load_parts(conn, d["id"])
    d["links"] = load_links(conn, "maintenance", d["id"])
    return d


def load_record(conn, mid):
    return record_out(conn, conn.execute("SELECT * FROM maintenance WHERE id=?", (mid,)).fetchone())


def record_or_404(conn, mid):
    return row_or_404(conn, "SELECT * FROM maintenance WHERE id=?", mid)


def read_odometer(raw):
    """A whole number of miles or kilometers, None when blank."""
    raw = "".join(raw.split()).replace(",", "")
    if not raw:
        return None
    if not raw.isdigit():
        fail("Odometer must be a whole number.")
    return int(raw)


def read_cost(raw):
    cost, err = parse_money(raw, "Cost")
    if err:
        fail(err)
    return cost


def read_record_form(entry=None):
    """The record form's fields, checked. A field left out of the form keeps
    the entry's value (for an update); a field sent blank clears it. Returns
    (fields, parts, extras, links); parts, extras and links are None when the
    form leaves them out."""
    form = request.form
    fields = {k: form.get(k, (entry[k] or "") if entry else "").strip() for k in TEXT_FIELDS}
    for key, read in (("odometer", read_odometer), ("cost", read_cost)):
        raw = form.get(key)
        fields[key] = entry[key] if raw is None and entry else read(raw or "")
    if not fields["title"] or not fields["maintenance_type"] or not fields["service_date"]:
        fail("Title, type, date required")
    if fields["maintenance_type"] not in TYPES:
        fail("Invalid type")
    parts, extras, err = parse_parts_input(form)
    if err:
        fail(err)
    links, err = parse_links_input(form.get("links"))
    if err:
        fail(err)
    return fields, parts, extras, links


def record_values(f, odometer, cost, extras):
    """The text fields, then odometer, vendor, cost, notes and extras, in
    COLUMNS order after car_id."""
    return (
        f["title"],
        f["maintenance_type"],
        f["service_date"],
        odometer,
        f["parts_vendor"] or None,
        cost,
        f["notes"] or None,
        *(extras[k] for k in COST_PARTS),
    )


def insert_record(conn, cid, values):
    return conn.execute(
        f"INSERT INTO maintenance ({COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (cid, *values)
    ).lastrowid


@bp.route("/api/cars/<int:cid>/maintenance", methods=["GET"])
@login_required
def get_maintenance(cid):
    conn = get_db()
    car_or_404(conn, cid)
    q = request.args.get("q", "").strip()
    order = SORTS.get(request.args.get("sort", "date_desc"), "service_date DESC")
    if q:
        query = f"SELECT * FROM maintenance m WHERE car_id=? AND ({RECORD_SEARCH}) ORDER BY {order}"
        entries = conn.execute(query, (cid, *(f"%{q}%",) * 8)).fetchall()
    else:
        entries = conn.execute(
            f"SELECT * FROM maintenance WHERE car_id=? ORDER BY {order}", (cid,)
        ).fetchall()
    result = [record_out(conn, e) for e in entries]
    conn.close()
    return jsonify(result)


@bp.route("/api/cars/<int:cid>/maintenance", methods=["POST"])
@perm_required("can_add_records")
def add_maintenance(cid):
    conn = get_db()
    car_or_404(conn, cid)
    f, parts, extras, links = read_record_form()
    parts, extras = parts or [], extras or dict(NO_EXTRAS)
    cost = parts_total(parts, extras) if itemized(parts, extras) else f["cost"]
    odo = f["odometer"]
    mid = insert_record(conn, cid, record_values(f, odo, cost, extras))
    if parts:
        save_parts(conn, mid, parts)
    if links:
        save_links(conn, "maintenance", mid, links)
    save_record_files(conn, mid)
    reset_ids = reset_reminder_baselines(
        conn, cid, request.form.getlist("reset_reminders"), odo, f["service_date"]
    )
    conn.commit()
    entry = load_record(conn, mid)
    entry["reminders_reset"] = reset_ids
    conn.close()
    return jsonify(entry), 201


@bp.route("/api/maintenance/<int:mid>", methods=["PUT"])
@perm_required("can_edit_records")
def update_maintenance(mid):
    conn = get_db()
    entry = record_or_404(conn, mid)
    f, parts, extras, links = read_record_form(entry)
    if links is not None:
        save_links(conn, "maintenance", mid, links)
    cost = f["cost"]
    if parts is None:  # no parts list sent: parts, labor, shipping and tax stay as they are
        extras = {k: entry[k] for k in COST_PARTS}
        if itemized(load_parts(conn, mid), extras):
            cost = entry["cost"]
    else:
        if itemized(parts, extras):
            cost = parts_total(parts, extras)
        save_parts(conn, mid, parts)
    odo = f["odometer"]
    assignments = ",".join(f"{c}=?" for c in COLUMNS.split(",")[1:])
    conn.execute(
        f"UPDATE maintenance SET {assignments} WHERE id=?", (*record_values(f, odo, cost, extras), mid)
    )
    save_record_files(conn, mid)
    conn.commit()
    updated = load_record(conn, mid)
    conn.close()
    return jsonify(updated)


@bp.route("/api/maintenance/<int:mid>", methods=["DELETE"])
@perm_required("can_delete_records")
def delete_maintenance(mid):
    conn = get_db()
    record_or_404(conn, mid)
    for img in conn.execute(
        "SELECT filename FROM maintenance_images WHERE maintenance_id=?", (mid,)
    ).fetchall():
        remove_upload("maintenance", img["filename"])
    conn.execute("DELETE FROM maintenance WHERE id=?", (mid,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@bp.route("/api/maintenance/<int:mid>/duplicate", methods=["POST"])
@perm_required("can_add_records")
def duplicate_maintenance(mid):
    conn = get_db()
    e = record_or_404(conn, mid)
    values = tuple(e[c] for c in COLUMNS.split(",")[1:])
    new_id = insert_record(conn, e["car_id"], (e["title"] + " (copy)", *values[1:]))
    save_parts(conn, new_id, load_parts(conn, mid))
    save_links(conn, "maintenance", new_id, load_links(conn, "maintenance", mid))
    conn.commit()
    new_entry = load_record(conn, new_id)
    conn.close()
    return jsonify(new_entry), 201


@bp.route("/api/maintenance/<int:mid>/images", methods=["POST"])
@perm_required("can_edit_records")
def add_maintenance_images(mid):
    conn = get_db()
    row_or_404(conn, "SELECT car_id FROM maintenance WHERE id=?", mid)
    added = save_record_files(conn, mid)
    conn.commit()
    conn.close()
    return jsonify(added), 201


@bp.route("/api/maintenance/images/<int:iid>", methods=["DELETE"])
@perm_required("can_edit_records")
def delete_maintenance_image(iid):
    conn = get_db()
    img = row_or_404(
        conn,
        "SELECT mi.*, m.car_id FROM maintenance_images mi JOIN maintenance m ON mi.maintenance_id=m.id WHERE mi.id=?",
        iid,
    )
    remove_upload("maintenance", img["filename"])
    conn.execute("DELETE FROM maintenance_images WHERE id=?", (iid,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})
