from dataclasses import dataclass, field
from uuid import uuid4

from ..llm.types import Message


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid4().hex)
    messages: list[Message] = field(default_factory=list)


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def get_or_create(self, session_id: str | None) -> Session:
        if session_id and session_id in self._sessions:
            return self._sessions[session_id]
        session = Session()
        self._sessions[session.id] = session
        return session
