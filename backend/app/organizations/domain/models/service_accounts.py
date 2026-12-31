from dataclasses import dataclass, field
from enum import StrEnum


class SecretState(StrEnum):
    """All that is ever shown of a saved secret."""

    MISSING = "missing"
    SAVED = "saved"
    UNREADABLE = "unreadable"  # the server's encryption key changed: it must be entered again


@dataclass(frozen=True)
class Secret:
    value: str = field(default="", repr=False)
    state: SecretState = SecretState.MISSING

    @classmethod
    def of(cls, value: str) -> "Secret":
        return cls(value, SecretState.SAVED) if value else cls()


@dataclass
class ServiceAccounts:
    """The organization's own accounts on other services, and who receives its expense reports."""

    treasurer_email: str = ""  # empty: only the member receives the report
    helloasso_organization: str = ""  # as in helloasso.com/associations/<organization>
    helloasso_client_id: str = ""
    helloasso_client_secret: Secret = Secret()
    brevo_api_key: Secret = Secret()  # missing: campaigns are only logged, nobody receives them
    mail_from_email: str = ""  # must be a sender verified in Brevo
    mail_from_name: str = ""  # empty: the organization's name

    @property
    def has_external_account(self) -> bool:
        """Even an incomplete one."""
        return bool(
            self.helloasso_organization
            or self.helloasso_client_id
            or self.helloasso_client_secret.state is not SecretState.MISSING
            or self.brevo_api_key.state is not SecretState.MISSING
        )

    @property
    def uses_helloasso(self) -> bool:
        return bool(
            self.helloasso_organization
            and self.helloasso_client_id
            and self.helloasso_client_secret.state is not SecretState.MISSING
        )
