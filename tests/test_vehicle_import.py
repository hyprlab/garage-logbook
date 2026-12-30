"""Importing vehicles from CSV, for admins: the columns mapped to fields, every
row checked first, then the rows that pass added with their owner and the
editors they are shared with."""

import json

import pytest
from conftest import add_car, error, sql, upload

HEADER = "Year,Make,Model,VIN,Purchase Date,Owner,Shared With\n"
MAPPING = {
    "Year": "year",
    "Make": "make",
    "Model": "model",
    "VIN": "vin",
    "Purchase Date": "purchase_date",
    "Owner": "owner",
    "Shared With": "shared_with",
}


def send(client, body, commit=False, name="fleet.csv", mapping=MAPPING):
    data = {"file": upload(body.encode(), name), "mapping": json.dumps(mapping)}
    if commit:
        data["commit"] = "1"
    return client.post("/api/import/vehicles", data=data)


def rows(client, body, **kw):
    r = send(client, body, **kw)
    assert r.status_code == 200, r.get_json()
    return r.get_json()


@pytest.fixture
def users(editor, other):
    return editor, other


def test_a_preview_adds_nothing(admin, users):
    out = rows(admin, HEADER + "2019,Ford,Transit,1ftbw2cm5kka12345,2019-06-01,ed,bob\n")
    [row] = out["preview_rows"]
    assert (out["valid_count"], out["added"]) == (1, 0)
    assert (row["year"], row["vin"], row["owner"], row["shared_with"]) == (
        2019,
        "1FTBW2CM5KKA12345",
        "ed",
        ["bob"],
    )
    assert sql("SELECT * FROM cars") == []


def test_importing_adds_the_rows_with_owners_and_shares(admin, users):
    body = HEADER + "2019,Ford,Transit,,06/01/2019,ed,bob\n2020,Ram,ProMaster,,,,ed; bob\n"
    assert rows(admin, body, commit=True)["added"] == 2
    cars = sql("SELECT c.id, c.make, c.purchase_date, u.username FROM cars c JOIN users u ON u.id=c.user_id")
    assert [(c["make"], c["purchase_date"], c["username"]) for c in cars] == [
        ("Ford", "2019-06-01", "ed"),
        ("Ram", None, "admin"),
    ]
    shares = sql(
        "SELECT c.make, u.username FROM car_access a JOIN cars c ON c.id=a.car_id JOIN users u ON u.id=a.user_id"
    )
    assert sorted((s["make"], s["username"]) for s in shares) == [
        ("Ford", "bob"),
        ("Ram", "bob"),
        ("Ram", "ed"),
    ]
    _, other = users
    assert sorted(c["make"] for c in other.get("/api/cars").get_json()) == ["Ford", "Ram"]


def test_any_column_can_be_mapped_and_only_three_are_needed(admin):
    mapping = {"Name": "model", "Brand": "make", "Built": "year", "Color": "", "Notes": "nonsense"}
    out = rows(admin, "Name,Brand,Built,Color,Notes\nCivic,Honda,2004,Red,x\n", commit=True, mapping=mapping)
    assert (out["added"], out["row_count"], out["preview_rows"][0]["owner"]) == (1, 1, "admin")
    assert sql("SELECT year, make, model FROM cars") == [{"year": 2004, "make": "Honda", "model": "Civic"}]


def test_year_make_and_model_must_be_mapped(admin):
    r = send(admin, "Year,Name\n2004,Civic\n", mapping={"Year": "year", "Name": "model"})
    assert (r.status_code, error(r)) == (400, "Required: Make")
    r = send(admin, HEADER, mapping={})
    assert (r.status_code, error(r)) == (400, "Required: Year, Make, Model")


@pytest.mark.parametrize("mapping", ["[1]", "{"])
def test_the_mapping_must_be_an_object(admin, mapping):
    data = {"file": upload(HEADER.encode(), "fleet.csv"), "mapping": mapping}
    assert error(admin.post("/api/import/vehicles", data=data)) == "Invalid mapping"


@pytest.mark.parametrize(
    "line, problem",
    [
        ("19x9,Ford,F-150,,,,", 'Year "19x9" is not a whole number'),
        (",Ford,F-150,,,,", "Year empty"),
        ("1999,,F-150,,,,", "Make empty"),
        ("1999,Ford,F-150,,yesterday,,", 'Purchase date "yesterday" not understood'),
        ("1999,Ford,F-150,,13/40/2020,,", 'Purchase date "13/40/2020" not understood'),
        ("1999,Ford,F-150,,,nobody,", 'No user "nobody"'),
        ("1999,Ford,F-150,,,,ed;ghost", 'No user "ghost"'),
        ("1999,Ford,F-150,OLD123,,,", "VIN OLD123 is already in the garage"),
    ],
)
def test_a_row_with_a_problem_is_skipped(admin, users, line, problem):
    add_car(admin, vin="old123")
    out = rows(admin, HEADER + line + "\n2001,Mazda,Miata,,,,\n", commit=True)
    assert [r["_errors"] for r in out["preview_rows"]] == [[problem], []]
    assert out["added"] == 1


def test_a_vin_repeated_in_the_file_is_added_once(admin):
    out = rows(admin, HEADER + "1999,Ford,F-150,ABC,,,\n2000,Ford,F-250,abc,,,\n", commit=True)
    assert [r["_valid"] for r in out["preview_rows"]] == [True, False]
    assert sql("SELECT model FROM cars") == [{"model": "F-150"}]


def test_admins_and_the_owner_are_not_added_as_shares(admin, users):
    out = rows(admin, HEADER + "1999,Ford,F-150,,,ed,ed;admin;ED\n", commit=True)
    assert (out["preview_rows"][0]["shared_with"], out["preview_rows"][0]["_errors"]) == ([], [])
    assert sql("SELECT * FROM car_access") == []


def test_only_a_csv_file(admin):
    assert error(send(admin, HEADER, name="fleet.xlsx")) == "Must be .csv"
    assert error(admin.post("/api/import/vehicles", data={})) == "No CSV"


def test_importing_vehicles_is_for_admins(editor):
    assert send(editor, HEADER).status_code == 403
