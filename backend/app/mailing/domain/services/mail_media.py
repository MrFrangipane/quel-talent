from abc import ABC, abstractmethod
from collections.abc import Mapping


class MailMedia(ABC):
    """Anti-corruption port onto the media library: the files a template may show."""

    @abstractmethod
    async def get_addresses(self) -> Mapping[str, str]:
        """The public address of every file, of any edition, by the key templates use
        (`{{ media.plan }}`)."""
