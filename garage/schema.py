"""The tables, made at every start when missing, then the migrations that
bring an older database up to date."""

import contextlib
import os

from .auth import hash_password
from .db import DATABASE, fcntl, get_db
from .migrations import run_migrations

SCHEMA = """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password TEXT NOT NULL, display_name TEXT,
        role TEXT NOT NULL DEFAULT 'editor' CHECK(role IN ('admin','editor')),
        permissions TEXT NOT NULL DEFAULT '{}',
        must_change_password INTEGER NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS cars (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        year INTEGER NOT NULL, make TEXT NOT NULL, model TEXT NOT NULL,
        vin TEXT, image TEXT, purchase_date TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS car_access (
        car_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
        PRIMARY KEY (car_id, user_id),
        FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE INDEX IF NOT EXISTS idx_car_access_user ON car_access(user_id);
    CREATE TABLE IF NOT EXISTS maintenance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        car_id INTEGER NOT NULL, title TEXT NOT NULL,
        maintenance_type TEXT NOT NULL CHECK(maintenance_type IN ('Repair','Maintenance','Upgrade','Inspection')),
        service_date TEXT NOT NULL, odometer INTEGER,
        parts_vendor TEXT, cost REAL, notes TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS maintenance_images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        maintenance_id INTEGER NOT NULL, filename TEXT NOT NULL,
        original_name TEXT, file_type TEXT NOT NULL DEFAULT 'image',
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (maintenance_id) REFERENCES maintenance(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS maintenance_parts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        maintenance_id INTEGER NOT NULL, position INTEGER NOT NULL DEFAULT 0,
        name TEXT NOT NULL, vendor TEXT, cost REAL,
        FOREIGN KEY (maintenance_id) REFERENCES maintenance(id) ON DELETE CASCADE
    );
    CREATE INDEX IF NOT EXISTS idx_parts_maintenance ON maintenance_parts(maintenance_id);
    CREATE TABLE IF NOT EXISTS maintenance_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        maintenance_id INTEGER NOT NULL, position INTEGER NOT NULL DEFAULT 0,
        url TEXT NOT NULL, label TEXT,
        FOREIGN KEY (maintenance_id) REFERENCES maintenance(id) ON DELETE CASCADE
    );
    CREATE INDEX IF NOT EXISTS idx_links_maintenance ON maintenance_links(maintenance_id);
    CREATE TABLE IF NOT EXISTS service_reminders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        car_id INTEGER NOT NULL, title TEXT NOT NULL,
        interval_type TEXT NOT NULL DEFAULT 'miles',
        interval_miles INTEGER NOT NULL DEFAULT 0,
        interval_months INTEGER,
        last_done_odometer INTEGER, last_done_date TEXT, notes TEXT,
        estimated_cost REAL,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS reminder_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reminder_id INTEGER NOT NULL, position INTEGER NOT NULL DEFAULT 0,
        url TEXT NOT NULL, label TEXT,
        FOREIGN KEY (reminder_id) REFERENCES service_reminders(id) ON DELETE CASCADE
    );
    CREATE INDEX IF NOT EXISTS idx_links_reminder ON reminder_links(reminder_id);
    CREATE TABLE IF NOT EXISTS vendors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL, match_key TEXT NOT NULL,
        created_at TEXT DEFAULT (datetime('now')),
        UNIQUE (user_id, match_key),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS app_meta (key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS user_settings (
        user_id INTEGER PRIMARY KEY,
        settings TEXT NOT NULL DEFAULT '{}',
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
"""


def init_db():
    """Serialized across worker processes: gunicorn imports the app once per
    worker, so without a lock all of them run the migrations concurrently and
    can interleave the table-rebuild steps."""
    lock_path = DATABASE + ".init.lock"
    with contextlib.suppress(Exception):
        os.makedirs(os.path.dirname(os.path.abspath(lock_path)), exist_ok=True)
    if fcntl is None:
        return _init_db()
    with open(lock_path, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            return _init_db()
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def _init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    add_default_admin(conn)
    conn.commit()
    run_migrations(conn)
    conn.close()


def add_default_admin(conn):
    """admin / admin on a new install, to be changed at the first sign-in."""
    if conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"] != 0:
        return
    # OR IGNORE: gunicorn runs several workers, each importing the app.
    # Without it the losers of the race crash on the UNIQUE username.
    cur = conn.execute(
        "INSERT OR IGNORE INTO users (username,password,display_name,role,permissions,must_change_password)"
        " VALUES (?,?,?,?,?,?)",
        ("admin", hash_password("admin"), "Administrator", "admin", "{}", 1),
    )
    if cur.rowcount:
        print("\n  Default admin: admin / admin — change immediately!\n")
