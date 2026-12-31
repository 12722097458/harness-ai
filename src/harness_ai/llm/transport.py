import json
from collections.abc import Mapping
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .types import ModelClientError


class JsonTransport(Protocol):
    def post(self, url: str, headers: Mapping[str, str], body: dict[str, Any]) -> dict[str, Any]: ...


class UrlLibJsonTransport:
    def __init__(self, timeout: float = 60.0) -> None:
        self._timeout = timeout

    def post(self, url: str, headers: Mapping[str, str], body: dict[str, Any]) -> dict[str, Any]:
        request = Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={**headers, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                payload = response.read().decode("utf-8")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise ModelClientError(f"provider returned HTTP {exc.code}: {detail}") from exc
        except URLError as exc:
            raise ModelClientError(f"provider request failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise ModelClientError("provider request timed out") from exc

        try:
            decoded = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ModelClientError("provider returned invalid JSON") from exc
        if not isinstance(decoded, dict):
            raise ModelClientError("provider returned a non-object JSON response")
        return decoded
