"""Parts. A record can list the parts that went into it, each with a vendor and
cost, and the labor paid for, plus shipping and tax. Itemized like that, the
record's cost is their total, so every sum and chart that reads
maintenance.cost stays right. Otherwise it is one amount, typed in."""

import json

from .units import parse_money
from .vendors import clean_vendor_name

PARTS_MAX = 100
COST_PARTS = ("labor", "shipping", "tax")
NO_EXTRAS = dict.fromkeys(COST_PARTS)
UNREADABLE = "The parts list could not be read."


def parse_part(item):
    """(part, error) for one line of the list; part is None for a blank line."""
    if not isinstance(item, dict):
        return None, UNREADABLE
    name = " ".join(str(item.get("name") or "").split())[:200]
    vendor = clean_vendor_name(str(item.get("vendor") or ""))[:100]
    cost, err = parse_money(item.get("cost"), "A part cost")
    if err:
        return None, err
    if not name and not vendor and cost is None:
        return None, None
    if not name:
        return None, "Each part needs a name."
    return {"name": name, "vendor": vendor or None, "cost": cost}, None


def parse_parts_input(form):
    """From a record form: (parts, extras, error), extras being labor, shipping
    and tax. parts is None when the form carries no parts list (older clients),
    which leaves parts and extras alone."""
    if "parts" not in form:
        return None, None, None
    try:
        raw = json.loads(form.get("parts") or "[]")
    except ValueError:
        return None, None, UNREADABLE
    if not isinstance(raw, list):
        return None, None, UNREADABLE
    parts = []
    for item in raw:
        part, err = parse_part(item)
        if err:
            return None, None, err
        if part:
            parts.append(part)
    if len(parts) > PARTS_MAX:
        return None, None, f"A record can list up to {PARTS_MAX} parts."
    extras = {}
    for key in COST_PARTS:
        extras[key], err = parse_money(form.get(key), key.capitalize())
        if err:
            return None, None, err
    return parts, extras, None


def itemized(parts, extras):
    """Whether the cost adds itself up: there are parts, labor, shipping or tax."""
    return bool(parts) or any(extras[k] is not None for k in COST_PARTS)


def parts_total(parts, extras):
    return round(sum(p["cost"] or 0 for p in parts) + sum(extras[k] or 0 for k in COST_PARTS), 3)


def save_parts(conn, mid, parts):
    conn.execute("DELETE FROM maintenance_parts WHERE maintenance_id=?", (mid,))
    conn.executemany(
        "INSERT INTO maintenance_parts (maintenance_id,position,name,vendor,cost) VALUES (?,?,?,?,?)",
        [(mid, i, p["name"], p["vendor"], p["cost"]) for i, p in enumerate(parts)],
    )


def load_parts(conn, mid):
    rows = conn.execute(
        "SELECT id,name,vendor,cost FROM maintenance_parts WHERE maintenance_id=? ORDER BY position, id",
        (mid,),
    ).fetchall()
    return [dict(p) for p in rows]
