"""Importing vehicles from a CSV file, for admins: each row checked and shown,
then the rows that passed added. A row can name the vehicle's owner and the
editors it is shared with, by username; without an owner it is the admin's."""

import csv
import re

from flask import Blueprint, g, jsonify, request

from .auth import role_required
from .db import get_db
from .importer import csv_upload, parse_date, read_csv
from .sharing import replace_access
from .web import fail

bp = Blueprint("vehicle_import", __name__)

# Each field and the headers that mean it, compared without case, spaces or
# punctuation.
COLUMNS = {
    "year": ("year",),
    "make": ("make", "manufacturer"),
    "model": ("model",),
    "vin": ("vin",),
    "purchase_date": ("purchasedate", "purchased", "dateofpurchase"),
    "owner": ("owner", "ownerusername"),
    "shared_with": ("sharedwith", "shared", "access", "users"),
}
REQUIRED = ("year", "make", "model")


def squash(header):
    return re.sub(r"[^a-z0-9]", "", (header or "").lower())


def column_map(headers):
    """{field: header} for the fields the file has; Year, Make and Model are
    required."""
    found = {squash(h): h for h in headers}
    cols = {}
    for field, names in COLUMNS.items():
        header = next((found[n] for n in names if n in found), None)
        if header is not None:
            cols[field] = header
    missing = [f.title() for f in REQUIRED if f not in cols]
    if missing:
        fail(f"The file needs a column for {', '.join(missing)}.")
    return cols


class Checker:
    """Checks rows one at a time against the users and the VINs already in the
    garage, and the VINs of the rows before."""

    def __init__(self, conn):
        self.users = {r["username"].lower(): r for r in conn.execute("SELECT id, username, role FROM users")}
        self.vins = {r[0].upper() for r in conn.execute("SELECT vin FROM cars WHERE vin IS NOT NULL")}

    def row(self, values, rn):
        errs = []
        year = values.get("year", "")
        if not year.isdigit():
            errs.append(f'Year "{year}" is not a whole number' if year else "Year empty")
        car = {"year": int(year) if year.isdigit() else year}
        for field in ("make", "model"):
            car[field] = values.get(field, "")
            if not car[field]:
                errs.append(f"{field.title()} empty")
        car["purchase_date"] = self.date(values.get("purchase_date", ""), errs)
        car["owner"], car["owner_id"] = self.owner(values.get("owner", ""), errs)
        car["shared_with"], car["shared_ids"] = self.shared(
            values.get("shared_with", ""), car["owner_id"], errs
        )
        car["vin"] = self.vin(values.get("vin", ""), errs)
        car.update(_row_num=rn, _errors=errs, _valid=not errs)
        return car

    def date(self, raw, errs):
        day = parse_date(raw)
        if raw and not day:
            errs.append(f'Purchase date "{raw}" not understood')
        return day

    def owner(self, name, errs):
        if not name:
            return g.user["username"], g.user["id"]
        user = self.users.get(name.lower())
        if not user:
            errs.append(f'No user "{name}"')
            return name, None
        return user["username"], user["id"]

    def shared(self, raw, owner_id, errs):
        """The editors named, other than the owner. Admins see every vehicle
        already, so naming one changes nothing."""
        names, ids = [], []
        for name in filter(None, (n.strip() for n in re.split(r"[;,|]", raw))):
            user = self.users.get(name.lower())
            if not user:
                errs.append(f'No user "{name}"')
            elif user["role"] == "editor" and user["id"] != owner_id and user["id"] not in ids:
                names.append(user["username"])
                ids.append(user["id"])
        return names, ids

    def vin(self, raw, errs):
        """The VIN in capitals, which must not be in the garage or an earlier
        row already. Checked last, so only a row that passes claims it."""
        vin = re.sub(r"\s", "", raw).upper()
        if vin and vin in self.vins:
            errs.append(f"VIN {vin} is already in the garage")
        elif vin and not errs:
            self.vins.add(vin)
        return vin or None


def checked_rows(conn, file):
    try:
        reader = read_csv(file)
        cols = column_map(reader.fieldnames or [])
        check = Checker(conn)
        return [
            check.row({f: (row.get(h) or "").strip() for f, h in cols.items()}, rn)
            for rn, row in enumerate(reader, start=2)
        ]
    except csv.Error as e:
        fail(f"The file could not be read: {e}")


def add_rows(conn, rows):
    for r in rows:
        cur = conn.execute(
            "INSERT INTO cars (user_id,year,make,model,vin,purchase_date) VALUES (?,?,?,?,?,?)",
            (r["owner_id"], r["year"], r["make"], r["model"], r["vin"], r["purchase_date"]),
        )
        replace_access(conn, "car_id", cur.lastrowid, r["shared_ids"])
    conn.commit()


@bp.route("/api/import/vehicles", methods=["POST"])
@role_required("admin")
def import_vehicles():
    """Check every row of the CSV sent; with commit=1, also add the rows that
    pass, all in one transaction."""
    file = csv_upload()
    conn = get_db()
    rows = checked_rows(conn, file)
    valid = [r for r in rows if r["_valid"]]
    committing = request.form.get("commit") == "1"
    if committing:
        add_rows(conn, valid)
    conn.close()
    return jsonify({"rows": rows, "valid_count": len(valid), "added": len(valid) if committing else 0})
