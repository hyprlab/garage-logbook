"""Signing in and out, the current user, passwords, and the pages."""

import re
import sys

from conftest import PASSWORD, error, login


def test_login_needs_both_fields(anon):
    r = anon.post("/api/auth/login", json={"username": "admin"})
    assert r.status_code == 400
    assert error(r) == "Username and password required"


def test_login_refuses_a_wrong_password(anon):
    r = anon.post("/api/auth/login", json={"username": "admin", "password": "nope"})
    assert r.status_code == 401
    assert error(r) == "Invalid credentials"


def test_login_returns_the_user(anon):
    r = anon.post("/api/auth/login", json={"username": "ADMIN", "password": "admin"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["username"] == "admin"
    assert body["role"] == "admin"
    assert body["display_name"] == "Administrator"
    assert body["must_change_password"] is True


def test_me_needs_a_session(anon):
    r = anon.get("/api/auth/me")
    assert r.status_code == 401
    assert error(r) == "Authentication required"


def test_me_for_an_admin(admin):
    me = admin.get("/api/auth/me").get_json()
    assert me["username"] == "admin"
    assert "password" not in me
    assert all(me["effective_permissions"].values())
    assert len(me["effective_permissions"]) == 9


def test_me_for_an_editor_has_the_default_permissions(editor):
    perms = editor.get("/api/auth/me").get_json()["effective_permissions"]
    assert sorted(k for k, v in perms.items() if v) == [
        "can_add_cars",
        "can_add_records",
        "can_delete_cars",
        "can_delete_records",
        "can_edit_cars",
        "can_edit_records",
        "can_export",
    ]
    assert sorted(k for k, v in perms.items() if v is False) == ["can_edit_shared_cars", "can_import"]


def test_logout_ends_the_session(admin):
    assert admin.post("/api/auth/logout").get_json() == {"success": True}
    assert admin.get("/api/auth/me").status_code == 401


def test_change_password_checks_its_input(editor):
    url = "/api/auth/change-password"
    r = editor.post(url, json={"current_password": PASSWORD})
    assert (r.status_code, error(r)) == (400, "Both passwords required")
    r = editor.post(url, json={"current_password": PASSWORD, "new_password": "abc"})
    assert (r.status_code, error(r)) == (400, "Min 4 characters")
    r = editor.post(url, json={"current_password": "wrong", "new_password": "abcd"})
    assert (r.status_code, error(r)) == (401, "Current password incorrect")


def test_change_password_clears_the_must_change_flag(app, admin):
    assert admin.get("/api/auth/me").get_json()["must_change_password"] == 1
    r = admin.post(
        "/api/auth/change-password", json={"current_password": "admin", "new_password": "n3w-pass"}
    )
    assert r.get_json() == {"success": True}
    assert admin.get("/api/auth/me").get_json()["must_change_password"] == 0
    login(app, "admin", "n3w-pass")
    assert (
        app.test_client().post("/api/auth/login", json={"username": "admin", "password": "admin"}).status_code
        == 401
    )


def test_pages_send_a_visitor_to_sign_in(anon):
    r = anon.get("/")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/login")
    assert anon.get("/uploads/cars/x.png").status_code == 302


def test_login_page_shows_the_version(garage, anon):
    r = anon.get("/login")
    assert r.status_code == 200
    assert f"Version {garage.APP_VERSION}" in r.get_data(as_text=True)


def test_login_page_sends_a_signed_in_user_home(admin):
    r = admin.get("/login")
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/")


def test_index_renders_for_a_user(garage, editor):
    r = editor.get("/")
    assert r.status_code == 200
    page = r.get_data(as_text=True)
    assert '"ed"' in page
    assert f'APP_VERSION="{garage.APP_VERSION}"' in page
    assert '"can_import": false' in page


def test_index_carries_the_saved_theme(editor):
    editor.put("/api/settings", json={"theme": "light"})
    assert "'light'" in editor.get("/").get_data(as_text=True)
    editor.put("/api/settings", json={"theme": "purple"})
    assert "'dark'" in editor.get("/").get_data(as_text=True)


def test_version(garage, anon):
    assert anon.get("/api/version").get_json() == {"version": garage.APP_VERSION}


def test_version_string_is_semver(garage):
    """X.Y.Z, or X.Y.Z-beta.K on the beta branch."""
    assert re.fullmatch(r"\d+\.\d+\.\d+(-beta\.[1-9]\d*)?", garage.APP_VERSION)


def test_server_error_is_json_on_the_api(monkeypatch, admin):
    def broken(raw):
        raise RuntimeError("broken")

    monkeypatch.setattr(sys.modules["garage.cars"], "read_year", broken)
    r = admin.post("/api/cars", data={"year": "2015", "make": "Mazda", "model": "MX-5"})
    assert r.status_code == 500
    assert error(r) == "Internal server error"


def test_upload_too_large(admin):
    r = admin.post(
        "/api/cars", data={"year": "2015", "make": "M", "model": "X", "pad": "x" * (33 * 1024 * 1024)}
    )
    assert r.status_code == 413
    assert error(r) == "File too large (max 32MB)"


def test_deleted_user_session_counts_as_signed_out(app, admin):
    uid = admin.post("/api/users", json={"username": "gone", "password": PASSWORD}).get_json()["id"]
    client = login(app, "gone")
    admin.delete(f"/api/users/{uid}")
    assert client.get("/api/auth/me").status_code == 401


def test_sign_out_asks_first(admin):
    html = admin.get("/").get_data(as_text=True)
    assert 'popovertarget="sign-out-ask"' in html and "Sign out of Garage Logbook?" in html
    assert "ui/js/popover.js" in html  # what places the question over the account card
