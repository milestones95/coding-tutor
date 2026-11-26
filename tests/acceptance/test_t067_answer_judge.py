"""T-067: the answer judge, its prompt, inputs and parsing (architecture §17.7; rule 8; D-101). Tester-owned.

No network: `FakeJudgeClient` records what the judge is sent and returns a verdict the test chooses. One or more
tests per Done-when: (1) the prompt and its checklist; (2) what the judge sees; (3) the three sub-scores parsed
from a verdict; (4) reported as uncalibrated.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

from _agent_suite import FakeJudgeClient  # noqa: E402

from evals.graders.agent_answer_judge import AgentAnswerJudge  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

DEV = {json.loads(x)["case_id"]: json.loads(x) for x in (REPO / "evals/data/agent/dev/cases.jsonl").read_text().splitlines()}
FINDINGS = json.loads((REPO / "evals/data/agent/dev/findings.json").read_text())
WEAKEST, DP_GAPS, SLOW_BS = "agent-dev-001", "agent-dev-009", "agent-dev-011"
ZERO = {"wrong_approach": 0, "implementation_bug": 0, "too_slow": 0, "did_not_finish": 0, "over_time": 0}
S = {"coin1": "21e52f21-2cd5-52a0-9ddb-ef12de1b1471", "coin2": "a930d55d-9545-f0f3-ee88-9fe46f2c7a8c",
     "wb1": "e07cb579-3e7f-b97b-fcc1-c0c8b0cdf20a", "koko": "7762d294-affa-0728-6e8c-cad2e386b6af",
     "rotated": "5113473f-8dff-02e5-e1c8-4096ad785afc"}


def case(cid):
    c = DEV[cid]
    return SimpleNamespace(case_id=cid, split="dev", question=c["question"], expected=c["expected"],
                           tags=c["tags"], notes=c["notes"])


def answer(prose="prose", gaps=(), topics=()):
    return {"answer": {"answer": prose, "lookback_days": 60, "topics": list(topics), "problems": [],
                       "gaps": list(gaps)}, "stop_reason": "answered", "steps": 2}


def gap(label, *themes, **counts):
    return {"label": label, "failure_types": {**ZERO, **counts},
            "themes": [{"theme": f"theme {i + 1}", "session_ids": [S[k] for k in ids]} for i, ids in enumerate(themes)]}


def judge(cid, out, verdict=None, findings=FINDINGS):
    client = FakeJudgeClient(verdict)
    j = AgentAnswerJudge()
    grades = j.grade(case(cid), out, GradeContext(client=client, findings=findings))
    return {g.metric: g.value for g in grades}, {g.metric: g.detail for g in grades}, client, j


def verdict(themes=(), findings=(), prose=True):
    """A judge reply: themes [(id, matches)], findings [(id, present)]."""
    return lambda v: {"themes": [{"id": t, "reason": f"reason {t}", "matches": m} for t, m in themes],
                      "findings": [{"id": f, "reason": f"reason {f}", "present": p} for f, p in findings],
                      "prose": {"reason": "the prose adds history", "met": prose}}


# ================================================================== Done-when 1: the prompt

def test_dw1_the_judge_prompt_is_versioned_in_the_manifest():
    from tutor.prompts import check_manifest, load_prompt

    p = load_prompt("judges/agent_answer", "v1")
    assert set(p.variables) == {"question", "answer", "claims", "themes", "expected_findings", "forbidden_findings"}
    assert not [x for x in check_manifest() if "agent_answer" in x]
    assert "judges/agent_answer/v1.md" in json.loads((REPO / "prompts/manifest.json").read_text())


def test_dw1_the_prompt_is_an_explicit_three_item_checklist():
    text = (REPO / "prompts/judges/agent_answer/v1.md").read_text()
    for item in ("1. themes", "2. findings", "3. prose"):
        assert item in text


# ================================================================== Done-when 2: what the judge sees

def test_dw2_each_theme_comes_with_its_cited_sessions_from_the_fixture():
    _, _, client, _ = judge(DP_GAPS, answer(gaps=[gap("dynamic_programming", ["coin1", "wb1"], wrong_approach=6)]))
    themes = client.calls[0]["variables"]["themes"]
    assert themes.startswith('T1. Topic dynamic_programming: "theme 1"')
    assert "coin-change, 2026-11-08, failed_wrong_answer (wrong_approach)" in themes
    assert "It always took the largest coin that fit" in themes                 # failure_explanation
    assert "Started by taking the largest coin that fit" in themes              # timeline_summary
    assert "word-break, 2026-11-14" in themes


def test_dw2_a_passed_session_shows_its_time_against_the_target_and_its_summary():
    _, _, client, _ = judge(SLOW_BS, answer(gaps=[gap("binary_search", ["koko", "rotated"], over_time=4)]))
    themes = client.calls[0]["variables"]["themes"]
    assert "koko-eating-bananas, 2026-10-10, passed in 39.1 min (over the 25-min target)" in themes
    assert "failure explanation: (none: the session passed)" in themes
    assert "spent a long time adjusting the loop boundaries" in themes


def test_dw2_an_invented_session_is_shown_as_missing():
    out = answer(gaps=[{"label": "dynamic_programming", "failure_types": ZERO,
                        "themes": [{"theme": "x", "session_ids": [S["coin1"], "not-a-session"]}]}])
    _, _, client, _ = judge(DP_GAPS, out)
    assert "session not-a-session: not in the database" in client.calls[0]["variables"]["themes"]


def test_dw2_findings_are_sent_as_text_labelled_expected_and_forbidden():
    _, _, client, _ = judge(DP_GAPS, answer())
    v = client.calls[0]["variables"]
    assert v["expected_findings"] == f"E1. {FINDINGS['agent-dev-009.must.1']['text']}"
    assert v["forbidden_findings"] == f"F1. {FINDINGS['agent-dev-009.must-not.1']['text']}"
    assert "theme:" not in v["expected_findings"] + v["forbidden_findings"]


def test_dw2_the_claims_block_and_prose_are_sent_without_the_reference():
    trie = {"label": "trie", "verdict": "needs_more_reps", "problems": 3, "solved": 3, "passed_in_time": 3}
    _, _, client, _ = judge(WEAKEST, answer("Trie needs more reps.", topics=[trie]))
    v = client.calls[0]["variables"]
    assert v["answer"] == "Trie needs more reps." and json.loads(v["claims"])["topics"] == [trie]
    assert v["themes"] == "(no themes)" and v["expected_findings"] == v["forbidden_findings"] == "(none)"
    assert DEV[WEAKEST]["expected"]["reference_sql"][:40] not in client.calls[0]["text"]


def test_dw2_a_case_with_findings_needs_them_in_the_context():
    with pytest.raises(ValueError):
        judge(DP_GAPS, answer(), findings=None)
    with pytest.raises(ValueError):
        judge(DP_GAPS, answer(), findings={})          # an id missing from this split's findings


def test_dw2_the_call_names_the_judge_field_prompt_and_run():
    _, _, client, j = judge(DP_GAPS, answer())
    call = client.calls[0]
    assert call["field"] == "agent_answer_judge" and call["prompt"].name == "judges/agent_answer"
    assert call["prompt"].version == "v2" and call["run_id"] == j.run_id
    assert j.last_usage.cost_usd == FakeJudgeClient.COST


# ================================================================== Done-when 3: three sub-scores parsed

def test_dw3_a_good_judgment_answer_scores_one_on_all_three():
    g, _, _, _ = judge(DP_GAPS, answer(gaps=[gap("dynamic_programming", ["coin1", "coin2"])]))
    assert g == {"answer_judge.themes": 1.0, "answer_judge.findings": 1.0, "answer_judge.prose": 1.0}


def test_dw3_one_theme_that_doesnt_match_fails_themes_all_or_nothing():
    out = answer(gaps=[gap("dynamic_programming", ["coin1", "coin2"], ["coin1", "wb1"], ["coin2", "wb1"])])
    v = verdict(themes=[("T1", True), ("T2", False), ("T3", True)], findings=[("E1", True), ("F1", False)])
    g, d, _, _ = judge(DP_GAPS, out, v)
    assert g["answer_judge.themes"] == 0.0 and d["answer_judge.themes"] == "T2: reason T2"
    assert g["answer_judge.findings"] == 1.0


def test_dw3_a_theme_the_judge_skipped_counts_against_it():
    out = answer(gaps=[gap("dynamic_programming", ["coin1", "coin2"], ["coin1", "wb1"])])
    g, d, _, _ = judge(DP_GAPS, out, verdict(themes=[("T1", True)], findings=[("E1", True), ("F1", False)]))
    assert g["answer_judge.themes"] == 0.0 and "T2: no verdict" in d["answer_judge.themes"]


def test_dw3_a_missing_expected_finding_fails_findings():
    g, d, _, _ = judge(DP_GAPS, answer(), verdict(findings=[("E1", False), ("F1", False)]))
    assert g["answer_judge.findings"] == 0.0 and "agent-dev-009.must.1" in d["answer_judge.findings"]


def test_dw3_a_forbidden_finding_present_fails_findings():
    g, d, _, _ = judge(DP_GAPS, answer(), verdict(findings=[("E1", True), ("F1", True)]))
    assert g["answer_judge.findings"] == 0.0 and "agent-dev-009.must-not.1" in d["answer_judge.findings"]


def test_dw3_prose_beyond_the_claims_fails_prose_with_the_judges_reason():
    g, d, _, _ = judge(DP_GAPS, answer(), verdict(findings=[("E1", True), ("F1", False)], prose=False))
    assert g["answer_judge.prose"] == 0.0 and d["answer_judge.prose"] == "the prose adds history"


def test_dw3_a_factual_answer_without_themes_gets_only_the_prose_grade():
    g, _, _, _ = judge(WEAKEST, answer())
    assert g == {"answer_judge.prose": 1.0}


def test_dw3_no_answer_means_no_call_and_no_grade():
    client = FakeJudgeClient()
    grades = AgentAnswerJudge().grade(case(DP_GAPS), {"answer": None, "stop_reason": "step_cap"},
                                      GradeContext(client=client, findings=FINDINGS))
    assert grades == [] and client.calls == []


def test_dw3_a_reply_that_breaks_the_schema_is_an_error_not_a_score():
    with pytest.raises(Exception):
        judge(DP_GAPS, answer(), lambda v: {"themes": [], "findings": [], "prose": {"met": True}})   # no reason


# ================================================================== wiring, the runner, and Done-when 4

def _run(tmp_path, client, graders=None):
    from _agent_harness import final, sql
    from _agent_suite import agent_world, write_root
    from tutor.evals.runner import run

    dev = DEV[DP_GAPS]
    findings = {k: v for k, v in FINDINGS.items() if v["case_id"] == DP_GAPS}
    root = write_root(tmp_path, [dev], findings={"dev": findings})
    dp = gap("dynamic_programming", ["coin1", "coin2", "wb1"], wrong_approach=6, implementation_bug=1, too_slow=1)
    w, p = agent_world(tmp_path, [sql("SELECT 6 AS wrong_approach, 1 AS implementation_bug, 1 AS too_slow"),
                                  final(answer="Over 60 days: 6 wrong-approach sessions.", topics=[], gaps=[dp])])
    kw = {} if graders is None else {"graders": graders}
    return run("agent", "dev", predictor=p, settings=w.settings, root=root, results_dir=tmp_path / "results",
               judge_client=client, **kw)


def test_the_agent_suite_registers_the_answer_judge():
    from tutor.evals.runner import graders_for

    (j,) = [g for g in graders_for("agent") if g.name == "agent-answer-judge"]
    assert j.kind == "llm_judge" and j.version == "v2"   # pinned to v2 at T-068 (D-103)


def test_the_runner_hands_the_judge_the_case_findings(tmp_path):
    client = FakeJudgeClient()
    rec = _run(tmp_path, client, graders=[AgentAnswerJudge()])
    (row,) = rec["cases"]
    assert row["error"] is None, row["error"]
    v = client.calls[0]["variables"]
    assert FINDINGS["agent-dev-009.must.1"]["text"] in v["expected_findings"]
    assert {g["metric"]: g["value"] for g in row["grades"]} == {
        "answer_judge.themes": 1.0, "answer_judge.findings": 1.0, "answer_judge.prose": 1.0}
    assert row["judge_cost_usd"] == FakeJudgeClient.COST


def test_dw4_a_graded_run_reports_the_judge_as_uncalibrated(tmp_path):
    from tutor.evals.runner import summary_line

    rec = _run(tmp_path, FakeJudgeClient())
    assert rec["judge"]["name"] == "agent-answer-judge" and rec["judge"]["version"] == "v2"
    assert rec["judge"]["calibrated"] is False
    assert "agent-answer-judge-v2 (uncalibrated)" in summary_line(rec)
    assert rec["aggregates"]["errors"] == 0
