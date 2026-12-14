"""Photos and documents on records, and who can fetch any uploaded file."""

import io

import pillow_heif
import pytest
from conftest import PDF, add_car, add_record, error, png, sql, upload
from PIL import Image


@pytest.fixture
def car(editor):
    return add_car(editor, image=upload(png(), "car.png"))


def heic():
    pillow_heif.register_heif_opener()
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "green").save(buf, "HEIF")
    return buf.getvalue()


def test_add_record_with_files(editor, car, data_dir):
    rec = add_record(
        editor,
        car["id"],
        gallery=[upload(png(), "a.png"), upload(PDF, "scan.pdf"), upload(b"x", "virus.exe")],
        documents=[upload(PDF, "receipt.pdf")],
    )
    files = [(f["original_name"], f["file_type"], f["filename"].rsplit(".", 1)[1]) for f in rec["images"]]
    assert files == [
        ("a.png", "image", "png"),
        ("scan.pdf", "document", "pdf"),
        ("receipt.pdf", "document", "pdf"),
    ]
    for f in rec["images"]:
        assert (data_dir / "uploads" / "maintenance" / f["filename"]).is_file()


def test_heic_photos_become_jpeg(editor, car, data_dir):
    rec = add_record(
        editor, car["id"], gallery=[upload(heic(), "IMG_1.HEIC"), upload(b"not an image", "bad.heic")]
    )
    assert len(rec["images"]) == 1
    f = rec["images"][0]
    assert (f["original_name"], f["file_type"]) == ("IMG_1.HEIC", "image")
    assert f["filename"].endswith(".jpg")
    with Image.open(data_dir / "uploads" / "maintenance" / f["filename"]) as im:
        assert im.format == "JPEG"


def test_update_record_adds_files(editor, car):
    rec = add_record(editor, car["id"], gallery=upload(png(), "a.png"))
    got = editor.put(f"/api/maintenance/{rec['id']}", data={"documents": upload(PDF, "r.pdf")}).get_json()
    assert [f["file_type"] for f in got["images"]] == ["image", "document"]


def test_add_images_reports_what_was_added(editor, car):
    rec = add_record(editor, car["id"])
    data = {"gallery": [upload(png(), "a.png"), upload(PDF, "g.pdf")], "documents": upload(PDF, "d.pdf")}
    r = editor.post(f"/api/maintenance/{rec['id']}/images", data=data)
    assert r.status_code == 201
    added = r.get_json()
    # The reply calls a PDF sent with the photos an image; it is stored as a document.
    assert [(a["original_name"], a["file_type"]) for a in added] == [
        ("a.png", "image"),
        ("g.pdf", "image"),
        ("d.pdf", "document"),
    ]
    stored = editor.get(f"/api/cars/{car['id']}/maintenance").get_json()[0]["images"]
    assert [f["file_type"] for f in stored] == ["image", "document", "document"]


def test_delete_image(editor, car, data_dir):
    rec = add_record(editor, car["id"], gallery=upload(png(), "a.png"))
    img = rec["images"][0]
    assert editor.delete(f"/api/maintenance/images/{img['id']}").get_json() == {"success": True}
    assert not (data_dir / "uploads" / "maintenance" / img["filename"]).exists()
    assert editor.get(f"/api/cars/{car['id']}/maintenance").get_json()[0]["images"] == []
    assert editor.delete(f"/api/maintenance/images/{img['id']}").status_code == 404


def test_delete_record_removes_its_files(editor, car, data_dir):
    rec = add_record(editor, car["id"], gallery=upload(png(), "a.png"))
    editor.delete(f"/api/maintenance/{rec['id']}")
    assert not (data_dir / "uploads" / "maintenance" / rec["images"][0]["filename"]).exists()
    assert sql("SELECT id FROM maintenance_images") == []


def test_another_user_cannot_touch_the_files(editor, other, car, data_dir):
    rec = add_record(editor, car["id"], gallery=upload(png(), "a.png"))
    img = rec["images"][0]
    r = other.post(f"/api/maintenance/{rec['id']}/images", data={"gallery": upload(png(), "b.png")})
    assert (r.status_code, error(r)) == (404, "Not found")
    r = other.delete(f"/api/maintenance/images/{img['id']}")
    assert (r.status_code, error(r)) == (404, "Not found")
    assert (data_dir / "uploads" / "maintenance" / img["filename"]).is_file()
    assert editor.post("/api/maintenance/999/images", data={}).status_code == 404


def test_uploads_reach_only_the_owner_and_admins(admin, editor, other, car):
    rec = add_record(editor, car["id"], gallery=upload(png(), "a.png"))
    paths = [f"/uploads/cars/{car['image']}", f"/uploads/maintenance/{rec['images'][0]['filename']}"]
    for path in paths:
        assert editor.get(path).status_code == 200
        assert admin.get(path).status_code == 200
        r = other.get(path)
        assert (r.status_code, r.get_data(as_text=True)) == (404, "Not found")
    assert editor.get(paths[0]).data == png()


def test_uploads_outside_the_known_folders_are_not_found(editor, car, data_dir):
    (data_dir / "uploads" / "secret.txt").write_text("x")
    assert editor.get("/uploads/secret.txt").status_code == 404
    assert editor.get(f"/uploads/other/{car['image']}").status_code == 404
    assert editor.get("/uploads/cars/unknown.png").status_code == 404
    assert editor.get(f"/uploads/maintenance/{car['image']}").status_code == 404
