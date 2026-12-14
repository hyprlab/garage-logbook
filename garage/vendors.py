"""Vendors. Each user keeps their own list. Records still store the vendor as
plain text, so renaming or removing a vendor here never touches existing
records."""

import unicodedata

from flask import Blueprint, g, jsonify, request

from .auth import login_required
from .db import get_db
from .web import fail

bp = Blueprint("vendors", __name__)

VENDOR_NAME_MAX = 100


def clean_vendor_name(name):
    """Trim and collapse inner whitespace: how a vendor name is stored."""
    return " ".join((name or "").split())


def vendor_key(name):
    """Matching key for vendor names. Ignores case, accents, spacing and
    punctuation, and treats '&' as 'and', so 'AutoZone', 'Auto Zone' and
    'autozone.' are one vendor. static/js/vendors.js has the same rule."""
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("&", "and")
    return "".join(c for c in s if c.isalnum())


def seed_vendors_from_records(conn):
    """Save the vendors found on each user's records to that user's list,
    one per matching key. The spelling used most often wins; ties go to the
    most recent record. Returns how many vendors were added."""
    rows = conn.execute("""SELECT c.user_id, m.parts_vendor, COUNT(*) AS uses,
            MAX(m.service_date || '|' || printf('%010d', m.id)) AS latest
        FROM maintenance m JOIN cars c ON c.id=m.car_id
        WHERE m.parts_vendor IS NOT NULL AND TRIM(m.parts_vendor) != ''
        GROUP BY c.user_id, m.parts_vendor""").fetchall()
    # Tally per spelling first: raw values differing only in spacing are one spelling.
    tally = {}  # (user_id, key) -> {name: [uses, latest]}
    for r in rows:
        name = clean_vendor_name(r["parts_vendor"])[:VENDOR_NAME_MAX].strip()
        k = vendor_key(name)
        if not k:
            continue
        t = tally.setdefault((r["user_id"], k), {}).setdefault(name, [0, ""])
        t[0] += r["uses"]
        t[1] = max(t[1], r["latest"])
    added = 0
    for (uid, k), spellings in tally.items():
        name = max(spellings, key=lambda n, s=spellings: tuple(s[n]))
        added += conn.execute(
            "INSERT OR IGNORE INTO vendors (user_id,name,match_key) VALUES (?,?,?)", (uid, name, k)
        ).rowcount
    return added


def parse_vendor_name():
    """(name, key) from the request body; a bad name ends the request."""
    name = clean_vendor_name((request.get_json() or {}).get("name"))
    if not name:
        fail("Vendor name required")
    if len(name) > VENDOR_NAME_MAX:
        fail(f"Max {VENDOR_NAME_MAX} characters")
    k = vendor_key(name)
    if not k:
        fail("Vendor name needs a letter or number")
    return name, k


@bp.route("/api/vendors", methods=["GET"])
@login_required
def get_vendors():
    conn = get_db()
    rows = conn.execute(
        "SELECT id,name FROM vendors WHERE user_id=? ORDER BY name COLLATE NOCASE", (g.user["id"],)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@bp.route("/api/vendors", methods=["POST"])
@login_required
def add_vendor():
    name, k = parse_vendor_name()
    conn = get_db()
    # A name matching a saved vendor returns that vendor instead of a duplicate.
    cur = conn.execute(
        "INSERT OR IGNORE INTO vendors (user_id,name,match_key) VALUES (?,?,?)", (g.user["id"], name, k)
    )
    conn.commit()
    row = dict(
        conn.execute(
            "SELECT id,name FROM vendors WHERE user_id=? AND match_key=?", (g.user["id"], k)
        ).fetchone()
    )
    conn.close()
    return jsonify(row), 201 if cur.rowcount else 200


@bp.route("/api/vendors/<int:vid>", methods=["PUT"])
@login_required
def rename_vendor(vid):
    name, k = parse_vendor_name()
    conn = get_db()
    if not conn.execute("SELECT 1 FROM vendors WHERE id=? AND user_id=?", (vid, g.user["id"])).fetchone():
        fail("Not found", 404)
    clash = conn.execute(
        "SELECT name FROM vendors WHERE user_id=? AND match_key=? AND id!=?", (g.user["id"], k, vid)
    ).fetchone()
    if clash:
        fail(f'"{clash["name"]}" is already saved', 409)
    conn.execute("UPDATE vendors SET name=?,match_key=? WHERE id=?", (name, k, vid))
    conn.commit()
    conn.close()
    return jsonify({"id": vid, "name": name})


@bp.route("/api/vendors/<int:vid>", methods=["DELETE"])
@login_required
def delete_vendor(vid):
    conn = get_db()
    cur = conn.execute("DELETE FROM vendors WHERE id=? AND user_id=?", (vid, g.user["id"]))
    conn.commit()
    conn.close()
    if not cur.rowcount:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"success": True})
