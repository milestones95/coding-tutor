"""T-055 acceptance: `LLMClient.chat()` with tool calls (architecture §6.1, §6.2, §6.5; rule 5; D-083, D-086).

Black-box against the client, with `tests/_llm_fake.py`'s scripted FakeAdapter as the provider; no network.
The real OpenAI adapter is checked in tests/contract/test_t055_openai_chat.py.

    LLMClient.chat(*, purpose, messages, tools, tool_choice, run_id, prompt, model=None) -> ChatResult
    ChatResult: text | None, tool_calls: list[ToolCall], call_id, usage, latency_ms
    model: `model=` > `llm.fields.<purpose>` > `llm.default`
    tool-call arguments arrive as raw JSON text; the client parses them into a dict. Text that isn't a
    JSON object is `invalid_output`: resent unchanged within `llm.max_output_retries`, then
    `LLMOutputInvalid`. Whether arguments fit the tool's schema is the loop's check, not the client's.
"""

import json

import pytest

from _llm_fake import FakeAdapter

PROMPT = """---
name: agent
version: v1
field: agent
variables: []
output_schema: none
---
You answer questions about practice history.
"""
PRICING = """
[models."openai:gpt-5.5"]
input_per_mtok = 1.00
output_per_mtok = 2.00
as_of = "2026-11-21"

[models."openai:gpt-agent"]
input_per_mtok = 1.00
output_per_mtok = 2.00
as_of = "2026-11-21"

[models."openai:gpt-arg"]
input_per_mtok = 1.00
output_per_mtok = 2.00
as_of = "2026-11-21"
"""
COST_PER_ATTEMPT = 0.002   # FakeAdapter: 1000 in + 500 out → 1000 * 1/1e6 + 500 * 2/1e6
LOG_FIELDS = {"ts", "run_id", "call_id", "attempt", "kind", "field", "prompt_name", "prompt_version",
              "prompt_sha256", "provider", "model", "input_tokens", "output_tokens", "cost_usd",
              "latency_ms", "outcome", "error"}

SQL_CALL = {"tool_calls": [{"id": "call_1", "name": "run_sql", "arguments": {"query": "SELECT 1"}}]}


def llm():
    import tutor.llm

    return tutor.llm


@pytest.fixture
def pricing(tmp_path):
    p = tmp_path / "pricing.toml"
    p.write_text(PRICING)
    return p


@pytest.fixture
def prompt(tmp_path):
    from tutor.prompts import load_prompt

    (tmp_path / "prompts" / "agent").mkdir(parents=True)
    (tmp_path / "prompts" / "agent" / "v1.md").write_text(PROMPT)
    return load_prompt("agent", "v1", root=tmp_path / "prompts")


class Sleeps(list):
    def __call__(self, seconds):
        self.append(seconds)


def make(tmp_path, fake, pricing, *, sleep=None, extra_env=None):
    from tutor.config import load_settings

    settings = load_settings(env={"TUTOR__PATHS__LOGS": str(tmp_path / "logs"), **(extra_env or {})},
                             dotenv_path=tmp_path / "none.env")
    return llm().LLMClient(settings, adapters={"openai": fake}, pricing_path=pricing,
                           sleep=sleep if sleep is not None else Sleeps())


def messages():
    from tutor.llm.messages import Message

    return [Message(role="system", content="You answer questions."),
            Message(role="user", content="What are my strengths?")]


def tools():
    from tutor.agent.tools import RUN_SQL

    return [RUN_SQL]


def chat(client, prompt, **kw):
    args = {"purpose": "agent", "messages": messages(), "tools": tools(), "tool_choice": "auto",
            "run_id": "run-t055", "prompt": prompt}
    return client.chat(**{**args, **kw})


def log_lines(tmp_path):
    path = tmp_path / "logs" / "llm_calls.jsonl"
    assert path.is_file()
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


# ------------------------------------------------------------------ Done when 1: the shape of chat()

def test_dw1_a_tool_call_comes_back_parsed(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL])
    r = chat(make(tmp_path, fake, pricing), prompt)
    assert isinstance(r, llm().ChatResult)
    assert r.text is None
    [call] = r.tool_calls
    assert (call.id, call.name, call.arguments) == ("call_1", "run_sql", {"query": "SELECT 1"})
    assert r.call_id and r.latency_ms >= 0


def test_dw1_a_text_reply_comes_back_as_text(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[{"text": "You are strong at two pointers."}])
    r = chat(make(tmp_path, fake, pricing), prompt)
    assert (r.text, r.tool_calls) == ("You are strong at two pointers.", [])


def test_dw1_text_and_a_tool_call_together(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[{"text": "Let me check.", **SQL_CALL}])
    r = chat(make(tmp_path, fake, pricing), prompt)
    assert r.text == "Let me check." and len(r.tool_calls) == 1


def test_dw1_messages_tools_and_tool_choice_reach_the_adapter_unchanged(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL])
    chat(make(tmp_path, fake, pricing), prompt, tool_choice="none")
    [sent] = fake.chat_calls
    assert sent["messages"] == messages()
    assert sent["tools"] == tools()
    assert sent["tool_choice"] == "none"
    assert sent["model"] == "gpt-5.5"
    assert isinstance(sent["timeout_s"], float)


def test_dw1_a_full_conversation_with_tool_results_is_passed_through(tmp_path, pricing, prompt):
    from tutor.llm.messages import Message, ToolCall

    convo = messages() + [
        Message(role="assistant", content="", tool_calls=[ToolCall(id="call_1", name="run_sql",
                                                                    arguments={"query": "SELECT x"})]),
        Message(role="tool", content="ERROR (sql_error): no such column: x", tool_call_id="call_1", is_error=True),
    ]
    fake = FakeAdapter(chat_script=[SQL_CALL])
    chat(make(tmp_path, fake, pricing), prompt, messages=convo)
    assert fake.chat_calls[0]["messages"] == convo


# ------------------------------------------------------------------ model choice (§6.1)

def test_the_model_comes_from_llm_default(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL])
    chat(make(tmp_path, fake, pricing), prompt)
    assert fake.chat_calls[0]["model"] == "gpt-5.5"


def test_a_per_purpose_model_beats_the_default(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL, SQL_CALL])
    c = make(tmp_path, fake, pricing, extra_env={"TUTOR__LLM__FIELDS__AGENT": "openai:gpt-agent"})
    chat(c, prompt)
    chat(c, prompt, purpose="other")
    assert [x["model"] for x in fake.chat_calls] == ["gpt-agent", "gpt-5.5"]


def test_an_explicit_model_beats_purpose_and_default(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL])
    c = make(tmp_path, fake, pricing, extra_env={"TUTOR__LLM__FIELDS__AGENT": "openai:gpt-agent"})
    chat(c, prompt, model=llm().ModelRef.parse("openai:gpt-arg"))
    assert fake.chat_calls[0]["model"] == "gpt-arg"


# ------------------------------------------------------------------ arguments that aren't a JSON object (D-086)

@pytest.mark.parametrize("bad", ['{"query": "SELECT 1"', "not json", "[1, 2]", '"just a string"', ""])
def test_unreadable_arguments_are_invalid_output_and_resent_unchanged(tmp_path, pricing, prompt, bad):
    broken = {"tool_calls": [{"id": "call_1", "name": "run_sql", "arguments": bad}]}
    fake = FakeAdapter(chat_script=[broken, SQL_CALL])
    r = chat(make(tmp_path, fake, pricing), prompt)
    assert r.tool_calls[0].arguments == {"query": "SELECT 1"}
    assert fake.chat_calls[1]["messages"] == fake.chat_calls[0]["messages"], "resent unchanged"
    assert [x["outcome"] for x in log_lines(tmp_path)] == ["invalid_output", "ok"]


def test_unreadable_arguments_twice_raise_llm_output_invalid(tmp_path, pricing, prompt):
    broken = {"tool_calls": [{"id": "call_1", "name": "run_sql", "arguments": "nope"}]}
    fake = FakeAdapter(chat_script=[broken, broken])
    with pytest.raises(llm().LLMOutputInvalid):
        chat(make(tmp_path, fake, pricing), prompt)
    assert len(fake.chat_calls) == 2


def test_the_output_retry_budget_comes_from_config(tmp_path, pricing, prompt):
    broken = {"tool_calls": [{"id": "call_1", "name": "run_sql", "arguments": "nope"}]}
    fake = FakeAdapter(chat_script=[broken] * 3 + [SQL_CALL])
    c = make(tmp_path, fake, pricing, extra_env={"TUTOR__LLM__MAX_OUTPUT_RETRIES": "3"})
    assert chat(c, prompt).tool_calls[0].arguments == {"query": "SELECT 1"}


def test_arguments_that_parse_but_miss_the_tools_schema_are_returned_for_the_loop(tmp_path, pricing, prompt):
    # The client checks "is it a JSON object"; "does it fit run_sql" is the loop's (D-086).
    odd = {"tool_calls": [{"id": "call_1", "name": "run_sql", "arguments": {"sql": "SELECT 1"}}]}
    fake = FakeAdapter(chat_script=[odd])
    r = chat(make(tmp_path, fake, pricing), prompt)
    assert r.tool_calls[0].arguments == {"sql": "SELECT 1"}
    assert len(fake.chat_calls) == 1


# ------------------------------------------------------------------ retries and errors (§6.4)

def test_transient_errors_are_retried_with_backoff(tmp_path, pricing, prompt):
    err = llm().LLMProviderError("simulated", retryable=True, status_code=503)
    sleeps = Sleeps()
    fake = FakeAdapter(chat_script=[err, err, SQL_CALL])
    r = chat(make(tmp_path, fake, pricing, sleep=sleeps), prompt)
    assert len(r.tool_calls) == 1
    assert len(sleeps) == 2 and 2 <= sleeps[0] < 3 and 4 <= sleeps[1] < 5


def test_transient_errors_past_the_limit_raise(tmp_path, pricing, prompt):
    err = llm().LLMProviderError("simulated", retryable=True, status_code=500)
    fake = FakeAdapter(chat_script=[err] * 4)
    with pytest.raises(llm().LLMProviderError):
        chat(make(tmp_path, fake, pricing), prompt)
    assert len(fake.chat_calls) == 4


def test_a_non_retryable_error_is_not_retried(tmp_path, pricing, prompt):
    err = llm().LLMProviderError("bad request", retryable=False, status_code=400)
    sleeps = Sleeps()
    fake = FakeAdapter(chat_script=[err])
    with pytest.raises(llm().LLMProviderError):
        chat(make(tmp_path, fake, pricing, sleep=sleeps), prompt)
    assert len(fake.chat_calls) == 1 and sleeps == []


def test_a_model_without_a_price_fails_before_calling(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL])
    with pytest.raises(llm().LLMConfigError):
        chat(make(tmp_path, fake, pricing), prompt, model=llm().ModelRef.parse("openai:no-price"))
    assert fake.chat_calls == []


def test_a_provider_without_an_adapter_fails_before_calling(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL])
    with pytest.raises(llm().LLMConfigError):
        chat(make(tmp_path, fake, pricing), prompt, model=llm().ModelRef.parse("anthropic:claude-x"))
    assert fake.chat_calls == []


# ------------------------------------------------------------------ Done when 3: logging (§6.5)

def test_dw3_every_attempt_writes_one_line_with_all_fields(tmp_path, pricing, prompt):
    err = llm().LLMProviderError("simulated", retryable=True, status_code=503)
    fake = FakeAdapter(chat_script=[err, SQL_CALL])
    r = chat(make(tmp_path, fake, pricing), prompt)
    lines = log_lines(tmp_path)
    assert len(lines) == 2
    for line in lines:
        assert LOG_FIELDS <= set(line)
        assert (line["kind"], line["field"], line["run_id"], line["call_id"]) == ("chat", "agent", "run-t055", r.call_id)
        assert (line["prompt_name"], line["prompt_version"], line["prompt_sha256"]) == ("agent", "v1", prompt.sha256)
        assert (line["provider"], line["model"]) == ("openai", "gpt-5.5")
    assert [x["attempt"] for x in lines] == [1, 2]
    assert [x["outcome"] for x in lines] == ["provider_error", "ok"]
    assert lines[0]["cost_usd"] == 0.0
    assert lines[1]["cost_usd"] == pytest.approx(COST_PER_ATTEMPT)
    assert (lines[1]["input_tokens"], lines[1]["output_tokens"]) == (1000, 500)


def test_dw3_usage_sums_every_paid_attempt(tmp_path, pricing, prompt):
    broken = {"tool_calls": [{"id": "call_1", "name": "run_sql", "arguments": "nope"}]}
    fake = FakeAdapter(chat_script=[broken, SQL_CALL])
    r = chat(make(tmp_path, fake, pricing), prompt)
    assert (r.usage.input_tokens, r.usage.output_tokens) == (2000, 1000)
    assert r.usage.cost_usd == pytest.approx(2 * COST_PER_ATTEMPT)


def test_dw3_bodies_go_to_their_own_file(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL])
    r = chat(make(tmp_path, fake, pricing), prompt)
    body = tmp_path / "logs" / "llm_bodies" / f"{r.call_id}.json"
    assert body.is_file()
    assert "What are my strengths?" in body.read_text()
    assert "What are my strengths?" not in (tmp_path / "logs" / "llm_calls.jsonl").read_text()


def test_dw3_two_calls_get_different_call_ids(tmp_path, pricing, prompt):
    fake = FakeAdapter(chat_script=[SQL_CALL, SQL_CALL])
    c = make(tmp_path, fake, pricing)
    assert chat(c, prompt).call_id != chat(c, prompt).call_id


def test_structured_still_logs_kind_structured(tmp_path, pricing, prompt):
    from pydantic import BaseModel

    class Out(BaseModel):
        a: int

    fake = FakeAdapter([{"a": 1}])
    make(tmp_path, fake, pricing).structured(field="agent", prompt=prompt, variables={}, output=Out, run_id="r")
    assert log_lines(tmp_path)[0]["kind"] == "structured"
