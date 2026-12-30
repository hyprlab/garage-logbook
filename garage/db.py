"""The SQLite database: where it lives and how a connection is opened and
released."""

import contextlib
import os
import sqlite3

from flask import g, has_request_context

try:
    import fcntl
except ImportError:  # non-POSIX; single-process only
    fcntl = None

# The folder holding app.py, static/ and templates/.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE = os.environ.get("DATABASE_PATH", os.path.join(ROOT, "garage_logbook.db"))


def data_dir():
    """The folder the database is in, where restores do their work too."""
    return os.path.dirname(os.path.abspath(DATABASE))


@contextlib.contextmanager
def startup_lock():
    """Held by one worker process at a time: gunicorn imports the app once
    per worker, so whatever a start creates or migrates would otherwise be
    done by all of them at once."""
    lock_path = DATABASE + ".init.lock"
    with contextlib.suppress(Exception):
        os.makedirs(data_dir(), exist_ok=True)
    if fcntl is None:
        yield
        return
    with open(lock_path, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def get_db():
    conn = sqlite3.connect(DATABASE, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    # Track the connection so teardown_request can roll back and close it even if
    # the view raises before reaching its own conn.close(). Without this, a failed
    # write leaves an open transaction pinned by the logged traceback, and every
    # later write fails with "database is locked" until the worker recycles.
    if has_request_context():
        if "_db_conns" not in g:
            g._db_conns = []
        g._db_conns.append(conn)
    return conn


def close_db_conns(exc):
    """Release any connection a view opened, rolling back if it failed."""
    for conn in g.pop("_db_conns", []):
        try:
            if exc is not None:
                conn.rollback()
            conn.close()
        except Exception:
            pass
