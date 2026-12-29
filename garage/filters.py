"""Template helpers: money, numbers and dates for the PDF export, and
static_url() and icon() for the pages, which the UI kit's templates call."""

import calendar
from datetime import date

from flask import current_app, url_for
from jinja2 import pass_context
from markupsafe import Markup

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


def static_url(filename):
    """A static file's address, with the version in it so an update is never
    served from the browser's cache."""
    return url_for("static", filename=filename, v=current_app.config["APP_VERSION"])


def icon(name):
    """An icon of the sprite in partials/icons.html, as the UI kit's templates
    ask for one."""
    return Markup('<svg class="i" aria-hidden="true"><use href="#i-{}"/></svg>').format(name)


def register(app):
    app.add_template_global(static_url)
    app.add_template_global(icon)
    app.add_template_filter(fmt_money, "money")
    app.add_template_filter(fmt_num, "num")
    app.add_template_filter(fmt_day, "day")
