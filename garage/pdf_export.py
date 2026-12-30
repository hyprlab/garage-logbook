"""The PDF export routes: a vehicle's whole history as one PDF, or the chosen
records as one PDF each."""

import io
import zipfile

from flask import Blueprint, request

from .auth import perm_required
from .db import get_db
from .pdf import pdf_load, pdf_name, pdf_render, pdf_slug, unique_name
from .web import download, fail

bp = Blueprint("pdf_export", __name__)

# Each PDF takes about a second to render; this many stays well inside the
# worker's 120 second timeout on slower hardware too.
PDF_BATCH_MAX = 50


def load_or_404(cid, ids=None):
    conn = get_db()
    car, records = pdf_load(conn, cid, ids)
    conn.close()
    if car is None:
        fail("Not found", 404)
    return car, records


def chosen_ids():
    """The record ids asked for; a bad list ends the request."""
    try:
        ids = {int(x) for x in request.args.get("ids", "").split(",") if x.strip()}
    except ValueError:
        fail("Invalid record list")
    if not ids:
        fail("Choose at least one record")
    if len(ids) > PDF_BATCH_MAX:
        fail(f"Export up to {PDF_BATCH_MAX} records at a time, or use Export all records as one PDF")
    return ids


def zip_of_pdfs(car, records):
    from weasyprint.text.fonts import FontConfiguration

    fonts, buf, used = FontConfiguration(), io.BytesIO(), set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:  # PDFs are compressed already
        for r in records:
            stem = pdf_name(car, r)[:-4]
            name = unique_name(stem + ".pdf", used, lambda n, s=stem: f"{s}-{n}.pdf")
            z.writestr(name, pdf_render(car, [r], fonts))
    return buf.getvalue()


@bp.route("/api/cars/<int:cid>/export.pdf")
@perm_required("can_export")
def export_pdf(cid):
    """Every record of one vehicle, combined into its service history."""
    car, records = load_or_404(cid)
    if not records:
        fail("This vehicle has no records to export")
    return download(
        pdf_render(car, records), "application/pdf", pdf_name(car, records[0] if len(records) == 1 else None)
    )


@bp.route("/api/cars/<int:cid>/export-records")
@perm_required("can_export")
def export_record_pdfs(cid):
    """The chosen records, one PDF each: the PDF itself for one record, a zip
    of them for several, since browsers stop a page saving many files at once."""
    car, records = load_or_404(cid, chosen_ids())
    if not records:
        fail("No records to export")
    if len(records) == 1:
        return download(pdf_render(car, records), "application/pdf", pdf_name(car, records[0]))
    name = pdf_slug(car["year"], car["make"], car["model"], "service-records") + ".zip"
    return download(zip_of_pdfs(car, records), "application/zip", name)
