import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class Actor:
    """Who performs a finance use case: owners may edit their own proofs, managers (accountants,
    admins) any proof."""

    user_id: uuid.UUID
    is_manager: bool

    def can_edit(self, owner_id: uuid.UUID) -> bool:
        return self.is_manager or self.user_id == owner_id
