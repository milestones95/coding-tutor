"""The adapter interface (D-027). Only modules in this package may import a provider SDK (§4.3 #2).

An adapter does one thing: translate a provider-neutral request into one SDK call and the
answer back. `structured()` asks for JSON matching a schema; `chat()` (D-086) offers tools and
returns any tool calls with their arguments as the raw JSON text the provider sent. Retries,
validation, cost and logging all live in the client, so every provider gets them the same way.
"""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from tutor.llm.messages import Message, ToolSpec


class AdapterResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str             # the raw output text; the client validates it
    input_tokens: int
    output_tokens: int
    request: dict         # what was sent, minus credentials — kept in llm_bodies/ for debugging
    response: dict        # what came back


class AdapterToolCall(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str               # the provider's call id; the tool result is sent back under it
    name: str
    arguments: str        # raw JSON text; the client parses it (D-086)


class AdapterChatResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str | None      # None when the reply had no text
    tool_calls: list[AdapterToolCall]
    input_tokens: int
    output_tokens: int
    request: dict         # what was sent, minus credentials
    response: dict        # what came back
    provider_content: dict | None = None   # D-114: raw reply blocks to send back unchanged (see Message)


class Adapter(Protocol):
    def structured(self, *, model: str, messages: list[Message], schema: dict, schema_name: str,
                   timeout_s: float) -> AdapterResponse:
        """One request. Raises `LLMProviderError` (with `retryable`) on any provider failure."""
        ...

    def chat(self, *, model: str, messages: list[Message], tools: list[ToolSpec],
             tool_choice: Literal["auto", "none"], timeout_s: float) -> AdapterChatResponse:
        """One request offering `tools`. Raises `LLMProviderError` (with `retryable`) on any provider failure."""
        ...
