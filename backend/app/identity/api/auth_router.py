from html import escape
from typing import Annotated
from urllib.parse import urlencode, urljoin

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse

from app.config import settings
from app.identity.application.commands.authenticate import AuthenticateCommand
from app.identity.application.commands.update_my_profile import UpdateMyProfileCommand
from app.identity.application.dto.identity_dto import (
    AuthorizeUrlResponse,
    CodeLoginRequest,
    LoginRequest,
    MeResponse,
    TokenResponse,
    UpdateMyProfileRequest,
)
from app.identity.application.queries.get_me import GetMeQuery
from app.identity.dependencies import (
    get_current_user,
    get_identity_provider,
    get_token_service,
    get_user_repo,
)
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.identity.domain.services.identity_provider import IdentityProvider
from app.identity.domain.services.token_service import TokenService
from app.identity.infrastructure.auth.mock_identity_provider import (
    MOCK_GOOGLE_ACCOUNTS,
    MOCK_GOOGLE_CODE_PREFIX,
    MockIdentityProvider,
)
from app.organizations.dependencies import get_logo_links
from app.organizations.domain.services.logos import LogoLinks
from app.shared.http_errors import ApiError

router = APIRouter()


@router.post("/login", response_model=TokenResponse, operation_id="login")
async def login(
    body: LoginRequest,
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    identity_provider: Annotated[IdentityProvider, Depends(get_identity_provider)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
):
    # Public by nature: this is how a token is obtained.
    result = await AuthenticateCommand(repo, identity_provider, token_service).execute(
        body.email, body.password
    )
    if result is None:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "invalid_credentials", "Email ou mot de passe incorrect")
    return result


@router.get("/google/authorize", response_model=AuthorizeUrlResponse, operation_id="get_google_authorize_url")
async def get_google_authorize_url(
    request: Request,
    state: Annotated[str, Query(min_length=16, max_length=128)],
    identity_provider: Annotated[IdentityProvider, Depends(get_identity_provider)],
):
    # Public: first leg of the Google sign-in. `state` is generated and checked by the frontend.
    url = identity_provider.google_authorize_url(settings.login_callback_url, state)
    return AuthorizeUrlResponse(url=urljoin(str(request.base_url), url))


@router.post("/google/callback", response_model=TokenResponse, operation_id="login_with_code")
async def login_with_code(
    body: CodeLoginRequest,
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    identity_provider: Annotated[IdentityProvider, Depends(get_identity_provider)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
):
    # Public: second leg of the Google sign-in, with the code the IdP sent to the frontend callback.
    result = await AuthenticateCommand(repo, identity_provider, token_service).execute_with_code(
        body.code, settings.login_callback_url
    )
    if result is None:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED, "google_login_failed", "Connexion Google refusée ou expirée"
        )
    return result


@router.get(
    "/google/mock-consent",
    response_class=HTMLResponse,
    operation_id="google_mock_consent",
    include_in_schema=False,
)
async def google_mock_consent(
    redirect_uri: str,
    state: str,
    identity_provider: Annotated[IdentityProvider, Depends(get_identity_provider)],
):
    """Development only: stands in for Google's account chooser when Auth0 is not configured."""
    if not isinstance(identity_provider, MockIdentityProvider):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if redirect_uri != settings.login_callback_url:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "unexpected_redirect_uri", "redirect_uri inattendue")

    def back_to_app(**params: str) -> str:
        return escape(f"{redirect_uri}?{urlencode({**params, 'state': state})}")

    accounts = "".join(
        f'<a class="account" href="{back_to_app(code=MOCK_GOOGLE_CODE_PREFIX + info.email)}">'
        f"<strong>{escape(f'{info.name} {info.surname}')}</strong><span>{escape(info.email)}</span></a>"
        for info in MOCK_GOOGLE_ACCOUNTS
    )
    custom_account = back_to_app(code=MOCK_GOOGLE_CODE_PREFIX + "__EMAIL__")
    return HTMLResponse(f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Google (simulé)</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f8fafc; display: grid; place-items: center;
         min-height: 100vh; margin: 0; padding: 1rem; box-sizing: border-box; color: #1e293b; }}
  main {{ background: #fff; border-radius: 12px; box-shadow: 0 2px 12px #0001; padding: 2rem;
          width: 100%; max-width: 24rem; box-sizing: border-box; }}
  h1 {{ font-size: 1.25rem; margin: 0 0 .25rem; }}
  p {{ color: #64748b; margin: 0 0 1.5rem; font-size: .9rem; }}
  .account {{ display: flex; flex-direction: column; padding: .75rem 1rem; border: 1px solid #e2e8f0;
              border-radius: 8px; margin-bottom: .5rem; text-decoration: none; color: inherit; }}
  .account:hover {{ background: #f1f5f9; }}
  .account span {{ color: #64748b; font-size: .85rem; }}
  form {{ display: flex; gap: .5rem; margin-top: 1rem; }}
  input {{ flex: 1; padding: .5rem; border: 1px solid #cbd5e1; border-radius: 6px; min-width: 0; }}
  button {{ padding: .5rem .9rem; border-radius: 6px; border: 0; background: #1a73e8; color: #fff;
            cursor: pointer; font: inherit; }}
  .cancel {{ display: block; text-align: center; margin-top: 1rem; color: #64748b; }}
</style></head>
<body><main>
  <h1>Choisir un compte Google</h1>
  <p>Simulation de développement : Auth0 n'est pas configuré.</p>
  {accounts}
  <form data-target="{custom_account}" onsubmit="event.preventDefault();
      location.href = this.dataset.target.replace('__EMAIL__', encodeURIComponent(this.email.value))">
    <input name="email" type="email" required placeholder="autre.compte@gmail.com" aria-label="Autre email">
    <button type="submit">Continuer</button>
  </form>
  <a class="cancel" href="{back_to_app(error="access_denied")}">Annuler</a>
</main></body></html>""")


@router.get("/me", response_model=MeResponse, operation_id="get_me")
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    logo_links: Annotated[LogoLinks, Depends(get_logo_links)],
):
    return await GetMeQuery(repo, logo_links).execute(current_user)


@router.put("/me", response_model=MeResponse, operation_id="update_me")
async def update_me(
    body: UpdateMyProfileRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    logo_links: Annotated[LogoLinks, Depends(get_logo_links)],
):
    return await UpdateMyProfileCommand(repo, logo_links).execute(current_user, body)
