"""The CSV export, and the PDF exports: one history, or one PDF per record."""

import csv
import io
import zipfile

import pytest
from conftest import PDF, add_car, add_record, error, png, upload


@pytest.fixture
def car(editor):
    return add_car(editor, year=2015, make="Mazda", model="MX 5")


def test_csv_export(editor, car):
    add_record(editor, car["id"], title="Old", service_date="2023-01-01", cost="5")
    parts = [{"name": "Pads", "vendor": "Napa", "cost": "50"}, {"name": "Clips"}]
    links = [{"url": "a.io", "label": "Shop"}, {"url": "b.io"}]
    add_record(editor, car["id"], title="Brakes", odometer="1200", parts=parts, labor="20", links=links)
    r = editor.get(f"/api/cars/{car['id']}/export")
    assert r.status_code == 200
    assert r.mimetype == "text/csv"
    assert r.headers["Content-Disposition"] == 'attachment; filename="2015_Mazda_MX_5_maintenance.csv"'
    rows = list(csv.reader(io.StringIO(r.get_data(as_text=True))))
    assert rows[0] == [
        "Title",
        "Type",
        "Service Date",
        "Odometer",
        "Vendor",
        "Cost",
        "Notes",
        "Labor",
        "Shipping",
        "Tax",
        "Parts",
        "Links",
    ]
    assert rows[1] == [
        "Brakes",
        "Maintenance",
        "2024-03-01",
        "1200",
        "",
        "70.0",
        "",
        "20.0",
        "",
        "",
        "Pads, Napa, 50.00; Clips",
        "Shop (https://a.io); https://b.io",
    ]
    assert rows[2] == ["Old", "Maintenance", "2023-01-01", "", "", "5.0", "", "", "", "", "", ""]


def test_exports_of_another_users_car_are_not_found(other, car):
    for path in ("export", "export.pdf", "export-records?ids=1"):
        r = other.get(f"/api/cars/{car['id']}/{path}")
        assert (r.status_code, error(r)) == (404, "Not found"), path


def test_pdf_history_needs_records(editor, car):
    r = editor.get(f"/api/cars/{car['id']}/export.pdf")
    assert (r.status_code, error(r)) == (400, "This vehicle has no records to export")


def test_pdf_of_one_record_is_a_record_sheet(editor, car):
    add_record(editor, car["id"], title="Oil & Filter", service_date="2024-03-01", cost="45")
    r = editor.get(f"/api/cars/{car['id']}/export.pdf")
    assert r.status_code == 200 and r.mimetype == "application/pdf"
    assert (
        r.headers["Content-Disposition"] == 'attachment; filename="2015-mazda-mx-5-oil-filter-2024-03-01.pdf"'
    )
    assert r.data.startswith(b"%PDF")


def test_pdf_history_with_everything(admin, editor, car):
    editor.put(f"/api/cars/{car['id']}", data={"image": upload(png(), "car.png")})
    parts = [{"name": "Pads", "vendor": "Napa", "cost": "50"}]
    files = {
        "gallery": upload(png(), "p.png"),
        "documents": [upload(PDF, "receipt.pdf"), upload(PDF, "receipt.pdf")],
    }
    add_record(
        editor, car["id"], title="Brakes", parts=parts, tax="4", notes="n", links=[{"url": "a.io"}], **files
    )
    add_record(editor, car["id"], title="Oil", maintenance_type="Repair", odometer="9000", cost="30")
    for client in (editor, admin):
        r = client.get(f"/api/cars/{car['id']}/export.pdf?sort=cost_desc")
        assert r.status_code == 200
        assert (
            r.headers["Content-Disposition"] == 'attachment; filename="2015-mazda-mx-5-service-history.pdf"'
        )
        assert r.data.startswith(b"%PDF") and b"/EmbeddedFile" in r.data


@pytest.mark.parametrize(
    "ids, message",
    [
        ("", "Choose at least one record"),
        ("1,x", "Invalid record list"),
        (
            ",".join(str(i) for i in range(1, 52)),
            "Export up to 50 records at a time, or use Export all records as one PDF",
        ),
        ("999", "No records to export"),
    ],
)
def test_record_pdfs_check_the_list(editor, car, ids, message):
    r = editor.get(f"/api/cars/{car['id']}/export-records?ids={ids}")
    assert (r.status_code, error(r)) == (400, message)


def test_record_pdfs_one_record_is_one_pdf(editor, car):
    rec = add_record(editor, car["id"], title="Oil")
    r = editor.get(f"/api/cars/{car['id']}/export-records?ids={rec['id']}")
    assert r.mimetype == "application/pdf"
    assert r.headers["Content-Disposition"] == 'attachment; filename="2015-mazda-mx-5-oil-2024-03-01.pdf"'


def test_record_pdfs_several_are_a_zip(editor, car):
    ids = [add_record(editor, car["id"], title="Oil")["id"] for _ in range(2)]
    ids.append(add_record(editor, car["id"], title="Tires", service_date="2024-04-01")["id"])
    add_record(editor, car["id"], title="Not chosen")
    r = editor.get(f"/api/cars/{car['id']}/export-records?ids={','.join(map(str, ids))}&sort=date_asc")
    assert r.mimetype == "application/zip"
    assert r.headers["Content-Disposition"] == 'attachment; filename="2015-mazda-mx-5-service-records.zip"'
    with zipfile.ZipFile(io.BytesIO(r.data)) as z:
        assert z.namelist() == [
            "2015-mazda-mx-5-oil-2024-03-01.pdf",
            "2015-mazda-mx-5-oil-2024-03-01-2.pdf",
            "2015-mazda-mx-5-tires-2024-04-01.pdf",
        ]
        assert all(z.read(n).startswith(b"%PDF") for n in z.namelist())
