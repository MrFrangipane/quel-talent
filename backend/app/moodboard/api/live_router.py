import asyncio
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.events.infrastructure.persistence.sqlalchemy_event_repository import SqlAlchemyEditionRepository
from app.identity.dependencies import find_member_with_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.moodboard.application.dto.live_dto import CLIENT_MESSAGE, HelloMessage
from app.moodboard.dependencies import get_live_boards
from app.moodboard.infrastructure.gateways.events_edition_directory import EventsEditionDirectory
from app.moodboard.infrastructure.live.live_boards import LiveBoards, LiveConnection
from app.shared.dependencies import get_session_factory
from app.shared.http_errors import ApiError

live_moodboard_router = APIRouter()

HELLO_SECONDS = 10
RELEASE_SECONDS = 5
ACCESS_SECONDS = 60
MAX_MESSAGE = 64 * 1024

# Why a socket is closed. The frontend does not come back after a 44xx.
NOT_UNDERSTOOD = 4400
NOT_FOUND = 4404
TOO_SLOW = 4000


class _Closed(Exception):
    def __init__(self, code: int):
        self.code = code


@live_moodboard_router.websocket("/editions/{edition_id}/moodboard/live")
async def follow_moodboard(
    socket: WebSocket,
    edition_id: int,
    boards: Annotated[LiveBoards, Depends(get_live_boards)],
    # Not a session: it would keep one of the few database connections as long as the page is open.
    sessions: Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)],
) -> None:
    """The changes, the cursors and what is held, as they happen. Everyone who sees the moodboard may follow
    it; saving goes through the ordinary routes."""
    await socket.accept()
    try:
        hello = await _read_hello(socket)

        async def check_access() -> User:
            return await _find_member(sessions, hello, edition_id)

        member = await check_access()
        # Never the email: members do not see those of the others.
        connection = boards.join(
            edition_id, member.full_name or "Sans nom", hello.page, member.can(Permission.MANAGE_MOODBOARD)
        )
        try:
            await _until_first_ends(
                _read(socket, boards, connection),
                _write(socket, connection),
                _release_expired(boards, connection),
                _keep_checking(check_access, connection),
                _notice_slowness(connection),
            )
        finally:
            boards.leave(connection)
    except _Closed as closed:
        await _close(socket, closed.code)
    except WebSocketDisconnect:
        pass


async def _read_hello(socket: WebSocket) -> HelloMessage:
    try:
        async with asyncio.timeout(HELLO_SECONDS):
            return HelloMessage.model_validate_json(await _receive(socket))
    except TimeoutError as error:
        raise _Closed(TOO_SLOW) from error
    except ValidationError as error:
        raise _Closed(NOT_UNDERSTOOD) from error


async def _receive(socket: WebSocket) -> str:
    try:
        text = await socket.receive_text()
    except KeyError as error:  # bytes
        raise _Closed(NOT_UNDERSTOOD) from error
    if len(text) > MAX_MESSAGE:
        raise _Closed(NOT_UNDERSTOOD)
    return text


async def _find_member(
    sessions: async_sessionmaker[AsyncSession], hello: HelloMessage, edition_id: int
) -> User:
    async with sessions() as session:
        try:
            member = await find_member_with_permission(
                session, hello.token, hello.organization, Permission.READ_EVENTS
            )
        except ApiError as error:
            raise _Closed(4000 + error.status_code) from error
        if not await EventsEditionDirectory(SqlAlchemyEditionRepository(session)).edition_exists(edition_id):
            raise _Closed(NOT_FOUND)
        return member


async def _until_first_ends(*works: Awaitable[None]) -> None:
    tasks = [asyncio.ensure_future(work) for work in works]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
    # Every one of them only ends with an exception.
    errors = [error for error in results if isinstance(error, Exception)]
    raise next((error for error in errors if isinstance(error, _Closed)), errors[0])


async def _read(socket: WebSocket, boards: LiveBoards, connection: LiveConnection) -> None:
    while True:
        text = await _receive(socket)
        try:
            message = CLIENT_MESSAGE.validate_json(text)
        except ValidationError as error:
            raise _Closed(NOT_UNDERSTOOD) from error
        boards.receive(connection, message)


async def _write(socket: WebSocket, connection: LiveConnection) -> None:
    while True:
        text = await connection.outgoing.get()
        try:
            await socket.send_text(text)
        except RuntimeError as error:  # closed meanwhile
            raise WebSocketDisconnect from error


async def _release_expired(boards: LiveBoards, connection: LiveConnection) -> None:
    while True:
        await asyncio.sleep(RELEASE_SECONDS)
        boards.release_expired(connection)


async def _keep_checking(check_access: Callable[[], Awaitable[User]], connection: LiveConnection) -> None:
    """Someone who loses their role, or whose session ends, does not go on following."""
    while True:
        await asyncio.sleep(ACCESS_SECONDS)
        member = await check_access()
        connection.can_manage = member.can(Permission.MANAGE_MOODBOARD)


async def _notice_slowness(connection: LiveConnection) -> None:
    await connection.too_slow.wait()
    raise _Closed(TOO_SLOW)


async def _close(socket: WebSocket, code: int) -> None:
    try:
        await socket.close(code)
    except RuntimeError:
        pass  # already closed
