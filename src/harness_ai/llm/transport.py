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
        raw_request = json.dumps(body, ensure_ascii=False, indent=2).encode("utf-8")
        request = Request(
            url,
            data=raw_request,
            headers={**headers, "Content-Type": "application/json"},
            method="POST",
        )
        if self._trace:
            self._trace.request(body, raw_request)
        self._logger.info("llm_request model=%s url=%s", body.get("model", "-"), url.split("?")[0])
        try:
            with urlopen(request, timeout=self._timeout) as response:
                raw_response = response.read()
                status = response.status
        except HTTPError as exc:
            raw_response = exc.read()
            status = exc.code
        except URLError as exc:
            raise ModelClientError(f"provider request failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise ModelClientError("provider request timed out") from exc

        http_error = status is not None and not 200 <= status < 300
        try:
            decoded = json.loads(raw_response)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            if self._trace:
                self._trace.raw_response(raw_response)
            if not http_error:
                raise ModelClientError("provider returned invalid JSON") from exc
            decoded = None
        else:
            if self._trace:
                self._trace.raw_response(decoded if isinstance(decoded, (dict, list)) else raw_response)
        if self._trace and isinstance(decoded, dict):
            self._trace.observe(decoded)
        if http_error:
            detail = raw_response.decode("utf-8", errors="replace")
            raise ModelClientError(f"provider returned HTTP {status}: {detail[:500]}")
        if not isinstance(decoded, dict):
            raise ModelClientError("provider returned a non-object JSON response")
        self._logger.info("llm_response model=%s status=%s", body.get("model", "-"), status)
        return decoded
