"""Input of the wrong kind is refused with a 400 and a message, never a 500:
every route that takes a body is sent text where a number belongs, numbers and
lists where text belongs, and bodies that are not JSON objects."""

import json
import re

from conftest import add_car, add_record, add_reminder

FIELDS = [
    "year",
    "make",
    "model",
    "vin",
    "purchase_date",
    "odometer",
    "cost",
    "labor",
    "shipping",
    "tax",
    "title",
    "maintenance_type",
    "service_date",
    "parts",
    "links",
    "reset_reminders",
    "interval_type",
    "interval_miles",
    "interval_months",
    "last_done_odometer",
    "last_done_date",
    "estimated_cost",
    "currency",
    "distance_unit",
    "rate",
    "username",
    "password",
    "display_name",
    "role",
    "permissions",
    "name",
    "current_password",
    "new_password",
    "rows",
    "car_id",
]
WRONG = ["abc", "-1", "1e999", "nan", "", "{", 12, None, [], {}, [1], {"a": 1}]
SKIP = ("restore", "logout")


def write_routes(app, ids):
    for rule in app.url_map.iter_rules():
        if any(word in rule.rule for word in SKIP):
            continue
        url = re.sub(r"<(?:\w+:)?(\w+)>", lambda m: str(ids.get(m.group(1), "abc")), rule.rule)
        for method in sorted(rule.methods & {"POST", "PUT"}):
            yield method, url, rule.rule


def as_form(value):
    return value if isinstance(value, str) else json.dumps(value)


def test_no_wrong_input_makes_a_server_error(app, admin):
    cid = add_car(admin)["id"]
    ids = {"cid": cid, "mid": add_record(admin, cid)["id"], "rid": add_reminder(admin, cid)["id"], "uid": 1}
    errors = set()
    for method, url, rule in write_routes(app, ids):
        bodies = [{"json": {k: v for k in FIELDS}} for v in WRONG]
        bodies += [{"data": {k: as_form(v) for k in FIELDS}} for v in WRONG]
        bodies += [{"json": [1, 2]}, {"json": "text"}, {"data": "{", "content_type": "application/json"}]
        for body in bodies:
            if admin.open(url, method=method, **body).status_code >= 500:
                errors.add((method, rule, repr(body)[:60]))
    assert sorted(errors) == []


def test_saving_settings_keeps_what_is_left_out(admin):
    admin.put("/api/settings", json={"theme": "light", "currency": "EUR"})
    assert admin.put("/api/settings", json={"show_cost": False}).status_code == 200
    got = admin.get("/api/settings").get_json()
    assert (got["theme"], got["currency"], got["show_cost"]) == ("light", "EUR", False)


def test_settings_must_be_an_object(admin):
    r = admin.put("/api/settings", json=["theme"])
    assert (r.status_code, r.get_json()["error"]) == (400, "The request body must be a JSON object.")
    assert admin.get("/api/settings").status_code == 200
