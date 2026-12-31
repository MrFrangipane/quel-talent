from abc import ABC, abstractmethod

from app.finance.domain.models.proof import StoredFile


class DocumentStorage(ABC):
    """Port for uploaded proofs (converted to page images) and generated report PDFs."""

    @abstractmethod
    async def store_proof(self, original_filename: str, content: bytes) -> StoredFile:
        """Persist an upload and render its pages. Raises BusinessRuleViolation if it cannot be read."""

    @abstractmethod
    async def read_proof_page(self, file: StoredFile, page: int, thumbnail: bool) -> bytes | None:
        """JPEG bytes of one page, None when missing."""

    @abstractmethod
    async def read_proof_original(self, file: StoredFile) -> bytes | None:
        """Bytes of the file as uploaded, None when missing."""

    @abstractmethod
    async def delete_proof(self, folder: str) -> None:
        """Remove an upload and its pages, if they exist."""

    @abstractmethod
    async def missing_page_placeholder(self) -> bytes:
        """Image shown instead of a missing page."""

    @abstractmethod
    async def store_report(self, filename: str, content: bytes) -> None:
        """Archive a generated expense report PDF."""

    @abstractmethod
    async def delete_report(self, filename: str) -> None:
        """Remove an archived report PDF, if it exists."""

    @abstractmethod
    async def read_report(self, filename: str) -> bytes | None:
        """Bytes of an archived report PDF."""
