"""Builder's unit tests for `chat()` internals (T-055). No network, no LLM."""

import pytest

from tutor.llm.adapters import AdapterToolCall
from tutor.llm.adapters.openai import _chat_items, _function_tool
from tutor.llm.client import _BadArguments, _parse_calls
from tutor.llm.messages import Message, ToolCall, ToolSpec


def test_an_assistant_turn_with_text_and_a_call_becomes_two_items_text_first():
    m = Message(role="assistant", content="Checking.",
                tool_calls=[ToolCall(id="c1", name="run_sql", arguments={"query": "SELECT 1"})])
    assert _chat_items([m]) == [
        {"role": "assistant", "content": "Checking."},
        {"type": "function_call", "call_id": "c1", "name": "run_sql", "arguments": '{"query": "SELECT 1"}'},
    ]


def test_an_assistant_turn_with_only_a_call_sends_no_empty_message():
    m = Message(role="assistant", content="", tool_calls=[ToolCall(id="c1", name="run_sql", arguments={})])
    assert [i.get("type") for i in _chat_items([m])] == ["function_call"]


def test_a_tool_error_is_sent_as_its_text():
    m = Message(role="tool", content="ERROR (timeout): query exceeded 5.0 s and was stopped.",
                tool_call_id="c1", is_error=True)
    assert _chat_items([m]) == [{"type": "function_call_output", "call_id": "c1",
                                 "output": "ERROR (timeout): query exceeded 5.0 s and was stopped."}]


def test_two_calls_in_one_turn_keep_their_order():
    m = Message(role="assistant", content="", tool_calls=[ToolCall(id="a", name="x", arguments={}),
                                                          ToolCall(id="b", name="y", arguments={})])
    assert [i["call_id"] for i in _chat_items([m])] == ["a", "b"]


def test_a_function_tool_is_strict():
    t = ToolSpec(name="run_sql", description="d", parameters={
        "type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"],
        "additionalProperties": False})
    out = _function_tool(t)
    assert (out["type"], out["name"], out["description"], out["strict"]) == ("function", "run_sql", "d", True)
    assert out["parameters"]["additionalProperties"] is False


def test_parse_calls_turns_arguments_into_dicts_in_order():
    calls = [AdapterToolCall(id="a", name="run_sql", arguments='{"query": "SELECT 1"}'),
             AdapterToolCall(id="b", name="final_answer", arguments='{"answer": "x"}')]
    assert _parse_calls(calls) == [ToolCall(id="a", name="run_sql", arguments={"query": "SELECT 1"}),
                                   ToolCall(id="b", name="final_answer", arguments={"answer": "x"})]


@pytest.mark.parametrize(("raw", "why"), [("{", "not valid JSON"), ("[1]", "not a JSON object"),
                                          ("null", "not a JSON object"), ("", "not valid JSON")])
def test_parse_calls_names_what_is_wrong(raw, why):
    with pytest.raises(_BadArguments, match=why):
        _parse_calls([AdapterToolCall(id="a", name="run_sql", arguments=raw)])


def test_no_calls_parse_to_no_calls():
    assert _parse_calls([]) == []


def test_structured_and_chat_share_one_backoff(tmp_path):
    from tutor.config import load_settings
    from tutor.llm import LLMClient

    waits = []
    c = LLMClient(load_settings(env={"TUTOR__PATHS__LOGS": str(tmp_path)}, dotenv_path=tmp_path / "n.env"),
                  adapters={}, sleep=waits.append)
    c._backoff(1)
    c._backoff(3)
    assert 2 <= waits[0] < 3 and 8 <= waits[1] < 9


def test_anthropic_turns_text_only_reply_and_nudge_without_provider_content():
    # T-078: a text-only assistant reply built from fields (no raw blocks) and the nudge that follows it
    from tutor.llm.adapters.anthropic import _chat_turns
    from tutor.llm.messages import Message

    turns = _chat_turns([Message(role="system", content="S"), Message(role="user", content="Q"),
                         Message(role="assistant", content="Here it is."), Message(role="user", content="Finish.")])
    assert turns == [{"role": "user", "content": "Q"},
                     {"role": "assistant", "content": [{"type": "text", "text": "Here it is."}]},
                     {"role": "user", "content": "Finish."}]


def test_anthropic_turns_tool_results_after_a_nudge_start_a_new_user_turn():
    from tutor.llm.adapters.anthropic import _chat_turns
    from tutor.llm.messages import Message, ToolCall

    call = ToolCall(id="t1", name="run_sql", arguments={"query": "SELECT 1"})
    turns = _chat_turns([Message(role="user", content="Q"), Message(role="assistant", content="", tool_calls=[call]),
                         Message(role="tool", content="OK", tool_call_id="t1")])
    assert turns[1] == {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "run_sql",
                                                          "input": {"query": "SELECT 1"}}]}
    assert turns[2] == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "OK"}]}
