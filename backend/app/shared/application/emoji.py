"""One emoji in a request: what users choose to tell their events, pôles, types and people apart."""

import re
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

_PICTURE = r"[©®‼⁉™ℹ←-⯿〰〽㊗㊙\U0001F000-\U0001F1E5\U0001F200-\U0001FAFF]"
# A picture, then how to draw it: in colour, with a skin tone, or as the flag of a region.
_DRAWN = rf"{_PICTURE}\uFE0F?[\U0001F3FB-\U0001F3FF]?[\U000E0020-\U000E007F]*"
_EMOJI = re.compile(
    rf"[\U0001F1E6-\U0001F1FF]{{2}}"  # flag of a country
    rf"|[0-9#*]\uFE0F?\u20E3"  # keycap
    rf"|{_DRAWN}(?:\u200D{_DRAWN})*"  # several joined into one: 👩‍🍳
)


def _one_emoji(value: str) -> str:
    if value and not _EMOJI.fullmatch(value):
        raise ValueError("must be a single emoji")
    return value


Emoji = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=16),
    AfterValidator(_one_emoji),
]
OptionalEmoji = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=16), AfterValidator(_one_emoji)
]
