from pydantic import BaseModel, Field

from app.organizations.domain.models.service_accounts import SecretState, ServiceAccounts

_EMAIL = r"^\s*([^@\s]+@[^@\s]+\.[^@\s]+)?\s*$"  # or empty


# ── Inbound ───────────────────────────────────────────────
class ServiceAccountsRequest(BaseModel):
    treasurer_email: str = Field("", max_length=255, pattern=_EMAIL)
    helloasso_organization: str = Field("", max_length=255, pattern=r"^\s*[A-Za-z0-9_-]*\s*$")
    helloasso_client_id: str = Field("", max_length=255)
    helloasso_client_secret: str | None = Field(None, max_length=1000)  # None: unchanged; empty: removed
    brevo_api_key: str | None = Field(None, max_length=1000)  # None: unchanged; empty: removed
    mail_from_email: str = Field("", max_length=255, pattern=_EMAIL)
    mail_from_name: str = Field("", max_length=255)


# ── Outbound ──────────────────────────────────────────────
class ServiceAccountsResponse(BaseModel):
    """Never the secrets themselves."""

    treasurer_email: str
    helloasso_organization: str
    helloasso_client_id: str
    helloasso_client_secret: SecretState
    brevo_api_key: SecretState
    mail_from_email: str
    mail_from_name: str


def to_service_accounts_response(accounts: ServiceAccounts) -> ServiceAccountsResponse:
    return ServiceAccountsResponse(
        treasurer_email=accounts.treasurer_email,
        helloasso_organization=accounts.helloasso_organization,
        helloasso_client_id=accounts.helloasso_client_id,
        helloasso_client_secret=accounts.helloasso_client_secret.state,
        brevo_api_key=accounts.brevo_api_key.state,
        mail_from_email=accounts.mail_from_email,
        mail_from_name=accounts.mail_from_name,
    )
