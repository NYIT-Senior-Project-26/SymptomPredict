import anthropic
from functools import lru_cache
from typing import TypeVar
from pydantic import BaseModel
from app.chat.schemas import ChatMessage
from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)

class ChatUnavailableError(RuntimeError):
    """Claude couldn't produce a usable turn (refusal, API error, bad output)."""


@lru_cache(maxsize=1)
def get_client() -> anthropic.AsyncAnthropic:
    settings = get_settings()
    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key or None)


def to_api_messages(messages: list[ChatMessage]) -> list[dict]:
    """The app may keep its local greeting as the first bubble; the API needs
    the conversation to start with a user turn, so drop leading assistant turns."""
    start = next(i for i, m in enumerate(messages) if m.role == "user")
    return [{"role": m.role, "content": m.content} for m in messages[start:]]


async def structured_turn(system: str, messages: list[ChatMessage], output: type[T]) -> T:
    try:
        response = await get_client().beta.messages.parse(
            model=get_settings().claude_model,
            max_tokens=16000,
            system=system,
            messages=to_api_messages(messages),
            output_format=output,
            # Conversational extraction doesn't need deep reasoning; keep turns fast
            output_config={"effort": "low"},
            # The system prompt + history repeat every turn; cache the prefix
            cache_control={"type": "ephemeral"},
            # Re-run on a fallback model if a safety classifier declines the request
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.APIError as e:
        raise ChatUnavailableError(f"Assistant request failed: {e}") from e

    if response.stop_reason == "refusal":
        raise ChatUnavailableError("The assistant declined to respond to this conversation")
    if response.parsed_output is None:
        raise ChatUnavailableError(f"Assistant returned no structured output ({response.stop_reason})")
    return response.parsed_output
