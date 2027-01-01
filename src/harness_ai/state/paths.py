"""会话文件和模型追踪共用同一套项目相对路径。"""

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
SESSIONS_DIR = Path(".data", "sessions")
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def trace_dir(session_id: str) -> Path:
    if not SESSION_ID.fullmatch(session_id):
        raise ValueError("invalid trace session")
    return SESSIONS_DIR / session_id / "traces"
