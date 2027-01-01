import json
from collections.abc import Mapping
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..observability.logging import get_logger
from ..observability.model_trace import ModelTrace
from .types import ModelClientError


class JsonTransport(Protocol):
    def post(self, url: str, headers: Mapping[str, str], body: dict[str, Any]) -> dict[str, Any]: ...


class UrlLibJsonTransport:
    def __init__(self, timeout: float = 60.0, *, trace: ModelTrace | None = None) -> None:
        self._trace = trace
        self._timeout = timeout
        self._logger = get_logger("harness_ai.llm.transport")

    def post(self, url: str, headers: Mapping[str, str], body: dict[str, Any]) -> dict[str, Any]:
        request = Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={**headers, "Content-Type": "application/json"},
            method="POST",
        )
        if self._trace:
            self._trace.request(body)
        self._logger.info("llm_request model=%s url=%s", body.get("model", "-"), url.split("?")[0])
        try:
            with urlopen(request, timeout=self._timeout) as response:
                payload = response.read().decode("utf-8")
                status = response.status
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if self._trace:
                try:
                    error = json.loads(detail)
                except json.JSONDecodeError:
                    error = None
                if isinstance(error, dict):
                    self._trace.observe(error)
            raise ModelClientError(f"provider returned HTTP {exc.code}: {detail[:500]}") from exc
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
        self._logger.info("llm_response model=%s status=%s", body.get("model", "-"), status)
        if self._trace:
            self._trace.observe(decoded)
        return decoded
