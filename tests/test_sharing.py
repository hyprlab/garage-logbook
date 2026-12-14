"""Sharing vehicles: an admin gives editors a vehicle another user owns, and
they log its service there; only an owner or admin deletes it, and a shared
user edits it only with the permission to."""

import pytest
from conftest import add_car, add_record, add_reminder, error, login, make_user, sql


def me(client):
    return client.get("/api/auth/me").get_json()["id"]


def share(admin, cid, *user_ids):
    r = admin.put(f"/api/cars/{cid}/access", json={"user_ids": list(user_ids)})
    assert r.status_code == 200, r.get_json()
    return r.get_json()


@pytest.fixture
def car(editor):
    return add_car(editor, make="Ford", model="Transit")


def test_a_vehicle_is_not_shared_until_an_admin_shares_it(car, other):
    assert other.get("/api/cars").get_json() == []
    assert other.get(f"/api/cars/{car['id']}").status_code == 404


def test_a_shared_vehicle_is_listed_with_its_owner(admin, car, other):
    share(admin, car["id"], me(other))
    [listed] = other.get("/api/cars").get_json()
    assert (listed["id"], listed["owner_name"], listed["shared"]) == (car["id"], "Ed", True)
    assert (listed["can_edit"], listed["can_delete"]) == (False, False)
    assert other.get(f"/api/cars/{car['id']}").get_json()["owner_name"] == "Ed"
    assert [c["make"] for c in other.get("/api/cars?q=transit").get_json()] == ["Ford"]


def test_the_owner_sees_their_vehicle_as_their_own(admin, car, editor, other):
    share(admin, car["id"], me(other))
    [own] = editor.get("/api/cars").get_json()
    assert "owner_name" not in own and own["shared"] is False
    assert (own["can_edit"], own["can_delete"]) == (True, True)


def test_a_shared_user_logs_service(admin, car, editor, other):
    cid = car["id"]
    share(admin, cid, me(other))
    rec = add_record(other, cid, cost="40", odometer="1200")
    rem = add_reminder(other, cid, last_done_odometer=1000)
    assert [r["id"] for r in editor.get(f"/api/cars/{cid}/maintenance").get_json()] == [rec["id"]]
    assert other.put(f"/api/maintenance/{rec['id']}", data={"title": "Oil and filter"}).status_code == 200
    assert other.delete(f"/api/reminders/{rem['id']}").status_code == 200
    stats = other.get("/api/stats").get_json()
    assert (stats["total_cars"], stats["total_maintenance"], stats["total_cost"]) == (1, 1, 40)


def test_upcoming_reminders_include_shared_vehicles(admin, car, other):
    add_reminder(admin, car["id"], title="Brakes", last_done_odometer=0)
    assert other.get("/api/reminders/upcoming").get_json()["reminders"] == []
    share(admin, car["id"], me(other))
    assert [r["title"] for r in other.get("/api/reminders/upcoming").get_json()["reminders"]] == ["Brakes"]


def test_a_shared_user_cannot_edit_or_delete_the_vehicle(admin, car, other):
    share(admin, car["id"], me(other))
    r = other.put(f"/api/cars/{car['id']}", data={"model": "Connect"})
    assert (r.status_code, error(r)) == (403, "Permission denied")
    r = other.delete(f"/api/cars/{car['id']}")
    assert (r.status_code, error(r)) == (403, "Permission denied")
    assert sql("SELECT model FROM cars") == [{"model": "Transit"}]


def test_the_permission_to_edit_shared_vehicles(app, admin, car):
    perms = {"can_edit_shared_cars": True}
    bob = make_user(admin, "bob", display_name="Bob", permissions=perms)
    client = login(app, "bob")
    share(admin, car["id"], bob["id"])
    [listed] = client.get("/api/cars").get_json()
    assert (listed["can_edit"], listed["can_delete"]) == (True, False)
    assert client.put(f"/api/cars/{car['id']}", data={"model": "Connect"}).status_code == 200
    assert client.delete(f"/api/cars/{car['id']}").status_code == 403
    # Editing vehicles at all still needs the permission to edit vehicles.
    admin.put(f"/api/users/{bob['id']}", json={"permissions": {**perms, "can_edit_cars": False}})
    assert client.put(f"/api/cars/{car['id']}", data={"model": "Custom"}).status_code == 403


def test_unsharing_takes_the_vehicle_away(admin, car, other):
    share(admin, car["id"], me(other))
    assert share(admin, car["id"])["user_ids"] == []
    assert other.get("/api/cars").get_json() == []
    assert other.post(f"/api/cars/{car['id']}/maintenance", data={"title": "x"}).status_code == 404


def test_the_access_list_offers_editors_but_the_owner(admin, car, other):
    access = admin.get(f"/api/cars/{car['id']}/access").get_json()
    assert [u["username"] for u in access["choices"]] == ["bob"]
    assert access["user_ids"] == []


@pytest.mark.parametrize("ids", [["x"], [True], None, "2"])
def test_the_access_list_must_be_ids(admin, car, ids):
    r = admin.put(f"/api/cars/{car['id']}/access", json={"user_ids": ids})
    assert (r.status_code, error(r)) == (400, "user_ids must be a list of ids.")


def test_only_editors_other_than_the_owner_can_be_given_a_vehicle(admin, car, editor):
    for uid in (me(editor), me(admin), 999):
        r = admin.put(f"/api/cars/{car['id']}/access", json={"user_ids": [uid]})
        assert (r.status_code, error(r)) == (400, "That cannot be shared there.")


def test_sharing_from_the_user_side(admin, car, editor, other):
    mine = add_car(other, make="Honda")
    bob = me(other)
    choices = admin.get(f"/api/users/{bob}/vehicles").get_json()["choices"]
    assert [(c["id"], c["owner_name"]) for c in choices] == [(car["id"], "Ed")]
    r = admin.put(f"/api/users/{bob}/vehicles", json={"car_ids": [car["id"]]})
    assert r.get_json()["car_ids"] == [car["id"]]
    assert sorted(c["id"] for c in other.get("/api/cars").get_json()) == sorted([car["id"], mine["id"]])
    r = admin.put(f"/api/users/{bob}/vehicles", json={"car_ids": [mine["id"]]})
    assert (r.status_code, error(r)) == (400, "That cannot be shared there.")
    assert admin.get("/api/users/999/vehicles").status_code == 404


def test_sharing_is_for_admins(car, editor, other):
    assert editor.get(f"/api/cars/{car['id']}/access").status_code == 403
    assert editor.put(f"/api/cars/{car['id']}/access", json={"user_ids": [me(other)]}).status_code == 403
    assert editor.get(f"/api/users/{me(other)}/vehicles").status_code == 403


def test_deleting_a_user_or_vehicle_removes_its_shares(admin, car, other):
    share(admin, car["id"], me(other))
    admin.delete(f"/api/users/{me(other)}")
    assert sql("SELECT * FROM car_access") == []
    bob = make_user(admin, "bob2")
    share(admin, car["id"], bob["id"])
    admin.delete(f"/api/cars/{car['id']}")
    assert sql("SELECT * FROM car_access") == []


def give(admin, cid, owner_id, *user_ids):
    return admin.put(f"/api/cars/{cid}/access", json={"owner_id": owner_id, "user_ids": list(user_ids)})


def test_the_access_list_names_the_owner_and_who_could_own_it(admin, car, editor, other):
    access = admin.get(f"/api/cars/{car['id']}/access").get_json()
    assert access["owner_id"] == me(editor)
    assert sorted(u["username"] for u in access["owners"]) == ["admin", "bob", "ed"]


def test_changing_the_owner_moves_the_vehicle_and_its_records(admin, car, editor, other):
    rec = add_record(editor, car["id"])
    r = give(admin, car["id"], me(other))
    assert (r.status_code, r.get_json()["owner_id"]) == (200, me(other))
    [own] = other.get("/api/cars").get_json()
    assert (own["shared"], own["can_delete"]) == (False, True)
    assert [x["id"] for x in other.get(f"/api/cars/{car['id']}/maintenance").get_json()] == [rec["id"]]
    # The previous owner loses it, unless it is shared with them.
    assert editor.get("/api/cars").get_json() == []
    give(admin, car["id"], me(other), me(editor))
    assert editor.get("/api/cars").get_json()[0]["shared"] is True


def test_the_new_owner_comes_off_the_share_list(admin, car, other):
    share(admin, car["id"], me(other))
    r = give(admin, car["id"], me(other), me(other))
    assert (r.status_code, error(r)) == (400, "That cannot be shared there.")
    assert give(admin, car["id"], me(other)).get_json()["user_ids"] == []
    assert sql("SELECT * FROM car_access") == []


@pytest.mark.parametrize("owner", [999, "2", True])
def test_the_owner_must_be_a_user(admin, car, editor, owner):
    r = give(admin, car["id"], owner)
    assert (r.status_code, error(r)) == (400, "That user does not exist.")
    assert sql("SELECT user_id FROM cars") == [{"user_id": me(editor)}]


def test_a_bad_share_list_leaves_the_owner_unchanged(admin, car, editor, other):
    r = give(admin, car["id"], me(other), 999)
    assert r.status_code == 400
    assert sql("SELECT user_id FROM cars") == [{"user_id": me(editor)}]
