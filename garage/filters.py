"""Template filters for the PDF export: money, numbers and dates."""

import calendar
from datetime import date

from jinja2 import pass_context

from .units import format_money


@pass_context
def fmt_money(ctx, v):
    return "—" if v is None or v == "" else format_money(v, ctx.get("currency", "USD"))


def fmt_num(v):
    return "—" if v is None or v == "" else f"{int(float(v)):,}"


def fmt_day(v, style="long"):
    """'long' Sep 30, 2026; 'month' Sep 2026."""
    if not v:
        return "—"
    try:
        d = v if isinstance(v, date) else date.fromisoformat(str(v)[:10])
    except ValueError:
        return str(v)
    month = calendar.month_abbr[d.month]
    return f"{month} {d.year}" if style == "month" else f"{month} {d.day}, {d.year}"


def register(app):
    app.add_template_filter(fmt_money, "money")
    app.add_template_filter(fmt_num, "num")
    app.add_template_filter(fmt_day, "day")
