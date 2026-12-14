"""Uploaded files: vehicle photos in uploads/cars, a record's photos and
documents in uploads/maintenance. Saved under a random name; fetched only by
the vehicle's owner or an admin."""

import os
import uuid

from flask import Blueprint, current_app, g, request, send_from_directory

from .auth import can_access_car, login_required
from .db import get_db

bp = Blueprint("uploads", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "heic", "heif", "pdf"}
# Photos most browsers cannot show, saved as JPEG instead.
CONVERT_TO_JPEG = {"heic", "heif"}


def upload_folder():
    return current_app.config["UPLOAD_FOLDER"]


def allowed_file(fn):
    return "." in fn and fn.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_upload(file, subfolder):
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit(".", 1)[1].lower()
        folder = os.path.join(upload_folder(), subfolder)
        os.makedirs(folder, exist_ok=True)
        if ext in CONVERT_TO_JPEG:
            return save_as_jpeg(file, folder)
        fn = f"{uuid.uuid4().hex}.{ext}"
        file.save(os.path.join(folder, fn))
        return fn
    return None


def save_as_jpeg(file, folder):
    """An iPhone's HEIC photo, saved as a JPEG every browser and the PDF export
    can show. Turned upright, and without its metadata (location included).
    None when the file cannot be read as an image."""
    import pillow_heif
    from PIL import Image, ImageOps

    pillow_heif.register_heif_opener()
    fn = f"{uuid.uuid4().hex}.jpg"
    try:
        with Image.open(file.stream) as im:
            ImageOps.exif_transpose(im).convert("RGB").save(
                os.path.join(folder, fn), "JPEG", quality=88, optimize=True
            )
    except Exception as e:
        print(f"Could not convert {file.filename!r} to JPEG: {e}")
        return None
    return fn


def get_file_type(filename):
    if filename and filename.rsplit(".", 1)[1].lower() == "pdf":
        return "document"
    return "image"


def remove_upload(subfolder, filename):
    p = os.path.join(upload_folder(), subfolder, filename)
    if os.path.exists(p):
        os.remove(p)


def save_record_files(conn, mid):
    """Save the request's photos (gallery) and documents to record mid. Returns
    what was added. The reply has always called everything sent as a photo an
    image, though a PDF among them is stored as a document."""
    added = []
    for field, reported in (("gallery", "image"), ("documents", "document")):
        for f in request.files.getlist(field):
            fn = save_upload(f, "maintenance")
            if not fn:
                continue
            stored = get_file_type(fn) if field == "gallery" else "document"
            conn.execute(
                "INSERT INTO maintenance_images (maintenance_id,filename,original_name,file_type) VALUES (?,?,?,?)",
                (mid, fn, f.filename, stored),
            )
            added.append({"filename": fn, "original_name": f.filename, "file_type": reported})
    return added


@bp.route("/uploads/<path:filename>")
@login_required
def serve_upload(filename):
    # Every upload belongs to one vehicle: only its owner or an admin gets it.
    sub, _, name = filename.partition("/")
    conn = get_db()
    if sub == "cars":
        row = conn.execute("SELECT id AS car_id FROM cars WHERE image=?", (name,)).fetchone()
    elif sub == "maintenance":
        row = conn.execute(
            "SELECT m.car_id FROM maintenance_images mi JOIN maintenance m ON mi.maintenance_id=m.id"
            " WHERE mi.filename=?",
            (name,),
        ).fetchone()
    else:
        row = None
    allowed = row is not None and can_access_car(conn, row["car_id"], g.user)
    conn.close()
    if not allowed:
        return "Not found", 404
    return send_from_directory(upload_folder(), filename)
