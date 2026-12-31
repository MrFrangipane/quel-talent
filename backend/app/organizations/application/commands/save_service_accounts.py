from app.organizations.application.dto.service_accounts_dto import (
    ServiceAccountsRequest,
    ServiceAccountsResponse,
    to_service_accounts_response,
)
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.models.service_accounts import Secret, SecretState, ServiceAccounts
from app.organizations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.shared.domain.errors import BusinessRuleViolation


class GetServiceAccountsQuery:
    def __init__(self, repo: ServiceAccountsRepository):
        self._repo = repo

    async def execute(self) -> ServiceAccountsResponse:
        return to_service_accounts_response(await self._repo.get_accounts())


class SaveServiceAccountsCommand:
    def __init__(self, repo: ServiceAccountsRepository):
        self._repo = repo

    async def execute(
        self, organization: Organization, body: ServiceAccountsRequest
    ) -> ServiceAccountsResponse:
        saved = await self._repo.get_accounts()
        accounts = ServiceAccounts(
            treasurer_email=body.treasurer_email.strip(),
            helloasso_organization=body.helloasso_organization.strip(),
            helloasso_client_id=body.helloasso_client_id.strip(),
            helloasso_client_secret=_changed(saved.helloasso_client_secret, body.helloasso_client_secret),
            brevo_api_key=_changed(saved.brevo_api_key, body.brevo_api_key),
            mail_from_email=body.mail_from_email.strip(),
            mail_from_name=body.mail_from_name.strip(),
        )
        if organization.is_sandbox and accounts.has_external_account:
            raise BusinessRuleViolation(
                "Un bac à sable n'a ni compte HelloAsso ni compte Brevo : ses billets sont fictifs et ses "
                "emails ne partent pas"
            )
        helloasso = (
            accounts.helloasso_organization,
            accounts.helloasso_client_id,
            accounts.helloasso_client_secret.state is not SecretState.MISSING,
        )
        if any(helloasso) and not all(helloasso):
            raise BusinessRuleViolation(
                "Pour HelloAsso, il faut le nom dans l'adresse, l'identifiant client et le secret client"
            )
        if accounts.brevo_api_key.state is not SecretState.MISSING and not accounts.mail_from_email:
            raise BusinessRuleViolation("Pour Brevo, il faut aussi l'adresse d'expédition")
        await self._repo.save_accounts(accounts)
        return to_service_accounts_response(accounts)


def _changed(saved: Secret, value: str | None) -> Secret:
    """None keeps the saved secret, which is never shown; an empty text removes it."""
    return saved if value is None else Secret.of(value.strip())
