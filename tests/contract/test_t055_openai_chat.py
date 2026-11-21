"""T-055 contract: the real OpenAI adapter's `chat()`, against a fake OpenAI server on loopback
(architecture §6.1, §6.2; rule 5; D-083, D-086).

The production path runs: `LLMClient.chat` → `adapters/openai.py` → the real `openai` SDK → HTTP to a
server in this process. No real network is used.

What this protects:
- Every message kind reaches the Responses API in its native shape, and a tool result is tied back to
  its call by id. A tool error is an ordinary `function_call_output` whose text says ERROR (D-086).
- Tools are strict function schemas; parallel tool calls are off (D-083); `tool_choice="none"` offers no tool.
- A function call in the reply comes back as a `ToolCall` with its arguments parsed.
- Only the client retries; the key never reaches a log, a body file or an error.
"""

import json

import pytest

from _fake_openai import function_call_item, start_fake_openai, text_item

KEY = "sk-SENTINEL-t055-must-never-be-logged-91ab"
PROMPT = """---
name: agent
version: v1
field: agent
variables: []
output_schema: none
---
You answer questions about practice history.
"""


@pytest.fixture
def server(monkeypatch):
    s = start_fake_openai(monkeypatch, key=KEY, output={})
    yield s
    s.close()


@pytest.fixture
def prompt(tmp_path):
    from tutor.prompts import load_prompt

    (tmp_path / "prompts" / "agent").mkdir(parents=True)
    (tmp_path / "prompts" / "agent" / "v1.md").write_text(PROMPT)
    return load_prompt("agent", "v1", root=tmp_path / "prompts")


class Sleeps(list):
    def __call__(self, seconds):
        self.append(seconds)


def client(tmp_path, sleeps=None):
    from tutor.config import load_settings
    from tutor.llm import LLMClient

    settings = load_settings(env={"TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")
    return LLMClient(settings, sleep=sleeps if sleeps is not None else Sleeps())   # real adapter, real pricing


def convo():
    from tutor.llm.messages import Message, ToolCall

    return [
        Message(role="system", content="SYSTEM-TEXT"),
        Message(role="user", content="USER-QUESTION"),
        Message(role="assistant", content="ASSISTANT-THINKING",
                tool_calls=[ToolCall(id="call_a", name="run_sql", arguments={"query": "SELECT nosuch"})]),
        Message(role="tool", content="ERROR (sql_error): no such column: nosuch", tool_call_id="call_a", is_error=True),
        Message(role="assistant", content="",
                tool_calls=[ToolCall(id="call_b", name="run_sql", arguments={"query": "SELECT 1"})]),
        Message(role="tool", content="OK · 1 row · columns: 1\n1\n1", tool_call_id="call_b"),
    ]


def do_chat(c, prompt, *, messages=None, tool_choice="auto"):
    from tutor.agent.tools import RUN_SQL

    return c.chat(purpose="agent", messages=messages or convo(), tools=[RUN_SQL], tool_choice=tool_choice,
                  run_id="run-t055-contract", prompt=prompt)


def _items(body):
    return body["input"]


# ------------------------------------------------------------------ outgoing: messages and tools

def test_every_message_kind_reaches_the_responses_api_natively(tmp_path, server, prompt):
    do_chat(client(tmp_path), prompt)
    [req] = server.requests
    assert req["path"].endswith("/responses"), "chat uses the Responses API, like structured() (D-086)"
    items = _items(req["body"])
    msgs = [(i.get("role"), i.get("content")) for i in items if i.get("role")]
    assert ("system", "SYSTEM-TEXT") in msgs and ("user", "USER-QUESTION") in msgs
    assert ("assistant", "ASSISTANT-THINKING") in msgs
    calls = [i for i in items if i.get("type") == "function_call"]
    outs = [i for i in items if i.get("type") == "function_call_output"]
    assert [(c["call_id"], c["name"], json.loads(c["arguments"])) for c in calls] == [
        ("call_a", "run_sql", {"query": "SELECT nosuch"}), ("call_b", "run_sql", {"query": "SELECT 1"})]
    assert [(o["call_id"], o["output"]) for o in outs] == [
        ("call_a", "ERROR (sql_error): no such column: nosuch"), ("call_b", "OK · 1 row · columns: 1\n1\n1")]


def test_the_order_of_the_conversation_is_kept(tmp_path, server, prompt):
    do_chat(client(tmp_path), prompt)
    items = _items(server.requests[0]["body"])

    def key(i):
        return i.get("content") if i.get("role") else (i["type"], i["call_id"])

    order = [key(i) for i in items if key(i) not in ("", None)]
    assert order == ["SYSTEM-TEXT", "USER-QUESTION", "ASSISTANT-THINKING", ("function_call", "call_a"),
                     ("function_call_output", "call_a"), ("function_call", "call_b"),
                     ("function_call_output", "call_b")]


def test_tools_are_strict_function_schemas_and_parallel_calls_are_off(tmp_path, server, prompt):
    do_chat(client(tmp_path), prompt)
    body = server.requests[0]["body"]
    [tool] = body["tools"]
    assert (tool["type"], tool["name"], tool["strict"]) == ("function", "run_sql", True)
    assert tool["description"] == "Run one read-only SQLite SELECT against the practice database."
    assert tool["parameters"]["properties"] == {"query": {"type": "string"}}
    assert tool["parameters"]["required"] == ["query"]
    assert tool["parameters"]["additionalProperties"] is False
    assert body["parallel_tool_calls"] is False, "one tool call per step (D-083)"
    assert body["tool_choice"] == "auto"
    assert body.get("store") is False


def test_tool_choice_none_offers_no_tool(tmp_path, server, prompt):
    server.outputs = [[text_item("Done.")]]
    do_chat(client(tmp_path), prompt, tool_choice="none")
    body = server.requests[0]["body"]
    assert body.get("tool_choice") == "none" or not body.get("tools")


# ------------------------------------------------------------------ incoming: the reply

def test_a_function_call_reply_comes_back_as_a_parsed_tool_call(tmp_path, server, prompt):
    server.outputs = [[function_call_item("call_9", "run_sql", '{"query": "SELECT count(*) FROM sessions"}')]]
    r = do_chat(client(tmp_path), prompt)
    [call] = r.tool_calls
    assert (call.id, call.name, call.arguments) == ("call_9", "run_sql", {"query": "SELECT count(*) FROM sessions"})
    assert r.text in (None, "")


def test_text_and_a_function_call_in_one_reply(tmp_path, server, prompt):
    server.outputs = [[text_item("Checking."), function_call_item("call_9", "run_sql", '{"query": "SELECT 1"}')]]
    r = do_chat(client(tmp_path), prompt)
    assert r.text == "Checking." and [c.id for c in r.tool_calls] == ["call_9"]


def test_a_text_reply_comes_back_as_text(tmp_path, server, prompt):
    server.outputs = [[text_item("You are strong at two pointers.")]]
    r = do_chat(client(tmp_path), prompt)
    assert (r.text, r.tool_calls) == ("You are strong at two pointers.", [])


def test_tokens_and_cost_come_from_the_response_and_pricing_toml(tmp_path, server, prompt):
    server.outputs = [[text_item("ok")]]
    r = do_chat(client(tmp_path), prompt)
    assert (r.usage.input_tokens, r.usage.output_tokens) == (1200, 300)
    assert r.usage.cost_usd == pytest.approx(1200 * 5.00 / 1e6 + 300 * 30.00 / 1e6)   # config/pricing.toml
    [line] = [json.loads(x) for x in (tmp_path / "logs" / "llm_calls.jsonl").read_text().splitlines()]
    assert (line["kind"], line["provider"], line["model"], line["outcome"]) == ("chat", "openai", "gpt-5.5", "ok")


def test_malformed_arguments_from_the_api_are_retried_by_the_client(tmp_path, server, prompt):
    server.outputs = [[function_call_item("call_1", "run_sql", '{"query": ')],
                      [function_call_item("call_2", "run_sql", '{"query": "SELECT 1"}')]]
    r = do_chat(client(tmp_path), prompt)
    assert r.tool_calls[0].arguments == {"query": "SELECT 1"}
    assert len(server.requests) == 2


# ------------------------------------------------------------------ retries and the key

def test_a_server_error_is_retried_by_the_client_only(tmp_path, server, prompt):
    from tutor.llm import LLMProviderError

    sleeps = Sleeps()
    server.replies = [(500, None)] * 10
    with pytest.raises(LLMProviderError):
        do_chat(client(tmp_path, sleeps), prompt)
    assert len(server.requests) == 4, "1 attempt + 3 client retries; the SDK's own retries must be off"
    assert len(sleeps) == 3


@pytest.mark.parametrize("status", [400, 401])
def test_a_client_error_is_not_retried(tmp_path, server, prompt, status):
    from tutor.llm import LLMProviderError

    server.replies = [(status, None)]
    with pytest.raises(LLMProviderError) as err:
        do_chat(client(tmp_path), prompt)
    assert len(server.requests) == 1 and err.value.retryable is False


def test_the_key_is_never_logged(tmp_path, server, prompt):
    from tutor.llm import LLMProviderError

    c = client(tmp_path)
    server.outputs = [[text_item("ok")]]
    do_chat(c, prompt)
    server.replies = [(401, None)]
    with pytest.raises(LLMProviderError) as err:
        do_chat(c, prompt)
    assert server.requests[0]["headers"].get("authorization") == f"Bearer {KEY}"
    assert KEY not in str(err.value)
    logged = "\n".join(p.read_text() for p in (tmp_path / "logs").rglob("*") if p.is_file())
    assert logged and KEY not in logged
