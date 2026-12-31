import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config.env_file import EnvFileError, load_env_file
from ..llm.client import create_model_client
from ..llm.types import Message, ModelClientError


PROJECT_ROOT = Path(__file__).resolve().parents[3]
FRONTEND_ROOT = PROJECT_ROOT / "frontend"


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)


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


@app.post("/chat")
async def chat(request: ChatRequest) -> dict[str, object]:
    try:
        _load_local_config()
        messages = [Message(role=item.role, content=item.content) for item in request.messages]
        response = create_model_client().complete(messages, max_tokens=512)
    except (EnvFileError, ModelClientError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "text": response.text,
        "provider": response.provider,
        "model": response.model,
        "usage": {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "total_tokens": response.usage.total_tokens,
            "cached_tokens": response.usage.cached_tokens,
        },
    }


def main() -> None:
    uvicorn.run("harness_ai.app.web:app", host="127.0.0.1", port=8000, reload=False)
