import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from ..llm.types import Message


SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid4().hex)
    messages: list[Message] = field(default_factory=list)


class SessionStore:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._root.mkdir(parents=True, exist_ok=True)
        self._sessions: dict[str, Session] = {}

    def get_or_create(self, session_id: str | None) -> Session:
        if session_id and SESSION_ID.fullmatch(session_id):
            existing = self._sessions.get(session_id)
            if existing is not None:
                return existing
            loaded = self._load(session_id)
            if loaded is not None:
                self._sessions[session_id] = loaded
                return loaded
        session = Session()
        self._sessions[session.id] = session
        return session

    def save(self, session: Session) -> None:
        if not SESSION_ID.fullmatch(session.id):
            raise ValueError("invalid session id")
        payload = {
            "id": session.id,
            "messages": [message.as_dict() for message in session.messages],
        }
        target = self._root / f"{session.id}.json"
        temporary = target.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(target)
        self._sessions[session.id] = session

    def _load(self, session_id: str) -> Session | None:
        target = self._root / f"{session_id}.json"
        if not target.exists():
            return None
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
            messages = [
                Message(
                    role=item["role"] if item["role"] in {"system", "user", "assistant"} else "user",
                    content=str(item["content"]),
                )
                for item in payload.get("messages", [])
            ]
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            return None
        return Session(id=session_id, messages=messages)
