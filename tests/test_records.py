"""Service records: the plain fields, parts with labor, shipping and tax, and
links. Files on records are in test_record_files.py."""

import json

import pytest
from conftest import add_car, add_record, error


@pytest.fixture
def cid(editor):
    return add_car(editor)["id"]


def post(client, cid, **form):
    base = {"title": "T", "maintenance_type": "Repair", "service_date": "2024-01-01"}
    return client.post(f"/api/cars/{cid}/maintenance", data={**base, **form})


def test_add_record_plain(editor, cid):
    rec = add_record(
        editor, cid, title=" Oil ", odometer="12000", cost="45.5", parts_vendor=" Napa ", notes=" n "
    )
    assert (rec["title"], rec["maintenance_type"], rec["service_date"]) == (
        "Oil",
        "Maintenance",
        "2024-03-01",
    )
    assert (rec["odometer"], rec["cost"], rec["parts_vendor"], rec["notes"]) == (12000, 45.5, "Napa", "n")
    assert (rec["labor"], rec["shipping"], rec["tax"]) == (None, None, None)
    assert (rec["images"], rec["parts"], rec["links"], rec["reminders_reset"]) == ([], [], [], [])


def test_add_record_blanks_are_none(editor, cid):
    rec = add_record(editor, cid, odometer="", cost="", parts_vendor="", notes="")
    assert (rec["odometer"], rec["cost"], rec["parts_vendor"], rec["notes"]) == (None, None, None, None)


@pytest.mark.parametrize(
    "form, message",
    [
        ({"title": ""}, "Title, type, date required"),
        ({"service_date": ""}, "Title, type, date required"),
        ({"maintenance_type": "Wash"}, "Invalid type"),
        ({"parts": "not json"}, "The parts list could not be read."),
        ({"parts": '{"a": 1}'}, "The parts list could not be read."),
        ({"parts": '["x"]'}, "The parts list could not be read."),
        ({"parts": '[{"vendor": "Napa"}]'}, "Each part needs a name."),
        ({"parts": '[{"name": "a", "cost": "abc"}]'}, "A part cost must be a number."),
        ({"parts": '[{"name": "a", "cost": "-1"}]'}, "A part cost cannot be negative."),
        ({"parts": '[{"name": "a", "cost": "nan"}]'}, "A part cost must be a number."),
        ({"parts": json.dumps([{"name": "p"}] * 101)}, "A record can list up to 100 parts."),
        ({"parts": "[]", "labor": "x"}, "Labor must be a number."),
        ({"parts": "[]", "tax": "-2"}, "Tax cannot be negative."),
        ({"links": "nope"}, "The links could not be read."),
        ({"links": '[{"label": "manual"}]'}, "Each link needs a web address."),
        (
            {"links": '[{"url": "javascript:alert(1)"}]'},
            '"javascript:alert(1)" is not a web address. Use one that starts with http or https.',
        ),
        (
            {"links": '[{"url": "https://exa mple.com"}]'},
            '"https://exa mple.com" is not a web address. Use one that starts with http or https.',
        ),
        (
            {"links": json.dumps([{"url": "https://" + "a" * 2000}])},
            "A link can be at most 2,000 characters.",
        ),
        ({"links": json.dumps([{"url": "a.com"}] * 51)}, "Up to 50 links can be added."),
    ],
)
def test_add_record_checks_its_input(editor, cid, form, message):
    r = post(editor, cid, **form)
    assert (r.status_code, error(r)) == (400, message)


def test_itemized_cost_adds_itself_up(editor, cid):
    parts = [
        {"name": "  Oil  filter ", "vendor": " Napa ", "cost": "$1,234.50"},
        {"name": "Oil", "cost": ""},
        {},
    ]
    rec = add_record(editor, cid, cost="999", parts=parts, labor="100", shipping="", tax="8.255")
    assert rec["parts"][0]["name"] == "Oil filter" and rec["parts"][0]["vendor"] == "Napa"
    assert [p["cost"] for p in rec["parts"]] == [1234.5, None]
    assert (rec["labor"], rec["shipping"], rec["tax"]) == (100, None, 8.255)
    assert rec["cost"] == 1342.755


def test_extras_alone_make_a_record_itemized(editor, cid):
    assert add_record(editor, cid, cost="5", parts=[], labor="20")["cost"] == 20
    assert add_record(editor, cid, cost="5", parts=[])["cost"] == 5


def test_links_are_cleaned(editor, cid):
    links = [
        {"url": " example.com/manual ", "label": " The   manual "},
        {"url": "", "label": ""},
        {"url": "HTTP://a.io"},
    ]
    rec = add_record(editor, cid, links=links)
    assert [(lk["url"], lk["label"]) for lk in rec["links"]] == [
        ("https://example.com/manual", "The manual"),
        ("HTTP://a.io", None),
    ]


def test_records_of_another_users_car_are_not_found(editor, other, cid):
    rec = add_record(editor, cid)
    assert other.get(f"/api/cars/{cid}/maintenance").status_code == 404
    assert post(other, cid).status_code == 404
    for r in (
        other.put(f"/api/maintenance/{rec['id']}", data={"title": "x"}),
        other.delete(f"/api/maintenance/{rec['id']}"),
        other.post(f"/api/maintenance/{rec['id']}/duplicate"),
    ):
        assert (r.status_code, error(r)) == (404, "Not found")
    assert editor.get(f"/api/cars/{cid}/maintenance").get_json()[0]["title"] == "Oil change"


def test_missing_records_are_not_found(editor):
    assert editor.put("/api/maintenance/999", data={}).status_code == 404
    assert editor.delete("/api/maintenance/999").status_code == 404
    assert editor.post("/api/maintenance/999/duplicate").status_code == 404
    assert editor.post("/api/cars/999/maintenance", data={}).status_code == 404


def test_list_sorts(editor, cid):
    add_record(editor, cid, title="A", service_date="2024-01-01", cost="30", odometer="100")
    add_record(editor, cid, title="B", service_date="2024-03-01", cost="10", odometer="300")
    add_record(editor, cid, title="C", service_date="2024-02-01", cost="20", odometer="200")
    for sort, order in (
        ("", "BCA"),
        ("date_asc", "ACB"),
        ("cost_desc", "ACB"),
        ("cost_asc", "BCA"),
        ("odo_desc", "BCA"),
        ("bogus", "BCA"),
    ):
        got = editor.get(f"/api/cars/{cid}/maintenance?sort={sort}").get_json()
        assert "".join(r["title"] for r in got) == order, sort


def test_list_search_reaches_parts_and_links(editor, cid):
    add_record(editor, cid, title="Brakes", maintenance_type="Repair", notes="squeal")
    add_record(editor, cid, title="Oil", parts=[{"name": "Filter", "vendor": "Wix"}])
    add_record(
        editor, cid, title="Tires", links=[{"url": "tirerack.com", "label": "Order"}], parts_vendor="Costco"
    )
    for q, titles in (
        ("brak", {"Brakes"}),
        ("repair", {"Brakes"}),
        ("squeal", {"Brakes"}),
        ("wix", {"Oil"}),
        ("filter", {"Oil"}),
        ("tirerack", {"Tires"}),
        ("order", {"Tires"}),
        ("costco", {"Tires"}),
        ("maint", {"Oil", "Tires"}),
    ):
        assert {r["title"] for r in editor.get(f"/api/cars/{cid}/maintenance?q={q}").get_json()} == titles, q


def test_update_record_keeps_what_is_left_out(editor, cid):
    parts = [{"name": "Pads", "cost": "50"}]
    rec = add_record(
        editor, cid, odometer="5000", cost="1", parts=parts, labor="25", notes="n", links=[{"url": "a.io"}]
    )
    url = f"/api/maintenance/{rec['id']}"
    got = editor.put(url, data={"title": "Brakes", "cost": "999"}).get_json()
    assert (got["title"], got["odometer"], got["notes"], got["cost"]) == ("Brakes", 5000, "n", 75)
    assert (got["labor"], [p["name"] for p in got["parts"]], len(got["links"])) == (25, ["Pads"], 1)


def test_update_record_plain_cost(editor, cid):
    rec = add_record(editor, cid, cost="10")
    url = f"/api/maintenance/{rec['id']}"
    assert editor.put(url, data={"cost": "12.5"}).get_json()["cost"] == 12.5
    assert editor.put(url, data={"odometer": "8000"}).get_json()["cost"] == 12.5


def test_update_record_clears_a_blank_odometer_and_cost(editor, cid):
    rec = add_record(editor, cid, odometer="5000", cost="10")
    got = editor.put(f"/api/maintenance/{rec['id']}", data={"odometer": "", "cost": ""}).get_json()
    assert (got["odometer"], got["cost"]) == (None, None)


def test_numbers_that_are_not_numbers_are_refused(editor, cid):
    rec = add_record(editor, cid)
    for form, message in (
        ({"odometer": "abc"}, "Odometer must be a whole number."),
        ({"odometer": "12.5"}, "Odometer must be a whole number."),
        ({"cost": "abc"}, "Cost must be a number."),
        ({"cost": "-3"}, "Cost cannot be negative."),
    ):
        r = editor.put(f"/api/maintenance/{rec['id']}", data=form)
        assert (r.status_code, r.get_json()["error"]) == (400, message), form
        form = {"title": "x", "maintenance_type": "Repair", "service_date": "2024-01-01", **form}
        r = editor.post(f"/api/cars/{cid}/maintenance", data=form)
        assert (r.status_code, r.get_json()["error"]) == (400, message), form
    assert add_record(editor, cid, odometer="12,000", cost="$1,234.50")["odometer"] == 12000


def test_update_record_replaces_parts_and_links(editor, cid):
    rec = add_record(editor, cid, parts=[{"name": "Pads", "cost": "50"}], labor="25", links=[{"url": "a.io"}])
    url = f"/api/maintenance/{rec['id']}"
    got = editor.put(
        url, data={"parts": json.dumps([{"name": "Rotor", "cost": "80"}]), "links": "[]"}
    ).get_json()
    assert ([p["name"] for p in got["parts"]], got["labor"], got["cost"], got["links"]) == (
        ["Rotor"],
        None,
        80,
        [],
    )
    got = editor.put(url, data={"parts": "[]", "cost": "5"}).get_json()
    assert (got["parts"], got["cost"]) == ([], 5)


def test_update_record_checks_its_input(editor, cid):
    url = f"/api/maintenance/{add_record(editor, cid)['id']}"
    for form, message in (
        ({"title": " "}, "Title, type, date required"),
        ({"maintenance_type": "Wash"}, "Invalid type"),
        ({"parts": "x"}, "The parts list could not be read."),
        ({"links": "x"}, "The links could not be read."),
    ):
        r = editor.put(url, data=form)
        assert (r.status_code, error(r)) == (400, message)


def test_delete_record(editor, cid):
    rec = add_record(editor, cid)
    assert editor.delete(f"/api/maintenance/{rec['id']}").get_json() == {"success": True}
    assert editor.get(f"/api/cars/{cid}/maintenance").get_json() == []


def test_duplicate_copies_parts_and_links_not_files(editor, cid):
    from conftest import png, upload

    rec = add_record(editor, cid, parts=[{"name": "Pads", "cost": "50"}], tax="4", links=[{"url": "a.io"}])
    editor.post(f"/api/maintenance/{rec['id']}/images", data={"gallery": upload(png(), "p.png")})
    r = editor.post(f"/api/maintenance/{rec['id']}/duplicate")
    assert r.status_code == 201
    dup = r.get_json()
    assert dup["id"] != rec["id"] and dup["title"] == "Oil change (copy)"
    assert (dup["cost"], dup["tax"], dup["images"]) == (54, 4, [])
    assert [p["name"] for p in dup["parts"]] == ["Pads"]
    assert [lk["url"] for lk in dup["links"]] == ["https://a.io"]
