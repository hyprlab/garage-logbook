"""Importing records from a CSV file, for admins and editors allowed to: a
preview with each row checked against the columns the user mapped, then the
rows they keep."""

import csv
import io
import json
import re
from datetime import datetime

from flask import Blueprint, g, jsonify, request

from .auth import can_access_car, perm_required
from .db import get_db
from .records import TYPES
from .web import fail, json_body

bp = Blueprint("importer", __name__)

DB_FIELDS = ["title", "maintenance_type", "service_date", "odometer", "parts_vendor", "cost", "notes"]
TYPE_MAP = {
    "repair": "Repair",
    "maintenance": "Maintenance",
    "upgrade": "Upgrade",
    "service": "Maintenance",
    "mod": "Upgrade",
    "modification": "Upgrade",
    "fix": "Repair",
    "maint": "Maintenance",
    "inspection": "Inspection",
    "inspect": "Inspection",
}
DATE_FORMATS = ("%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y", "%d %b %Y", "%d %B %Y")


def parse_date(raw):
    """YYYY-MM-DD from the date formats a spreadsheet tends to write, or None,
    also for a date that does not exist, such as month 13."""
    day = date_text(raw.strip()) if raw else None
    try:
        return day and datetime.strptime(day, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        return None


def date_text(raw):
    """raw rewritten as YYYY-MM-DD when it has a known shape, unchecked."""
    if re.match(r"^\d{4}-\d{2}-\d{2}$", raw):
        return raw
    m = re.match(r"^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$", raw)
    if m:
        return f"{m.group(3)}-{m.group(1).zfill(2)}-{m.group(2).zfill(2)}"
    m = re.match(r"^(\d{4})[/](\d{1,2})[/](\d{1,2})$", raw)
    if m:
        return f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def read_csv(file):
    """A DictReader over the upload, read as UTF-8 or else Latin-1."""
    raw = file.read()
    try:
        text = raw.decode("utf-8-sig")
    except Exception:
        text = raw.decode("latin-1")
    return csv.DictReader(io.StringIO(text))


def csv_upload():
    """The CSV file sent with the form; anything else ends the request."""
    if "file" not in request.files:
        fail("No CSV")
    file = request.files["file"]
    if not file.filename.lower().endswith(".csv"):
        fail("Must be .csv")
    return file


def mapping_sent():
    """The {CSV column: field} mapping the user chose, sent with the form."""
    try:
        mapping = json.loads(request.form.get("mapping", "{}"))
    except Exception:
        fail("Invalid mapping")
    if not isinstance(mapping, dict):
        fail("Invalid mapping")
    return mapping


def field_map(mapping, fields, required):
    """{field: CSV column} for the fields mapped; required is ((field,
    label), ...), and each must be mapped."""
    fmap = {field: column for column, field in mapping.items() if field in fields}
    missing = [label for key, label in required if key not in fmap]
    if missing:
        fail(f"Required: {', '.join(missing)}")
    return fmap


def preview_input():
    """(file, mapping, car) from the upload form; bad input ends the request."""
    file = csv_upload()
    car_id = request.form.get("car_id", "")
    mapping = mapping_sent()
    if not car_id:
        fail("Vehicle required")
    conn = get_db()
    car = can_access_car(conn, car_id, g.user)
    conn.close()
    if not car:
        fail("Vehicle not found", 404)
    return file, mapping, car


def number(row, field_map, key, convert, label, errs):
    """A mapped number column: digits and dots only, converted; None when blank."""
    if key not in field_map:
        return None
    raw = re.sub(r"[^\d.]", "", row.get(field_map[key], "").strip())
    if not raw:
        return None
    try:
        return convert(float(raw))
    except Exception:
        errs.append(label)
        return None


def mapped_type(row, field_map, errs):
    if "maintenance_type" not in field_map:
        return "Maintenance"
    rt = row.get(field_map["maintenance_type"], "").strip()
    n = TYPE_MAP.get(rt.lower(), rt)
    if n not in TYPES:
        if rt:
            errs.append(f'Unknown type "{rt}"')
        n = "Maintenance"
    return n


def mapped_date(row, field_map, errs):
    rd = row.get(field_map["service_date"], "").strip()
    pd = parse_date(rd)
    if not pd:
        errs.append(f'Invalid date "{rd}"')
    return pd or rd


def preview_row(row, field_map, rn):
    """One CSV row as a record, with what is wrong with it."""
    errs = []
    rec = {"title": row.get(field_map.get("title", ""), "").strip()}
    if not rec["title"]:
        errs.append("Title empty")
    rec["maintenance_type"] = mapped_type(row, field_map, errs)
    rec["service_date"] = mapped_date(row, field_map, errs)
    rec["odometer"] = number(row, field_map, "odometer", int, "Bad odo", errs)
    rec["parts_vendor"] = row.get(field_map.get("parts_vendor", ""), "").strip() or None
    rec["cost"] = number(row, field_map, "cost", lambda v: round(v, 3), "Bad cost", errs)
    rec["notes"] = row.get(field_map.get("notes", ""), "").strip() or None
    crit = any("empty" in e.lower() or "invalid date" in e.lower() for e in errs)
    rec.update(_row_num=rn, _errors=errs, _valid=not crit)
    return rec


@bp.route("/api/import/preview", methods=["POST"])
@perm_required("can_import")
def csv_preview():
    file, mapping, car = preview_input()
    try:
        reader = read_csv(file)
        csv_headers = reader.fieldnames or []
    except Exception as e:
        fail(f"Parse error: {e}")
    if not csv_headers:
        fail("No headers")
    out = {"csv_headers": csv_headers, "target_car": dict(car)}
    if not mapping or all(v == "" for v in mapping.values()):
        rows = sum(1 for _ in reader)
        return jsonify({**out, "row_count": rows, "preview_rows": [], "errors": [], "valid_count": 0})
    fmap = field_map(mapping, DB_FIELDS, (("title", "Title"), ("service_date", "Service Date")))
    file.seek(0)
    try:
        reader = read_csv(file)
    except Exception:
        fail("Re-read failed")
    rows = [preview_row(row, fmap, rn) for rn, row in enumerate(reader, start=2)]
    errors = [f"Row {r['_row_num']}: {e}" for r in rows for e in r["_errors"]]
    valid = sum(1 for r in rows if r["_valid"])
    return jsonify(
        {**out, "row_count": len(rows), "preview_rows": rows, "errors": errors, "valid_count": valid}
    )


def commit_values(car_id, r):
    """The row to insert for one previewed record, or None when it lacks a
    title or date."""
    t, sd = r.get("title", "").strip(), r.get("service_date", "").strip()
    if not t or not sd:
        return None
    mt = r.get("maintenance_type", "Maintenance")
    mt = mt if mt in TYPES else "Maintenance"
    return (car_id, t, mt, sd, r.get("odometer"), r.get("parts_vendor"), r.get("cost"), r.get("notes"))


@bp.route("/api/import/commit", methods=["POST"])
@perm_required("can_import")
def csv_commit():
    data = json_body()
    car_id, rows = data.get("car_id"), data.get("rows", [])
    if not car_id or not rows:
        fail("Car ID and rows required")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        fail("rows must be a list of objects.")
    conn = get_db()
    if not can_access_car(conn, car_id, g.user):
        fail("Not found", 404)
    imported = skipped = 0
    for r in rows:
        values = r.get("_valid") and commit_values(car_id, r)
        if not values:
            skipped += 1
            continue
        conn.execute(
            "INSERT INTO maintenance (car_id,title,maintenance_type,service_date,odometer,parts_vendor,cost,notes)"
            " VALUES (?,?,?,?,?,?,?,?)",
            values,
        )
        imported += 1
    conn.commit()
    conn.close()
    return jsonify({"imported": imported, "skipped": skipped})
