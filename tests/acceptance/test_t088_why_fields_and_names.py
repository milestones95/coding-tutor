"""T-088: the "why fields filled" code metric and the display names (the human's calls in the T-088 notes, 2026-12-13;
D-117 (7); `docs/eval-upgrade-plan.md`, "Names used in this plan"). Tester-owned; no LLM call.

Done when, as tests:
- `why_fields.filled` is the share of the fact sheet's repeated mistakes with all three of `what_was_done`,
  `what_was_needed` and `breaks_on` filled (null, missing and blank are not filled); no answer or no repeated
  mistake gives no grade; its display name is "why fields filled";
- every old metric id in the plan's table prints its plain name, and judge v3's metrics print theirs;
- the noise-band report prints the display names beside the ids;
- the agent suite runs the why-fields grader (a builder item: `graders_for` is in `src/`).
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_why_fields import AgentWhyFields  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402
from evals.report.display_names import DISPLAY, display, label  # noqa: E402


def theme(**why):
    return {"theme": "t", "session_ids": ["a", "b"], **why}


FULL = {"what_was_done": "did x", "what_was_needed": "needed y", "breaks_on": "inputs like z"}


def grade(gaps):
    return AgentWhyFields().grade(None, {"answer": {"answer": "x", "gaps": gaps}}, GradeContext())


def test_all_three_filled_on_every_repeated_mistake_is_one():
    (g,) = grade([{"label": "a", "themes": [theme(**FULL), theme(**FULL)]}])
    assert (g.metric, g.value, g.detail) == ("why_fields.filled", 1.0, None)


def test_the_share_counts_repeated_mistakes_across_gaps():
    (g,) = grade([{"label": "a", "themes": [theme(**FULL), theme(what_was_done="x", what_was_needed="y")]},
                  {"label": "b", "themes": [theme(**FULL), theme()]}])
    assert g.value == 0.5
    assert "breaks_on" in g.detail and "a:" in g.detail and "b:" in g.detail


def test_null_and_blank_are_not_filled():
    (g,) = grade([{"label": "a", "themes": [theme(**{**FULL, "breaks_on": None}),
                                            theme(**{**FULL, "what_was_needed": "   "})]}])
    assert g.value == 0.0


def test_no_answer_or_no_repeated_mistake_gives_no_grade():
    assert AgentWhyFields().grade(None, {"answer": None}, GradeContext()) == []
    assert grade([]) == [] and grade([{"label": "a", "themes": []}]) == []


def test_the_grader_is_deterministic_with_the_shared_interface():
    g = AgentWhyFields()
    assert (g.name, g.version, g.kind) == ("why_fields", "v1", "deterministic")


def test_display_names_for_the_old_ids_follow_the_plan_table():
    want = {"claims.precision": "facts correct", "claims.recall": "weaknesses found",
            "claims.topic_recall": "weaknesses found", "claims.ranked_right": "ranked right",
            "claims.order": "date order", "grounding.grounded": "numbers traced", "lookback.exact": "time window right",
            "theme_citations.valid": "mistakes cite enough sessions", "trajectory.pass": "tool use sound",
            "why_fields.filled": "why fields filled"}
    for metric, name in want.items():
        assert display(metric) == name, metric


def test_judge_metrics_have_plain_names_and_v2_ids_say_judge_v2():
    want = {"answers_the_question": "answers the question", "nothing_made_up": "nothing made up",
            "avoids_must_not_say": "avoids must-not-say points", "mistakes_match_sessions": "mistakes match sessions",
            "covers_the_points": "covers the points", "explains_why": "explains why", "worst_first": "worst first"}
    for m, name in want.items():
        assert display(m) == name, m
    for m in ("answer_judge.prose", "answer_judge.themes", "answer_judge.findings"):
        assert DISPLAY[m].endswith("(judge v2)"), m


def test_label_keeps_the_id_beside_the_name_and_unknown_ids_print_as_themselves():
    assert label("claims.precision") == "facts correct [claims.precision]"
    assert label("claims.counts_exact") == "claims.counts_exact"


def test_the_noise_band_report_prints_display_names(tmp_path, capsys):
    from evals.report.repeat_band import main

    rec = {"suite": "agent", "run_id": "r", "repeats": 1, "dataset_version": "dev-v9", "prompt_versions": {},
           "judge": None, "cases": [{"repeat": 1, "grades": [{"metric": "claims.precision", "value": 1.0}]}]}
    p = tmp_path / "rec.json"
    p.write_text(json.dumps(rec))
    assert main([str(p)]) == 0
    assert "facts correct [claims.precision]" in capsys.readouterr().out


def test_the_agent_suite_runs_the_why_fields_grader():
    """Builder item (`src/tutor/evals/runner.py` `graders_for`): fails until the grader is wired in."""
    from tutor.evals.runner import graders_for

    assert "why_fields" in [g.name for g in graders_for("agent")]
