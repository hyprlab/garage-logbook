"""Each change made to the schema since the first release, applied at start to
a database made before it. Every step checks whether it is needed, so running
them all again changes nothing. A step that fails is reported and skipped, and
the next start tries it again."""

import re

from .vendors import seed_vendors_from_records


def columns(conn, table):
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def table_sql(conn, table):
    """The CREATE statement SQLite keeps for a table, '' if it has none, None
    without the table."""
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    return (row["sql"] or "") if row else None


def add_user_columns(conn):
    cols = columns(conn, "users")
    if "must_change_password" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0")
    if "permissions" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN permissions TEXT NOT NULL DEFAULT '{}'")
    conn.commit()


def add_car_owner(conn):
    """Vehicles became per user; the ones already there go to the first admin."""
    if "user_id" not in columns(conn, "cars"):
        admin = conn.execute("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()
        admin_id = int(admin["id"]) if admin else 1
        conn.execute(f"ALTER TABLE cars ADD COLUMN user_id INTEGER NOT NULL DEFAULT {admin_id}")
        conn.commit()


def viewers_become_editors(conn):
    conn.execute("UPDATE users SET role='editor' WHERE role='viewer'")
    conn.commit()


def add_file_type(conn):
    if "file_type" not in columns(conn, "maintenance_images"):
        conn.execute("ALTER TABLE maintenance_images ADD COLUMN file_type TEXT NOT NULL DEFAULT 'image'")
        conn.commit()


def repair_images_foreign_key(conn):
    """Repair the maintenance_images foreign key left dangling by the pre-0.2.x
    Inspection-CHECK migration. That version renamed `maintenance` to a temp
    table without disabling foreign keys first; SQLite >=3.25 rewrites
    REFERENCES clauses in other tables to follow a rename, so this table ended
    up pointing at the temp table, which was then dropped. Result: every
    insert here fails with "no such table: main._maint_old"."""
    sql = table_sql(conn, "maintenance_images")
    if sql and ("_maint_old" in sql or "_m_old" in sql):
        conn.executescript("""PRAGMA foreign_keys=OFF;
            BEGIN;
            CREATE TABLE maintenance_images_new (id INTEGER PRIMARY KEY AUTOINCREMENT,
            maintenance_id INTEGER NOT NULL,filename TEXT NOT NULL,original_name TEXT,
            file_type TEXT NOT NULL DEFAULT 'image',created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (maintenance_id) REFERENCES maintenance(id) ON DELETE CASCADE);
            INSERT INTO maintenance_images_new (id,maintenance_id,filename,original_name,file_type,created_at)
            SELECT id,maintenance_id,filename,original_name,file_type,created_at FROM maintenance_images;
            DROP TABLE maintenance_images;
            ALTER TABLE maintenance_images_new RENAME TO maintenance_images;
            COMMIT;""")
        conn.commit()
        print("Migration: repaired dangling maintenance_images foreign key")


def add_inspection_type(conn):
    sql = table_sql(conn, "maintenance")
    if sql is not None and "Inspection" not in sql:
        conn.executescript("""PRAGMA foreign_keys=OFF;ALTER TABLE maintenance RENAME TO _m_old;
            CREATE TABLE maintenance (id INTEGER PRIMARY KEY AUTOINCREMENT,car_id INTEGER NOT NULL,title TEXT NOT NULL,
            maintenance_type TEXT NOT NULL CHECK(maintenance_type IN ('Repair','Maintenance','Upgrade','Inspection')),
            service_date TEXT NOT NULL,odometer INTEGER,parts_vendor TEXT,cost REAL,notes TEXT,
            created_at TEXT DEFAULT (datetime('now')),FOREIGN KEY (car_id) REFERENCES cars(id) ON DELETE CASCADE);
            INSERT INTO maintenance SELECT * FROM _m_old;DROP TABLE _m_old;PRAGMA foreign_keys=ON;""")
        conn.commit()


# Reminders gained a time-based mode, so interval_miles is no longer the only
# interval (pre-0.3.2 rows are all mileage-based), then an estimated cost.
REMINDER_COLUMNS = (
    ("interval_type", "TEXT NOT NULL DEFAULT 'miles'"),
    ("interval_months", "INTEGER"),
    ("last_done_date", "TEXT"),
    ("estimated_cost", "REAL"),
)


def add_reminder_columns(conn):
    cols = columns(conn, "service_reminders")
    for name, kind in REMINDER_COLUMNS:
        if name not in cols:
            conn.execute(f"ALTER TABLE service_reminders ADD COLUMN {name} {kind}")
    conn.commit()


def add_cost_columns(conn):
    """Records gained labor, shipping and tax, which add up with their parts."""
    cols = columns(conn, "maintenance")
    for col in ("labor", "shipping", "tax"):
        if col not in cols:
            conn.execute(f"ALTER TABLE maintenance ADD COLUMN {col} REAL")
    conn.commit()


def seed_vendors(conn):
    """One-time: fill each user's vendor list from the vendors already on their
    records. Recorded in app_meta so vendors removed later stay removed."""
    try:
        if conn.execute("SELECT 1 FROM app_meta WHERE key='vendors_seeded'").fetchone():
            return
        n = seed_vendors_from_records(conn)
        conn.execute("INSERT INTO app_meta (key,value) VALUES ('vendors_seeded',datetime('now'))")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    if n:
        print(f"Migration: saved {n} vendor(s) from existing records")


# The temporary names the Inspection step and its predecessor gave `maintenance`
# while rebuilding it, quoted or not, wherever another table still points at one.
DANGLING = re.compile(r"""(["'`]?)\b(_m_old|_maint_old)\b\1""")
# The table name at the head of a CREATE TABLE statement.
TABLE_NAME = re.compile(r"""^CREATE TABLE\s+(["'`]?)\w+\1""", re.I)


def rebuild_table(conn, name, create_sql):
    """Recreate a table from create_sql with its rows and indexes. With
    legacy_alter_table on, the final rename rewrites no other table."""
    indexes = [
        r["sql"]
        for r in conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL", (name,)
        )
    ]
    temp = f"{name}__repair"
    conn.execute(TABLE_NAME.sub(f'CREATE TABLE "{temp}"', create_sql, count=1))
    conn.execute(f'INSERT INTO "{temp}" SELECT * FROM "{name}"')
    conn.execute(f'DROP TABLE "{name}"')
    conn.execute(f'ALTER TABLE "{temp}" RENAME TO "{name}"')
    for sql in indexes:
        conn.execute(sql)


def repair_dangling_references(conn):
    """Point every table the Inspection step left referencing its dropped
    temporary table back at `maintenance`. SQLite rewrote the REFERENCES clauses
    of maintenance_parts and maintenance_links (and maintenance_images, which
    its own step repairs) to follow the rename, so inserts there failed."""
    rows = conn.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL"
    ).fetchall()
    broken = [(r["name"], r["sql"]) for r in rows if DANGLING.search(r["sql"])]
    if not broken:
        return
    conn.commit()
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("PRAGMA legacy_alter_table=ON")
    try:
        with conn:
            for name, sql in broken:
                rebuild_table(conn, name, DANGLING.sub("maintenance", sql))
    finally:
        conn.execute("PRAGMA legacy_alter_table=OFF")
        conn.execute("PRAGMA foreign_keys=ON")
    print(f"Migration: repaired the maintenance references of {', '.join(n for n, _ in broken)}")


MIGRATIONS = (
    ("users columns", add_user_columns),
    ("user_id", add_car_owner),
    ("viewer->editor", viewers_become_editors),
    ("file_type", add_file_type),
    ("maintenance_images FK", repair_images_foreign_key),
    ("Inspection CHECK", add_inspection_type),
    ("reminder interval columns", add_reminder_columns),
    ("labor, shipping and tax columns", add_cost_columns),
    ("vendors from records", seed_vendors),
    ("dangling maintenance references", repair_dangling_references),
)


def run_migrations(conn):
    for name, step in MIGRATIONS:
        try:
            step(conn)
        except Exception as e:
            print(f"Migration {name}: {e}")
