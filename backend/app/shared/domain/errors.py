"""Domain exceptions shared by every context. `app.main` maps them to HTTP status codes, so the
application layer never deals with HTTP."""


class DomainError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BusinessRuleViolation(DomainError):
    """The request breaks a business rule (→ 400)."""


class PermissionDenied(DomainError):
    """The current user may not perform this action on this resource (→ 403)."""


class AlreadyExists(DomainError):
    """A natural key is already taken (→ 409)."""


class StateConflict(DomainError):
    """The request conflicts with the current state of the resource (→ 409)."""


class ResourceLocked(DomainError):
    """The resource is locked against modification (→ 423)."""


class TooManyRequests(DomainError):
    """Rate limit exceeded (→ 429)."""


class EmailDeliveryFailed(DomainError):
    """The mail server did not accept the email (→ 502)."""
