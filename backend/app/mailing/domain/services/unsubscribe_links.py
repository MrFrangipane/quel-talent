import secrets
from dataclasses import dataclass

EXAMPLE_TOKEN = "exemple"  # in previews and test emails: the link shows, but unsubscribes nobody


def new_unsubscribe_token() -> str:
    """Random and unguessable: the link carries no email or id."""
    return secrets.token_urlsafe(32)


@dataclass(frozen=True)
class UnsubscribeLinks:
    """Where an email's unsubscribe links lead. The API is served under the app's address (`/api`)."""

    home_url: str

    def page_url(self, token: str) -> str:
        """The confirmation page, linked at the bottom of every campaign email."""
        return f"{self.home_url.rstrip('/')}/unsubscribe/{token}"

    def one_click_url(self, token: str) -> str:
        """Where mail clients post `List-Unsubscribe=One-Click` (RFC 8058), without a page."""
        return f"{self.home_url.rstrip('/')}/api/v1/public/unsubscribe/{token}"

    def headers(self, token: str) -> dict[str, str]:
        return {
            "List-Unsubscribe": f"<{self.one_click_url(token)}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }
