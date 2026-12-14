"""Units and money. Each user picks the currency and the distance unit the app
shows. They are labels only: amounts and odometer readings are stored as typed
and never converted (unless the user asks, see settings.py), so changing
either relabels what is already there."""

import contextlib
import json
import unicodedata
from datetime import date

DISTANCE_UNITS = {"mi": "miles", "km": "kilometers"}


def _currencies():
    """Every currency that is legal tender somewhere today, as (code, name)
    sorted by name, from the Unicode CLDR data Babel ships."""
    from babel import Locale
    from babel.numbers import get_currency_name, get_territory_currencies

    codes = {"USD"}
    for t in Locale("en", "US").territories:
        with contextlib.suppress(Exception):
            codes.update(get_territory_currencies(t, date.today(), tender=True))
    return sorted(((c, get_currency_name(c, locale="en_US")) for c in codes), key=lambda c: c[1].lower())


CURRENCIES = _currencies()
CURRENCY_CODES = {c for c, _ in CURRENCIES}


def saved_settings(conn, uid):
    """What a user saved in Settings, {} when nothing (readable) is saved or
    what is saved is not an object."""
    row = conn.execute("SELECT settings FROM user_settings WHERE user_id=?", (uid,)).fetchone()
    try:
        saved = json.loads(row["settings"]) if row else {}
    except (ValueError, TypeError):
        return {}
    return saved if isinstance(saved, dict) else {}


def user_units(conn, uid):
    """(currency code, distance unit) from a user's settings, defaulting to
    US dollars and miles."""
    s = saved_settings(conn, uid)
    cur, du = s.get("currency"), s.get("distance_unit")
    cur = cur if isinstance(cur, str) and cur in CURRENCY_CODES else "USD"
    return cur, (du if isinstance(du, str) and du in DISTANCE_UNITS else "mi")


def format_money(v, code="USD"):
    """$1,234.56, ¥1,235, CHF 1,234.50: the browser's en-US currency format."""
    from babel.numbers import get_currency_precision, get_currency_symbol

    sym, dec = get_currency_symbol(code, locale="en_US"), get_currency_precision(code)
    gap = " " if sym[-1:].isalpha() else ""
    return f"{sym}{gap}{float(v):,.{dec}f}"


def parse_money(raw, label):
    """(value, error) for an optional amount: None when blank. A currency
    sign, spaces and thousands commas are ignored. Three decimals, for the
    dinars and rials that use them."""
    raw = "".join(
        ch
        for ch in str(raw if raw is not None else "")
        if ch != "," and not ch.isspace() and unicodedata.category(ch) != "Sc"
    )
    if not raw:
        return None, None
    try:
        v = round(float(raw), 3)
    except ValueError:
        return None, f"{label} must be a number."
    if v != v or v in (float("inf"), float("-inf")):
        return None, f"{label} must be a number."
    if v < 0:
        return None, f"{label} cannot be negative."
    return v, None
