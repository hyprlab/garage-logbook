"""A vehicle's records as a CSV file."""

import csv
import io

from flask import Blueprint

from .auth import car_or_404, perm_required
from .db import get_db
from .links import link_text, load_links
from .parts import COST_PARTS, load_parts
from .web import download

bp = Blueprint("csv_export", __name__)

HEADER = [
    "Title",
    "Type",
    "Service Date",
    "Odometer",
    "Vendor",
    "Cost",
    "Notes",
    "Labor",
    "Shipping",
    "Tax",
    "Parts",
    "Links",
]


def part_text(p):
    return ", ".join(
        x for x in (p["name"], p["vendor"], f"{p['cost']:.2f}" if p["cost"] is not None else "") if x
    )


def csv_row(conn, e):
    parts = "; ".join(part_text(p) for p in load_parts(conn, e["id"]))
    links = "; ".join(link_text(link) for link in load_links(conn, "maintenance", e["id"]))
    plain = (e["title"], e["maintenance_type"], e["service_date"])
    optional = (e["odometer"], e["parts_vendor"], e["cost"], e["notes"])
    return [
        *plain,
        *(v or "" for v in optional),
        *("" if e[k] is None else e[k] for k in COST_PARTS),
        parts,
        links,
    ]


@bp.route("/api/cars/<int:cid>/export")
@perm_required("can_export")
def export_csv(cid):
    conn = get_db()
    car = car_or_404(conn, cid)
    entries = conn.execute(
        "SELECT * FROM maintenance WHERE car_id=? ORDER BY service_date DESC", (cid,)
    ).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(HEADER)
    for e in entries:
        writer.writerow(csv_row(conn, e))
    conn.close()
    fname = f"{car['year']}_{car['make']}_{car['model']}_maintenance.csv".replace(" ", "_")
    return download(output.getvalue(), "text/csv", fname)
