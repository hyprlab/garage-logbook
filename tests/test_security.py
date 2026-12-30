"""Cross-site request forgery: a change sent from another site's page is
refused, whether the browser says so in Sec-Fetch-Site or only in Origin."""

import pytest

CAR = {"year": "2015", "make": "Mazda", "model": "MX-5"}


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
    ],
)
def test_a_change_from_another_site_is_refused(admin, headers):
    r = admin.post("/api/cars", data=CAR, headers=headers)
    assert r.status_code == 403
    assert "another site" in r.get_json()["error"]
    assert admin.get("/api/cars").get_json() == []


def test_signing_in_from_another_site_is_refused(anon):
    r = anon.post(
        "/api/auth/login",
        json={"username": "admin", "password": "x"},
        headers={"Origin": "https://evil.example"},
    )
    assert r.status_code == 403


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "same-origin"},
        {"Sec-Fetch-Site": "none"},
        {"Origin": "http://localhost"},
        {},
    ],
)
def test_a_change_from_this_app_goes_through(admin, headers):
    r = admin.post("/api/cars", data=CAR, headers=headers)
    assert r.status_code == 201


def test_sec_fetch_site_wins_over_origin(admin):
    """Behind a proxy the Host the app sees may differ from the page's origin;
    a browser's same-origin is trusted over that comparison."""
    headers = {"Sec-Fetch-Site": "same-origin", "Origin": "https://garage.example"}
    assert admin.post("/api/cars", data=CAR, headers=headers).status_code == 201


def test_reading_from_another_site_is_not_a_change(admin):
    assert admin.get("/api/cars", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200


def test_the_session_cookie_is_same_site_lax(anon):
    r = anon.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert "SameSite=Lax" in r.headers["Set-Cookie"]


def test_another_apps_cookie_signs_nobody_out(admin):
    """Browsers share cookies between a host's ports, so this app's has a name
    no other app sets."""
    admin.set_cookie("session", "another-app")
    assert admin.get("/api/cars").status_code == 200
    assert admin.get_cookie("session").value == "another-app"
