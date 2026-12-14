"""The dashboard's figures. Admins see every vehicle; everyone else only their
own. One scope clause serves every query, so the figures always agree with
each other."""

from datetime import date

from flask import Blueprint, g, jsonify, request

from .auth import login_required
from .db import get_db

bp = Blueprint("stats", __name__)

RANGES = {
    "month": "AND m.service_date >= date('now','start of month')",
    "year": "AND m.service_date >= date('now','start of year')",
}


def last_twelve_months(rows):
    """The last twelve calendar months, this one included, with empty months
    filled in so the chart keeps an even axis."""
    by_month = {r["ym"]: r for r in rows}
    first = date.today().replace(day=1)
    months = []
    for i in range(11, -1, -1):
        y, mo = divmod(first.year * 12 + first.month - 1 - i, 12)
        ym = f"{y:04d}-{mo + 1:02d}"
        r = by_month.get(ym)
        months.append({"month": ym, "count": r["count"] if r else 0, "cost": round(r["cost"], 2) if r else 0})
    return months


def scope(conn):
    """(WHERE clause, its arguments, the number of vehicles in scope)."""
    if g.user["role"] == "admin":
        return "WHERE 1=1", (), conn.execute("SELECT COUNT(*) as c FROM cars").fetchone()["c"]
    uid = g.user["id"]
    return (
        "WHERE c.user_id=?",
        (uid,),
        conn.execute("SELECT COUNT(*) as c FROM cars WHERE user_id=?", (uid,)).fetchone()["c"],
    )


@bp.route("/api/stats")
@login_required
def get_stats():
    date_clause = RANGES.get(request.args.get("range", "all"), "")
    conn = get_db()
    where, args, tc = scope(conn)
    base = f"FROM maintenance m JOIN cars c ON m.car_id=c.id {where}"
    totals = conn.execute(
        f"SELECT COUNT(*) AS n, COALESCE(SUM(m.cost),0) AS cost, MAX(m.service_date) AS last {base} {date_clause}",
        args,
    ).fetchone()
    recent = conn.execute(
        f"SELECT m.*, c.year, c.make, c.model {base} ORDER BY m.service_date DESC, m.id DESC LIMIT 8", args
    ).fetchall()
    by_type = conn.execute(
        "SELECT m.maintenance_type AS type, COUNT(*) AS count, COALESCE(SUM(m.cost),0) AS cost"
        f" {base} {date_clause} GROUP BY m.maintenance_type",
        args,
    ).fetchall()
    monthly = conn.execute(
        "SELECT strftime('%Y-%m', m.service_date) AS ym, COUNT(*) AS count, COALESCE(SUM(m.cost),0) AS cost"
        f" {base} AND m.service_date >= date('now','start of month','-11 months') GROUP BY ym",
        args,
    ).fetchall()
    conn.close()
    return jsonify(
        {
            "total_cars": tc,
            "total_maintenance": totals["n"],
            "total_cost": round(totals["cost"], 2),
            "last_service": totals["last"],
            "recent_entries": [dict(r) for r in recent],
            "by_type": [
                {"type": r["type"], "count": r["count"], "cost": round(r["cost"], 2)} for r in by_type
            ],
            "monthly": last_twelve_months(monthly),
        }
    )
