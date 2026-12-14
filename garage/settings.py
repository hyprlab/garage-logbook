"""Each user's settings, and changing units. Changing units can also convert
what the user has logged on the vehicles they own: odometer readings and
mileage intervals by 1.609344, amounts by an exchange rate the user types (one
rate for every amount, past and present). Other users' vehicles are never
touched, even by an admin."""

import json

from flask import Blueprint, g, jsonify

from .auth import get_user_perms, login_required
from .db import get_db
from .units import CURRENCY_CODES, DISTANCE_UNITS, saved_settings, user_units
from .web import fail, json_body, text

bp = Blueprint("settings", __name__)

DEFAULTS = {
    "dashboard_range": "all",
    "show_vehicles": True,
    "show_records": True,
    "show_cost": True,
    "show_due": True,
    "theme": "dark",
    "currency": "USD",
    "distance_unit": "mi",
}
KM_PER_MILE = 1.609344
OWNED = "car_id IN (SELECT id FROM cars WHERE user_id=?)"
OWNED_RECORD = (
    "maintenance_id IN (SELECT m.id FROM maintenance m JOIN cars c ON c.id=m.car_id WHERE c.user_id=?)"
)


def check_units(data):
    if "currency" in data and text(data, "currency") not in CURRENCY_CODES:
        fail("Unknown currency")
    if "distance_unit" in data and text(data, "distance_unit") not in DISTANCE_UNITS:
        fail("Unknown distance unit")


def store_settings(conn, uid, settings, exists):
    if exists:
        conn.execute("UPDATE user_settings SET settings=? WHERE user_id=?", (json.dumps(settings), uid))
    else:
        conn.execute("INSERT INTO user_settings (user_id,settings) VALUES (?,?)", (uid, json.dumps(settings)))


@bp.route("/api/settings", methods=["GET"])
@login_required
def get_settings():
    conn = get_db()
    settings = {**DEFAULTS, **saved_settings(conn, g.user["id"])}
    conn.close()
    if not isinstance(settings["currency"], str) or settings["currency"] not in CURRENCY_CODES:
        settings["currency"] = "USD"
    if not isinstance(settings["distance_unit"], str) or settings["distance_unit"] not in DISTANCE_UNITS:
        settings["distance_unit"] = "mi"
    return jsonify(settings)


@bp.route("/api/settings", methods=["PUT"])
@login_required
def save_settings():
    """Save the settings sent, keeping any saved before that this request
    leaves out."""
    data = json_body()
    check_units(data)
    conn = get_db()
    existing = conn.execute("SELECT user_id FROM user_settings WHERE user_id=?", (g.user["id"],)).fetchone()
    store_settings(conn, g.user["id"], {**saved_settings(conn, g.user["id"]), **data}, existing)
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@bp.route("/api/settings/units", methods=["GET"])
@login_required
def units_summary():
    """What a conversion would change: the user's own vehicles, records and reminders."""
    conn = get_db()
    uid = g.user["id"]

    def one(q, *a):
        return conn.execute(q, a).fetchone()[0]

    out = {
        "vehicles": one("SELECT COUNT(*) FROM cars WHERE user_id=?", uid),
        "records": one(f"SELECT COUNT(*) FROM maintenance WHERE {OWNED}", uid),
        "reminders": one(f"SELECT COUNT(*) FROM service_reminders WHERE {OWNED}", uid),
        "others": one("SELECT COUNT(*) FROM cars WHERE user_id!=?", uid) if g.user["role"] == "admin" else 0,
    }
    conn.close()
    return jsonify(out)


def exchange_rate(d):
    try:
        rate = float(d.get("rate"))
    except (TypeError, ValueError):
        rate = 0
    if not (0 < rate < 1e9):
        fail("Enter an exchange rate greater than zero")
    return rate


def convert_currency(conn, uid, rate, code):
    from babel.numbers import get_currency_precision

    dec = min(get_currency_precision(code), 3)
    for col in ("cost", "labor", "shipping", "tax"):
        conn.execute(
            f"UPDATE maintenance SET {col}=ROUND({col}*?,?) WHERE {col} IS NOT NULL AND {OWNED}",
            (rate, dec, uid),
        )
    conn.execute(
        f"UPDATE maintenance_parts SET cost=ROUND(cost*?,?) WHERE cost IS NOT NULL AND {OWNED_RECORD}",
        (rate, dec, uid),
    )
    conn.execute(
        "UPDATE service_reminders SET estimated_cost=ROUND(estimated_cost*?,?)"
        f" WHERE estimated_cost IS NOT NULL AND {OWNED}",
        (rate, dec, uid),
    )
    # An itemized record's cost is its lines' total, so it is added up again
    # from the converted lines rather than rounded on its own.
    conn.execute(
        f"""UPDATE maintenance SET cost=ROUND(
                COALESCE((SELECT SUM(p.cost) FROM maintenance_parts p WHERE p.maintenance_id=maintenance.id),0)
                +COALESCE(labor,0)+COALESCE(shipping,0)+COALESCE(tax,0),?)
            WHERE {OWNED} AND (labor IS NOT NULL OR shipping IS NOT NULL OR tax IS NOT NULL
                OR EXISTS (SELECT 1 FROM maintenance_parts p WHERE p.maintenance_id=maintenance.id))""",
        (dec, uid),
    )


def convert_distance(conn, uid, f):
    conn.execute(
        f"UPDATE maintenance SET odometer=CAST(ROUND(odometer*?) AS INTEGER) WHERE odometer IS NOT NULL AND {OWNED}",
        (f, uid),
    )
    conn.execute(
        "UPDATE service_reminders SET interval_miles=MAX(1,CAST(ROUND(interval_miles*?) AS INTEGER))"
        f" WHERE interval_miles>0 AND {OWNED}",
        (f, uid),
    )
    conn.execute(
        "UPDATE service_reminders SET last_done_odometer=CAST(ROUND(last_done_odometer*?) AS INTEGER)"
        f" WHERE last_done_odometer IS NOT NULL AND {OWNED}",
        (f, uid),
    )


@bp.route("/api/settings/units", methods=["POST"])
@login_required
def change_units():
    """Save the currency and distance unit, converting the user's logged values
    if asked, all in one transaction."""
    d = json_body()
    cur, du = text(d, "currency"), text(d, "distance_unit")
    if cur not in CURRENCY_CODES:
        fail("Unknown currency")
    if du not in DISTANCE_UNITS:
        fail("Unknown distance unit")
    conn = get_db()
    uid = g.user["id"]
    old_cur, old_du = user_units(conn, uid)
    convert_cur = bool(d.get("convert_currency")) and cur != old_cur
    convert_du = bool(d.get("convert_distance")) and du != old_du
    if (convert_cur or convert_du) and not get_user_perms(g.user).get("can_edit_records"):
        fail("Converting needs permission to edit records", 403)
    if convert_cur:
        convert_currency(conn, uid, exchange_rate(d), cur)
    if convert_du:
        convert_distance(conn, uid, KM_PER_MILE if du == "km" else 1 / KM_PER_MILE)
    exists = conn.execute("SELECT 1 FROM user_settings WHERE user_id=?", (uid,)).fetchone()
    saved = saved_settings(conn, uid)
    saved.update(currency=cur, distance_unit=du)
    store_settings(conn, uid, saved, exists)
    conn.commit()
    conn.close()
    return jsonify({"success": True, "converted_currency": convert_cur, "converted_distance": convert_du})
