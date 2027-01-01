"""把三种协议的实际用量换算成同一口径，缺失的统计保留为 None。"""

from .types import Usage


def _count(*values: object) -> int | None:
    return next((v for v in values if type(v) is int and v >= 0), None)


def parse_usage(provider: str, payload: dict) -> Usage:
    data = payload.get("usage")
    if not isinstance(data, dict):
        return Usage()
    inputs = _count(data.get("input_tokens"), data.get("prompt_tokens"))
    outputs = _count(data.get("output_tokens"), data.get("completion_tokens"))
    if provider == "anthropic":
        cached = _count(data.get("cache_read_input_tokens"))
        # Anthropic 把缓存读取、写入和普通输入分开计数。
        if inputs is not None:
            inputs += (cached or 0) + (_count(data.get("cache_creation_input_tokens")) or 0)
    else:
        details = data.get("input_tokens_details") or data.get("prompt_tokens_details") or {}
        cached = _count(
            details.get("cached_tokens") if isinstance(details, dict) else None,
            data.get("cached_tokens"), data.get("prompt_cache_hit_tokens"),
        )
    completion = data.get("output_tokens_details") or data.get("completion_tokens_details") or {}
    reasoning = _count(
        completion.get("reasoning_tokens") if isinstance(completion, dict) else None,
        data.get("reasoning_tokens"),
    )
    total = _count(data.get("total_tokens"))
    if total is None and inputs is not None and outputs is not None:
        total = inputs + outputs
    return Usage(inputs, outputs, total, cached, reasoning)
