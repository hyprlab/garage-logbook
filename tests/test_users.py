"""User management, for admins only, and the permissions it grants."""

import pytest
from conftest import PASSWORD, add_car, error, login, make_user, sql


def test_only_admins_manage_users(anon, editor):
    assert anon.get("/api/users").status_code == 401
    for r in (
        editor.get("/api/users"),
        editor.post("/api/users", json={"username": "x", "password": "abcd"}),
        editor.put("/api/users/1", json={}),
        editor.delete("/api/users/1"),
    ):
        assert (r.status_code, error(r)) == (403, "Insufficient permissions")


def test_list_users(admin):
    make_user(admin, "ed")
    users = admin.get("/api/users").get_json()
    assert [u["username"] for u in users] == ["admin", "ed"]
    assert set(users[1]) == {
        "id",
        "username",
        "display_name",
        "role",
        "permissions",
        "created_at",
        "effective_permissions",
    }
    assert users[1]["effective_permissions"]["can_import"] is False


def test_create_user(admin):
    r = admin.post(
        "/api/users", json={"username": " NewUser ", "password": "abcd", "permissions": {"can_import": True}}
    )
    assert r.status_code == 201
    u = r.get_json()
    assert (u["username"], u["display_name"], u["role"]) == ("newuser", "newuser", "editor")
    assert u["effective_permissions"]["can_import"] is True


@pytest.mark.parametrize(
    "body, status, message",
    [
        ({"username": "x"}, 400, "Username and password required"),
        ({"username": "x", "password": "abcd", "role": "owner"}, 400, "Invalid role"),
        ({"username": "x", "password": "abc"}, 400, "Min 4 chars"),
        ({"username": "ADMIN", "password": "abcd"}, 409, "Username exists"),
    ],
)
def test_create_user_checks_its_input(admin, body, status, message):
    r = admin.post("/api/users", json=body)
    assert (r.status_code, error(r)) == (status, message)


def test_update_user(app, admin):
    uid = make_user(admin, "ed")["id"]
    r = admin.put(
        f"/api/users/{uid}", json={"display_name": " Eddie ", "role": "admin", "password": "n3wpass"}
    )
    u = r.get_json()
    assert (u["display_name"], u["role"]) == ("Eddie", "admin")
    assert all(u["effective_permissions"].values())
    login(app, "ed", "n3wpass")


def test_update_keeps_what_is_left_out(admin):
    uid = make_user(admin, "ed", display_name="Ed", permissions={"can_export": False})["id"]
    u = admin.put(f"/api/users/{uid}", json={}).get_json()
    assert (u["display_name"], u["role"]) == ("Ed", "editor")
    assert u["effective_permissions"]["can_export"] is False


def test_update_user_checks_its_input(admin):
    uid = make_user(admin, "ed")["id"]
    assert admin.put("/api/users/999", json={}).status_code == 404
    r = admin.put(f"/api/users/{uid}", json={"role": "owner"})
    assert (r.status_code, error(r)) == (400, "Invalid role")
    r = admin.put(f"/api/users/{uid}", json={"password": "abc"})
    assert (r.status_code, error(r)) == (400, "Min 4 chars")


def test_the_last_admin_stays_an_admin(admin):
    r = admin.put("/api/users/1", json={"role": "editor"})
    assert (r.status_code, error(r)) == (400, "Cannot remove last admin")
    make_user(admin, "second", role="admin")
    assert admin.put("/api/users/1", json={"role": "editor"}).get_json()["role"] == "editor"


def test_delete_user_and_their_vehicles(app, admin):
    uid = make_user(admin, "ed")["id"]
    add_car(login(app, "ed"))
    assert admin.get("/api/cars").get_json() != []
    assert admin.delete(f"/api/users/{uid}").get_json() == {"success": True}
    assert admin.get("/api/cars").get_json() == []
    assert admin.delete(f"/api/users/{uid}").status_code == 404


def test_cannot_delete_yourself(admin):
    r = admin.delete("/api/users/1")
    assert (r.status_code, error(r)) == (400, "Cannot delete yourself")


@pytest.mark.parametrize(
    "perm, method, path",
    [
        ("can_add_cars", "post", "/api/cars"),
        ("can_edit_cars", "put", "/api/cars/1"),
        ("can_delete_cars", "delete", "/api/cars/1"),
        ("can_add_records", "post", "/api/cars/1/maintenance"),
        ("can_add_records", "post", "/api/maintenance/1/duplicate"),
        ("can_add_records", "post", "/api/cars/1/reminders"),
        ("can_edit_records", "put", "/api/maintenance/1"),
        ("can_edit_records", "post", "/api/maintenance/1/images"),
        ("can_edit_records", "delete", "/api/maintenance/images/1"),
        ("can_edit_records", "put", "/api/reminders/1"),
        ("can_delete_records", "delete", "/api/maintenance/1"),
        ("can_delete_records", "delete", "/api/reminders/1"),
        ("can_export", "get", "/api/cars/1/export"),
        ("can_export", "get", "/api/cars/1/export.pdf"),
        ("can_export", "get", "/api/cars/1/export-records?ids=1"),
        ("can_import", "post", "/api/import/preview"),
        ("can_import", "post", "/api/import/commit"),
    ],
)
def test_each_permission_guards_its_routes(app, admin, perm, method, path):
    make_user(admin, "limited", permissions={perm: False})
    client = login(app, "limited", PASSWORD)
    r = getattr(client, method)(path)
    assert (r.status_code, error(r)) == (403, "Permission denied")


def test_unreadable_permissions_fall_back_to_defaults(admin):
    uid = make_user(admin, "ed")["id"]
    sql("UPDATE users SET permissions='not json' WHERE id=?", uid)
    user = next(u for u in admin.get("/api/users").get_json() if u["id"] == uid)
    assert user["effective_permissions"]["can_export"] is True


def test_the_last_admin_always_stays(admin):
    """Deleting another admin is allowed; the one left can neither delete
    nor demote themselves, so there is always an admin."""
    other = make_user(admin, "second", role="admin")
    assert admin.delete(f"/api/users/{other['id']}").get_json() == {"success": True}
    me = admin.get("/api/auth/me").get_json()
    assert admin.delete(f"/api/users/{me['id']}").status_code == 400
    r = admin.put(f"/api/users/{me['id']}", json={"role": "editor"})
    assert (r.status_code, error(r)) == (400, "Cannot remove last admin")
