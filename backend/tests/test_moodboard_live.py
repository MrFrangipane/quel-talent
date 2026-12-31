import asyncio
import json
from contextlib import asynccontextmanager

import pytest

from app.main import app
from app.moodboard.api import live_router
from app.moodboard.domain.models.live_board import HELD_FOR_SECONDS, LiveBoard
from app.moodboard.infrastructure.live import live_boards
from tests.conftest import NEWCOMER, SLUG, join, login

FRAME = {"x": 0, "y": 10, "width": 320, "height": 240}
RECTANGLE = {"frame": FRAME, "color": "#ec4899"}


# ── Holding ───────────────────────────────────────────────


def test_what_someone_holds_is_theirs_until_they_let_go():
    board = LiveBoard()
    ana, bob = board.join("Ana"), board.join("Bob")
    assert ana.color != bob.color
    assert board.hold(ana.id, 1, {1, 2}, now=0) is None
    assert board.hold(bob.id, 1, {2, 3}, now=1) == ana.id  # all or none: 3 stays free
    assert board.hold(ana.id, 2, {2, 3}, now=1) is None  # her own, while the first ones are being saved
    assert board.release(ana.id, 1) and not board.release(ana.id, 1)
    assert board.hold(bob.id, 2, {1}, now=1) is None
    assert board.hold(bob.id, 3, {2}, now=1) == ana.id
    board.leave(ana.id)
    assert board.hold(bob.id, 3, {2}, now=1) is None


def test_what_is_forgotten_is_let_go_of():
    board = LiveBoard()
    ana, bob = board.join("Ana"), board.join("Bob")
    board.hold(ana.id, 1, {1}, now=0)
    board.keep(ana.id, 1, now=20)
    assert board.release_expired(HELD_FOR_SECONDS + 1) == []
    late = 20 + HELD_FOR_SECONDS
    assert board.hold(bob.id, 1, {1}, now=late) is None
    assert [hold.participant_id for hold in board.release_expired(late)] == [ana.id]


# ── Through the socket ────────────────────────────────────


class Socket:
    """A browser: the test client only knows ordinary requests, and another would run in another loop."""

    def __init__(self, edition_id: int):
        self._to_app: asyncio.Queue[dict] = asyncio.Queue()
        self._from_app: asyncio.Queue[dict] = asyncio.Queue()
        path = f"/api/v1/editions/{edition_id}/moodboard/live"
        scope = {
            "type": "websocket",
            "path": path,
            "raw_path": path.encode(),
            "root_path": "",
            "scheme": "ws",
            "query_string": b"",
            "headers": [],
            "subprotocols": [],
            "client": ("test", 1),
            "server": ("test", 80),
        }
        self._to_app.put_nowait({"type": "websocket.connect"})
        self.task = asyncio.create_task(app(scope, self._to_app.get, self._from_app.put))

    def send(self, **message) -> None:
        self._to_app.put_nowait({"type": "websocket.receive", "text": json.dumps(message)})

    async def _next(self) -> dict:
        return await asyncio.wait_for(self._from_app.get(), 5)

    async def event(self) -> dict:
        message = await self._next()
        if message["type"] == "websocket.accept":
            message = await self._next()
        assert message["type"] == "websocket.send", message
        return json.loads(message["text"])

    async def close_code(self) -> int:
        while (message := await self._next())["type"] != "websocket.close":
            pass
        await asyncio.wait_for(self.task, 5)
        return message["code"]

    async def silent(self) -> bool:
        await asyncio.sleep(0.05)
        return self._from_app.empty()

    async def leave(self) -> None:
        self._to_app.put_nowait({"type": "websocket.disconnect", "code": 1001})
        await asyncio.wait_for(self.task, 5)


def _hello(headers: dict[str, str], page: str = "") -> dict[str, str]:
    token = headers["Authorization"].removeprefix("Bearer ")
    return {"type": "hello", "token": token, "organization": headers["X-Organization"], "page": page}


@asynccontextmanager
async def _open(edition_id, headers, page=""):
    socket = Socket(edition_id)
    socket.send(**_hello(headers, page))
    welcome = await socket.event()
    assert welcome["type"] == "welcome"
    socket.welcome = welcome
    yield socket
    if not socket.task.done():
        await socket.leave()


async def _add(client, headers, edition_id) -> dict:
    url = f"/api/v1/editions/{edition_id}/moodboard/rectangles"
    return (await client.post(url, headers=headers, json=RECTANGLE)).json()


async def test_the_others_see_each_change_once_it_is_saved(client, organizer, member, setup_data):
    edition_id = setup_data["edition_id"]
    base = f"/api/v1/editions/{edition_id}/moodboard"
    mine = {**organizer, "X-Page": "mine"}
    async with _open(edition_id, organizer, "mine") as author, _open(edition_id, member, "other") as other:
        assert (await author.event())["type"] == "joined"
        item = await _add(client, mine, edition_id)
        assert await other.event() == {"type": "added", "items": [item]}

        moved = {"id": item["id"], **FRAME, "x": 50}
        await client.put(f"{base}/frames", headers=mine, json={"items": [moved]})
        assert await other.event() == {"type": "moved", "items": [moved]}

        color_url = f"/api/v1/moodboard-items/{item['id']}/color"
        await client.put(color_url, headers=mine, json={"color": "#000000"})
        changed = await other.event()
        assert (changed["type"], changed["id"], changed["color"]) == ("changed", item["id"], "#000000")

        ids = {"ids": [item["id"]]}
        await client.post(f"{base}/mark-deleted", headers=mine, json=ids)
        assert await other.event() == {"type": "deleted", **ids}
        await client.post(f"{base}/restore", headers=mine, json=ids)
        assert await other.event() == {"type": "added", "items": [{**item, "x": 50, "color": "#000000"}]}

        wrong = {"items": [{**moved, "id": 999}]}
        assert (await client.put(f"{base}/frames", headers=mine, json=wrong)).status_code == 404
        assert await other.silent() and await author.silent()  # its page already shows its own changes


async def test_a_change_that_is_not_saved_is_not_shown(
    client, organizer, member, setup_data, app_session_factory
):
    from app.moodboard.domain.models.moodboard_item import Frame
    from app.moodboard.infrastructure.live.live_board_audience import LiveBoardAudience

    boards = live_boards.LiveBoards()
    connection = boards.join(1, "Ana", "", can_manage=True)
    connection.outgoing.get_nowait()
    for saved in (False, True):
        async with app_session_factory() as session:
            await session.begin()
            await session.connection()
            LiveBoardAudience(boards, session, None).items_moved(1, {1: Frame(**FRAME)})
            assert connection.outgoing.empty()
            await (session.commit() if saved else session.rollback())
        assert connection.outgoing.empty() is not saved


async def test_everyone_sees_who_is_there_and_where_they_point(client, organizer, member, setup_data):
    edition_id = setup_data["edition_id"]
    async with _open(edition_id, organizer) as first:
        assert first.welcome["participants"] == []
        async with _open(edition_id, member) as second:
            joined = (await first.event())["participant"]
            [there] = second.welcome["participants"]
            assert "@" not in joined["name"] + there["name"]
            assert joined["color"] != there["color"]
            for at in ({"x": 1.5, "y": -2.0}, None):  # those who only look have a cursor too
                second.send(type="cursor", at=at)
                assert await first.event() == {"type": "cursor", "participant": joined["id"], "at": at}
        assert await first.event() == {"type": "left", "participant": joined["id"]}


async def test_an_item_is_held_by_one_person_at_a_time(client, organizer, communication, setup_data):
    edition_id = setup_data["edition_id"]
    async with _open(edition_id, organizer) as ana, _open(edition_id, communication) as bob:
        bob_id = (await ana.event())["participant"]["id"]
        ana_id = bob.welcome["participants"][0]["id"]
        ana.send(type="hold", hold=1, ids=[2, 1])
        held = {"participant": ana_id, "hold": 1, "ids": [1, 2]}
        assert await bob.event() == {"type": "held", **held}
        bob.send(type="hold", hold=7, ids=[2])
        assert await bob.event() == {"type": "refused", "hold": 7, "by": ana_id}
        bob.send(type="drag", hold=7, by={"x": 1, "y": 1})  # already on its way: nobody sees it

        ana.send(type="drag", hold=1, by={"x": 5, "y": 6})
        by = {"x": 5.0, "y": 6.0}
        assert await bob.event() == {"type": "dragged", "participant": ana_id, "hold": 1, "by": by}
        ana.send(type="resize", hold=1, frame=FRAME)
        assert (await bob.event())["type"] == "resized"
        async with _open(edition_id, organizer) as late:
            assert late.welcome["holds"] == [held]
            assert (await ana.event())["type"] == (await bob.event())["type"] == "joined"
        assert (await ana.event())["type"] == (await bob.event())["type"] == "left"

        ana.send(type="release", hold=1)
        assert await bob.event() == {"type": "released", "participant": ana_id, "hold": 1}
        bob.send(type="hold", hold=8, ids=[2])
        assert (await ana.event())["type"] == "held"
        await bob.leave()
        assert await ana.event() == {"type": "left", "participant": bob_id}


async def test_what_is_forgotten_is_released_for_the_others(
    client, organizer, member, setup_data, monkeypatch
):
    monkeypatch.setattr(live_router, "RELEASE_SECONDS", 0.02)
    edition_id = setup_data["edition_id"]
    async with _open(edition_id, organizer) as ana, _open(edition_id, member) as other:
        ana.send(type="hold", hold=1, ids=[1])
        assert (await other.event())["type"] == "held"
        later = live_boards.time.monotonic() + HELD_FOR_SECONDS + 1
        monkeypatch.setattr(live_boards.time, "monotonic", lambda: later)
        assert (await other.event())["type"] == "released"
        monkeypatch.undo()


async def test_members_who_only_look_hold_nothing(client, organizer, member, setup_data):
    edition_id = setup_data["edition_id"]
    async with _open(edition_id, organizer) as ana, _open(edition_id, member) as other:
        assert (await ana.event())["type"] == "joined"
        other.send(type="hold", hold=1, ids=[1])
        assert await ana.silent()


async def test_who_may_follow(client, admin, organizer, setup_data):
    edition_id = setup_data["edition_id"]
    without_role = await join(client, NEWCOMER)
    for hello, edition, code in (
        ({**_hello(organizer), "token": "wrong"}, edition_id, 4401),
        ({**_hello(organizer), "organization": "elsewhere"}, edition_id, 4403),
        ({**_hello(organizer), "organization": ""}, edition_id, 4400),
        (_hello(without_role), edition_id, 4403),
        (_hello(organizer), 999, 4404),
        ({"type": "cursor", "at": None}, edition_id, 4400),
    ):
        socket = Socket(edition)
        socket.send(**hello)
        assert await socket.close_code() == code, hello


async def test_the_moodboard_of_another_organization_does_not_exist(client, admin, setup_data):
    created = await client.post(
        "/api/v1/admin/organizations", headers=admin, json={"name": "Autre", "slug": "autre"}
    )
    other = {**await login(client, NEWCOMER), "X-Organization": "autre"}
    await client.post(f"/api/v1/join/{created.json()['join_secret']}", headers=other)
    me = (await client.get("/api/v1/auth/me", headers=other)).json()
    appointed = await client.put(
        f"/api/v1/admin/organizations/{created.json()['id']}/admins/{me['id']}", headers=admin
    )
    for hello, code in ((_hello(other), 4404), ({**_hello(other), "organization": SLUG}, 4403)):
        socket = Socket(setup_data["edition_id"])
        socket.send(**hello)
        assert await socket.close_code() == code, appointed.text


async def test_someone_who_loses_access_stops_following(client, admin, member, setup_data, monkeypatch):
    monkeypatch.setattr(live_router, "ACCESS_SECONDS", 0)
    me = (await client.get("/api/v1/auth/me", headers=member)).json()
    find_member = live_router._find_member
    changed = asyncio.Event()

    async def find_member_after_the_change(*args):
        # Not during it: the sessions of the tests share one connection, so also their transactions.
        await changed.wait()
        return await find_member(*args)

    async with _open(setup_data["edition_id"], member) as socket:
        monkeypatch.setattr(live_router, "_find_member", find_member_after_the_change)
        body = {"roles": ["staff"], "is_active": False}
        assert (await client.put(f"/api/v1/users/{me['id']}", headers=admin, json=body)).status_code == 200
        changed.set()
        assert await socket.close_code() == 4403


@pytest.mark.parametrize("text", ["nonsense", '{"type":"drag","hold":1,"by":{"x":1e99,"y":0}}', "x" * 70_000])
async def test_nonsense_closes_the_socket(client, organizer, setup_data, text):
    async with _open(setup_data["edition_id"], organizer) as socket:
        socket._to_app.put_nowait({"type": "websocket.receive", "text": text})
        assert await socket.close_code() == 4400


async def test_a_browser_that_is_too_slow_starts_again(client, organizer, setup_data, monkeypatch):
    boards = live_boards.LiveBoards()
    connection = boards.join(1, "Ana", "", can_manage=True)
    for _ in range(live_boards._MAX_WAITING + 1):
        connection.send("x")
    assert connection.too_slow.is_set()
