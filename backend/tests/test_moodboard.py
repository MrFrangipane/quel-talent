import io
from datetime import timedelta

import pytest
from PIL import Image

from app.moodboard.infrastructure.files.pillow_image_preparer import PillowImagePreparer
from app.shared.domain.clock import utc_now
from app.shared.domain.errors import BusinessRuleViolation
from tests.conftest import png_bytes

FRAME = {"x": -120.5, "y": 40, "width": 320, "height": 240}


def _encode(image: Image.Image, image_format: str, **options) -> bytes:
    output = io.BytesIO()
    image.save(output, format=image_format, **options)
    return output.getvalue()


def _open(content: bytes) -> Image.Image:
    return Image.open(io.BytesIO(content))


async def _add(client, headers, edition_id, frame=FRAME, content=None):
    return await client.post(
        f"/api/v1/editions/{edition_id}/moodboard/images",
        headers=headers,
        data=frame,
        files={"file": ("image.png", png_bytes() if content is None else content)},
    )


async def _items(client, headers, edition_id):
    return (await client.get(f"/api/v1/editions/{edition_id}/moodboard", headers=headers)).json()


# ── Preparing an image ────────────────────────────────────


async def test_photos_get_two_sizes_and_lose_their_metadata():
    exif = Image.Exif()
    exif[0x0112] = 6  # taken with the phone upright
    exif[0x010F] = "SecretPhone"
    prepared = await PillowImagePreparer().prepare(
        _encode(Image.new("RGB", (3000, 2400), (200, 30, 90)), "JPEG", exif=exif)
    )
    assert (_open(prepared.large).size, _open(prepared.small).size) == ((1600, 2000), (400, 500))
    for content in (prepared.large, prepared.small):
        assert _open(content).format == "WEBP" and not _open(content).getexif()
        assert b"Secret" not in content


async def test_small_images_are_not_enlarged_and_stay_transparent():
    prepared = await PillowImagePreparer().prepare(
        _encode(Image.new("RGBA", (50, 40), (255, 0, 0, 0)), "PNG")
    )
    for content in (prepared.large, prepared.small):
        assert _open(content).size == (50, 40) and _open(content).mode == "RGBA"


@pytest.mark.parametrize("content", [b"<svg></svg>", b"%PDF-1.7", png_bytes()[:60]])
async def test_other_files_are_refused(content):
    with pytest.raises(BusinessRuleViolation):
        await PillowImagePreparer().prepare(content)


# ── Canvas ────────────────────────────────────────────────


async def test_an_image_is_kept_where_it_was_put(client, organizer, member, setup_data):
    edition_id = setup_data["edition_id"]
    assert await _items(client, organizer, edition_id) == []
    added = await _add(client, organizer, edition_id)
    assert added.status_code == 201, added.text
    item = added.json()
    assert {key: item[key] for key in FRAME} == FRAME
    top = (await _add(client, organizer, edition_id)).json()
    assert await _items(client, member, edition_id) == [item, top]  # every member sees it, the latest on top

    for url in (item["small_url"], item["large_url"]):
        shown = await client.get(url)  # no account
        assert shown.status_code == 200 and shown.headers["content-type"] == "image/webp"
        assert shown.headers["x-content-type-options"] == "nosniff"
    assert (await client.get("/api/v1/public/moodboard-images/unknown/small")).status_code == 404
    assert (await client.get("/api/v1/public/moodboard-images/..%2Fx/small")).status_code == 404


async def test_images_are_moved_together_or_not_at_all(client, organizer, setup_data):
    edition_id = setup_data["edition_id"]
    first, second = [(await _add(client, organizer, edition_id)).json()["id"] for _ in range(2)]
    url = f"/api/v1/editions/{edition_id}/moodboard/frames"

    def frames(*ids):
        return {"items": [{"id": item_id, **FRAME, "x": 500 + item_id} for item_id in ids]}

    assert (await client.put(url, headers=organizer, json=frames(first, 999))).status_code == 404
    assert [item["x"] for item in await _items(client, organizer, edition_id)] == [FRAME["x"]] * 2
    assert (await client.put(url, headers=organizer, json=frames(first, second))).status_code == 204
    assert [item["x"] for item in await _items(client, organizer, edition_id)] == [500 + first, 500 + second]


async def _delete(client, headers, edition_id, *ids, action="mark-deleted"):
    url = f"/api/v1/editions/{edition_id}/moodboard/{action}"
    return (await client.post(url, headers=headers, json={"ids": list(ids)})).status_code


async def _restore(client, headers, edition_id, *ids):
    return await _delete(client, headers, edition_id, *ids, action="restore")


async def test_items_are_deleted_and_restored_together_or_not_at_all(client, organizer, setup_data):
    edition_id = setup_data["edition_id"]
    items = [(await _add(client, organizer, edition_id)).json() for _ in range(3)]
    first, second, third = [item["id"] for item in items]
    assert await _delete(client, organizer, edition_id, first, 999) == 404
    assert await _restore(client, organizer, edition_id, first) == 404  # it is not deleted
    assert await _items(client, organizer, edition_id) == items

    assert await _delete(client, organizer, edition_id, first, second) == 204
    assert await _items(client, organizer, edition_id) == [items[2]]
    assert await _delete(client, organizer, edition_id, first) == 404
    moved = {"items": [{"id": first, **FRAME}]}
    url = f"/api/v1/editions/{edition_id}/moodboard/frames"
    assert (await client.put(url, headers=organizer, json=moved)).status_code == 404

    assert await _restore(client, organizer, edition_id, first, third) == 404
    assert await _restore(client, organizer, edition_id, first, second) == 204
    assert await _items(client, organizer, edition_id) == items
    assert (await client.get(items[0]["large_url"])).status_code == 200


async def test_images_deleted_long_ago_lose_their_files(client, organizer, setup_data, monkeypatch):
    edition_id = setup_data["edition_id"]
    old, recent = [(await _add(client, organizer, edition_id)).json() for _ in range(2)]
    module = "app.moodboard.application.commands.manage_moodboard"
    now = utc_now()
    monkeypatch.setattr(f"{module}.utc_now", lambda: now - timedelta(days=2))
    assert await _delete(client, organizer, edition_id, old["id"]) == 204
    monkeypatch.setattr(f"{module}.utc_now", lambda: now)
    assert (await client.get(old["small_url"])).status_code == 200

    assert await _delete(client, organizer, edition_id, recent["id"]) == 204  # purges on the way
    for size in ("small_url", "large_url"):
        assert (await client.get(old[size])).status_code == 404
        assert (await client.get(recent[size])).status_code == 200
    assert await _restore(client, organizer, edition_id, old["id"]) == 404
    assert await _restore(client, organizer, edition_id, recent["id"]) == 204


async def test_members_only_look(client, organizer, member, setup_data):
    edition_id = setup_data["edition_id"]
    item = (await _add(client, organizer, edition_id)).json()
    moved = {"items": [{"id": item["id"], **FRAME}]}
    url = f"/api/v1/editions/{edition_id}/moodboard/frames"
    assert (await _add(client, member, edition_id)).status_code == 403
    assert (await client.put(url, headers=member, json=moved)).status_code == 403
    assert await _delete(client, member, edition_id, item["id"]) == 403
    assert await _restore(client, member, edition_id, item["id"]) == 403


async def test_refusals(client, organizer, setup_data, monkeypatch):
    edition_id = setup_data["edition_id"]
    assert (await _add(client, organizer, 999)).status_code == 404
    assert (await _add(client, organizer, edition_id, content=b"")).status_code == 400
    assert (await _add(client, organizer, edition_id, content=b"not an image")).status_code == 400
    for wrong in ({"width": 0}, {"height": 10**9}, {"x": "nan"}, {"y": "inf"}):
        assert (await _add(client, organizer, edition_id, {**FRAME, **wrong})).status_code == 400, wrong
    monkeypatch.setattr("app.config.settings.max_upload_size_bytes", 10)
    assert "volumineux" in (await _add(client, organizer, edition_id)).json()["detail"]
    assert await _items(client, organizer, edition_id) == []


# ── Rectangles and texts ──────────────────────────────────

RECTANGLE = {"frame": FRAME, "color": "#EC4899"}
TEXT = {"frame": FRAME, "text": "Ambiance\nforaine", "text_size": "large"}


async def _add_shape(client, headers, edition_id, shape, body):
    return await client.post(f"/api/v1/editions/{edition_id}/moodboard/{shape}", headers=headers, json=body)


async def test_rectangles_and_texts_are_kept_changed_and_deleted(client, organizer, member, setup_data):
    edition_id = setup_data["edition_id"]
    image = (await _add(client, organizer, edition_id)).json()
    added = [
        await _add_shape(client, organizer, edition_id, shape, body)
        for shape, body in (("rectangles", RECTANGLE), ("texts", TEXT))
    ]
    assert [answer.status_code for answer in added] == [201, 201]
    rectangle, text = [answer.json() for answer in added]
    assert (image["kind"], rectangle["kind"], text["kind"]) == ("image", "rectangle", "text")
    assert {key: rectangle[key] for key in FRAME} == FRAME
    assert (rectangle["color"], text["text"], text["text_size"]) == ("#ec4899", TEXT["text"], "large")
    assert rectangle["small_url"] is None

    color_url, text_url = (
        f"/api/v1/moodboard-items/{rectangle['id']}/color",
        f"/api/v1/moodboard-items/{text['id']}/text",
    )
    words = {"text": "Néons", "text_size": "small"}
    assert (await client.put(color_url, headers=organizer, json={"color": "#22c55e"})).status_code == 204
    assert (await client.put(text_url, headers=organizer, json=words)).status_code == 204
    assert await _items(client, member, edition_id) == [
        image,
        {**rectangle, "color": "#22c55e"},
        {**text, **words},
    ]

    assert await _delete(client, organizer, edition_id, rectangle["id"], text["id"]) == 204
    assert await _items(client, organizer, edition_id) == [image]


async def test_an_item_only_takes_what_its_kind_shows(client, organizer, setup_data):
    edition_id = setup_data["edition_id"]
    image = (await _add(client, organizer, edition_id)).json()["id"]
    rectangle = (await _add_shape(client, organizer, edition_id, "rectangles", RECTANGLE)).json()["id"]
    for item_id, change, body in (
        (image, "color", {"color": "#000000"}),
        (rectangle, "text", {"text": "X", "text_size": "small"}),
        (999, "color", {"color": "#000000"}),
    ):
        url = f"/api/v1/moodboard-items/{item_id}/{change}"
        assert (await client.put(url, headers=organizer, json=body)).status_code == 404


async def test_impossible_rectangles_and_texts_are_refused(client, organizer, member, setup_data):
    edition_id = setup_data["edition_id"]
    for shape, body, status in (
        ("rectangles", {**RECTANGLE, "color": "red"}, 400),
        ("rectangles", {**RECTANGLE, "frame": {**FRAME, "width": 0}}, 400),
        ("texts", {**TEXT, "text": " \n"}, 400),
        ("texts", {**TEXT, "text": "x" * 2001}, 400),
        ("texts", {**TEXT, "text_size": "huge"}, 422),
    ):
        answer = await _add_shape(client, organizer, edition_id, shape, body)
        assert answer.status_code == status, (body, answer.text)
    for shape, body in (("rectangles", RECTANGLE), ("texts", TEXT)):
        assert (await _add_shape(client, member, edition_id, shape, body)).status_code == 403
        assert (await _add_shape(client, organizer, 999, shape, body)).status_code == 404
    assert await _items(client, organizer, edition_id) == []
