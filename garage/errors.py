"""Errors the app answers itself: JSON on the API, plain text elsewhere."""

from flask import jsonify, request

from .restore_upload import RESTORE_CHUNK


def too_large(e):
    if request.path.startswith("/api/backup/restore/"):
        return jsonify(
            {"error": f"A piece of the backup was larger than {RESTORE_CHUNK // (1024 * 1024)} MB."}
        ), 413
    if request.path.startswith("/api/"):
        return jsonify({"error": "File too large (max 32MB)"}), 413
    return "File too large", 413


def server_error(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error"}), 500
    return "Internal server error", 500


def register(app):
    app.register_error_handler(413, too_large)
    app.register_error_handler(500, server_error)
