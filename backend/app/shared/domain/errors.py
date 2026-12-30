"""Domain exceptions shared by every context. `app.main` maps them to HTTP status codes, so the
application layer never deals with HTTP."""


class DomainError(Exception):
    """`message` is for people and may be reworded. `code` is for programs and stays: the one of the class,
    or a more precise one when the frontend must tell this error from the others."""

    code = "error"

    def __init__(self, message: str, *, code: str | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code


class BusinessRuleViolation(DomainError):
    """The request breaks a business rule (→ 400)."""

    code = "business_rule_violation"


class PermissionDenied(DomainError):
    """The current user may not perform this action on this resource (→ 403)."""

    code = "permission_denied"


class NotFound(DomainError):
    """What the request names does not exist (→ 404). With the code of the class, the message is not for
    users: the frontend shows its own words instead. A message written for them needs a code of its own."""

    code = "not_found"


class AlreadyExists(DomainError):
    """A natural key is already taken (→ 409)."""

    code = "already_exists"


class StateConflict(DomainError):
    """The request conflicts with the current state of the resource (→ 409)."""

    code = "state_conflict"


class ResourceLocked(DomainError):
    """The resource is locked against modification (→ 423)."""

    code = "resource_locked"


class TooManyRequests(DomainError):
    """Rate limit exceeded (→ 429)."""

    code = "too_many_requests"


class EmailDeliveryFailed(DomainError):
    """The mail server did not accept the email (→ 502)."""

    code = "email_delivery_failed"
