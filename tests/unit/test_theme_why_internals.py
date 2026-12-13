"""Unit tests for the why fields' validators on `Theme` (T-090; D-117 (5)). No LLM calls."""
import pytest
from pydantic import ValidationError

from tutor.agent.answer import FINAL_ANSWER, Theme, _not_blank, _not_code

BASE = {"theme": "skips the empty case", "session_ids": ["a", "b"]}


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
    assert _not_code("count i <= j as overlapping, using a[i] and a `set`") .startswith("count")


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
    for f in ("what_was_done", "what_was_needed", "breaks_on"):
        assert {alt["type"] for alt in theme["properties"][f]["anyOf"]} == {"string", "null"}
