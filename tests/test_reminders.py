"""Service reminders: by mileage or by months, anchored on the latest matching
record or the mark set by hand, whichever is further along."""

from datetime import date, timedelta

import pytest
from conftest import add_car, add_record, add_reminder, error


@pytest.fixture
def cid(editor):
    return add_car(editor)["id"]


def reminders(client, cid):
    return client.get(f"/api/cars/{cid}/reminders").get_json()


@pytest.mark.parametrize(
    "body, message",
    [
        ({"title": " "}, "Title is required"),
        ({"interval_miles": 0}, "Mileage interval is required and must be greater than zero"),
        ({"interval_miles": "abc"}, "Mileage and interval values must be whole numbers"),
        ({"last_done_odometer": "1.5"}, "Mileage and interval values must be whole numbers"),
        ({"last_done_odometer": -1}, "Last-done mileage cannot be negative"),
        ({"interval_type": "time"}, "Month interval is required and must be greater than zero"),
        (
            {"interval_type": "TIME", "interval_months": 6, "last_done_date": "2024-13-01"},
            "Last-done date must be a valid date",
        ),
        ({"estimated_cost": "lots"}, "Estimated cost must be a number."),
        ({"links": [{"label": "x"}]}, "Each link needs a web address."),
    ],
)
def test_add_reminder_checks_its_input(editor, cid, body, message):
    r = editor.post(f"/api/cars/{cid}/reminders", json={"title": "Oil", "interval_miles": 5000, **body})
    assert (r.status_code, error(r)) == (400, message)


def test_add_reminder_from_a_form(editor, cid):
    r = editor.post(
        f"/api/cars/{cid}/reminders", data={"title": "Oil", "interval_miles": "3000", "notes": " n "}
    )
    assert r.status_code == 201
    rem = r.get_json()
    assert (rem["interval_type"], rem["interval_miles"], rem["notes"], rem["status"]) == (
        "miles",
        3000,
        "n",
        "no_baseline",
    )


def test_mileage_status(editor, cid):
    rem = add_reminder(editor, cid, last_done_odometer=10000, estimated_cost="$80", links=[{"url": "a.io"}])
    assert (rem["status"], rem["next_due_odometer"], rem["current_odometer"]) == ("no_baseline", 15000, None)
    assert (rem["estimated_cost"], rem["links"][0]["url"]) == (80, "https://a.io")
    for odo, status, left in ((14000, "ok", 1000), (14750, "due_soon", 250), (15000, "overdue", 0)):
        add_record(editor, cid, title="Tires", odometer=str(odo))
        got = reminders(editor, cid)[0]
        assert (got["status"], got["miles_remaining"], got["current_odometer"]) == (status, left, odo)
        assert got["remaining_fraction"] == left / 5000


def test_a_matching_record_moves_the_mileage_anchor(editor, cid):
    add_reminder(editor, cid, title="Oil change", last_done_odometer=1000)
    add_record(editor, cid, title=" OIL CHANGE ", odometer="9000")
    got = reminders(editor, cid)[0]
    assert (got["last_service_odometer"], got["next_due_odometer"], got["status"]) == (9000, 14000, "ok")


def test_mileage_without_any_baseline(editor, cid):
    add_record(editor, cid, title="Tires", odometer="500")
    rem = add_reminder(editor, cid)
    assert (rem["status"], rem["next_due_odometer"], rem["current_odometer"]) == ("no_baseline", None, 500)


def test_time_status(editor, cid):
    today = date.today()
    for days_ago, status in ((30, "ok"), (175, "due_soon"), (400, "overdue")):
        done = (today - timedelta(days=days_ago)).isoformat()
        rem = add_reminder(
            editor, cid, title=f"T{days_ago}", interval_type="time", interval_months=6, last_done_date=done
        )
        assert rem["status"] == status, days_ago
        assert rem["last_service_date"] == done
        assert rem["days_remaining"] == (date.fromisoformat(rem["next_due_date"]) - today).days
        assert rem["remaining_fraction"] == pytest.approx(rem["days_remaining"] / (6 * 30.44))
        assert rem["miles_remaining"] is None


def test_time_due_date_clamps_to_the_month_end(editor, cid):
    rem = add_reminder(editor, cid, interval_type="time", interval_months=6, last_done_date="2025-08-31")
    assert rem["next_due_date"] == "2026-02-28"
    rem = add_reminder(
        editor, cid, title="B", interval_type="time", interval_months=18, last_done_date="2023-08-31"
    )
    assert rem["next_due_date"] == "2025-02-28"


def test_a_matching_record_moves_the_time_anchor(editor, cid):
    add_reminder(
        editor, cid, title="Inspection", interval_type="time", interval_months=12, last_done_date="2020-01-01"
    )
    add_record(editor, cid, title="inspection", service_date="2022-05-10")
    got = reminders(editor, cid)[0]
    assert (got["last_service_date"], got["next_due_date"]) == ("2022-05-10", "2023-05-10")
    assert (got["status"], got["days_remaining"] < 0) == ("overdue", True)


def test_time_without_a_baseline(editor, cid):
    rem = add_reminder(editor, cid, interval_type="time", interval_months=3)
    assert (rem["status"], rem["next_due_date"], rem["interval_miles"]) == ("no_baseline", None, 5000)


def test_list_is_soonest_first(editor, cid):
    add_record(editor, cid, title="x", odometer="10000")
    add_reminder(editor, cid, title="None")
    add_reminder(editor, cid, title="Late", last_done_odometer=4000)
    add_reminder(editor, cid, title="Soon", last_done_odometer=9000)
    add_reminder(
        editor, cid, title="Later", interval_type="time", interval_months=1200, last_done_date="2020-01-01"
    )
    assert [r["title"] for r in reminders(editor, cid)] == ["Late", "Soon", "Later", "None"]


def test_update_keeps_what_is_left_out(editor, cid):
    rem = add_reminder(
        editor, cid, last_done_odometer=100, estimated_cost="10", notes="n", links=[{"url": "a.io"}]
    )
    url = f"/api/reminders/{rem['id']}"
    got = editor.put(url, json={"title": "Oil 2", "interval_miles": ""}).get_json()
    assert (got["title"], got["interval_miles"], got["last_done_odometer"]) == ("Oil 2", 5000, 100)
    assert (got["estimated_cost"], got["notes"], len(got["links"])) == (10, "n", 1)
    got = editor.put(url, json={"last_done_odometer": "", "estimated_cost": "", "links": []}).get_json()
    assert (got["last_done_odometer"], got["estimated_cost"], got["links"]) == (None, None, [])


def test_update_switches_to_time(editor, cid):
    rem = add_reminder(editor, cid)
    body = {"interval_type": "time", "interval_months": 6, "last_done_date": "2024-01-31"}
    got = editor.put(f"/api/reminders/{rem['id']}", json=body).get_json()
    assert (got["interval_type"], got["next_due_date"], got["interval_miles"]) == ("time", "2024-07-31", 5000)
    r = editor.put(f"/api/reminders/{rem['id']}", json={"interval_months": "x"})
    assert (r.status_code, error(r)) == (400, "Mileage and interval values must be whole numbers")


def test_delete(editor, cid):
    rem = add_reminder(editor, cid)
    assert editor.delete(f"/api/reminders/{rem['id']}").get_json() == {"success": True}
    assert reminders(editor, cid) == []
    assert editor.delete(f"/api/reminders/{rem['id']}").status_code == 404
    assert editor.put(f"/api/reminders/{rem['id']}", json={}).status_code == 404


def test_another_users_reminders_are_not_found(editor, other, cid):
    rem = add_reminder(editor, cid)
    assert other.get(f"/api/cars/{cid}/reminders").status_code == 404
    assert (
        other.post(f"/api/cars/{cid}/reminders", json={"title": "x", "interval_miles": 1}).status_code == 404
    )
    assert other.put(f"/api/reminders/{rem['id']}", json={"title": "x"}).status_code == 404
    assert other.delete(f"/api/reminders/{rem['id']}").status_code == 404
    assert reminders(editor, cid)[0]["title"] == "Oil change"


def test_logging_a_record_can_reset_counters(editor, other, cid):
    miles = add_reminder(editor, cid, title="A")
    months = add_reminder(editor, cid, title="B", interval_type="time", interval_months=6)
    theirs = add_reminder(other, add_car(other)["id"], title="C")
    ids = [miles["id"], months["id"], theirs["id"], "junk"]
    rec = add_record(
        editor, cid, title="Service", odometer="7000", service_date="2024-02-02", reset_reminders=ids
    )
    assert rec["reminders_reset"] == [miles["id"], months["id"]]
    got = {r["title"]: r for r in reminders(editor, cid)}
    assert (got["A"]["last_done_odometer"], got["B"]["last_done_date"]) == (7000, "2024-02-02")
    assert add_record(editor, cid, reset_reminders=[miles["id"]])["reminders_reset"] == []


def test_upcoming_across_vehicles(admin, editor, other):
    mine, theirs = add_car(editor, make="Mazda"), add_car(other, make="Honda")
    add_record(editor, mine["id"], title="x", odometer="10000")
    add_reminder(editor, mine["id"], title="Late", last_done_odometer=1000)
    add_reminder(editor, mine["id"], title="Soon", last_done_odometer=5100)
    add_reminder(editor, mine["id"], title="Fine", last_done_odometer=9000)
    add_reminder(other, theirs["id"], title="Theirs")
    got = editor.get("/api/reminders/upcoming").get_json()
    assert [r["title"] for r in got["reminders"]] == ["Late", "Soon", "Fine"]
    assert got["reminders"][0]["car_name"] == "2015 Mazda MX-5"
    assert (got["overdue"], got["due_soon"]) == (1, 1)
    assert len(admin.get("/api/reminders/upcoming").get_json()["reminders"]) == 4
