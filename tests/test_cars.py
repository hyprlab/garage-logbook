"""Vehicles: each belongs to one user; admins see them all."""

from conftest import add_car, add_record, add_reminder, error, png, sql, upload


def test_add_car_checks_required_fields(editor):
    r = editor.post("/api/cars", data={"year": "2015", "make": "Mazda"})
    assert (r.status_code, error(r)) == (400, "Year, make, model required")


def test_add_car(editor):
    car = add_car(editor, make=" Mazda ", vin="", purchase_date="2020-05-01")
    assert (car["year"], car["make"], car["model"]) == (2015, "Mazda", "MX-5")
    assert car["vin"] is None and car["image"] is None
    assert car["purchase_date"] == "2020-05-01"
    assert car["user_id"] == editor.get("/api/auth/me").get_json()["id"]


def test_add_car_with_a_photo(editor, data_dir):
    car = add_car(editor, image=upload(png(), "car.PNG"))
    assert car["image"].endswith(".png")
    assert (data_dir / "uploads" / "cars" / car["image"]).is_file()


def test_add_car_ignores_a_file_type_not_allowed(editor):
    assert add_car(editor, image=upload(b"MZ", "car.exe"))["image"] is None


def test_list_cars_is_per_user_and_admins_see_all(admin, editor, other):
    mine = add_car(editor, make="Mazda")
    add_car(other, make="Honda")
    assert [c["id"] for c in editor.get("/api/cars").get_json()] == [mine["id"]]
    cars = admin.get("/api/cars").get_json()
    assert sorted(c["owner_name"] for c in cars) == ["Bob", "Ed"]


def test_list_cars_search(admin, editor):
    add_car(editor, make="Mazda", vin="JM1NA")
    add_car(editor, year=1999, make="Honda", model="Civic")
    for q, makes in (("maz", ["Mazda"]), ("1999", ["Honda"]), ("jm1", ["Mazda"]), ("zzz", [])):
        assert [c["make"] for c in editor.get(f"/api/cars?q={q}").get_json()] == makes
        assert [c["make"] for c in admin.get(f"/api/cars?q={q}").get_json()] == makes


def test_list_cars_is_newest_first(editor):
    first = add_car(editor)["id"]
    second = add_car(editor)["id"]
    sql("UPDATE cars SET created_at='2000-01-01' WHERE id=?", second)
    assert [c["id"] for c in editor.get("/api/cars").get_json()] == [first, second]


def test_list_cars_carries_totals_and_due_reminders(editor):
    cid = add_car(editor)["id"]
    add_record(editor, cid, cost="10.5", odometer="1000")
    add_record(editor, cid, title="Tires", cost="200", odometer="14900")
    for title, last in (("A", 10000), ("B", 9800), ("C", 14000), ("D", 12000)):
        add_reminder(editor, cid, title=title, last_done_odometer=last)
    add_reminder(editor, cid, title="No baseline")
    car = editor.get("/api/cars").get_json()[0]
    assert (car["maintenance_count"], car["total_cost"], car["latest_odometer"]) == (2, 210.5, 14900)
    assert [r["title"] for r in car["reminders"]] == ["B", "A", "D"]
    assert (car["reminders_total"], car["reminders_due"]) == (4, 2)


def test_get_car_only_for_its_owner_or_an_admin(admin, editor, other):
    cid = add_car(editor)["id"]
    assert editor.get(f"/api/cars/{cid}").get_json()["id"] == cid
    assert admin.get(f"/api/cars/{cid}").status_code == 200
    r = other.get(f"/api/cars/{cid}")
    assert (r.status_code, error(r)) == (404, "Not found")
    assert editor.get("/api/cars/999").status_code == 404


def test_update_car(editor):
    cid = add_car(editor, vin="ABC", purchase_date="2020-01-01")["id"]
    car = editor.put(f"/api/cars/{cid}", data={"model": " Miata ", "year": "2016"}).get_json()
    assert (car["year"], car["make"], car["model"], car["vin"]) == (2016, "Mazda", "Miata", "ABC")
    assert car["purchase_date"] == "2020-01-01"
    car = editor.put(f"/api/cars/{cid}", data={"vin": "", "purchase_date": ""}).get_json()
    assert car["vin"] is None and car["purchase_date"] is None


def test_update_car_photo_replaces_the_old_file(editor, data_dir):
    car = add_car(editor, image=upload(png(), "a.png"))
    old = data_dir / "uploads" / "cars" / car["image"]
    new = editor.put(f"/api/cars/{car['id']}", data={"image": upload(png("blue"), "b.jpg")}).get_json()
    assert new["image"] != car["image"] and new["image"].endswith(".jpg")
    assert not old.exists()
    assert (data_dir / "uploads" / "cars" / new["image"]).is_file()


def test_other_users_cannot_change_or_delete_a_car(admin, editor, other):
    cid = add_car(editor)["id"]
    assert other.put(f"/api/cars/{cid}", data={"make": "X"}).status_code == 404
    assert other.delete(f"/api/cars/{cid}").status_code == 404
    assert editor.get(f"/api/cars/{cid}").get_json()["make"] == "Mazda"
    assert admin.put(f"/api/cars/{cid}", data={"make": "Admin"}).get_json()["make"] == "Admin"


def test_delete_car_removes_its_files_and_records(editor, data_dir):
    car = add_car(editor, image=upload(png(), "a.png"))
    rec = add_record(editor, car["id"], gallery=upload(png(), "p.png"))
    files = [
        data_dir / "uploads" / "cars" / car["image"],
        data_dir / "uploads" / "maintenance" / rec["images"][0]["filename"],
    ]
    assert all(f.exists() for f in files)
    assert editor.delete(f"/api/cars/{car['id']}").get_json() == {"success": True}
    assert not any(f.exists() for f in files)
    assert editor.get(f"/api/cars/{car['id']}").status_code == 404
    assert sql("SELECT id FROM maintenance") == []


def test_a_year_that_is_not_a_number_is_refused(editor):
    r = editor.post("/api/cars", data={"year": "abc", "make": "Mazda", "model": "MX-5"})
    assert (r.status_code, r.get_json()["error"]) == (400, "Year must be a whole number.")
    cid = add_car(editor)["id"]
    r = editor.put(f"/api/cars/{cid}", data={"year": "20x5"})
    assert (r.status_code, r.get_json()["error"]) == (400, "Year must be a whole number.")


def test_an_admin_sees_a_vehicle_s_owner_on_its_own(admin, editor):
    cid = add_car(editor)["id"]
    assert admin.get(f"/api/cars/{cid}").get_json()["owner_name"] == "Ed"
    assert admin.put(f"/api/cars/{cid}", data={"make": "Mazda"}).get_json()["owner_name"] == "Ed"
    assert "owner_name" not in editor.get(f"/api/cars/{cid}").get_json()
