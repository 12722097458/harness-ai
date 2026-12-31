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
    loaded_tools: list[str] = field(default_factory=list)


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

    def create(self) -> Session:
        session = Session()
        self.save(session)
        return session

    def get(self, session_id: str | None) -> Session | None:
        if not session_id or not SESSION_ID.fullmatch(session_id):
            return None
        return self.get_or_create(session_id)

    def list_sessions(self) -> list[Session]:
        sessions = {path.stem: self._load(path.stem) for path in self._root.glob("*.json")}
        sessions.update(self._sessions)
        return sorted(
            (session for session in sessions.values() if session is not None),
            key=lambda session: (len(session.messages), session.id),
            reverse=True,
        )

    def delete(self, session_id: str) -> bool:
        if not SESSION_ID.fullmatch(session_id):
            return False
        self._sessions.pop(session_id, None)
        target = self._root / f"{session_id}.json"
        if not target.exists():
            return False
        target.unlink()
        return True

    def save(self, session: Session) -> None:
        if not SESSION_ID.fullmatch(session.id):
            raise ValueError("invalid session id")
        payload = {
            "id": session.id,
            "messages": [message.as_dict() for message in session.messages],
            "loaded_tools": session.loaded_tools,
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
        loaded_tools = payload.get("loaded_tools", [])
        if not isinstance(loaded_tools, list) or not all(isinstance(name, str) for name in loaded_tools):
            loaded_tools = []
        return Session(id=session_id, messages=messages, loaded_tools=loaded_tools)
