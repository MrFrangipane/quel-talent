import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable

_logger = logging.getLogger(__name__)


class DeliveryWorker:
    """Background loop of one app process: sends one queued email, pauses `interval` seconds (to stay under
    the email service's rate limit), and waits `idle_interval` seconds when nothing is queued. Every process
    runs its own loop; the queue makes sure each email is sent once. An error is logged and the loop goes
    on."""

    def __init__(
        self, process_one: Callable[[], Awaitable[int]], interval: float, idle_interval: float = 2.0
    ):
        self._process_one = process_one
        self._interval = interval
        self._idle_interval = idle_interval
        self._task: asyncio.Task | None = None

    async def run(self) -> None:
        while True:
            try:
                processed = await self._process_one()
            except Exception:
                _logger.exception("Mailing worker iteration failed")
                processed = 0
            await asyncio.sleep(self._interval if processed else self._idle_interval)

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="mailing-delivery-worker")

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        self._task = None
