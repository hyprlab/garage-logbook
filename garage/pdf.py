"""A printable service history, laid out as HTML (templates/pdf.html) and
rendered by WeasyPrint. One record becomes a record sheet; several become a
history with a table of every record and a page of detail for each that has
notes, parts, photos or receipts."""

import os
import re
import unicodedata
from datetime import date
from urllib.parse import unquote

from flask import current_app, g, render_template, request

from .auth import can_access_car
from .db import get_db
from .filters import fmt_day
from .links import load_links
from .parts import itemized, load_parts
from .units import DISTANCE_UNITS, user_units

PDF_SORTS = {
    "date_asc": "service_date ASC, id ASC",
    "cost_desc": "cost DESC",
    "cost_asc": "cost ASC",
    "odo_desc": "odometer DESC",
}


def pdf_slug(*parts):
    s = "-".join(str(p) for p in parts if p)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "export"


def pdf_url_fetcher():
    """A fetcher for local files from the app's static folder and the upload
    folder only. The template builds every URL itself, but a renderer that can
    be talked into fetching anything else is not worth the risk."""
    from weasyprint.urls import URLFetcher

    roots = [
        os.path.realpath(current_app.static_folder),
        os.path.realpath(current_app.config["UPLOAD_FOLDER"]),
    ]

    class LocalFetcher(URLFetcher):
        def fetch(self, url, headers=None):
            path = (
                os.path.realpath(unquote(url[len("file://") :].split("?")[0]))
                if url.startswith("file://")
                else ""
            )
            if not any(path == r or path.startswith(r + os.sep) for r in roots):
                raise ValueError(f"Blocked resource in PDF export: {url}")
            return super().fetch(url, headers)

    return LocalFetcher(allowed_protocols=("file",))


def pdf_record(conn, row, folder):
    """A record with the photos and documents still on disk, its parts and links."""
    d = dict(row)
    files = [
        dict(f)
        for f in conn.execute(
            "SELECT * FROM maintenance_images WHERE maintenance_id=? ORDER BY created_at", (row["id"],)
        ).fetchall()
    ]
    on_disk = [f for f in files if os.path.exists(os.path.join(folder, f["filename"]))]
    d["photos"] = [f for f in on_disk if f["file_type"] != "document"]
    d["documents"] = [f for f in on_disk if f["file_type"] == "document"]
    d["parts"] = load_parts(conn, row["id"])
    d["parts_subtotal"] = sum(p["cost"] or 0 for p in d["parts"])
    d["links"] = load_links(conn, "maintenance", row["id"])
    return d


def pdf_load(conn, cid, ids=None):
    """The car (with its owner's name, for admins) and its records in the
    requested order, each with the photos and documents still on disk."""
    car = can_access_car(conn, cid, g.user)
    if not car:
        return None, None
    car = dict(car)
    car["owner"] = None
    if g.user["role"] == "admin":
        u = conn.execute("SELECT display_name, username FROM users WHERE id=?", (car["user_id"],)).fetchone()
        car["owner"] = u and (u["display_name"] or u["username"])
    order = PDF_SORTS.get(request.args.get("sort", ""), "service_date DESC, id DESC")
    rows = conn.execute(f"SELECT * FROM maintenance WHERE car_id=? ORDER BY {order}", (cid,)).fetchall()
    if ids is not None:
        rows = [r for r in rows if r["id"] in ids]
    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], "maintenance")
    return car, [pdf_record(conn, r, folder) for r in rows]


def summary(records):
    """The history's figures: spending by type, first and last date, highest odometer."""
    by_type = {}
    for r in records:
        t = by_type.setdefault(
            r["maintenance_type"], {"type": r["maintenance_type"], "count": 0, "cost": 0.0}
        )
        t["count"] += 1
        t["cost"] += r["cost"] or 0
    dates = sorted(r["service_date"] for r in records if r["service_date"])
    odos = [r["odometer"] for r in records if r["odometer"]]
    return {
        "total_cost": sum(r["cost"] or 0 for r in records),
        "by_type": sorted(by_type.values(), key=lambda t: -t["cost"]),
        "first_date": dates[0] if dates else None,
        "last_date": dates[-1] if dates else None,
        "max_odo": max(odos) if odos else None,
    }


def pdf_html(car, records, uploads):
    car_photo = None
    if car.get("image") and os.path.exists(os.path.join(uploads, "cars", car["image"])):
        car_photo = "file://" + os.path.join(uploads, "cars", car["image"])
    conn = get_db()
    currency, dist = user_units(conn, g.user["id"])
    conn.close()
    detailed = [
        r
        for r in records
        if r["notes"] or itemized(r["parts"], r) or r["links"] or r["photos"] or r["documents"]
    ]
    return render_template(
        "pdf.html",
        currency=currency,
        dist=dist,
        dist_word=DISTANCE_UNITS[dist],
        car=car,
        car_name=f"{car['year']} {car['make']} {car['model']}",
        car_photo=car_photo,
        owner=car["owner"],
        records=records,
        single=len(records) == 1,
        detailed=detailed,
        **summary(records),
        uploads="file://" + os.path.join(uploads, "maintenance"),
        static="file://" + os.path.realpath(current_app.static_folder),
        exported=date.today(),
        version=current_app.config["APP_VERSION"],
        static_fonts=pdf_static_fonts(),
    )


def unique_name(name, used, rename, key=str):
    """name, or else the first of rename(2), rename(3), ... whose key is not
    in used yet. The key of the name returned is added to used."""
    n = 2
    while key(name) in used:
        name = rename(n)
        n += 1
    used.add(key(name))
    return name


def attachments_for(records, uploads):
    """Receipts travel inside the PDF as document attachments, under the names
    they were uploaded with, so every viewer lists them in its attachments panel."""
    from weasyprint import Attachment

    attachments, used = [], set()
    for r in records:
        for d in r["documents"]:
            stem, ext = os.path.splitext(d["original_name"] or "document.pdf")
            name = unique_name(stem + ext, used, lambda n, s=stem, e=ext: f"{s} ({n}){e}", str.lower)
            attachments.append(
                Attachment(
                    filename=os.path.join(uploads, "maintenance", d["filename"]),
                    name=name,
                    description=f"{r['title']}, {fmt_day(r['service_date'])}",
                )
            )
    return attachments


def pdf_render(car, records, font_config=None):
    """One PDF: a record sheet for a single record, a service history for more."""
    from weasyprint import HTML  # loaded on first export, not by every worker at start

    uploads = os.path.realpath(current_app.config["UPLOAD_FOLDER"])
    html = pdf_html(car, records, uploads)
    return HTML(string=html, base_url=current_app.static_folder, url_fetcher=pdf_url_fetcher()).write_pdf(
        optimize_images=True,
        jpeg_quality=82,
        dpi=200,
        attachments=attachments_for(records, uploads),
        font_config=font_config,
    )


def pdf_static_fonts():
    """The weights tools/build-pdf-fonts.py built, or none (variable font) without them."""
    folder = os.path.join(current_app.static_folder, "fonts", "pdf")
    weights = [w for w in (400, 600, 700, 800) if os.path.exists(os.path.join(folder, f"Inter-{w}.ttf"))]
    return weights if len(weights) == 4 else []


def pdf_name(car, record=None):
    if record:
        return (
            pdf_slug(car["year"], car["make"], car["model"], record["title"], record["service_date"]) + ".pdf"
        )
    return pdf_slug(car["year"], car["make"], car["model"], "service-history") + ".pdf"
