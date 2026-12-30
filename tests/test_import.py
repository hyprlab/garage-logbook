"""Importing records from a CSV file: a preview with each row checked, then
the rows the user keeps."""

import io
import json

import pytest
from conftest import add_car, error, login, make_user

CSV = """Title,Kind,Date,Miles,Shop,Price,Notes
Oil change,service,03/05/2024,"12,345 mi",Napa,$45.50,synthetic
Brakes,Repair,2024/1/9,,,"1,234.567",
,Upgrade,2024-02-01,100,,,
Wiper,Wash,Jan 5 2024,1.2.3,,1.2.3,
Tires,mod,not a date,,,,
Paint,,5 January 2024,,,,
"""
MAPPING = {
    "Title": "title",
    "Kind": "maintenance_type",
    "Date": "service_date",
    "Miles": "odometer",
    "Shop": "parts_vendor",
    "Price": "cost",
    "Notes": "notes",
}


@pytest.fixture
def importer(app, admin):
    make_user(admin, "imp", permissions={"can_import": True})
    return login(app, "imp")


@pytest.fixture
def cid(importer):
    return add_car(importer)["id"]


def preview(client, cid, text=CSV, mapping=None, name="records.csv", encoding="utf-8"):
    data = {"file": (io.BytesIO(text.encode(encoding)), name), "car_id": str(cid)}
    if mapping is not None:
        data["mapping"] = mapping if isinstance(mapping, str) else json.dumps(mapping)
    return client.post("/api/import/preview", data=data)


def test_editors_cannot_import_by_default(editor):
    assert editor.post("/api/import/preview").status_code == 403


def test_preview_checks_its_input(importer, other, cid):
    assert error(importer.post("/api/import/preview", data={})) == "No CSV"
    assert error(preview(importer, cid, name="x.txt")) == "Must be .csv"
    assert error(preview(importer, cid, mapping="{bad")) == "Invalid mapping"
    assert error(preview(importer, "", mapping={})) == "Vehicle required"
    r = preview(importer, add_car(other)["id"], mapping={})
    assert (r.status_code, error(r)) == (404, "Vehicle not found")
    assert error(preview(importer, cid, text="", mapping={"a": "title"})) == "No headers"
    r = preview(importer, cid, mapping={"Title": "title", "Kind": "bogus"})
    assert (r.status_code, error(r)) == (400, "Required: Service Date")
    assert error(preview(importer, cid, mapping={"Notes": "notes"})) == "Required: Title, Service Date"


def test_preview_without_a_mapping_lists_the_headers(importer, cid):
    for mapping in (None, {"Title": ""}):
        body = preview(importer, cid, mapping=mapping).get_json()
        assert body["csv_headers"] == list(MAPPING)
        assert (body["row_count"], body["preview_rows"], body["valid_count"]) == (6, [], 0)
        assert body["target_car"]["id"] == cid


def test_preview_checks_each_row(importer, cid):
    body = preview(importer, cid, mapping=MAPPING).get_json()
    rows = body["preview_rows"]
    assert (body["row_count"], body["valid_count"]) == (6, 4)
    keep = (
        "title",
        "maintenance_type",
        "service_date",
        "odometer",
        "parts_vendor",
        "cost",
        "notes",
        "_valid",
    )
    assert [tuple(r[k] for k in keep) for r in rows] == [
        ("Oil change", "Maintenance", "2024-03-05", 12345, "Napa", 45.5, "synthetic", True),
        ("Brakes", "Repair", "2024-01-09", None, None, 1234.567, None, True),
        ("", "Upgrade", "2024-02-01", 100, None, None, None, False),
        ("Wiper", "Maintenance", "2024-01-05", None, None, None, None, True),
        ("Tires", "Upgrade", "not a date", None, None, None, None, False),
        ("Paint", "Maintenance", "2024-01-05", None, None, None, None, True),
    ]
    assert [r["_row_num"] for r in rows] == [2, 3, 4, 5, 6, 7]
    assert body["errors"] == [
        "Row 4: Title empty",
        'Row 5: Unknown type "Wash"',
        "Row 5: Bad odo",
        "Row 5: Bad cost",
        'Row 6: Invalid date "not a date"',
    ]


def test_preview_without_optional_columns(importer, cid):
    rows = preview(importer, cid, mapping={"Title": "title", "Date": "service_date"}).get_json()[
        "preview_rows"
    ]
    assert (rows[0]["maintenance_type"], rows[0]["odometer"], rows[0]["cost"]) == ("Maintenance", None, None)


def test_preview_reads_latin_1(importer, cid):
    text = "Title,Date\nVidange moteur à huile,2024-01-01\n"
    rows = preview(
        importer, cid, text=text, mapping={"Title": "title", "Date": "service_date"}, encoding="latin-1"
    )
    assert rows.get_json()["preview_rows"][0]["title"] == "Vidange moteur à huile"


def test_commit(importer, other, cid):
    rows = preview(importer, cid, mapping=MAPPING).get_json()["preview_rows"]
    rows.append({"_valid": True, "title": "Forced", "maintenance_type": "Wash", "service_date": "2024-05-05"})
    rows.append({"_valid": True, "title": "No date", "service_date": " "})
    r = importer.post("/api/import/commit", json={"car_id": cid, "rows": rows})
    assert r.get_json() == {"imported": 5, "skipped": 3}
    recs = {m["title"]: m for m in importer.get(f"/api/cars/{cid}/maintenance").get_json()}
    assert set(recs) == {"Oil change", "Brakes", "Wiper", "Paint", "Forced"}
    assert (recs["Oil change"]["odometer"], recs["Oil change"]["cost"]) == (12345, 45.5)
    assert recs["Forced"]["maintenance_type"] == "Maintenance"


def test_commit_checks_its_input(importer, other):
    r = importer.post("/api/import/commit", json={"car_id": 1})
    assert (r.status_code, error(r)) == (400, "Car ID and rows required")
    r = importer.post("/api/import/commit", json={"car_id": add_car(other)["id"], "rows": [{}]})
    assert (r.status_code, error(r)) == (404, "Not found")


@pytest.mark.parametrize(
    "raw, day",
    [
        ("2024-03-05", "2024-03-05"),
        ("3/5/2024", "2024-03-05"),
        ("2024/3/5", "2024-03-05"),
        ("Mar 5, 2024", "2024-03-05"),
        ("13/40/2024", None),
        ("2024-02-30", None),
        ("2024/13/01", None),
        ("", None),
    ],
)
def test_dates_that_do_not_exist_are_refused(garage, raw, day):
    from garage.importer import parse_date

    assert parse_date(raw) == day
