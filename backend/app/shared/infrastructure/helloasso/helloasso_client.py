import logging
from typing import Any

import httpx

_logger = logging.getLogger(__name__)


class HelloAssoClient:
    """Thin HTTP client for the HelloAsso v5 API (OAuth2 client credentials, transparent paging)."""

    def __init__(self, domain: str, client_id: str, client_secret: str, organization: str):
        self._url_base = f"https://{domain}/v5"
        self._url_token = f"https://{domain}/oauth2/token"
        self._client_id = client_id
        self._client_secret = client_secret
        self._organization = organization
        self._token: str | None = None

    async def _fetch_token(self, http: httpx.AsyncClient) -> None:
        _logger.info("Getting HelloAsso token")
        response = await http.post(
            self._url_token,
            data={
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "grant_type": "client_credentials",
            },
        )
        response.raise_for_status()
        self._token = response.json()["access_token"]

    async def _request(self, http: httpx.AsyncClient, route: str, params: dict[str, Any]) -> Any:
        if self._token is None:
            await self._fetch_token(http)
        url = f"{self._url_base}/organizations/{self._organization}/{route}"

        response = await http.get(url, params=params, headers={"Authorization": f"Bearer {self._token}"})
        if response.status_code == 401:
            await self._fetch_token(http)
            response = await http.get(url, params=params, headers={"Authorization": f"Bearer {self._token}"})
        if response.status_code == 404:
            return {"data": []}
        response.raise_for_status()
        return response.json()

    async def get(self, route: str, params: dict[str, Any] | None = None) -> Any:
        """GET a route. Paged collections (`{"data": [...]}`) are flattened into one list."""
        params = dict(params or {})
        params["pageIndex"] = 1
        async with httpx.AsyncClient(timeout=30) as http:
            data = await self._request(http, route, params)
            if not isinstance(data, dict) or "data" not in data:
                return data

            items: list[dict] = list(data["data"])
            while data["data"]:
                params["pageIndex"] += 1
                data = await self._request(http, route, params)
                items += data["data"]
            return items
