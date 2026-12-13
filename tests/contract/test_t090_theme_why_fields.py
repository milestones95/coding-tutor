"""T-090 contract: each repeated mistake (`Theme`) carries a structured "why" (D-117 (5), D-108, D-107).

Tester-owned (`/test write T-090`, 2026-12-13). No LLM calls.

The why lives on the fact sheet, so the answer writer can explain a repeated mistake while still reading only the
question and the fact sheet (D-108). The contract for the three fields on `tutor.agent.answer.Theme`:

    what_was_done     what the code did: the technique or step the cited sessions used
    what_was_needed   the technique the problem needed: a technique, never code (eval plan: no "expected
                      approach" with code)
    breaks_on         the kind of input the mistake breaks on

- **Optional in the model, default None.** Stored answers written before T-090 (agent-v5) have no why fields and
  must still load, so the results on disk stay readable and comparable. That the agent fills them is agent-v6's
  instruction (static check in the acceptance tests); whether it fills them well is the judge's `explains_why`.
- **Non-empty when present.** An empty or whitespace-only string is rejected; None means "not given".
- **`what_was_needed` is not code.** The static heuristic, kept deliberately simple: the value is rejected when
  it contains a code fence (three backticks) or a line break (`\\n` or `\\r`). A single line of plain words that
  names a technique passes, even with brackets or symbols in it. Multi-line code can't get through; a one-line
  snippet can, and the judge's checks cover what this heuristic can't.
- **Unchanged:** `session_ids` still needs ≥ 2 entries, unknown keys are still rejected, `Theme` is still frozen.
- **The tool schema exposes them.** `final_answer`'s parameters hold the three fields on every theme, and after the
  strict-mode rewrite each is a string-or-null (D-088: no part of the answer may collapse to `{}`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))     # evals.graders (as T-065 does)

WHY = ("what_was_done", "what_was_needed", "breaks_on")
FULL = {"theme": "picks the locally best option",
        "session_ids": ["s1", "s2"],
        "what_was_done": "took the best-looking option at each step without comparing the rest",
        "what_was_needed": "compare every option at each step and keep a table of the best result so far",
        "breaks_on": "inputs where an early cheap choice blocks a better total later"}
OLD = {"theme": "picks the locally best option", "session_ids": ["s1", "s2"]}
COUNTS = {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0, "did_not_finish": 0, "over_time": 0}


def _theme(**over):
    from tutor.agent.answer import Theme

    return Theme.model_validate({**FULL, **over})


# ------------------------------------------------------------------------------------------------ the fields

def test_theme_has_the_three_why_fields():
    from tutor.agent.answer import Theme

    missing = [f for f in WHY if f not in Theme.model_fields]
    assert not missing, f"Theme is missing why fields: {missing}"


def test_a_theme_with_every_why_field_loads_and_keeps_them():
    t = _theme()
    for f in WHY:
        assert getattr(t, f) == FULL[f]


@pytest.mark.parametrize("field", WHY)
def test_each_why_field_is_optional_and_defaults_to_none(field):
    from tutor.agent.answer import Theme

    assert field in Theme.model_fields, f"no {field} on Theme"
    assert not Theme.model_fields[field].is_required(), f"{field} must be optional (old answers lack it)"
    t = Theme.model_validate({k: v for k, v in FULL.items() if k != field})
    assert getattr(t, field) is None


@pytest.mark.parametrize("field", WHY)
@pytest.mark.parametrize("blank", ["", "   ", "\t"])
def test_a_why_field_that_is_present_is_not_blank(field, blank):
    from tutor.agent.answer import Theme

    assert field in Theme.model_fields, f"no {field} on Theme"
    with pytest.raises(ValidationError):
        _theme(**{field: blank})


@pytest.mark.parametrize("field", WHY)
def test_a_why_field_may_be_given_as_null(field):
    from tutor.agent.answer import Theme

    assert field in Theme.model_fields, f"no {field} on Theme"
    assert getattr(_theme(**{field: None}), field) is None


# ------------------------------------------------------------------------- what_was_needed: a technique, not code

@pytest.mark.parametrize("code", [
    "```python\nfor i in range(n):\n    dp[i] = max(dp[i - 1], dp[i - 2] + a[i])\n```",
    "```dp[i] = max(dp[i - 1], dp[i - 2] + a[i])```",
    "for i in range(n):\n    best = max(best, a[i])",
    "keep a table of best results\nupdate it from the two before",
    "keep a table of best results\r\nupdate it from the two before",
])
def test_what_was_needed_rejects_code_fences_and_multi_line_text(code):
    from tutor.agent.answer import Theme

    assert "what_was_needed" in Theme.model_fields, "no what_was_needed on Theme"
    with pytest.raises(ValidationError):
        _theme(what_was_needed=code)


@pytest.mark.parametrize("technique", [
    "compare every option at each step and keep a table of the best result so far",
    "treat two intervals that only touch at an end point as overlapping (start <= previous end)",
    "a table where entry [i] holds the best total ending at position i",
    "memoize each subproblem's result so it is computed once",
])
def test_what_was_needed_accepts_a_one_line_technique(technique):
    assert _theme(what_was_needed=technique).what_was_needed == technique


# ------------------------------------------------------------------------------------------ what stays the same

def test_session_ids_still_needs_two():
    with pytest.raises(ValidationError):
        _theme(session_ids=["s1"])
    with pytest.raises(ValidationError):
        _theme(session_ids=[])


def test_unknown_theme_keys_are_still_rejected():
    with pytest.raises(ValidationError):
        _theme(why="free text the contract doesn't name")


def test_theme_is_still_frozen():
    t = _theme()
    with pytest.raises(ValidationError):
        t.what_was_done = "changed"  # type: ignore[misc]


# ------------------------------------------------------------------------------- old answers still load (rule 7)

def _old_answer():
    return {"answer": "Over the last 60 days, one mistake keeps coming back.",
            "lookback_days": 60, "topics": [], "problems": [],
            "gaps": [{"label": "dynamic_programming", "failure_types": COUNTS, "themes": [OLD]}]}


def test_a_stored_answer_without_why_fields_still_loads():
    from tutor.agent.answer import Claims, FinalAnswer

    for model, data in ((FinalAnswer, _old_answer()),
                        (Claims, {k: v for k, v in _old_answer().items() if k != "answer"})):
        loaded = model.model_validate_json(json.dumps(data))
        (theme,) = loaded.gaps[0].themes
        assert theme.theme == OLD["theme"] and theme.session_ids == OLD["session_ids"]
        for f in WHY:
            assert getattr(theme, f, "missing") is None, f"{f} on an old theme must load as None"


def test_a_new_answer_round_trips_through_json():
    from tutor.agent.answer import FinalAnswer

    new = {**_old_answer(), "gaps": [{"label": "dynamic_programming", "failure_types": COUNTS, "themes": [FULL]}]}
    a = FinalAnswer.model_validate(new)
    b = FinalAnswer.model_validate_json(a.model_dump_json())
    assert b == a
    (theme,) = b.gaps[0].themes
    assert {f: getattr(theme, f) for f in WHY} == {f: FULL[f] for f in WHY}


def test_theme_citations_grades_a_theme_the_same_with_or_without_why_fields():
    """The deterministic grader reads session ids only; the new fields don't change its grade."""
    from evals.graders.agent_theme_citations import AgentThemeCitations

    case = SimpleNamespace(expected={"reference_params": {"today": "2026-12-01", "lookback_days": 60}})
    old = AgentThemeCitations().grade(case, {"answer": _old_answer()}, None)
    new_answer = {**_old_answer(),
                  "gaps": [{"label": "dynamic_programming", "failure_types": COUNTS, "themes": [FULL]}]}
    new = AgentThemeCitations().grade(case, {"answer": new_answer}, None)
    assert [(g.metric, g.value) for g in old] == [(g.metric, g.value) for g in new]


# ---------------------------------------------------------------------------- the final_answer tool's schema

def _theme_schema(schema: dict) -> dict:
    defs = schema.get("$defs") or schema.get("definitions") or {}
    assert "Theme" in defs, "final_answer's schema has no Theme definition"
    return defs["Theme"]


def _is_string_or_null(prop: dict) -> bool:
    kinds = set()
    for alt in prop.get("anyOf", [prop]):
        t = alt.get("type")
        kinds |= set(t) if isinstance(t, list) else {t}
    return kinds == {"string", "null"}


def test_final_answer_offers_the_why_fields_on_every_theme():
    from tutor.agent.answer import FINAL_ANSWER

    props = _theme_schema(FINAL_ANSWER.parameters)["properties"]
    missing = [f for f in WHY if f not in props]
    assert not missing, f"final_answer's Theme schema lacks {missing}"


def test_after_the_strict_rewrite_each_why_field_is_a_required_string_or_null():
    from tutor.agent.answer import FINAL_ANSWER
    from tutor.llm.adapters.schema import strict_schema

    theme = _theme_schema(strict_schema(FINAL_ANSWER.parameters))
    for f in WHY:
        assert f in theme["properties"], f"{f} dropped by the strict rewrite"
        assert f in theme.get("required", []), f"strict mode needs {f} listed as required (nullable)"
        assert _is_string_or_null(theme["properties"][f]), f"{f}: {theme['properties'][f]}"
    assert "session_ids" in theme["required"]
