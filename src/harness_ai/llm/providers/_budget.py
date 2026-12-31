MIN_RETRY_OUTPUT_TOKENS = 1024
RETRY_OUTPUT_THRESHOLD = 2048


def expanded_output_budget(requested: int) -> int | None:
    if requested >= RETRY_OUTPUT_THRESHOLD:
        return None
    return max(requested * 4, MIN_RETRY_OUTPUT_TOKENS)
