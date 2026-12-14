"""A database shaped like one an early Garage Logbook made, from before every
migration the app runs at start: no per-user vehicles, a viewer role, no
Inspection type, no file types, mileage-only reminders, and none of the tables
added since (parts, links, vendors, settings, app_meta)."""

import sqlite3

SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password TEXT NOT NULL, display_name TEXT,
    role TEXT NOT NULL DEFAULT 'viewer' CHECK(role IN ('admin','editor','viewer')),
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE cars (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL, make TEXT NOT NULL, model TEXT NOT NULL,
    vin TEXT, image TEXT, purchase_date TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE maintenance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id INTEGER NOT NULL, title TEXT NOT NULL,
    maintenance_type TEXT NOT NULL CHECK(maintenance_type IN ('Repair','Maintenance','Upgrade')),
    service_date TEXT NOT NULL, odometer INTEGER,
    parts_vendor TEXT, cost REAL, notes TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE CASCADE
);
CREATE TABLE maintenance_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    maintenance_id INTEGER NOT NULL, filename TEXT NOT NULL, original_name TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (maintenance_id) REFERENCES maintenance(id) ON DELETE CASCADE
);
CREATE TABLE service_reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id INTEGER NOT NULL, title TEXT NOT NULL,
    interval_miles INTEGER NOT NULL DEFAULT 0,
    last_done_odometer INTEGER, notes TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE CASCADE
);
"""

# The password of both users is "secret", hashed the way the app does.
SECRET = "00112233445566778899aabbccddeeff$"

ROWS = [
    "INSERT INTO users (id,username,password,display_name,role) VALUES (1,'boss',?,'Boss','admin')",
    "INSERT INTO users (id,username,password,display_name,role) VALUES (2,'watcher',?,'W','viewer')",
]
DATA = """
INSERT INTO cars (id,year,make,model) VALUES (1,1999,'Honda','Civic'), (2,2004,'Mazda','Miata');
INSERT INTO maintenance (id,car_id,title,maintenance_type,service_date,odometer,parts_vendor,cost)
VALUES (1,1,'Oil','Maintenance','2020-01-01',1000,'Auto Zone',20),
       (2,1,'Oil','Maintenance','2020-06-01',4000,'AutoZone',22),
       (3,1,'Oil','Maintenance','2021-01-01',7000,'AutoZone',25),
       (4,2,'Brakes','Repair','2021-02-02',50000,'  napa ',100),
       (5,2,'Wax','Upgrade','2021-03-03',NULL,'',5);
INSERT INTO maintenance_images (maintenance_id,filename,original_name) VALUES (4,'a.jpg','a.jpg');
INSERT INTO service_reminders (car_id,title,interval_miles,last_done_odometer) VALUES (1,'Oil',3000,7000);
"""


def build_old_db(path, password_hash):
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    for row in ROWS:
        conn.execute(row, (password_hash,))
    conn.executescript(DATA)
    conn.commit()
    conn.close()


def schema(path):
    """Every table and index as SQLite stores it, one line each, with runs of
    whitespace folded so only the meaning is compared."""
    conn = sqlite3.connect(path)
    rows = conn.execute("SELECT type, name, sql FROM sqlite_master ORDER BY type, name").fetchall()
    conn.close()
    return [f"{kind} {name}: {' '.join((sql or '').split())}" for kind, name, sql in rows]
