from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.application.commands.authenticate import AuthenticateCommand
from app.identity.application.commands.update_my_profile import UpdateMyProfileCommand
from app.identity.application.dto.identity_dto import (
    LoginRequest,
    TokenResponse,
    UpdateMyProfileRequest,
    UserResponse,
    to_user_response,
)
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
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Email ou mot de passe incorrect"
        )
    return result


@router.get("/me", response_model=UserResponse, operation_id="get_me")
async def get_me(current_user: Annotated[User, Depends(get_current_user)]):
    return to_user_response(current_user)


@router.put("/me", response_model=UserResponse, operation_id="update_me")
async def update_me(
    body: UpdateMyProfileRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
):
    return await UpdateMyProfileCommand(repo).execute(current_user, body)
