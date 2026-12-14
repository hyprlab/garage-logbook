"""The dashboard's figures: admins count every vehicle, editors their own."""

from datetime import date

from conftest import add_car, add_record


def month(offset):
    """YYYY-MM-15 for the month `offset` months before this one."""
    first = date.today().replace(day=1)
    y, m = divmod(first.year * 12 + first.month - 1 - offset, 12)
    return f"{y:04d}-{m + 1:02d}-15"


def test_stats_need_a_session(anon):
    assert anon.get("/api/stats").status_code == 401


def test_stats_when_empty(editor):
    s = editor.get("/api/stats").get_json()
    assert (s["total_cars"], s["total_maintenance"], s["total_cost"], s["last_service"]) == (0, 0, 0, None)
    assert (s["recent_entries"], s["by_type"]) == ([], [])
    assert [m["month"] for m in s["monthly"]] == [month(i)[:7] for i in range(11, -1, -1)]
    assert all(m["count"] == 0 and m["cost"] == 0 for m in s["monthly"])


def test_stats_scope_and_figures(admin, editor, other):
    mine = add_car(editor)["id"]
    add_record(editor, mine, title="Now", service_date=month(0), cost="10.5")
    add_record(editor, mine, title="Earlier", maintenance_type="Repair", service_date=month(2), cost="5")
    add_record(editor, mine, title="Old", service_date="2001-01-01", cost="100")
    add_record(other, add_car(other)["id"], title="Theirs", service_date=month(0), cost="1")
    s = editor.get("/api/stats").get_json()
    assert (s["total_cars"], s["total_maintenance"], s["total_cost"]) == (1, 3, 115.5)
    assert s["last_service"] == month(0)
    assert [e["title"] for e in s["recent_entries"]] == ["Now", "Earlier", "Old"]
    assert (s["recent_entries"][0]["make"], s["recent_entries"][0]["year"]) == ("Mazda", 2015)
    assert sorted(s["by_type"], key=lambda t: t["type"]) == [
        {"type": "Maintenance", "count": 2, "cost": 110.5},
        {"type": "Repair", "count": 1, "cost": 5},
    ]
    assert s["monthly"][-1] == {"month": month(0)[:7], "count": 1, "cost": 10.5}
    assert s["monthly"][-3] == {"month": month(2)[:7], "count": 1, "cost": 5}
    a = admin.get("/api/stats").get_json()
    assert (a["total_cars"], a["total_maintenance"], len(a["recent_entries"])) == (2, 4, 4)


def test_stats_ranges(editor):
    cid = add_car(editor)["id"]
    add_record(editor, cid, service_date=month(0), cost="1")
    add_record(editor, cid, service_date="2001-06-01", cost="2")
    year = editor.get("/api/stats?range=year").get_json()
    assert (year["total_maintenance"], year["total_cost"]) == (1, 1)
    assert editor.get("/api/stats?range=month").get_json()["total_maintenance"] == 1
    assert editor.get("/api/stats?range=all").get_json()["total_maintenance"] == 2


def test_recent_entries_are_the_last_eight(editor):
    cid = add_car(editor)["id"]
    for i in range(10):
        add_record(editor, cid, title=f"R{i}", service_date=f"2024-01-{i + 1:02d}")
    titles = [e["title"] for e in editor.get("/api/stats").get_json()["recent_entries"]]
    assert titles == [f"R{i}" for i in range(9, 1, -1)]
