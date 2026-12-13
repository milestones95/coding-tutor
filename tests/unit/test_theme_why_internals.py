"""Unit tests for the why fields on `Theme` and the version-gated `final_answer` tool (T-090; D-117 (5), D-118).
No LLM calls."""
import json
from pathlib import Path

import pytest
from _agent_harness import final, make_world, sql
from pydantic import ValidationError

from tutor.agent.answer import FINAL_ANSWER, Theme, _not_blank, _not_code, final_answer_tool
from tutor.llm.adapters.schema import strict_schema

BASE = {"theme": "skips the empty case", "session_ids": ["a", "b"]}
WHY = ("what_was_done", "what_was_needed", "breaks_on")


def test_not_blank_keeps_the_value_as_given():
    assert _not_blank("  padded  ") == "  padded  "


@pytest.mark.parametrize("blank", ["", " ", "\n", "\t \r\n"])
def test_not_blank_rejects_whitespace_only(blank):
    with pytest.raises(ValueError):
        _not_blank(blank)


@pytest.mark.parametrize("text", ["a ```fence", "line one\nline two", "line one\rline two"])
def test_not_code_rejects_fences_and_line_breaks(text):
    with pytest.raises(ValueError):
        _not_code(text)


def test_not_code_allows_symbols_on_one_line():
    assert _not_code("count i <= j as overlapping, using a[i] and a `set`").startswith("count")


def test_only_what_was_needed_carries_the_code_check():
    """`what_was_done` and `breaks_on` may quote a multi-line step; only the needed technique must not be code."""
    t = Theme.model_validate({**BASE, "what_was_done": "line one\nline two", "breaks_on": "x\ny"})
    assert t.what_was_done == "line one\nline two"
    with pytest.raises(ValidationError):
        Theme.model_validate({**BASE, "what_was_needed": "line one\nline two"})


def test_the_blank_error_names_the_field():
    with pytest.raises(ValidationError) as e:
        Theme.model_validate({**BASE, "breaks_on": "  "})
    assert e.value.errors()[0]["loc"] == ("breaks_on",)


def test_tool_schema_keeps_the_why_fields_optional_before_the_strict_rewrite():
    theme = FINAL_ANSWER.parameters["$defs"]["Theme"]
    assert theme["required"] == ["theme", "session_ids"]
    for f in WHY:
        assert {alt["type"] for alt in theme["properties"][f]["anyOf"]} == {"string", "null"}


# ------------------------------------------- the tool a prompt version is offered (D-118: why fields from v6 on)

SNAPSHOT = Path(__file__).parent / "data" / "final_answer_pre_t090.json"   # FINAL_ANSWER at commit 747146a


def _dump(spec) -> str:
    return json.dumps({"name": spec.name, "description": spec.description, "parameters": spec.parameters},
                      indent=2) + "\n"


@pytest.mark.parametrize("version", ["v1", "v4", "v5"])
def test_before_agent_v6_the_tool_is_byte_identical_to_the_pre_t090_spec(version):
    spec = final_answer_tool(version)
    assert not set(WHY) & set(spec.parameters["$defs"]["Theme"]["properties"])
    assert _dump(spec) == SNAPSHOT.read_text()
    assert json.dumps(strict_schema(spec.parameters)) == json.dumps(
        strict_schema(json.loads(SNAPSHOT.read_text())["parameters"]))


@pytest.mark.parametrize("version", ["v6", "v7", "v12"])
def test_from_agent_v6_the_tool_offers_the_why_fields(version):
    spec = final_answer_tool(version)
    assert spec is FINAL_ANSWER
    assert set(WHY) <= set(spec.parameters["$defs"]["Theme"]["properties"])


def test_gating_the_tool_leaves_the_shared_schema_alone():
    final_answer_tool("v5")
    assert set(WHY) <= set(FINAL_ANSWER.parameters["$defs"]["Theme"]["properties"])


@pytest.mark.parametrize(("version", "offered"), [("v5", False), ("v6", True)])
def test_the_loop_sends_the_tool_for_its_agent_version(tmp_path, version, offered):
    w = make_world(tmp_path, [sql("SELECT 1"), final()], TUTOR__PROMPTS__AGENT=version)
    assert w.run().stop_reason == "answered"
    assert w.fake.chat_calls
    for call in w.fake.chat_calls:
        (tool,) = [t for t in call["tools"] if t.name == "final_answer"]
        theme = set(tool.parameters["$defs"]["Theme"]["properties"])
        assert (set(WHY) <= theme) if offered else not (set(WHY) & theme)
