"""Every error has a stable `code` next to its `detail`: the frontend relies on it (`api-error.ts`)."""

import pytest

from app.shared.domain.errors import DomainError, NotFound


def test_each_domain_error_has_its_own_code():
    codes = [error.code for error in DomainError.__subclasses__()]
    assert DomainError.code not in codes and len(set(codes)) == len(codes)


def test_an_error_can_be_more_precise_than_its_class():
    assert NotFound("Edition not found").code == "not_found"
    assert NotFound("Ce lien n'est pas valide", code="invalid_link").code == "invalid_link"
    assert NotFound.code == "not_found"


@pytest.mark.parametrize(
    ("path", "status", "code"),
    [
        ("/api/v1/auth/me", 401, "not_authenticated"),
        ("/api/v1/public/unsubscribe/not-a-token", 404, "invalid_link"),
        ("/api/v1/no-such-route", 404, "not_found"),
        ("/api/v1/auth/google/authorize", 422, "invalid_request"),
    ],
)
async def test_answers_carry_the_code(client, path, status, code):
    response = await client.get(path)
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert response.json()["detail"]


async def test_guards_carry_the_code_and_keep_their_headers(client, member):
    anonymous = await client.get("/api/v1/auth/me")
    assert anonymous.headers["WWW-Authenticate"] == "Bearer"
    refused = await client.get("/api/v1/mail-suppressions", headers=member)
    assert (refused.status_code, refused.json()["code"]) == (403, "insufficient_permissions")
