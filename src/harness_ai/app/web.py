import os
from pathlib import Path

import uvicorn
from fastapi import Cookie, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config.env_file import EnvFileError, load_env_file
from ..core.agent_loop import AgentLoop
from ..llm.client import create_model_client
from ..llm.types import Message, ModelClientError
from ..observability.logging import configure_logging
from ..state.session_store import SessionStore


PROJECT_ROOT = Path(__file__).resolve().parents[3]
FRONTEND_ROOT = PROJECT_ROOT / "frontend"
session_store = SessionStore(PROJECT_ROOT / ".data" / "sessions")
configure_logging(os.getenv("HARNESS_LOG_LEVEL", "INFO"))


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    max_tokens: int = Field(default=512, ge=16, le=4096)
    context_window: int = Field(default=4096, ge=256, le=131072)


app = FastAPI(title="harness-ai lesson 01")
app.mount("/assets", StaticFiles(directory=FRONTEND_ROOT / "assets"), name="assets")


def _load_local_config() -> None:
    env_file = os.getenv("HARNESS_ENV_FILE")
    path = Path(env_file) if env_file else PROJECT_ROOT / ".env"
    if path.exists():
        load_env_file(path)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(FRONTEND_ROOT / "index.html")


@app.get("/session")
async def get_session(
    response: Response,
    harness_session_id: str | None = Cookie(default=None),
) -> dict[str, object]:
    session = session_store.get_or_create(harness_session_id)
    response.set_cookie("harness_session_id", session.id, httponly=True, samesite="lax")
    return {"messages": [message.as_dict() for message in session.messages]}


@app.post("/chat")
async def chat(
    request: ChatRequest,
    response: Response,
    harness_session_id: str | None = Cookie(default=None),
) -> dict[str, object]:
    try:
        _load_local_config()
        session = session_store.get_or_create(harness_session_id)
        session.messages.append(Message(role="user", content=request.message))
        run = AgentLoop(create_model_client()).run(
            session.messages,
            max_tokens=request.max_tokens,
            context_window=request.context_window,
        )
        session.messages.append(Message(role="assistant", content=run.response.text))
        session_store.save(session)
    except (EnvFileError, ModelClientError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    response.set_cookie("harness_session_id", session.id, httponly=True, samesite="lax")
    return {
        "text": run.response.text,
        "provider": run.response.provider,
        "model": run.response.model,
        "steps": run.steps,
        "truncated": run.truncated,
        "context": {
            "input_tokens": run.context_budget.input_tokens if run.context_budget else None,
            "requested_output_tokens": run.context_budget.requested_output_tokens if run.context_budget else None,
            "output_tokens": run.context_budget.output_tokens if run.context_budget else None,
            "context_window": run.context_budget.context_window if run.context_budget else None,
            "reserved_tokens": run.context_budget.reserved_tokens if run.context_budget else None,
            "clamped": run.context_budget.clamped if run.context_budget else None,
        },
        "usage": {
            "input_tokens": run.response.usage.input_tokens,
            "output_tokens": run.response.usage.output_tokens,
            "total_tokens": run.response.usage.total_tokens,
            "cached_tokens": run.response.usage.cached_tokens,
        },
    }


def main() -> None:
    uvicorn.run("harness_ai.app.web:app", host="127.0.0.1", port=8000, reload=False)
