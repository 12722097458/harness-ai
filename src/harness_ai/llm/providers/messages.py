from collections.abc import Sequence

from ..types import Message


def split_system_messages(messages: Sequence[Message]) -> tuple[str | None, list[Message]]:
    """把顶层系统提示和对话分开，保留各自的顺序。"""
    prompts = []
    conversation = []
    for message in messages:
        if message.role == "system":
            prompts.append(message.content)
        else:
            conversation.append(message)
    return "\n\n".join(prompts) if prompts else None, conversation
