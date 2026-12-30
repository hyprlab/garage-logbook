"""Each user's list of vendors, matched by a key that ignores case, spacing,
accents and punctuation."""

import pytest
from conftest import error


def add(client, name):
    return client.post("/api/vendors", json={"name": name})


def test_vendors_need_a_session(anon):
    assert anon.get("/api/vendors").status_code == 401


def test_add_cleans_the_name(editor):
    r = add(editor, "  Auto   Zone ")
    assert r.status_code == 201
    assert r.get_json()["name"] == "Auto Zone"


def test_a_matching_name_returns_the_saved_vendor(editor):
    first = add(editor, "AutoZone").get_json()
    for spelling in ("auto zone", "AUTOZONE.", "Àutozone"):
        r = add(editor, spelling)
        assert (r.status_code, r.get_json()) == (200, first)
    assert len(editor.get("/api/vendors").get_json()) == 1


def test_ampersand_matches_and(editor):
    first = add(editor, "Smith & Sons").get_json()
    assert add(editor, "smith and sons").get_json() == first


@pytest.mark.parametrize(
    "name, message",
    [
        ("", "Vendor name required"),
        ("   ", "Vendor name required"),
        ("x" * 101, "Max 100 characters"),
        ("!!!", "Vendor name needs a letter or number"),
    ],
)
def test_add_refuses_bad_names(editor, name, message):
    r = add(editor, name)
    assert (r.status_code, error(r)) == (400, message)


def test_list_is_sorted_and_per_user(editor, other):
    for name in ("napa", "Advance", "Bosch"):
        add(editor, name)
    add(other, "Zeta")
    assert [v["name"] for v in editor.get("/api/vendors").get_json()] == ["Advance", "Bosch", "napa"]
    assert [v["name"] for v in other.get("/api/vendors").get_json()] == ["Zeta"]


def test_rename(editor):
    vid = add(editor, "Napa").get_json()["id"]
    r = editor.put(f"/api/vendors/{vid}", json={"name": "NAPA Auto Parts"})
    assert r.get_json() == {"id": vid, "name": "NAPA Auto Parts"}
    assert editor.put(f"/api/vendors/{vid}", json={"name": "napa auto parts"}).status_code == 200


def test_rename_refuses_a_clash(editor):
    add(editor, "Bosch")
    vid = add(editor, "Napa").get_json()["id"]
    r = editor.put(f"/api/vendors/{vid}", json={"name": "bosch"})
    assert (r.status_code, error(r)) == (409, '"Bosch" is already saved')
    r = editor.put(f"/api/vendors/{vid}", json={"name": ""})
    assert r.status_code == 400


def test_another_users_vendor_is_not_found(editor, other):
    vid = add(other, "Bosch").get_json()["id"]
    assert editor.put(f"/api/vendors/{vid}", json={"name": "Mine"}).status_code == 404
    assert editor.delete(f"/api/vendors/{vid}").status_code == 404
    assert other.get("/api/vendors").get_json()[0]["name"] == "Bosch"


def test_delete(editor):
    vid = add(editor, "Bosch").get_json()["id"]
    assert editor.delete(f"/api/vendors/{vid}").get_json() == {"success": True}
    assert editor.delete(f"/api/vendors/{vid}").status_code == 404
    assert editor.get("/api/vendors").get_json() == []
