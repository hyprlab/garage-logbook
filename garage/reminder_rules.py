"""When a service reminder is due, and what a reminder form may hold.

A reminder counts down either mileage or calendar time, per `interval_type`.
Either way the anchor is the most recent service record whose title matches
the reminder's, so logging the service again rolls the next due point forward
on its own. `last_done_odometer` / `last_done_date` hold the manual mark (set
by hand, or by ticking the counter while logging a record) and the anchor is
whichever of the two is further along, so marking a counter reset always
takes effect."""

import calendar
from datetime import date

from .links import load_links
from .units import parse_money

MONTH_DAYS = 30.44  # average calendar month, for months-to-days comparisons
MATCHING_TITLE = "lower(trim(title))=lower(trim(?))"


def _rem_date(v):
    """Parse a stored YYYY-MM-DD date; None for anything unusable."""
    if not v:
        return None
    try:
        return date.fromisoformat(str(v).strip()[:10])
    except (ValueError, TypeError):
        return None


def _add_months(d, months):
    """`d` plus N calendar months, clamped to the last day of the target month."""
    m = d.month - 1 + int(months)
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def due_state(remaining, soon):
    return "overdue" if remaining <= 0 else ("due_soon" if remaining <= soon else "ok")


def current_odometer(conn, cid):
    """The highest odometer reading on a vehicle's records, or None."""
    row = conn.execute("SELECT MAX(odometer) AS o FROM maintenance WHERE car_id=?", (cid,)).fetchone()
    return row["o"] if row and row["o"] is not None else None


def reminder_status(conn, rem, current_odo=None, today=None):
    """Expand a service_reminders row with its computed due state.

    `remaining_fraction` is how much of the interval is left, and is the one
    field comparable across both modes: use it to sort mixed lists.
    """
    d = dict(rem)
    d["interval_type"] = "time" if (d.get("interval_type") or "miles") == "time" else "miles"
    d.setdefault("interval_months", None)
    d.setdefault("last_done_date", None)
    d.update(
        current_odometer=None,
        last_service_odometer=None,
        next_due_odometer=None,
        miles_remaining=None,
        last_service_date=None,
        next_due_date=None,
        days_remaining=None,
        remaining_fraction=None,
    )
    if d["interval_type"] == "time":
        return time_status(conn, d, today or date.today())
    return mileage_status(conn, d, current_odo)


def time_status(conn, d, today):
    match = conn.execute(
        f"SELECT MAX(service_date) AS s FROM maintenance WHERE car_id=? AND {MATCHING_TITLE}",
        (d["car_id"], d["title"]),
    ).fetchone()
    dates = (_rem_date(match["s"] if match else None), _rem_date(d.get("last_done_date")))
    anchor = max([x for x in dates if x], default=None)
    interval = int(d.get("interval_months") or 0)
    d["last_service_date"] = anchor.isoformat() if anchor else None
    if anchor is None or interval <= 0:
        d["status"] = "no_baseline"
        return d
    due = _add_months(anchor, interval)
    d["next_due_date"] = due.isoformat()
    remaining = (due - today).days
    d["days_remaining"] = remaining
    d["remaining_fraction"] = remaining / (interval * MONTH_DAYS)
    d["status"] = due_state(remaining, max(14, int(interval * MONTH_DAYS * 0.05)))
    return d


def mileage_status(conn, d, current_odo):
    if current_odo is None:
        current_odo = current_odometer(conn, d["car_id"])
    match = conn.execute(
        f"SELECT MAX(odometer) AS o FROM maintenance WHERE car_id=? AND odometer IS NOT NULL AND {MATCHING_TITLE}",
        (d["car_id"], d["title"]),
    ).fetchone()
    marks = (match["o"] if match else None, d.get("last_done_odometer"))
    anchor = max([int(x) for x in marks if x is not None], default=None)
    interval = int(d.get("interval_miles") or 0)
    d["current_odometer"] = current_odo
    d["last_service_odometer"] = anchor
    if anchor is None or interval <= 0:
        d["status"] = "no_baseline"
        return d
    next_due = int(anchor) + interval
    d["next_due_odometer"] = next_due
    if current_odo is None:
        d["status"] = "no_baseline"
        return d
    remaining = next_due - int(current_odo)
    d["miles_remaining"] = remaining
    d["remaining_fraction"] = remaining / interval
    d["status"] = due_state(remaining, max(250, int(interval * 0.05)))
    return d


def reset_reminder_baselines(conn, cid, ids, odo, service_date):
    """Restart the named counters from this service record: mileage counters
    from its odometer, time counters from its date. Ids that aren't this car's
    are ignored, as is a mileage counter on a record with no odometer."""
    done = []
    for raw in ids:
        try:
            rid = int(str(raw).strip())
        except (TypeError, ValueError):
            continue
        rem = conn.execute("SELECT * FROM service_reminders WHERE id=? AND car_id=?", (rid, cid)).fetchone()
        if not rem:
            continue
        if (rem["interval_type"] or "miles") == "time":
            if not _rem_date(service_date):
                continue
            conn.execute("UPDATE service_reminders SET last_done_date=? WHERE id=?", (service_date, rid))
        else:
            if odo is None:
                continue
            conn.execute("UPDATE service_reminders SET last_done_odometer=? WHERE id=?", (int(odo), rid))
        done.append(rid)
    return done


def reminder_out(conn, rem):
    """A reminder as the vehicle page shows it: its due state and its links."""
    d = reminder_status(conn, rem)
    d["links"] = load_links(conn, "reminder", rem["id"])
    return d


def reminder_sort_key(r):
    """Soonest-due first across both interval modes, baseline-less rows last."""
    f = r.get("remaining_fraction")
    return (f is None, f if f is not None else 0.0)


def whole_number(v):
    return int(str(v).strip()) if v is not None and str(v).strip() else None


def parse_reminder_input(d, base=None):
    """Validate reminder JSON/form input, falling back to `base` (the existing
    row) for anything the caller omitted. Returns (fields, error)."""
    old = dict(base) if base is not None else {}

    def pick(key, default=None):
        v = d.get(key)
        if v is not None:
            return v
        return old.get(key, default)

    def interval(key):
        # blank means "unchanged" for an interval, never "cleared"
        v = d.get(key)
        if v is None or not str(v).strip():
            v = old.get(key)
        return whole_number(v)

    f = {
        "title": str(pick("title", "") or "").strip(),
        "interval_type": "time"
        if str(pick("interval_type", "miles") or "").strip().lower() == "time"
        else "miles",
        "notes": str(pick("notes", "") or "").strip() or None,
        "last_done_date": str(pick("last_done_date", "") or "").strip() or None,
    }
    try:
        f["interval_miles"], f["interval_months"] = interval("interval_miles"), interval("interval_months")
        # blank *does* clear a manual baseline
        f["last_done_odometer"] = whole_number(pick("last_done_odometer"))
    except ValueError:
        return None, "Mileage and interval values must be whole numbers"
    # blank clears the estimate; leaving it out keeps the stored one
    f["estimated_cost"], err = parse_money(pick("estimated_cost"), "Estimated cost")
    err = err or reminder_error(f)
    if err:
        return None, err
    f["interval_miles"] = f["interval_miles"] or 0
    return f, None


def reminder_error(f):
    """What is wrong with a reminder's fields, or None."""
    if not f["title"]:
        return "Title is required"
    if f["interval_type"] == "time":
        if not f["interval_months"] or f["interval_months"] <= 0:
            return "Month interval is required and must be greater than zero"
        if f["last_done_date"] and _rem_date(f["last_done_date"]) is None:
            return "Last-done date must be a valid date"
    else:
        if not f["interval_miles"] or f["interval_miles"] <= 0:
            return "Mileage interval is required and must be greater than zero"
        if f["last_done_odometer"] is not None and f["last_done_odometer"] < 0:
            return "Last-done mileage cannot be negative"
    return None
