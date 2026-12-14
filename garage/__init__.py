"""Garage Logbook's server. create_app() builds the Flask app from the modules
here, one per concern; app.py, the entry point, calls it with the version."""

import os

from flask import Flask

from . import (
    backup,
    cars,
    csv_export,
    errors,
    filters,
    importer,
    pages,
    pdf_export,
    records,
    reminders,
    restore_upload,
    security,
    settings,
    sharing,
    stats,
    turnstile,
    uploads,
    users,
    vehicle_import,
    vendors,
)
from .auth import load_user
from .db import ROOT, close_db_conns
from .schema import init_db

BLUEPRINTS = (
    pages,
    uploads,
    settings,
    turnstile,
    vendors,
    users,
    cars,
    records,
    reminders,
    csv_export,
    pdf_export,
    backup,
    restore_upload,
    importer,
    vehicle_import,
    sharing,
    stats,
)


def create_app(version):
    """The app, its database made or brought up to date."""
    app = Flask(__name__, root_path=ROOT)
    app.config["APP_VERSION"] = version
    app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY", "change-this-to-a-random-secret-key-in-production"
    )
    app.config["UPLOAD_FOLDER"] = os.environ.get("UPLOAD_FOLDER", os.path.join(ROOT, "static", "uploads"))
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024
    errors.register(app)
    security.register(app)
    filters.register(app)
    app.before_request(load_user)
    app.teardown_request(close_db_conns)
    for module in BLUEPRINTS:
        app.register_blueprint(module.bp)
    init_db()
    return app
