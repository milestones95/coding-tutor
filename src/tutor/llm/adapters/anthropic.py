"""Anthropic adapter: the Messages API with native structured output (D-018, D-027, T-015).

- The output schema goes in `output_config.format` as a `json_schema`, so the model is constrained
  to it. The client still validates with pydantic (and retries an invalid answer), so constraints
  the API's schema subset doesn't take (lengths, ranges, item counts) are dropped here and enforced
  there.
- Opus 5.5 always thinks and rejects a thinking-disable or sampling parameters (`temperature`,
  `top_p`, `top_k`), so none are sent. The reply's first block is `thinking`; the JSON is the first
  `text` block.
- `max_retries=0`: as with OpenAI, the client is the only one that retries (429 / 5xx / timeouts).
- A refusal (`stop_reason == "refusal"`) is a non-retryable `LLMProviderError` (D-047): asking again
  with the same input gets the same answer and costs money.
- The key comes from `ANTHROPIC_API_KEY` (loaded from `.env` by config). The base URL is the SDK's
  default, which honours `ANTHROPIC_BASE_URL` (the contract tests point it at a local server).

`chat()` (T-078, D-114, architecture §17.10) drives the agent loop's tool calls:
- Tools are strict with closed schemas; `tool_choice` is auto with parallel tool use off (one call per step,
  D-083). Forced tool choice isn't used: Opus / Sonnet 5.5 reject it.
- No `thinking`, `effort`, sampling or server-side `fallbacks`: each model runs adaptive thinking at its own
  default effort, and a refusal is reported, never silently re-run on another model (it would mix models in
  the model comparison).
- A reply's raw content blocks (thinking with its signature, text, tool_use) come back as `provider_content`;
  the loop keeps them on the assistant message and this adapter sends them back verbatim on the next turn, as
  the API requires for thinking blocks in a tool loop.
"""

import os

import anthropic

import json

from tutor.llm.adapters import AdapterChatResponse, AdapterResponse, AdapterToolCall
from tutor.llm.adapters.schema import strict_schema
from tutor.llm.errors import LLMConfigError, LLMProviderError
from tutor.llm.messages import Message, ToolSpec

KEY_ENV = "ANTHROPIC_API_KEY"
PROVIDER = "anthropic"
# Thinking shares this budget with the answer. The Part 1 answers are a few hundred tokens; the
# rest is room to think. Only output actually produced is billed.
MAX_TOKENS = 16000
# JSON-schema keywords the structured-output subset doesn't accept; pydantic still checks them.
UNSUPPORTED = ("minLength", "maxLength", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
               "multipleOf", "minItems", "maxItems", "pattern", "format", "title")


class AnthropicAdapter:
    def __init__(self) -> None:
        key = os.environ.get(KEY_ENV)
        if not key:
            raise LLMConfigError(f"{KEY_ENV} is not set; put it in .env to use an anthropic: model")
        self._key = key
        self._client = anthropic.Anthropic(api_key=key, max_retries=0)

    def chat(self, *, model: str, messages: list[Message], tools: list[ToolSpec], tool_choice: str,
             timeout_s: float) -> AdapterChatResponse:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        request: dict = {
            "model": model, "max_tokens": MAX_TOKENS, "messages": _chat_turns(messages),
            "tools": [{"name": t.name, "description": t.description, "input_schema": closed_schema(t.parameters),
                       "strict": True} for t in tools],
            "tool_choice": ({"type": "none"} if tool_choice == "none"
                            else {"type": "auto", "disable_parallel_tool_use": True}),
        }
        if system:
            request["system"] = system
        resp = self._create(request, timeout_s)
        blocks = [b.model_dump(mode="json", exclude_none=True) for b in resp.content]
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [AdapterToolCall(id=b.id, name=b.name, arguments=json.dumps(b.input))
                 for b in resp.content if b.type == "tool_use"]
        return AdapterChatResponse(
            text=text or None, tool_calls=calls,
            input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens,
            request=request, response=resp.model_dump(mode="json"),
            provider_content={"provider": PROVIDER, "blocks": blocks},
        )

    def _create(self, request: dict, timeout_s: float):
        """One Messages API request; provider failures become `LLMProviderError` (retryable or not)."""
        try:
            resp = self._client.messages.create(**request, timeout=timeout_s)
        except anthropic.APIStatusError as e:
            status = e.status_code
            raise LLMProviderError(self._scrub(f"Anthropic HTTP {status}: {e.message}"),
                                   retryable=status == 429 or status >= 500, status_code=status) from None
        except anthropic.APIConnectionError as e:  # includes APITimeoutError
            raise LLMProviderError(f"Anthropic {type(e).__name__}: {e}", retryable=True) from None
        if resp.stop_reason == "refusal":
            raise LLMProviderError("Anthropic refused the request (stop_reason: refusal)", retryable=False)
        return resp

    def structured(self, *, model: str, messages: list[Message], schema: dict, schema_name: str,
                   timeout_s: float) -> AdapterResponse:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        turns = [_turn(m) for m in messages if m.role != "system"]
        output_config = {"format": {"type": "json_schema", "schema": closed_schema(schema)}}
        request: dict = {"model": model, "max_tokens": MAX_TOKENS, "messages": turns, "output_config": output_config}
        if system:
            request["system"] = system
        try:
            resp = self._client.messages.create(**request, timeout=timeout_s)
        except anthropic.APIStatusError as e:
            status = e.status_code
            raise LLMProviderError(self._scrub(f"Anthropic HTTP {status}: {e.message}"),
                                   retryable=status == 429 or status >= 500, status_code=status) from None
        except anthropic.APIConnectionError as e:  # includes APITimeoutError
            raise LLMProviderError(f"Anthropic {type(e).__name__}: {e}", retryable=True) from None
        if resp.stop_reason == "refusal":
            raise LLMProviderError("Anthropic refused the request (stop_reason: refusal)", retryable=False)
        text = next((b.text for b in resp.content if b.type == "text"), "")
        return AdapterResponse(
            text=text,
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
            request=request,
            response=resp.model_dump(mode="json"),
        )

    def _scrub(self, text: str) -> str:
        """Provider error messages can quote the key back; never let it travel further."""
        return text.replace(self._key, "***")


def _turn(m: Message) -> dict:
    # structured() only sends user/assistant text. Tool messages belong to chat() (M5).
    if m.role == "tool":
        raise ValueError("a tool message can't be sent through structured()")
    return {"role": m.role, "content": m.content}


def _chat_turns(messages: list[Message]) -> list[dict]:
    """The loop's messages as Messages API turns (§17.10): an assistant reply goes back as its own raw blocks
    when it came from this provider; consecutive tool messages become one user turn of tool_result blocks."""
    turns: list[dict] = []
    for m in messages:
        if m.role == "system":
            continue
        if m.role == "tool":
            result: dict = {"type": "tool_result", "tool_use_id": m.tool_call_id, "content": m.content}
            if m.is_error:
                result["is_error"] = True
            if turns and turns[-1]["role"] == "user" and isinstance(turns[-1]["content"], list) \
                    and turns[-1]["content"] and turns[-1]["content"][-1].get("type") == "tool_result":
                turns[-1]["content"].append(result)
            else:
                turns.append({"role": "user", "content": [result]})
        elif m.role == "assistant":
            pc = m.provider_content
            if pc and pc.get("provider") == PROVIDER:
                turns.append({"role": "assistant", "content": pc["blocks"]})
            else:
                content: list[dict] = [{"type": "text", "text": m.content}] if m.content else []
                content += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments} for c in m.tool_calls]
                turns.append({"role": "assistant", "content": content or m.content})
        else:
            turns.append({"role": "user", "content": m.content})
    return turns


def closed_schema(schema: dict) -> dict:
    """Every object closed and fully required (the same rewrite as OpenAI's strict mode), minus the
    keywords the structured-output subset rejects. The input is not modified."""

    def strip(node):
        if isinstance(node, list):
            return [strip(n) for n in node]
        if not isinstance(node, dict):
            return node
        out = {}
        for k, v in node.items():
            if k in ("properties", "$defs", "definitions"):
                out[k] = {name: strip(sub) for name, sub in v.items()}
            elif k not in UNSUPPORTED:
                out[k] = strip(v)
        return out

    return strip(strict_schema(schema))
