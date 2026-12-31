from collections.abc import Collection
from dataclasses import dataclass

from app.shared.domain.errors import NotFound

COLOR_COUNT = 8  # `CURSOR_COLORS` in the frontend
# An item is let go of when nothing more is heard about it: whoever holds it says so again every few seconds.
HELD_FOR_SECONDS = 30


@dataclass(frozen=True)
class Participant:
    """Someone who has the moodboard open. The same person in two windows is two participants."""

    id: int
    name: str
    color: int  # its rank among the colors of the frontend


@dataclass(frozen=True)
class Hold:
    """Items someone is moving, resizing or writing: the others leave them alone. Its number is given by
    whoever holds them, who may already be holding others while the last ones are being saved."""

    participant_id: int
    number: int
    item_ids: frozenset[int]
    until: float


class LiveBoard:
    """Who has a moodboard open, and what each of them holds. Only lives in memory."""

    def __init__(self) -> None:
        self._participants: dict[int, Participant] = {}
        self._holds: dict[tuple[int, int], Hold] = {}
        self._last_id = 0

    @property
    def participants(self) -> list[Participant]:
        return list(self._participants.values())

    @property
    def holds(self) -> list[Hold]:
        return list(self._holds.values())

    def join(self, name: str) -> Participant:
        self._last_id += 1
        used = [participant.color for participant in self._participants.values()]
        color = min(range(COLOR_COUNT), key=used.count)  # the first of the least used
        participant = Participant(id=self._last_id, name=name, color=color)
        self._participants[participant.id] = participant
        return participant

    def leave(self, participant_id: int) -> None:
        self._participants.pop(participant_id, None)
        self._holds = {key: hold for key, hold in self._holds.items() if key[0] != participant_id}

    def hold(self, participant_id: int, number: int, item_ids: Collection[int], now: float) -> int | None:
        """All or none. Answers with who already holds one of them, if someone does. Asking again for the same
        hold makes it last."""
        wanted = frozenset(item_ids)
        for other in self._holds.values():
            if other.participant_id != participant_id and other.until > now and other.item_ids & wanted:
                return other.participant_id
        self._holds[participant_id, number] = Hold(participant_id, number, wanted, now + HELD_FOR_SECONDS)
        return None

    def keep(self, participant_id: int, number: int, now: float) -> Hold:
        """Something was done with what is held."""
        hold = self._holds.get((participant_id, number))
        if hold is None:
            raise NotFound("Hold not found")
        hold = Hold(participant_id, number, hold.item_ids, now + HELD_FOR_SECONDS)
        self._holds[participant_id, number] = hold
        return hold

    def release(self, participant_id: int, number: int) -> bool:
        return self._holds.pop((participant_id, number), None) is not None

    def release_expired(self, now: float) -> list[Hold]:
        expired = [hold for hold in self._holds.values() if hold.until <= now]
        for hold in expired:
            del self._holds[hold.participant_id, hold.number]
        return expired
