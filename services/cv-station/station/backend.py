"""HTTP client for the Imarah backend CV contract (docs/cv-spec-for-ayaan.md §6)."""

from typing import Any

import httpx


class AuthError(Exception):
    """401 from the backend: key missing, wrong or revoked."""


class Backend:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"X-API-Key": api_key, "User-Agent": "imarah-cv-station"},
            timeout=timeout,
            transport=transport,
        )

    def _check(self, r: httpx.Response) -> httpx.Response:
        if r.status_code == 401:
            raise AuthError(r.text)
        r.raise_for_status()
        return r

    def config(self) -> dict[str, Any]:
        return self._check(self._client.get("/config")).json()  # type: ignore[no-any-return]

    def workers(self, project_id: str, since: str | None = None) -> dict[str, Any]:
        params = {"updated_since": since} if since else None
        r = self._client.get(f"/projects/{project_id}/workers", params=params)
        return self._check(r).json()  # type: ignore[no-any-return]

    def photo(self, photo_url: str) -> bytes:
        # photo_url is an absolute path on the backend host ("/api/v1/integrations/cv/...")
        url = photo_url
        if photo_url.startswith("/"):
            origin = str(httpx.URL(self.base_url).copy_with(path="/", query=None))
            url = origin.rstrip("/") + photo_url
        return self._check(self._client.get(url)).content

    def heartbeat(self, payload: dict[str, Any]) -> None:
        self._check(self._client.post("/heartbeat", json=payload))

    def attendance_events(self, events: list[dict[str, Any]]) -> httpx.Response:
        return self._client.post("/attendance-events", json={"events": events})

    def close(self) -> None:
        self._client.close()
