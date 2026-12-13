"""T-068: answer judge v2, written after v1 was rejected at calibration (D-102, D-103).

v1 failed on two patterns: prose graded stricter than the human (D-101 (c) superseded by D-103, a trial), and
broad themes accepted when a cited session showed a different mistake, which also hid a forbidden finding.
These tests check the v2 prompt says the three general rules; whether the judge follows them is the
calibration run's job, not a test's (no LLM in tests/).
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
V1 = REPO / "prompts/judges/agent_answer/v1.md"
V2 = REPO / "prompts/judges/agent_answer/v2.md"


def _section(text: str, start: str, end: str | None) -> str:
    body = text.split(start, 1)[1]
    return body.split(end, 1)[0] if end else body.split("Question:", 1)[0]


def test_v2_is_in_the_manifest_with_v1_unchanged():
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((REPO / "prompts/manifest.json").read_text())
    assert "judges/agent_answer/v1.md" in manifest and "judges/agent_answer/v2.md" in manifest
    assert not [x for x in check_manifest() if "agent_answer" in x]   # both files match their hashes
    assert load_prompt("judges/agent_answer", "v2").variables == load_prompt("judges/agent_answer", "v1").variables


def test_v2_keeps_the_three_item_checklist():
    text = V2.read_text()
    for item in ("1. themes", "2. findings", "3. prose"):
        assert item in text


def test_prose_names_the_three_sources_of_support():
    prose = _section(V2.read_text(), "3. prose", None)
    assert "(a) the claims block" in prose
    assert "(b) the cited sessions" in prose
    assert "(c) what follows directly from the claims and the time window" in prose


def test_prose_still_fails_what_d103_keeps_out():
    prose = _section(V2.read_text(), "3. prose", None)
    for kept_out in ("outside the time window", "no theme cites", "trend or comparison", "contradicts the claims"):
        assert kept_out in prose, kept_out


def test_themes_need_the_same_specific_mistake_in_every_cited_session():
    themes = _section(V2.read_text(), "1. themes", "2. findings")
    assert "one at a time" in themes
    assert "yes for every cited session" in themes
    assert "one specific mistake" in themes
    assert "stretched" in themes


def test_findings_treat_a_theme_as_a_claim():
    findings = _section(V2.read_text(), "2. findings", "3. prose")
    assert "treat each theme as a claim" in findings
    assert "implies a forbidden\n   finding when one of its themes does" in findings


def test_the_grader_is_pinned_to_v2():
    from evals.graders.agent_answer_judge import AgentAnswerJudge

    assert AgentAnswerJudge().version == "v2"
