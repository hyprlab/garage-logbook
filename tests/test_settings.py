"""Per-user settings, and changing units with or without converting."""

import pytest
from conftest import add_car, add_record, add_reminder, error, make_user

DEFAULTS = {
    "currency": "USD",
    "dashboard_range": "all",
    "distance_unit": "mi",
    "show_cost": True,
    "show_due": True,
    "show_records": True,
    "show_vehicles": True,
    "theme": "dark",
}


def test_settings_need_a_session(anon):
    assert anon.get("/api/settings").status_code == 401


def test_settings_defaults(editor):
    assert editor.get("/api/settings").get_json() == DEFAULTS


def test_settings_are_merged_over_what_was_saved_and_the_defaults(editor):
    assert editor.put("/api/settings", json={"currency": "EUR", "show_cost": False}).get_json() == {
        "success": True
    }
    got = editor.get("/api/settings").get_json()
    assert got == {**DEFAULTS, "currency": "EUR", "show_cost": False}
    editor.put("/api/settings", json={"theme": "light"})
    got = editor.get("/api/settings").get_json()
    assert got == {**DEFAULTS, "currency": "EUR", "show_cost": False, "theme": "light"}


def test_settings_refuse_unknown_units(editor):
    r = editor.put("/api/settings", json={"currency": "XXX"})
    assert (r.status_code, error(r)) == (400, "Unknown currency")
    r = editor.put("/api/settings", json={"distance_unit": "furlong"})
    assert (r.status_code, error(r)) == (400, "Unknown distance unit")


def test_settings_are_per_user(editor, other):
    editor.put("/api/settings", json={"theme": "light"})
    assert other.get("/api/settings").get_json()["theme"] == "dark"


def test_units_summary_counts_only_own_vehicles(admin, editor):
    cid = add_car(editor)["id"]
    add_record(editor, cid)
    add_reminder(editor, cid)
    add_car(admin)
    assert editor.get("/api/settings/units").get_json() == {
        "vehicles": 1,
        "records": 1,
        "reminders": 1,
        "others": 0,
    }
    assert admin.get("/api/settings/units").get_json() == {
        "vehicles": 1,
        "records": 0,
        "reminders": 0,
        "others": 1,
    }


@pytest.mark.parametrize(
    "body, message",
    [
        ({"currency": "XXX", "distance_unit": "mi"}, "Unknown currency"),
        ({"currency": "USD", "distance_unit": "yd"}, "Unknown distance unit"),
        (
            {"currency": "EUR", "distance_unit": "mi", "convert_currency": True},
            "Enter an exchange rate greater than zero",
        ),
        (
            {"currency": "EUR", "distance_unit": "mi", "convert_currency": True, "rate": "x"},
            "Enter an exchange rate greater than zero",
        ),
        (
            {"currency": "EUR", "distance_unit": "mi", "convert_currency": True, "rate": 0},
            "Enter an exchange rate greater than zero",
        ),
    ],
)
def test_change_units_checks_its_input(editor, body, message):
    r = editor.post("/api/settings/units", json=body)
    assert (r.status_code, error(r)) == (400, message)


def test_change_units_without_converting_only_relabels(editor):
    cid = add_car(editor)["id"]
    add_record(editor, cid, cost="10", odometer="1000")
    r = editor.post("/api/settings/units", json={"currency": "EUR", "distance_unit": "km", "rate": 2})
    assert r.get_json() == {"success": True, "converted_currency": False, "converted_distance": False}
    rec = editor.get(f"/api/cars/{cid}/maintenance").get_json()[0]
    assert (rec["cost"], rec["odometer"]) == (10, 1000)
    got = editor.get("/api/settings").get_json()
    assert (got["currency"], got["distance_unit"]) == ("EUR", "km")


def test_converting_needs_edit_permission(admin, app):
    from conftest import login

    make_user(admin, "ro", permissions={"can_edit_records": False})
    client = login(app, "ro")
    body = {"currency": "EUR", "distance_unit": "mi", "convert_currency": True, "rate": 2}
    r = client.post("/api/settings/units", json=body)
    assert (r.status_code, error(r)) == (403, "Converting needs permission to edit records")


def test_converting_the_same_currency_does_nothing(editor):
    body = {"currency": "USD", "distance_unit": "mi", "convert_currency": True, "convert_distance": True}
    assert editor.post("/api/settings/units", json=body).get_json()["converted_currency"] is False


def test_convert_currency(editor, other):
    cid = add_car(editor)["id"]
    plain = add_record(editor, cid, title="Plain", cost="10.005")
    parts = [{"name": "Filter", "cost": "3.333"}, {"name": "Oil", "cost": "20"}]
    itemized = add_record(editor, cid, title="Itemized", parts=parts, labor="7", tax="1")
    add_reminder(editor, cid, estimated_cost="50")
    theirs = add_record(other, add_car(other)["id"], cost="10")
    body = {"currency": "EUR", "distance_unit": "mi", "convert_currency": True, "rate": "0.5"}
    assert editor.post("/api/settings/units", json=body).get_json()["converted_currency"] is True
    recs = {r["title"]: r for r in editor.get(f"/api/cars/{cid}/maintenance").get_json()}
    assert recs["Plain"]["cost"] == pytest.approx(5.0)
    assert [p["cost"] for p in recs["Itemized"]["parts"]] == [pytest.approx(1.67), 10]
    assert (recs["Itemized"]["labor"], recs["Itemized"]["tax"]) == (3.5, 0.5)
    assert recs["Itemized"]["cost"] == pytest.approx(15.67)
    assert editor.get(f"/api/cars/{cid}/reminders").get_json()[0]["estimated_cost"] == 25
    assert other.get(f"/api/cars/{theirs['car_id']}/maintenance").get_json()[0]["cost"] == 10
    assert plain["cost"] == 10.005 and itemized["cost"] == pytest.approx(31.333)


def test_convert_to_a_currency_without_cents_rounds_to_whole(editor):
    cid = add_car(editor)["id"]
    add_record(editor, cid, cost="10.40")
    body = {"currency": "JPY", "distance_unit": "mi", "convert_currency": True, "rate": "150"}
    editor.post("/api/settings/units", json=body)
    assert editor.get(f"/api/cars/{cid}/maintenance").get_json()[0]["cost"] == 1560


def test_convert_distance_both_ways(editor):
    cid = add_car(editor)["id"]
    add_record(editor, cid, odometer="10000")
    add_reminder(editor, cid, interval_miles=5000, last_done_odometer=8000)
    body = {"currency": "USD", "distance_unit": "km", "convert_distance": True}
    assert editor.post("/api/settings/units", json=body).get_json()["converted_distance"] is True
    assert editor.get(f"/api/cars/{cid}/maintenance").get_json()[0]["odometer"] == 16093
    rem = editor.get(f"/api/cars/{cid}/reminders").get_json()[0]
    assert (rem["interval_miles"], rem["last_done_odometer"]) == (8047, 12875)
    editor.post("/api/settings/units", json={**body, "distance_unit": "mi"})
    assert editor.get(f"/api/cars/{cid}/maintenance").get_json()[0]["odometer"] == 10000
