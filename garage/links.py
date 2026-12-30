"""Links. Records and reminders can each keep links: where to buy a part, a
diagram, the manual, a how-to video. A link is a web address and an optional
label."""

import json
import re
from urllib.parse import urlsplit

LINKS_MAX = 50
LINK_TABLES = {
    "maintenance": ("maintenance_links", "maintenance_id"),
    "reminder": ("reminder_links", "reminder_id"),
}
UNREADABLE = "The links could not be read."


def clean_link_url(raw):
    """(url, error): http and https only, so a stored link can never run
    script when opened. An address typed without a scheme gets https://."""
    u = str(raw or "").strip()
    if not u:
        return None, None
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", u):
        u = "https://" + u.lstrip("/")
    if len(u) > 2000:
        return None, "A link can be at most 2,000 characters."
    try:
        parts = urlsplit(u)
    except ValueError:
        parts = None
    if (
        not parts
        or parts.scheme.lower() not in ("http", "https")
        or not parts.hostname
        or any(c.isspace() for c in u)
    ):
        return (
            None,
            f'"{str(raw).strip()[:80]}" is not a web address. Use one that starts with http or https.',
        )
    return u, None


def parse_link(item):
    """(link, error) for one line; link is None for a blank line."""
    if not isinstance(item, dict):
        return None, UNREADABLE
    label = " ".join(str(item.get("label") or "").split())[:200]
    url, err = clean_link_url(item.get("url"))
    if err:
        return None, err
    if not url:
        return None, "Each link needs a web address." if label else None
    return {"url": url, "label": label or None}, None


def parse_links_input(raw):
    """(links, error) from a list, or the JSON of one. links is None when
    nothing was sent (older clients), which leaves the stored links alone."""
    if raw is None:
        return None, None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "[]")
        except ValueError:
            return None, UNREADABLE
    if not isinstance(raw, list):
        return None, UNREADABLE
    links = []
    for item in raw:
        link, err = parse_link(item)
        if err:
            return None, err
        if link:
            links.append(link)
    if len(links) > LINKS_MAX:
        return None, f"Up to {LINKS_MAX} links can be added."
    return links, None


def save_links(conn, kind, owner_id, links):
    table, col = LINK_TABLES[kind]
    conn.execute(f"DELETE FROM {table} WHERE {col}=?", (owner_id,))
    conn.executemany(
        f"INSERT INTO {table} ({col},position,url,label) VALUES (?,?,?,?)",
        [(owner_id, i, link["url"], link["label"]) for i, link in enumerate(links)],
    )


def load_links(conn, kind, owner_id):
    table, col = LINK_TABLES[kind]
    rows = conn.execute(
        f"SELECT id,url,label FROM {table} WHERE {col}=? ORDER BY position, id", (owner_id,)
    ).fetchall()
    return [dict(link) for link in rows]


def link_text(link):
    return f"{link['label']} ({link['url']})" if link["label"] else link["url"]
