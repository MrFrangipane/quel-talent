import io
import re

import pymupdf
import pytest
from PIL import Image

from app.legacy_import.infrastructure.persistence.sqlalchemy_legacy_data_store import (
    CLEARED_TABLES,
    REPLACED_TABLES,
)
from app.media.domain.models.media_file import address_filename, new_media_key
from app.media.infrastructure.files.pillow_media_preparer import MAX_GIF_BYTES, PillowMediaPreparer
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.persistence.sqlalchemy_database import Base
from tests.conftest import mjml, png_bytes


def _encode(image: Image.Image, image_format: str, **options) -> bytes:
    output = io.BytesIO()
    image.save(output, format=image_format, **options)
    return output.getvalue()


def _open(content: bytes) -> Image.Image:
    return Image.open(io.BytesIO(content))


def _pdf() -> bytes:
    with pymupdf.open() as document:
        document.new_page()
        return document.tobytes()


async def _upload(client, headers, occurrence_id, name="Équipe rouge.png", content=None):
    return await client.post(
        f"/api/v1/occurrences/{occurrence_id}/media",
        headers=headers,
        files={"file": (name, content or png_bytes())},
    )


def _path(url: str) -> str:
    return re.sub(r"^https?://[^/]+", "", url)


# ── Preparing an upload ───────────────────────────────────


@pytest.mark.parametrize(
    ("original", "extension", "expected"),
    [
        ("Équipe rouge.PNG", ".jpg", "Equipe-rouge.jpg"),
        ("../../etc/passwd", ".png", "passwd.png"),
        ("C:\\photos\\a.b.png", ".png", "a-b.png"),
        ('"><script>.png', ".png", "script.png"),
        ("日本.png", ".png", "fichier.png"),
        ("", ".pdf", "fichier.pdf"),
        ("x" * 300 + ".png", ".png", "x" * 80 + ".png"),
    ],
)
def test_the_name_in_the_address_is_safe(original, extension, expected):
    assert address_filename(original, extension) == expected


@pytest.mark.parametrize(
    ("filename", "key"),
    [
        ("Equipe-rouge.jpg", "equipe_rouge"),
        ("plan.png", "plan_3"),
        ("2026.png", "fichier_2026"),
        ("__a__.png", "a"),
        ("items.png", "items_2"),  # `media.items` is a method
        ("_.png", "fichier"),
    ],
)
def test_the_key_can_be_written_in_a_template(filename, key):
    assert new_media_key(filename, {"plan", "plan_2"}) == key


async def test_photos_are_resized_turned_and_lose_their_metadata():
    exif = Image.Exif()
    exif[0x0112] = 6  # taken with the phone upright
    exif[0x010F] = "SecretPhone"
    photo = _encode(Image.new("RGB", (3000, 2400), (200, 30, 90)), "JPEG", exif=exif, comment=b"SecretNote")
    prepared = await PillowMediaPreparer().prepare(photo)
    assert (prepared.media_type, prepared.extension) == ("image/jpeg", ".jpg")
    assert (prepared.width, prepared.height) == _open(prepared.content).size == (1200, 1500)
    assert not _open(prepared.content).getexif() and b"Secret" not in prepared.content


async def test_a_transparent_logo_stays_transparent():
    logo = Image.new("RGBA", (50, 40), (255, 0, 0, 0))
    for image_format in ("PNG", "WEBP"):
        prepared = await PillowMediaPreparer().prepare(_encode(logo, image_format, lossless=True))
        assert prepared.media_type == "image/png" and _open(prepared.content).mode == "RGBA"


async def test_a_photo_saved_as_png_becomes_a_jpeg_and_a_drawing_does_not():
    noise = Image.effect_noise((1000, 1000), 80)
    photo = Image.merge("RGBA", (noise, noise, noise, Image.new("L", noise.size, 255)))
    source = _encode(photo, "PNG")
    prepared = await PillowMediaPreparer().prepare(source)
    assert prepared.media_type == "image/jpeg" and len(prepared.content) < len(source)
    assert (await PillowMediaPreparer().prepare(png_bytes(800, 600))).media_type == "image/png"


@pytest.mark.parametrize("mode", ["CMYK", "L"])
async def test_unusual_jpegs_are_converted(mode):
    prepared = await PillowMediaPreparer().prepare(_encode(Image.new(mode, (20, 20)), "JPEG"))
    assert _open(prepared.content).mode == "RGB"


async def test_gifs_and_pdfs_are_kept_as_they_are():
    frames = [Image.new("P", (20, 10), color) for color in (0, 1)]
    gif = _encode(frames[0], "GIF", save_all=True, append_images=frames[1:])
    for content, media_type in ((gif, "image/gif"), (_pdf(), "application/pdf")):
        prepared = await PillowMediaPreparer().prepare(content)
        assert prepared.content == content and prepared.media_type == media_type


@pytest.mark.parametrize(
    "content",
    [
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"<html></html>",
        png_bytes()[:60],
        b"%PDF-1.7 not really",
        _encode(Image.new("P", (10, 10)), "GIF") + b"0" * MAX_GIF_BYTES,
    ],
)
async def test_other_files_are_refused(content):
    with pytest.raises(BusinessRuleViolation):
        await PillowMediaPreparer().prepare(content)


# ── Library ───────────────────────────────────────────────


async def test_an_uploaded_file_is_listed_and_public(client, organizer, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    created = await _upload(client, organizer, occurrence_id)
    assert created.status_code == 201, created.text
    file = created.json()
    assert file["filename"] == "Equipe-rouge.png" and file["is_image"]
    assert (file["width"], file["height"]) == (40, 30)
    pdf = (await _upload(client, organizer, occurrence_id, "Infos.pdf", _pdf())).json()
    assert not pdf["is_image"] and pdf["width"] is None

    listed = (await client.get(f"/api/v1/occurrences/{occurrence_id}/media", headers=organizer)).json()
    assert [f["id"] for f in listed] == [pdf["id"], file["id"]]

    shown = await client.get(_path(file["url"]))  # no account
    assert shown.status_code == 200 and shown.headers["content-type"] == "image/png"
    assert shown.headers["x-content-type-options"] == "nosniff" and "public" in shown.headers["cache-control"]
    assert len(shown.content) == file["size_bytes"]
    assert (await client.get(_path(file["url"]) + "x")).status_code == 404
    assert (await client.get("/api/v1/public/media/unknown/Equipe-rouge.png")).status_code == 404
    assert (await client.get("/api/v1/public/media/..%2Fx/a.png")).status_code == 404


async def test_the_same_file_twice_gets_two_addresses(client, organizer, setup_data):
    first, second = [(await _upload(client, organizer, setup_data["occurrence_id"])).json() for _ in range(2)]
    assert first["url"] != second["url"]
    assert (first["key"], second["key"]) == ("equipe_rouge", "equipe_rouge_2")


async def test_a_template_shows_a_file_by_its_key(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    template = {"name": "Annonce", "subject": "x", "body_mjml": mjml('<img src="{{ media.equipe_rouge }}">')}
    refused = await client.post("/api/v1/mail-templates", headers=admin, json=template)
    assert refused.status_code == 400 and "media" in refused.json()["detail"]  # the library is empty

    first, second = [(await _upload(client, admin, occurrence_id)).json() for _ in range(2)]
    misspelled = template | {"body_mjml": mjml("{{ media.equipe_roug }}")}
    refused = await client.post("/api/v1/mail-templates", headers=admin, json=misspelled)
    assert "equipe_rouge" in refused.json()["detail"]
    assert (await client.post("/api/v1/mail-templates", headers=admin, json=template)).status_code == 201

    preview = {"subject": "x", "body_mjml": template["body_mjml"], "occurrence_id": occurrence_id}
    shown = (await client.post("/api/v1/mail-templates/preview", headers=admin, json=preview)).json()
    assert shown["errors"] == [] and f'src="{first["url"]}"' in shown["html"]

    # Only the file it names is kept.
    refused = await client.delete(f"/api/v1/media/{first['id']}", headers=admin)
    assert refused.json()["detail"] == "Ce fichier est utilisé par le modèle Annonce"
    assert (await client.delete(f"/api/v1/media/{second['id']}", headers=admin)).status_code == 204


async def test_upload_refusals(client, organizer, setup_data, monkeypatch):
    occurrence_id = setup_data["occurrence_id"]
    assert (await _upload(client, {}, occurrence_id)).status_code == 401
    assert (await client.get(f"/api/v1/occurrences/{occurrence_id}/media")).status_code == 401
    assert (await _upload(client, organizer, 999)).status_code == 404
    assert (await _upload(client, organizer, occurrence_id, "a.png", b"not an image")).status_code == 400
    monkeypatch.setattr("app.config.settings.max_upload_size_bytes", 10)
    assert "volumineux" in (await _upload(client, organizer, occurrence_id)).json()["detail"]


async def test_a_used_file_cannot_be_deleted(client, admin, setup_data):
    occurrence_id = setup_data["occurrence_id"]
    file = (await _upload(client, admin, occurrence_id)).json()
    team = {"name": "Rouge", "color": "#ff0000", "banner_url": file["url"]}
    team_id = (
        await client.post(f"/api/v1/occurrences/{occurrence_id}/teams", headers=admin, json=team)
    ).json()["id"]
    edition_url = f"/api/v1/occurrences/{occurrence_id}/content"
    await client.put(edition_url, headers=admin, json={"name": "Festival 2026", "logo_url": file["url"]})
    template = {"name": "Annonce", "subject": "x", "body_mjml": mjml(f'<img src="{file["url"]}">')}
    template_id = (await client.post("/api/v1/mail-templates", headers=admin, json=template)).json()["id"]

    refused = await client.delete(f"/api/v1/media/{file['id']}", headers=admin)
    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        "Ce fichier est utilisé par le contenu de Festival 2026, l'équipe Rouge, le modèle Annonce"
    )

    await client.delete(f"/api/v1/teams/{team_id}", headers=admin)
    await client.put(edition_url, headers=admin, json={"name": "Festival 2026"})
    await client.delete(f"/api/v1/mail-templates/{template_id}", headers=admin)
    assert (await client.delete(f"/api/v1/media/{file['id']}", headers=admin)).status_code == 204
    assert (await client.get(_path(file["url"]))).status_code == 404
    assert (await client.get(f"/api/v1/occurrences/{occurrence_id}/media", headers=admin)).json() == []
    assert (await client.delete(f"/api/v1/media/{file['id']}", headers=admin)).status_code == 404


def test_the_legacy_import_empties_every_table_pointing_to_what_it_replaces():
    handled = {*REPLACED_TABLES, *CLEARED_TABLES}
    pointing = {
        table.name
        for table in Base.metadata.tables.values()
        for key in table.foreign_keys
        if key.column.table.name in REPLACED_TABLES
        and key.ondelete != "SET NULL"  # those stay, and forget what they pointed to
    }
    assert pointing <= handled


async def test_accountants_upload_images_too(client, treasurer, setup_data):
    assert (await _upload(client, treasurer, setup_data["occurrence_id"])).status_code == 201
