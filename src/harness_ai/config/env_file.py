import os
import re
from pathlib import Path


class EnvFileError(ValueError):
    """Raised when an env file references a variable that is not available."""


_VARIABLE = re.compile(r"\$(?:\{(?P<braced>[A-Za-z_][A-Za-z0-9_]*)\}|(?P<plain>[A-Za-z_][A-Za-z0-9_]*))")


def _expand_value(value: str) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group("braced") or match.group("plain")
        if name not in os.environ:
            raise EnvFileError(f"environment variable {name} is not set")
        return os.environ[name]

    return _VARIABLE.sub(replace, value)


def load_env_file(path: str | Path) -> None:
    for raw_line in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = _expand_value(value.strip().strip("\"'"))
        os.environ.setdefault(key, value)
