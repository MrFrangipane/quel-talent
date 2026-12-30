from abc import ABC, abstractmethod

from app.content.domain.models.content import ContentField, EditionContent


class ContentRepository(ABC):
    @abstractmethod
    async def find_edition_content(self, edition_id: int) -> EditionContent | None:
        """None while nothing was filled in."""

    @abstractmethod
    async def save_edition_content(self, content: EditionContent) -> None:
        """Insert or replace."""

    @abstractmethod
    async def find_edition_contents_by_image(self, url_part: str) -> list[EditionContent]:
        """Of any edition, those with an address containing this text."""

    @abstractmethod
    async def get_fields(self, edition_id: int) -> list[ContentField]:
        """In the order chosen by the edition."""

    @abstractmethod
    async def get_all_fields(self) -> list[ContentField]:
        """Those of every edition: a template is not written for one of them."""

    @abstractmethod
    async def replace_fields(self, edition_id: int, fields: list[ContentField]) -> None:
        """The whole list, in order."""
