"""Contract: the real Anthropic adapter's `chat()`, against a fake Messages API on loopback (T-078; D-114, §17.10).

`LLMClient` runs with no injected adapter, so the production path runs: the client, `adapters/anthropic.py`,
the `anthropic` SDK, HTTP to `ANTHROPIC_BASE_URL`. Tester-owned (`/test write T-078`, 2026-12-12).

What this protects:
- The request: system apart, tools strict with closed schemas, auto tool choice with one call per step, no
  thinking / effort / sampling / fallbacks (each model at its defaults, no silent model switch: D-114).
- A `tool_use` reply becomes tool calls; the reply's raw blocks (thinking with its signature) go back
  **unchanged** on the next request; tool results are one user turn of `tool_result` blocks with `is_error`.
- The loop's tool list is the same on every step (changing it invalidates thinking blocks).
- Refusal is non-retryable; 429 retryable; the key never reaches a log.
- One scripted agent run on an `anthropic:` model answers end to end (loop + prose writer).
"""

import json
import shutil
from pathlib import Path

import pytest

from _fake_anthropic import start_fake_anthropic, text_block, thinking, tool_use

KEY = "sk-ant-SENTINEL-t078-never-logged-41aa"
MODEL = "anthropic:claude-sonnet-5-5"
REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "evals" / "fixtures"
AS_OF = json.loads((FIX / "fixture.json").read_text())["as_of"]
CLAIMS = {"lookback_days": 60, "topics": [], "problems": [], "gaps": []}
PROSE = "Over the last 60 days, nothing stands out."


@pytest.fixture
def server(monkeypatch):
    s = start_fake_anthropic(monkeypatch, key=KEY, output={"answer": PROSE})
    yield s
    s.close()


def settings_for(tmp_path, **env):
    from tutor.config import load_settings

    shutil.copy(FIX / "progress.db", tmp_path / "progress.db")
    base = {"TUTOR__PATHS__LOGS": str(tmp_path / "logs"), "TUTOR__PATHS__FIXTURE_DB": str(tmp_path / "progress.db"),
            "TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
            "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
            "TUTOR__PATHS__ANALYSIS_DB": str(tmp_path / "analysis.db"), "TUTOR__AGENT__TODAY": AS_OF}
    return load_settings(env={**base, **env}, dotenv_path=tmp_path / "none.env")


def chat(c, messages, tools=None):
    from tutor.agent.answer import FINAL_ANSWER
    from tutor.agent.tools import RUN_SQL
    from tutor.llm import ModelRef
    from tutor.prompts import load_prompt

    return c.chat(purpose="agent", messages=messages, tools=tools or [RUN_SQL, FINAL_ANSWER], tool_choice="auto",
                  run_id="run-t078", prompt=load_prompt("agent", "v5"), model=ModelRef.parse(MODEL))


def client(tmp_path):
    from tutor.llm import LLMClient

    return LLMClient(settings_for(tmp_path), sleep=lambda _s: None)


def first_turn():
    from tutor.llm.messages import Message

    return [Message(role="system", content="SYSTEM TEXT"), Message(role="user", content="What are my weak topics?")]


# ---------------------------------------------------------------- the request

def test_the_request_shape(tmp_path, server):
    server.contents = [[thinking("s1"), tool_use("tu_1", "run_sql", {"query": "SELECT 1"})]]
    chat(client(tmp_path), first_turn())
    body = server.requests[0]["body"]
    assert body["system"] == "SYSTEM TEXT" or body["system"] == [{"type": "text", "text": "SYSTEM TEXT"}]
    assert body["messages"] == [{"role": "user", "content": "What are my weak topics?"}]
    assert body["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}
    names = [t["name"] for t in body["tools"]]
    assert names == ["run_sql", "final_answer"]
    for t in body["tools"]:
        assert t["strict"] is True and set(t) == {"name", "description", "input_schema", "strict"}
        assert t["input_schema"].get("additionalProperties") is False
        assert "minItems" not in json.dumps(t["input_schema"]), "unsupported keywords are stripped (pydantic checks them)"
    for banned in ("thinking", "temperature", "top_p", "top_k", "fallbacks", "output_config"):
        assert banned not in body, f"D-114: {banned} must not be sent"


# ---------------------------------------------------------------- the reply and the next turn

def test_a_tool_use_reply_becomes_a_tool_call_and_keeps_its_raw_blocks(tmp_path, server):
    blocks = [thinking("sig_A"), text_block("Let me look."), tool_use("tu_1", "run_sql", {"query": "SELECT 1"})]
    server.contents = [blocks]
    r = chat(client(tmp_path), first_turn())
    assert [(c.id, c.name, c.arguments) for c in r.tool_calls] == [("tu_1", "run_sql", {"query": "SELECT 1"})]
    assert r.text == "Let me look."
    assert r.provider_content == {"provider": "anthropic", "blocks": blocks}
    assert r.usage.input_tokens == 1500 and r.usage.output_tokens == 400


def test_the_next_request_sends_the_blocks_back_unchanged_and_groups_tool_results(tmp_path, server):
    from tutor.llm.messages import Message, ToolCall

    blocks = [thinking("sig_B"), tool_use("tu_1", "run_sql", {"query": "SELECT 1"}),
              tool_use("tu_2", "run_sql", {"query": "SELECT 2"})]
    server.contents = [[text_block("done")]]
    msgs = first_turn() + [
        Message(role="assistant", content="", tool_calls=[ToolCall(id="tu_1", name="run_sql", arguments={"query": "SELECT 1"}),
                                                          ToolCall(id="tu_2", name="run_sql", arguments={"query": "SELECT 2"})],
                provider_content={"provider": "anthropic", "blocks": blocks}),
        Message(role="tool", content="OK · 1 row", tool_call_id="tu_1"),
        Message(role="tool", content="ERROR (one_call_per_step): call one tool per step.", tool_call_id="tu_2", is_error=True),
    ]
    chat(client(tmp_path), msgs)
    sent = server.requests[0]["body"]["messages"]
    assert sent[1] == {"role": "assistant", "content": blocks}, "the reply's blocks go back verbatim (signature kept)"
    assert sent[2]["role"] == "user" and len(sent) == 3, "consecutive tool results are one user turn"
    r1, r2 = sent[2]["content"]
    assert (r1["type"], r1["tool_use_id"], r1["content"], r1.get("is_error", False)) == ("tool_result", "tu_1", "OK · 1 row", False)
    assert (r2["tool_use_id"], r2["is_error"]) == ("tu_2", True)


def test_another_providers_content_is_not_sent_raw(tmp_path, server):
    from tutor.llm.messages import Message, ToolCall

    server.contents = [[text_block("ok")]]
    msgs = first_turn() + [
        Message(role="assistant", content="hi", tool_calls=[ToolCall(id="c1", name="run_sql", arguments={"query": "SELECT 1"})],
                provider_content={"provider": "openai", "blocks": [{"type": "reasoning", "x": 1}]}),
        Message(role="tool", content="OK", tool_call_id="c1"),
    ]
    chat(client(tmp_path), msgs)
    asst = server.requests[0]["body"]["messages"][1]
    assert asst["role"] == "assistant"
    assert {"type": "tool_use", "id": "c1", "name": "run_sql", "input": {"query": "SELECT 1"}} in asst["content"]
    assert "reasoning" not in json.dumps(asst)


# ---------------------------------------------------------------- errors

def test_a_refusal_is_not_retried(tmp_path, server):
    from tutor.llm import LLMProviderError

    server.replies = [("refusal", None)]
    with pytest.raises(LLMProviderError) as e:
        chat(client(tmp_path), first_turn())
    assert e.value.retryable is False and len(server.requests) == 1


def test_a_429_is_retried(tmp_path, server):
    server.replies = [(429, None)]
    server.contents = [[tool_use("tu_1", "run_sql", {"query": "SELECT 1"})]]
    r = chat(client(tmp_path), first_turn())
    assert len(server.requests) == 2 and r.tool_calls[0].id == "tu_1"


def test_the_key_never_reaches_a_log(tmp_path, server):
    server.contents = [[tool_use("tu_1", "run_sql", {"query": "SELECT 1"})]]
    chat(client(tmp_path), first_turn())
    for p in (tmp_path / "logs").rglob("*"):
        if p.is_file():
            assert KEY not in p.read_text(), p


# ---------------------------------------------------------------- the agent loop on Claude

def test_a_scripted_agent_run_on_claude_answers_end_to_end(tmp_path, server):
    from tutor.agent.loop import run_agent
    from tutor.llm import LLMClient, ModelRef

    s1 = [thinking("sig_1"), tool_use("tu_1", "run_sql", {"query": "SELECT COUNT(*) AS n FROM problems"})]
    s2 = [thinking("sig_2"), tool_use("tu_2", "final_answer", CLAIMS)]
    server.contents = [s1, s2]
    settings = settings_for(tmp_path)
    r = run_agent("How am I doing?", db_path=tmp_path / "progress.db", run_id="r-t078", question_id="q1",
                  client=LLMClient(settings, sleep=lambda _s: None), settings=settings, model=ModelRef.parse(MODEL))
    assert (r.stop_reason, r.steps) == ("answered", 2)
    assert r.answer.answer == PROSE and r.answer.lookback_days == 60
    tool_reqs = [q["body"] for q in server.requests if q["body"].get("tools")]
    assert len(tool_reqs) == 2
    assert tool_reqs[0]["tools"] == tool_reqs[1]["tools"], "the tool list is the same on every step (D-114)"
    assert tool_reqs[1]["messages"][1] == {"role": "assistant", "content": s1}, "step 1's blocks sent back unchanged"
    writer = [q["body"] for q in server.requests if not q["body"].get("tools")]
    assert len(writer) == 1 and writer[0]["model"] == "claude-sonnet-5-5", "the writer follows the agent's model"
