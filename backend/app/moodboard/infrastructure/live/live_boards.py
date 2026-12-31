import asyncio
import logging
import time
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.moodboard.application.dto.live_dto import (
    ClientMessage,
    CursorEvent,
    CursorMessage,
    DraggedEvent,
    DragMessage,
    HeldEvent,
    HoldMessage,
    JoinedEvent,
    LeftEvent,
    LiveHold,
    LiveParticipant,
    RefusedEvent,
    ReleasedEvent,
    ReleaseMessage,
    ResizedEvent,
    ResizeMessage,
    WelcomeEvent,
)
from app.moodboard.domain.models.live_board import Hold, LiveBoard, Participant
from app.shared.domain.errors import NotFound

_logger = logging.getLogger(__name__)

# About ten seconds of someone moving: a browser that is that late starts again.
_MAX_WAITING = 500


@dataclass(eq=False)
class LiveConnection:
    """One open moodboard. What waits in `outgoing` is sent by the route."""

    edition_id: int
    participant: Participant
    page: str
    can_manage: bool
    outgoing: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(_MAX_WAITING))
    too_slow: asyncio.Event = field(default_factory=asyncio.Event)

    def send(self, text: str) -> None:
        try:
            self.outgoing.put_nowait(text)
        except asyncio.QueueFull:
            self.too_slow.set()


@dataclass
class _Room:
    board: LiveBoard = field(default_factory=LiveBoard)
    connections: list[LiveConnection] = field(default_factory=list)

    def tell(
        self, event: BaseModel, *, but: LiveConnection | None = None, but_page: str | None = None
    ) -> None:
        text = event.model_dump_json()
        for connection in self.connections:
            if connection is not but and not (but_page and connection.page == but_page):
                connection.send(text)


class LiveBoards:
    """The moodboards that are open, in the memory of this process: with several workers (`WEB_CONCURRENCY`),
    people would only see those of the same worker. Everything runs in the event loop, without waiting."""

    def __init__(self) -> None:
        self._rooms: dict[int, _Room] = {}

    # ── Coming and going ──────────────────────────────────

    def join(self, edition_id: int, name: str, page: str, can_manage: bool) -> LiveConnection:
        room = self._rooms.setdefault(edition_id, _Room())
        self._release_expired(room)
        others = [_participant(other) for other in room.board.participants]
        connection = LiveConnection(edition_id, room.board.join(name), page, can_manage)
        welcome = WelcomeEvent(participants=others, holds=[_hold(hold) for hold in room.board.holds])
        connection.send(welcome.model_dump_json())
        room.connections.append(connection)
        room.tell(JoinedEvent(participant=_participant(connection.participant)), but=connection)
        return connection

    def leave(self, connection: LiveConnection) -> None:
        room = self._rooms[connection.edition_id]
        room.connections.remove(connection)
        room.board.leave(connection.participant.id)
        room.tell(LeftEvent(participant=connection.participant.id))
        if not room.connections:
            del self._rooms[connection.edition_id]

    # ── What a browser says ───────────────────────────────

    def receive(self, connection: LiveConnection, message: ClientMessage) -> None:
        room = self._rooms[connection.edition_id]
        me = connection.participant.id
        if isinstance(message, CursorMessage):
            room.tell(CursorEvent(participant=me, at=message.at), but=connection)
            return
        if not connection.can_manage:
            return
        now = time.monotonic()
        match message:
            case HoldMessage(hold=number, ids=ids):
                by = room.board.hold(me, number, ids, now)
                if by is None:
                    room.tell(HeldEvent(participant=me, hold=number, ids=sorted(ids)), but=connection)
                else:
                    connection.send(RefusedEvent(hold=number, by=by).model_dump_json())
            case ReleaseMessage(hold=number):
                if room.board.release(me, number):
                    room.tell(ReleasedEvent(participant=me, hold=number), but=connection)
            case DragMessage(hold=number) | ResizeMessage(hold=number):
                try:
                    room.board.keep(me, number, now)
                except NotFound:
                    return  # it was refused, or let go of: the browser is about to know
                event = (
                    DraggedEvent(participant=me, hold=number, by=message.by)
                    if isinstance(message, DragMessage)
                    else ResizedEvent(participant=me, hold=number, frame=message.frame)
                )
                room.tell(event, but=connection)

    def release_expired(self, connection: LiveConnection) -> None:
        self._release_expired(self._rooms[connection.edition_id])

    @staticmethod
    def _release_expired(room: _Room) -> None:
        for hold in room.board.release_expired(time.monotonic()):
            room.tell(ReleasedEvent(participant=hold.participant_id, hold=hold.number))

    # ── What was saved ────────────────────────────────────

    def tell(self, edition_id: int, event: BaseModel, *, but_page: str | None) -> None:
        """Called once the change is saved: it must not fail."""
        room = self._rooms.get(edition_id)
        if room is None:
            return
        try:
            room.tell(event, but_page=but_page)
        except Exception:
            _logger.exception("A change of moodboard %s could not be shown to the others", edition_id)


def _participant(participant: Participant) -> LiveParticipant:
    return LiveParticipant(id=participant.id, name=participant.name, color=participant.color)


def _hold(hold: Hold) -> LiveHold:
    return LiveHold(participant=hold.participant_id, hold=hold.number, ids=sorted(hold.item_ids))
