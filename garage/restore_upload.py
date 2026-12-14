"""Receiving a backup to restore. It arrives in pieces, so a backup larger than
a proxy's limit on one request (Cloudflare's is 100 MB) still gets through:
start an upload, send each piece at its offset, then finish. The restore
itself runs in the background, and the page asks how it is going, so no
single request has to outlast a proxy's timeout either. The upload id is the
secret that lets the page keep asking after the restore has signed everyone
out."""

import os
import re
import secrets
import shutil
import threading

from flask import Blueprint, current_app, jsonify, request

from .auth import role_required
from .backup import BACKUP_MAX
from .db import data_dir
from .restore import (
    SPARE_DISK,
    restore_cleanup,
    restore_paths,
    restore_read_status,
    restore_status,
    run_restore,
)
from .web import fail

bp = Blueprint("restore_upload", __name__)

RESTORE_CHUNK = 90 * 1024 * 1024
RESTORE_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def open_upload(rid):
    """The status of an upload still taking pieces; otherwise the request ends."""
    if not RESTORE_ID_RE.match(rid):
        fail("Not found", 404)
    st = restore_read_status(rid)
    if not st or st.get("state") != "uploading":
        fail("This upload is no longer open. Start the restore again.", 409)
    return st


def upload_path(rid):
    return os.path.join(restore_paths(rid)[0], "backup.zip")


@bp.route("/api/backup/restore", methods=["POST"])
@role_required("admin")
def restore_start():
    d = request.get_json(silent=True) or {}
    try:
        size = int(d.get("size"))
    except (TypeError, ValueError):
        fail("The backup file size is missing.")
    if size <= 0:
        fail("The backup file is empty.")
    if size > BACKUP_MAX:
        fail("This backup is too large to restore.")
    restore_cleanup()
    if 2 * size > shutil.disk_usage(data_dir()).free - SPARE_DISK:  # the zip, then what it unpacks to
        fail("There is not enough free disk space to restore this backup.")
    rid = secrets.token_hex(16)
    os.makedirs(restore_paths(rid)[0])
    open(upload_path(rid), "wb").close()
    restore_status(rid, state="uploading", size=size)
    return jsonify({"id": rid, "chunk_size": RESTORE_CHUNK}), 201


@bp.route("/api/backup/restore/<rid>/chunk", methods=["PUT"])
@role_required("admin")
def restore_chunk(rid):
    st = open_upload(rid)
    request.max_content_length = RESTORE_CHUNK + 1024 * 1024
    try:
        offset = int(request.args.get("offset", ""))
    except ValueError:
        fail("The piece has no offset.")
    zpath = upload_path(rid)
    have = os.path.getsize(zpath)
    length = request.content_length or 0
    if offset + length == have and length:  # a retry of a piece already written
        return jsonify({"received": have})
    if offset != have:
        fail("A piece arrived out of order.", 409, received=have)
    if have + length > st["size"]:
        fail("The upload is larger than the backup file.")
    with open(zpath, "ab") as fh:
        shutil.copyfileobj(request.stream, fh, 1024 * 1024)
    received = os.path.getsize(zpath)
    if received != have + length:  # cut short: drop the partial piece so it can be sent again
        with open(zpath, "ab") as fh:
            fh.truncate(have)
        fail("The piece was cut short.", received=have)
    return jsonify({"received": received})


@bp.route("/api/backup/restore/<rid>/finish", methods=["POST"])
@role_required("admin")
def restore_finish(rid):
    st = open_upload(rid)
    received = os.path.getsize(upload_path(rid))
    if received != st["size"]:
        fail("The upload is not complete.", 409, received=received)
    restore_status(rid, state="restoring")
    app = current_app._get_current_object()
    threading.Thread(target=run_restore, args=(app, rid), name=f"restore-{rid[:8]}").start()
    return jsonify({"state": "restoring"}), 202


@bp.route("/api/backup/restore/<rid>")
def restore_progress(rid):
    """No sign-in needed: a finished restore has signed everyone out. The
    upload id, known only to the page that started it, is the key."""
    st = restore_read_status(rid) if RESTORE_ID_RE.match(rid) else None
    if not st:
        fail("Not found", 404)
    return jsonify({k: st.get(k) for k in ("state", "error", "version", "created") if st.get(k) is not None})
