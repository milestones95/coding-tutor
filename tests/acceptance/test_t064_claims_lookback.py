"""T-064: the `claims` and `lookback` graders, graded (architecture §17.7; D-091, D-093, D-096). Tester-owned.

Each test hands a grader a made-up `FinalAnswer` for a real dev case (its frozen reference result) and checks the
score worked out by hand. Done-when 3's three named cases: one invented item, one missed tie, and a correct answer
in a different order.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_claims import AgentClaims  # noqa: E402
from evals.graders.agent_lookback import AgentLookback  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

DEV = {json.loads(x)["case_id"]: json.loads(x) for x in (REPO / "evals/data/agent/dev/cases.jsonl").read_text().splitlines()}
WEAKEST, TOO_FEW, NOT_PRACTICED, NOT_TOUCHED = "agent-dev-001", "agent-dev-002", "agent-dev-003", "agent-dev-004"
STACK, BINARY, SLOWEST, LAST_30 = "agent-dev-005", "agent-dev-006", "agent-dev-007", "agent-dev-008"
DP_GAPS, ALL_GAPS, HEAP_LATELY, GRAPHS = "agent-dev-009", "agent-dev-010", "agent-dev-012", "agent-dev-014"
ZERO = {"wrong_approach": 0, "implementation_bug": 0, "too_slow": 0, "did_not_finish": 0, "over_time": 0}


def case(cid):
    c = DEV[cid]
    return SimpleNamespace(case_id=cid, expected=c["expected"], question=c["question"])


def topic(label, problems, solved, in_time, verdict=None, median=None):
    t = {"label": label, "problems": problems, "solved": solved, "passed_in_time": in_time, "verdict": verdict}
    if median is not None:
        t["median_min"] = median
    return t


def ref_topics(cid):
    """The reference rows as topic claims: a perfect answer."""
    e = DEV[cid]["expected"]["reference_result"]
    return [topic(**{"label": r["label"], "problems": r.get("problems", 0), "solved": r.get("solved", 0),
                     "in_time": r.get("passed_in_time", 0), "verdict": r.get("verdict")})
            for r in (dict(zip(e["columns"], row)) for row in e["rows"])]


def answer(**over):
    a = {"answer": "prose", "lookback_days": 60, "topics": [], "problems": [], "gaps": []}
    a.update(over)
    return {"answer": a, "stop_reason": "answered", "steps": 2}


def grades(cid, out, grader=None):
    return {g.metric: g.value for g in (grader or AgentClaims()).grade(case(cid), out, GradeContext())}


WEAKEST_OK = [topic("binary_search", 6, 6, 2, "struggle"), topic("dynamic_programming", 10, 4, 4, "struggle"),
              topic("greedy", 5, 3, 3, "struggle"), topic("stack", 5, 3, 3, "struggle")]


# ------------------------------------------------------------------ ranking (strict)

# T-087 (claims v4): a topic ranking's order is graded as `claims.ranked_right`; `claims.order` is now the
# problem-list date order only. The expectations below are unchanged apart from that metric id.

def test_a_perfect_ranking_scores_one_everywhere():
    assert grades(WEAKEST, answer(topics=WEAKEST_OK)) == {
        "claims.precision": 1.0, "claims.recall": 1.0, "claims.counts_exact": 1.0, "claims.ranked_right": 1.0}


def test_dw3_a_missed_tie_lowers_recall_only():
    g = grades(WEAKEST, answer(topics=WEAKEST_OK[:3]))       # stack, tied 3rd, left out
    assert g == {"claims.precision": 1.0, "claims.recall": 0.75, "claims.counts_exact": 1.0,
                 "claims.ranked_right": 1.0}


def test_dw3_an_invented_item_lowers_precision():
    invented = topic("sorting", 5, 5, 5, "strength")           # sorting has no problems in the fixture
    g = grades(WEAKEST, answer(topics=WEAKEST_OK + [invented]))
    assert g["claims.precision"] == pytest.approx(4 / 5) and g["claims.recall"] == 1.0


def test_a_true_but_unasked_topic_in_a_ranking_still_counts_against_precision():
    extra = topic("hash_map", 5, 4, 4, "strength")            # true in the fixture, but not one of the weakest
    assert grades(WEAKEST, answer(topics=WEAKEST_OK + [extra]))["claims.precision"] == pytest.approx(4 / 5)


def test_a_wrong_count_lowers_precision_and_counts_exact():
    wrong = WEAKEST_OK[:2] + [topic("greedy", 5, 3, 2, "struggle")] + WEAKEST_OK[3:]
    g = grades(WEAKEST, answer(topics=wrong))
    assert g["claims.precision"] == 0.75 and g["claims.counts_exact"] == 0.75 and g["claims.recall"] == 1.0


def test_tied_topics_may_come_in_either_order():
    swapped = WEAKEST_OK[:2] + [WEAKEST_OK[3], WEAKEST_OK[2]]  # stack before greedy: both 3 / 5
    assert grades(WEAKEST, answer(topics=swapped))["claims.ranked_right"] == 1.0


def test_untied_topics_out_of_order_fail_order():
    swapped = [WEAKEST_OK[1], WEAKEST_OK[0]] + WEAKEST_OK[2:]  # DP (40%) before binary search (33%)
    g = grades(WEAKEST, answer(topics=swapped))
    assert g["claims.ranked_right"] == 0.0 and g["claims.precision"] == 1.0


def test_median_minutes_match_when_they_round_to_the_reference():
    assert grades(SLOWEST, answer(topics=[topic("binary_search", 6, 6, 2, median=37.35)]))["claims.counts_exact"] == 1.0
    g = grades(SLOWEST, answer(topics=[topic("binary_search", 6, 6, 2, median=37.3)]))
    assert g["claims.counts_exact"] == 0.0 and g["claims.precision"] == 0.0


def test_a_median_is_over_the_solved_problems_only():
    """D-097 (the human): stack's solved problems took 9.2, 17.2, 19.7 → 17.2. Its 2 failed ones (24.1, 52.4)
    show in the pass rate, not the median, so the all-problems median 19.7 is not true."""
    assert grades(STACK, answer(topics=[topic("stack", 5, 3, 3, "struggle", median=17.2)]))["claims.precision"] == 1.0
    all_problems = grades(STACK, answer(topics=[topic("stack", 5, 3, 3, "struggle", median=19.7)]))
    assert all_problems["claims.precision"] == 0.0 and all_problems["claims.counts_exact"] == 1.0


# ------------------------------------------------------------------ sets and counts (true extras allowed)

def test_dw3_a_correct_set_in_a_different_order_scores_one_and_has_no_order_grade():
    g = grades(NOT_PRACTICED, answer(topics=list(reversed(ref_topics(NOT_PRACTICED)))))
    assert g == {"claims.precision": 1.0, "claims.recall": 1.0, "claims.verdicts_exact": 1.0}


def test_a_true_extra_topic_in_a_set_answer_is_fine():
    extra = topic("trie", 3, 3, 3, "needs_more_reps")
    g = grades(NOT_PRACTICED, answer(topics=ref_topics(NOT_PRACTICED) + [extra]))
    assert g["claims.precision"] == 1.0


def test_a_false_extra_topic_lowers_precision():
    wrong = topic("trie", 3, 3, 3, "not_practiced")           # trie was practiced: the verdict is false
    g = grades(NOT_PRACTICED, answer(topics=ref_topics(NOT_PRACTICED) + [wrong]))
    assert g["claims.precision"] == pytest.approx(12 / 13)


def test_too_few_to_judge_needs_both_readings_with_their_own_verdicts():
    """D-096: "not enough problems to judge" covers 0 problems and 1–4."""
    assert grades(TOO_FEW, answer(topics=ref_topics(TOO_FEW)))["claims.recall"] == 1.0
    g = grades(TOO_FEW, answer(topics=[topic("trie", 3, 3, 3, "needs_more_reps")]))
    assert g["claims.recall"] == pytest.approx(1 / 13)
    lumped = [{**t, "verdict": "needs_more_reps"} for t in ref_topics(TOO_FEW)]   # every topic called "needs reps"
    assert grades(TOO_FEW, answer(topics=lumped))["claims.verdicts_exact"] == pytest.approx(1 / 13)


def test_a_missing_verdict_is_wrong_where_the_question_asks_for_one():
    g = grades(BINARY, answer(topics=[topic("binary_search", 6, 6, 2, None)]))
    assert g["claims.verdicts_exact"] == 0.0 and g["claims.counts_exact"] == 1.0 and g["claims.precision"] == 1.0


def test_a_counts_answer_over_30_days_uses_that_window_for_truth():
    g = grades(LAST_30, answer(lookback_days=30, topics=ref_topics(LAST_30)))
    assert g == {"claims.precision": 1.0, "claims.recall": 1.0, "claims.counts_exact": 1.0,
                 "claims.verdicts_exact": 1.0}
    sixty_day_counts = [topic("two_pointers", 10, 10, 10, "strength")]    # true for 60 days, not for 30
    assert grades(LAST_30, answer(topics=sixty_day_counts))["claims.precision"] == 0.0


def test_graphs_need_every_graph_topic():
    """D-096: "graph questions" means bfs, dfs_backtracking, graph_topological_sort and union_find."""
    assert grades(GRAPHS, answer(topics=ref_topics(GRAPHS)))["claims.recall"] == 1.0
    assert grades(GRAPHS, answer(topics=[topic("bfs", 0, 0, 0, "not_practiced")]))["claims.recall"] == 0.25


# ------------------------------------------------------------------ problem lists (strict)

NOT_TOUCHED_OK = [{"slug": "number-of-islands", "last_seen": "2026-08-19"},
                  {"slug": "rotting-oranges", "last_seen": "2026-08-22"},
                  {"slug": "shortest-path-in-binary-matrix", "last_seen": "2026-09-11"},
                  {"slug": "word-ladder", "last_seen": "2026-09-13"}]


def test_a_problem_list_has_precision_recall_and_order_only():
    assert grades(NOT_TOUCHED, answer(problems=NOT_TOUCHED_OK)) == {
        "claims.precision": 1.0, "claims.recall": 1.0, "claims.order": 1.0}


def test_a_problem_list_newest_first_fails_order():
    assert grades(NOT_TOUCHED, answer(problems=list(reversed(NOT_TOUCHED_OK))))["claims.order"] == 0.0


def test_a_wrong_last_seen_and_a_true_but_recent_extra_both_lower_precision():
    wrong_date = [{**NOT_TOUCHED_OK[0], "last_seen": "2026-08-20"}] + NOT_TOUCHED_OK[1:]
    assert grades(NOT_TOUCHED, answer(problems=wrong_date))["claims.precision"] == 0.75
    recent = NOT_TOUCHED_OK + [{"slug": "gas-station", "last_seen": "2026-10-07"}]   # true date, but 55 days
    assert grades(NOT_TOUCHED, answer(problems=recent))["claims.precision"] == pytest.approx(4 / 5)


# ------------------------------------------------------------------ gaps

def gap(label, **counts):
    return {"label": label, "failure_types": {**ZERO, **counts},
            "themes": [{"theme": "t", "session_ids": ["a", "b"]}]}


DP_GAP = gap("dynamic_programming", wrong_approach=6, implementation_bug=1, too_slow=1)
BS_GAP = gap("binary_search", over_time=4)


def test_keep_missing_requires_every_recurring_topic():
    """The human: "it should return multiple topics if there are multiple topics the user keeps missing"."""
    assert grades(ALL_GAPS, answer(gaps=[DP_GAP, BS_GAP])) == {
        "claims.precision": 1.0, "claims.recall": 1.0, "claims.counts_exact": 1.0}
    assert grades(ALL_GAPS, answer(gaps=[DP_GAP]))["claims.recall"] == 0.5


def test_a_one_off_topic_with_true_counts_is_not_required_and_not_penalised():
    g = grades(ALL_GAPS, answer(gaps=[DP_GAP, BS_GAP, gap("greedy", wrong_approach=1, implementation_bug=1)]))
    assert g["claims.precision"] == 1.0 and g["claims.recall"] == 1.0


def test_wrong_gap_counts_lower_counts_exact_and_precision():
    g = grades(DP_GAPS, answer(gaps=[gap("dynamic_programming", wrong_approach=4, implementation_bug=1, too_slow=1)]))
    assert g == {"claims.precision": 0.0, "claims.recall": 1.0, "claims.counts_exact": 0.0}


def test_nothing_recurring_lately_means_no_recall_grade():
    """J5: the heap theme recurs only in May, outside the 60 days, so 'no gaps' is complete."""
    g = grades(HEAP_LATELY, answer(topics=[topic("heap", 6, 6, 6, "strength")]))
    # T-074 (D-109): dev-012's verdict is now code-checked too (topics_reference)
    assert g == {"claims.precision": 1.0, "claims.topic_recall": 1.0, "claims.topic_verdicts_exact": 1.0}


def test_all_time_gaps_require_the_old_theme(tmp_path):
    from evals.build.build_agent_cases import gaps as gaps_sql

    e = {"kind": "judgment", "check": "gaps", "expected_lookback_days": None,
         "reference_params": {"today": "2026-12-01", "lookback_days": None},
         "reference_result": {"columns": ["label", *ZERO], "rows": [["heap", 0, 4, 1, 0, 0]]},
         "reference_sql": gaps_sql("label = 'heap'", all_time=True), "expected_findings": [], "forbidden_findings": []}
    c = SimpleNamespace(case_id="hand-made", expected=e, question="all time heap")
    got = {g.metric: g.value for g in AgentClaims().grade(c, answer(lookback_days=None, gaps=[]), GradeContext())}
    assert got == {"claims.recall": 0.0}
    got = {g.metric: g.value for g in AgentClaims().grade(
        c, answer(lookback_days=None, gaps=[gap("heap", implementation_bug=4, too_slow=1)]), GradeContext())}
    assert got == {"claims.precision": 1.0, "claims.recall": 1.0, "claims.counts_exact": 1.0}


# ------------------------------------------------------------------ no answer; lookback

@pytest.mark.parametrize("cid, metrics", [
    (WEAKEST, {"claims.precision", "claims.recall", "claims.counts_exact", "claims.ranked_right"}),   # T-087
    (NOT_TOUCHED, {"claims.precision", "claims.recall", "claims.order"}),
    (HEAP_LATELY, {"claims.precision", "claims.topic_recall", "claims.topic_verdicts_exact"}),   # T-074
])
def test_no_answer_scores_zero_on_every_metric_that_applies(cid, metrics):
    out = {"answer": None, "stop_reason": "step_cap", "steps": 10}
    assert grades(cid, out) == dict.fromkeys(metrics, 0.0)


@pytest.mark.parametrize("cid, used, value", [
    (WEAKEST, 60, 1.0), (WEAKEST, 30, 0.0), (LAST_30, 30, 1.0), (LAST_30, 60, 0.0), (WEAKEST, None, 0.0)])
def test_lookback_is_exact(cid, used, value):
    assert grades(cid, answer(lookback_days=used), AgentLookback()) == {"lookback.exact": value}


def test_lookback_all_time_is_none():
    c = SimpleNamespace(case_id="x", expected={"expected_lookback_days": None})
    assert [g.value for g in AgentLookback().grade(c, answer(lookback_days=None), GradeContext())] == [1.0]
    assert [g.value for g in AgentLookback().grade(c, answer(lookback_days=60), GradeContext())] == [0.0]
    assert [g.value for g in AgentLookback().grade(c, {"answer": None}, GradeContext())] == [0.0]


# ------------------------------------------------------------------ wiring (the builder's part)

def test_the_agent_suite_runs_both_graders():
    from tutor.evals.runner import graders_for

    names = [g.name for g in graders_for("agent")]
    assert names[:2] == ["claims", "lookback"]


def test_a_scripted_run_on_a_real_dev_case_is_graded_with_no_grader_errors(tmp_path):
    """End to end through the suite's own graders (graders=None): the grades appear and no row errors."""
    sys.path.insert(0, str(REPO / "tests"))
    from _agent_harness import final, sql
    from _agent_suite import FakeJudgeClient, agent_world, write_root
    from tutor.evals.runner import run

    root = write_root(tmp_path, [DEV[WEAKEST]])
    w, p = agent_world(tmp_path, [sql("SELECT COUNT(*) AS n FROM problems"), final(topics=WEAKEST_OK, gaps=[])])
    rec = run("agent", "dev", predictor=p, settings=w.settings, root=root, results_dir=tmp_path / "results",
              judge_client=FakeJudgeClient())   # T-067 registers the answer judge: no network in tests
    (row,) = rec["cases"]
    assert row["error"] is None and rec["aggregates"]["errors"] == 0
    got = {g["metric"]: g["value"] for g in row["grades"]}
    mine = {m: v for m, v in got.items() if m.startswith(("claims.", "lookback."))}   # T-065 adds other graders
    assert mine == {"claims.precision": 1.0, "claims.recall": 1.0, "claims.counts_exact": 1.0,
                    "claims.ranked_right": 1.0,
                    "lookback.exact": 1.0}
