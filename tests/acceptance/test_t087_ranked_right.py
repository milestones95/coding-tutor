"""T-087: "ranked right", the computable half of `worst_first` (D-117 (4); evals/graders/agent_answer_rubric.md §5).
Tester-owned. No LLM calls.

T-083 found that `claims.order` (claims v3) already compared the claimed order with the reference ranking, ties
included. T-087 extends that comparison (the same `_tie_groups`) and closes four gaps:

1. Apply rule: "ranked right" (`claims.ranked_right`) applies only when the case carries a severity ranking: a
   `topic_ranking` reference, or an `expected.ranking_reference` block (shape of `topics_reference`) on any
   other case. Cases without a ranking get no ranked-right grade, so it never lifts an average. dev-v9: dev-016
   (a "which first" choice of two topics) gains a ranking reference by D-075's SQL; the human approved it
   2026-12-13 (rule 10, T-087 log).
2. A dropped top item scores 0, even when the items claimed are in order (the rubric's worst case).
3. Problem-list date order is not a severity ranking: it keeps its existing id, `claims.order`, unchanged, and
   is no longer emitted for topic rankings.
4. Display name: the repo has no display-name mechanism yet; T-088 maps `claims.ranked_right` -> "ranked right"
   and `claims.order` -> "date order" (the human, 2026-12-13).
5. The rubric's `worst_first` (§4.3) was widened the same day to any order the question asks for, so the judge's
   half and code's half apply to the same questions.

The grader version goes v3 -> v4 because its output changed (rule 7).

Each test hands the grader a made-up `FinalAnswer` for a real dev case (its frozen reference result) or for a
hand-made case, and checks the score worked out by hand.
"""

import json
import re
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_claims import AgentClaims  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

DEV = {json.loads(x)["case_id"]: json.loads(x) for x in (REPO / "evals/data/agent/dev/cases.jsonl").read_text().splitlines()}
WEAKEST, NOT_TOUCHED, SLOWEST, DP_OR_HEAPS = "agent-dev-001", "agent-dev-004", "agent-dev-007", "agent-dev-016"
RANKED = {WEAKEST, SLOWEST, DP_OR_HEAPS}     # dev-v9: the cases ranked right applies to
RUBRIC = REPO / "evals/graders/agent_answer_rubric.md"
RR, ORDER = "claims.ranked_right", "claims.order"


def case(cid, drop=(), **extra):
    e = {k: v for k, v in dict(DEV[cid]["expected"], **extra).items() if k not in drop}
    return SimpleNamespace(case_id=cid, expected=e, question=DEV[cid]["question"])


def topic(label, problems, solved, in_time, verdict=None, median=None):
    t = {"label": label, "problems": problems, "solved": solved, "passed_in_time": in_time, "verdict": verdict}
    if median is not None:
        t["median_min"] = median
    return t


def answer(**over):
    a = {"answer": "prose", "lookback_days": 60, "topics": [], "problems": [], "gaps": []}
    a.update(over)
    return {"answer": a, "stop_reason": "answered", "steps": 2}


def grade_list(c, out):
    return AgentClaims().grade(c, out, GradeContext())


def grades(c, out):
    return {g.metric: g.value for g in grade_list(c, out)}


# dev-001's frozen reference: binary_search 2/6, dynamic_programming 4/10, greedy 3/5 and stack 3/5 (tied at the
# cutoff). Rank groups: binary_search 0, dynamic_programming 1, greedy and stack 2.
BS, DPR, GREEDY, STACK = (topic("binary_search", 6, 6, 2, "struggle"), topic("dynamic_programming", 10, 4, 4, "struggle"),
                          topic("greedy", 5, 3, 3, "struggle"), topic("stack", 5, 3, 3, "struggle"))
NOT_TOUCHED_OK = [{"slug": "number-of-islands", "last_seen": "2026-08-19"},
                  {"slug": "rotting-oranges", "last_seen": "2026-08-22"},
                  {"slug": "shortest-path-in-binary-matrix", "last_seen": "2026-09-11"},
                  {"slug": "word-ladder", "last_seen": "2026-09-13"}]

# A hand-made ranking reference, used only to test the grader on a case with the dataset's own reference
# replaced. Rows follow D-075: rate ascending.
HAND_RANKING = {"reference_sql": "hand-made for a grader test",
                "reference_result": {"columns": ["label", "problems", "solved", "passed_in_time"],
                                     "rows": [["dynamic_programming", 10, 4, 4], ["heap", 6, 6, 6]]}}
HEAP = topic("heap", 6, 6, 6, "strength")


# ------------------------------------------------------------------ gap 1: when ranked right applies

def test_dw1_a_topic_ranking_case_gets_ranked_right():
    assert RR in grades(case(WEAKEST), answer(topics=[BS, DPR, GREEDY, STACK]))
    assert RR in grades(case(SLOWEST), answer(topics=[topic("binary_search", 6, 6, 2, median=37.4)]))


def test_dw1_exactly_the_three_ranking_dev_cases_carry_a_ranking():
    got = {c for c, v in DEV.items() if v["expected"]["check"] == "topic_ranking" or "ranking_reference" in v["expected"]}
    assert got == RANKED
    assert [c for c, v in DEV.items() if "ranking_reference" in v["expected"]] == [DP_OR_HEAPS]


@pytest.mark.parametrize("cid", sorted(set(DEV) - RANKED))
def test_dw1_no_other_dev_case_gets_ranked_right(cid):
    """No other dev case carries a ranking, so none gets the grade, whatever the answer lists, and none gets it
    on a run with no answer either."""
    every_topic = [BS, DPR, GREEDY, STACK, HEAP]
    assert RR not in grades(case(cid), answer(topics=every_topic, problems=NOT_TOUCHED_OK))
    assert RR not in grades(case(cid), {"answer": None, "stop_reason": "step_cap", "steps": 10})


def test_dw1_a_ranking_reference_switches_it_on_for_a_judgment_case():
    c = case(DP_OR_HEAPS, ranking_reference=HAND_RANKING)
    assert grades(c, answer(topics=[DPR, HEAP]))[RR] == 1.0
    assert grades(c, answer(topics=[HEAP, DPR]))[RR] == 0.0


def test_dw1_a_ranking_reference_leaves_the_other_metrics_alone():
    plain = grades(case(DP_OR_HEAPS, drop=("ranking_reference",)), answer(topics=[HEAP, DPR]))
    ranked = grades(case(DP_OR_HEAPS), answer(topics=[HEAP, DPR]))
    assert ranked.pop(RR) == 0.0
    assert ranked == plain


def test_dw1_an_empty_ranking_reference_does_not_apply():
    empty = {"reference_sql": "-", "reference_result": {"columns": ["label", "problems", "passed_in_time"], "rows": []}}
    assert RR not in grades(case(DP_OR_HEAPS, ranking_reference=empty), answer(topics=[DPR, HEAP]))


def test_dw1_no_answer_scores_zero_on_ranked_right():
    out = {"answer": None, "stop_reason": "step_cap", "steps": 10}
    assert grades(case(WEAKEST), out)[RR] == 0.0
    assert grades(case(DP_OR_HEAPS, ranking_reference=HAND_RANKING), out)[RR] == 0.0


# ------------------------------------------------------------------ dev-016's ranking reference (dev-v9)

def test_dev_016_ranking_reference_is_d075_on_the_fixture():
    """The frozen ranking reproduces on the fixture and is DP (4 of 10 in time) before heap (6 of 6)."""
    c = DEV[DP_OR_HEAPS]
    assert c["dataset_version"] == "dev-v9"
    rr = c["expected"]["ranking_reference"]
    con = sqlite3.connect(f"file:{REPO / 'evals/fixtures/progress.db'}?mode=ro", uri=True)
    try:
        cur = con.execute(rr["reference_sql"], c["expected"]["reference_params"])
        got = {"columns": [d[0] for d in cur.description], "rows": [list(r) for r in cur.fetchall()]}
    finally:
        con.close()
    assert got == rr["reference_result"]
    assert rr["reference_result"] == {"columns": ["label", "verdict", "problems", "solved", "passed_in_time"],
                                      "rows": [["dynamic_programming", "struggle", 10, 4, 4],
                                               ["heap", "strength", 6, 6, 6]]}
    assert "RANK() OVER" in rr["reference_sql"] and "min_problems" in rr["reference_sql"]


def test_dev_016_other_expectations_are_unchanged_by_the_ranking():
    e = DEV[DP_OR_HEAPS]["expected"]
    assert e["check"] == "topic_counts" and "topics_reference" not in e
    assert [r[0] for r in e["reference_result"]["rows"]] == ["dynamic_programming", "heap"]


def test_dev_016_dp_first_is_ranked_right_and_heap_first_is_not():
    assert grades(case(DP_OR_HEAPS), answer(topics=[DPR, HEAP]))[RR] == 1.0
    assert grades(case(DP_OR_HEAPS), answer(topics=[HEAP, DPR]))[RR] == 0.0
    assert grades(case(DP_OR_HEAPS), answer(topics=[HEAP]))[RR] == 0.0          # the top item dropped


# ------------------------------------------------------------------ the rubric's half applies to the same questions

def _order_words() -> list[str]:
    body = RUBRIC.read_text().split("### 4.3 worst_first", 1)[1].split("\n## ", 1)[0]
    applies = body.split("**Applies only**", 1)[1].split("**N/A**", 1)[0]
    return [w.lower() for w in re.findall(r'"([^"]+)"', applies)]


def _asks_for_an_order(question: str) -> bool:
    q = question.lower()
    words = _order_words()
    listed = any(re.search(r"\b" + re.escape(w.replace(" n", "")) + r"\b", q) for w in words)
    choice = " or " in q and bool(re.search(r"\b(should i|which)\b", q))   # "a choice of which ... first"
    return listed or choice


def test_the_rubric_records_the_widening():
    text = RUBRIC.read_text()
    assert "§4.3 widened 2026-12-13 (the human, T-087)" in text.split("---", 1)[0]


@pytest.mark.parametrize("question", [
    "Which topic takes me longest to solve?", "What is my slowest topic?", "What are my two weakest topics?",
    "List the problems I haven't seen, oldest first.", "Which of topic A or topic B should I work on first?",
])
def test_the_rubric_order_words_cover_invented_order_questions(question):
    """Generic phrasings (rule 9: none is a dataset question) that ask for an order are covered by §4.3."""
    assert _asks_for_an_order(question)


@pytest.mark.parametrize("question", ["How am I doing on topic A?", "What do I keep missing?",
                                      "Am I ready for topic A questions in an interview?"])
def test_the_rubric_order_words_leave_out_questions_with_no_order(question):
    assert not _asks_for_an_order(question)


@pytest.mark.parametrize("cid", sorted(RANKED))
def test_every_case_ranked_right_applies_to_asks_for_an_order(cid):
    assert _asks_for_an_order(DEV[cid]["question"]), cid


# ------------------------------------------------------------------ the comparison (reused from claims.order)

def test_a_perfect_ranking_is_ranked_right():
    assert grades(case(WEAKEST), answer(topics=[BS, DPR, GREEDY, STACK]))[RR] == 1.0


def test_tied_items_may_come_in_either_order():
    assert grades(case(WEAKEST), answer(topics=[BS, DPR, STACK, GREEDY]))[RR] == 1.0


def test_untied_items_out_of_order_fail():
    g = grade_list(case(WEAKEST), answer(topics=[BS, GREEDY, DPR, STACK]))
    (rr,) = [x for x in g if x.metric == RR]
    assert rr.value == 0.0 and "claimed order" in rr.detail


def test_a_dropped_lower_item_is_recall_not_order():
    g = grades(case(WEAKEST), answer(topics=[BS, DPR, GREEDY]))       # stack, tied at the cutoff, dropped
    assert g[RR] == 1.0 and g["claims.recall"] == 0.75


# ------------------------------------------------------------------ gap 2: a dropped top item

def test_dw2_a_dropped_top_item_fails_even_when_the_rest_are_in_order():
    g = grade_list(case(WEAKEST), answer(topics=[DPR, GREEDY, STACK]))
    by = {x.metric: x for x in g}
    assert by[RR].value == 0.0
    assert "top item missing" in by[RR].detail and "binary_search" in by[RR].detail
    assert by["claims.recall"].value == 0.75                          # recall still counts the miss as before


def test_dw2_a_single_ranked_item_left_out_fails():
    assert grades(case(SLOWEST), answer(topics=[topic("dynamic_programming", 10, 4, 4)]))[RR] == 0.0
    assert grades(case(SLOWEST), answer(topics=[]))[RR] == 0.0


def test_dw2_no_reference_item_claimed_at_all_fails():
    """claims v3 gave no order grade when nothing matched; a ranking answer that names none of the ranking now
    scores 0 on ranked right."""
    assert grades(case(WEAKEST), answer(topics=[]))[RR] == 0.0


def test_dw2_with_a_tie_at_the_top_either_tied_item_may_lead():
    tied_top = {"reference_sql": "-",
                "reference_result": {"columns": ["label", "problems", "solved", "passed_in_time"],
                                     "rows": [["greedy", 5, 3, 3], ["stack", 5, 3, 3], ["dynamic_programming", 10, 4, 4]]}}
    c = case(DP_OR_HEAPS, ranking_reference=tied_top)      # the dataset's own ranking replaced
    assert grades(c, answer(topics=[STACK, DPR]))[RR] == 1.0
    assert grades(c, answer(topics=[GREEDY, STACK, DPR]))[RR] == 1.0
    assert grades(c, answer(topics=[DPR]))[RR] == 0.0


def test_dw2_a_top_item_after_a_lower_one_fails():
    assert grades(case(WEAKEST), answer(topics=[DPR, BS, GREEDY, STACK]))[RR] == 0.0


# ------------------------------------------------------------------ gap 3: problem-list date order

def test_dw3_a_problem_list_keeps_claims_order_and_gets_no_ranked_right():
    g = grades(case(NOT_TOUCHED), answer(problems=NOT_TOUCHED_OK))
    assert g == {"claims.precision": 1.0, "claims.recall": 1.0, ORDER: 1.0}
    assert grades(case(NOT_TOUCHED), answer(problems=list(reversed(NOT_TOUCHED_OK))))[ORDER] == 0.0


def test_dw3_problem_list_order_keeps_its_v3_behaviour_on_a_dropped_first_item():
    """Date order is unchanged: dropping the oldest problem is recall's job, not order's."""
    g = grades(case(NOT_TOUCHED), answer(problems=NOT_TOUCHED_OK[1:]))
    assert g[ORDER] == 1.0 and g["claims.recall"] == 0.75


def test_dw3_a_topic_ranking_no_longer_emits_claims_order():
    for cid in (WEAKEST, SLOWEST):
        assert ORDER not in grades(case(cid), answer(topics=[BS, DPR, GREEDY, STACK]))


# ------------------------------------------------------------------ version and display name

def test_the_grader_is_claims_v4():
    assert AgentClaims.name == "claims" and AgentClaims.version == "v4"


def test_the_grader_docstring_names_ranked_right_and_its_apply_rule():
    doc = (REPO / "evals/graders/agent_claims.py").read_text()
    assert "claims.ranked_right" in doc and '"ranked right"' in doc
    assert "ranking_reference" in doc and "top item" in doc
