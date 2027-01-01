import argparse
import sys

from ..config.env_file import EnvFileError, load_env_file
from ..core.agent_loop import AgentLoop
from ..llm.client import create_model_client
from ..llm.types import Message, ModelClientError
from ..observability.logging import configure_logging
from ..tools.registry import get_tool_registry


def main() -> int:
    configure_logging()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Call one real model through the minimal harness client")
    parser.add_argument("prompt")
    parser.add_argument("--env-file", type=str)
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--context-window", type=int, default=4096)
    args = parser.parse_args()
    try:
        if args.env_file:
            load_env_file(args.env_file)
        client = create_model_client(trace_session="cli")
        if client.trace:
            print(f"本次追踪目录 {client.trace.path}")
        registry = get_tool_registry()
        run = AgentLoop(client).run(
            [Message(role="user", content=args.prompt)],
            max_tokens=args.max_tokens,
            context_window=args.context_window,
            registry=registry,
        )
    except (EnvFileError, ModelClientError) as exc:
        print(f"模型调用失败：{exc}")
        return 1
    print(run.response.text)
    print(f"[provider={run.response.provider} model={run.response.model} visible_tools={list(run.visible_tools)} loaded_tools={list(run.loaded_tools)} called={list(run.tool_calls)} steps={run.steps} truncated={run.truncated} context={run.context_budget} usage={run.response.usage}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
