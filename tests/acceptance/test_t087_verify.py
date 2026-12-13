"""T-087 fresh verification (`/test run`, a tester who did not write the grader, its tests or dev-v9).
Tester-owned. No LLM calls. Reads only the dev split, the fixture and git history of the dev split.

Adds the checks `test_t087_ranked_right.py` does not make:
- dev-016's `ranking_reference` reproduced from the fixture with SQL written here, independently of
  `build_agent_cases.ranking_among` (D-075: ≥ min_problems problems, pass rate within time ascending,
  latest scorable attempt per problem in the lookback);
- dev-001's frozen ranking reproduced the same way (cutoff of three with ties at the cutoff included);
- rule 10: dev-v9 differs from dev-v8 (commit 747146a) only by `dataset_version` and dev-016's
  `expected.ranking_reference`;
- edge cases of `claims.ranked_right`: one claimed item that is the top, all tied top items in reverse order, an
  out-of-reference topic on a strict ranking (ignored by ranked right, failed by precision), an empty claim and no
  answer on dev-016;
- agreement between the rubric's §4.3 order words and the cases code grades for ranked right.
"""

import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_claims import AgentClaims  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

DEV_PATH = "evals/data/agent/dev/cases.jsonl"
DEV = {json.loads(x)["case_id"]: json.loads(x) for x in (REPO / DEV_PATH).read_text().splitlines()}
FIXTURE = REPO / "evals/fixtures/progress.db"
RUBRIC = REPO / "evals/graders/agent_answer_rubric.md"
RR = "claims.ranked_right"
DEV_V8_COMMIT = "747146a"

# Written for this verification; not shared with the build script. One row per topic: problems counted (latest
# scorable attempt per problem whose date is in the lookback), solved, passed within time.
MY_TOPIC_STATS = """
SELECT pt.label,
       COUNT(*)               AS problems,
       SUM(ca.solved)         AS solved,
       SUM(ca.passed_in_time) AS passed_in_time
FROM counted_attempts ca
JOIN problem_topics pt ON pt.slug = ca.slug
WHERE ca.is_latest = 1
  AND ca.status <> 'unknown'
  AND ca.attempted_date_local >= date(:today, :back)
  AND ca.attempted_date_local <= :today
GROUP BY pt.label
"""


def _my_ranking(today: str, lookback: int, labels=None) -> list[tuple]:
    con = sqlite3.connect(f"file:{FIXTURE}?mode=ro", uri=True)
    try:
        min_problems = con.execute("SELECT value FROM scoring_rules WHERE key = 'min_problems'").fetchone()[0]
        rows = con.execute(MY_TOPIC_STATS, {"today": today, "back": f"-{lookback} days"}).fetchall()
    finally:
        con.close()
    rows = [r for r in rows if r[1] >= min_problems and (labels is None or r[0] in labels)]
    return sorted(rows, key=lambda r: (r[3] / r[1], r[0]))


def _rows(ref: dict) -> list[tuple]:
    cols = ref["reference_result"]["columns"]
    return [tuple(dict(zip(cols, r))[c] for c in ("label", "problems", "solved", "passed_in_time"))
            for r in ref["reference_result"]["rows"]]


# ------------------------------------------------------------------ dev-016 and dev-001 reproduced independently

def test_dev_016_ranking_reference_matches_independent_sql():
    e = DEV["agent-dev-016"]["expected"]
    p = e["reference_params"]
    mine = _my_ranking(p["today"], p["lookback_days"], {"dynamic_programming", "heap"})
    assert mine == [("dynamic_programming", 10, 4, 4), ("heap", 6, 6, 6)]
    assert _rows(e["ranking_reference"]) == mine


def test_dev_016_ranking_has_no_tie_so_the_top_item_is_unambiguous():
    rows = _rows(DEV["agent-dev-016"]["expected"]["ranking_reference"])
    assert rows[0][3] / rows[0][1] < rows[1][3] / rows[1][1]


def test_dev_001_weakest_three_with_ties_matches_independent_sql():
    e = DEV["agent-dev-001"]["expected"]
    p = e["reference_params"]
    ranked = _my_ranking(p["today"], p["lookback_days"])
    cutoff_rate = ranked[2][3] / ranked[2][1]
    mine = [r for r in ranked if r[3] / r[1] <= cutoff_rate]          # every topic tied at the cutoff (D-075)
    assert [(r[0], r[1], r[2], r[3]) for r in mine] == _rows(e)


# ------------------------------------------------------------------ rule 10: what dev-v9 changed

def _dev_v8() -> dict:
    if shutil.which("git") is None:
        pytest.skip("git not available")
    out = subprocess.run(["git", "show", f"{DEV_V8_COMMIT}:{DEV_PATH}"], cwd=REPO, capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip(f"commit {DEV_V8_COMMIT} not available")
    return {json.loads(x)["case_id"]: json.loads(x) for x in out.stdout.splitlines()}


def test_dev_v9_changes_only_the_version_and_dev_016_ranking_reference():
    old = _dev_v8()
    assert set(old) == set(DEV)
    for cid, new in DEV.items():
        before = json.loads(json.dumps(old[cid]))
        after = json.loads(json.dumps(new))
        assert before.pop("dataset_version") == "dev-v8" and after.pop("dataset_version") == "dev-v9"
        if cid == "agent-dev-016":
            assert "ranking_reference" not in before["expected"]
            after["expected"].pop("ranking_reference")
        assert before == after, cid


def test_the_human_approval_and_reason_are_logged():
    text = (REPO / "docs/tracker.md").read_text()
    section = text.split("### T-087 · ", 1)[1].split("\n### ", 1)[0]
    assert "the human decided" in section
    assert "rule 10" in section and "reason: the human approved 2026-12-13" in section


# ------------------------------------------------------------------ edge cases of ranked right

def _case(cid, **extra):
    e = dict(DEV[cid]["expected"], **extra)
    return SimpleNamespace(case_id=cid, expected=e, question=DEV[cid]["question"])


def _topic(label, problems, solved, in_time, verdict=None):
    return {"label": label, "problems": problems, "solved": solved, "passed_in_time": in_time, "verdict": verdict}


def _answer(topics):
    return {"answer": {"answer": "prose", "lookback_days": 60, "topics": topics, "problems": [], "gaps": []},
            "stop_reason": "answered", "steps": 2}


def _grades(c, out):
    return {g.metric: g.value for g in AgentClaims().grade(c, out, GradeContext())}


DP = _topic("dynamic_programming", 10, 4, 4, "struggle")
HEAP = _topic("heap", 6, 6, 6, "strength")
BS = _topic("binary_search", 6, 6, 2, "struggle")


def test_one_claimed_item_that_is_the_top_is_ranked_right():
    """Rubric §4.3: with one ranked item the score is 0 or 3; the one item being the top is the 3."""
    assert _grades(_case("agent-dev-016"), _answer([DP]))[RR] == 1.0
    assert _grades(_case("agent-dev-016"), _answer([HEAP]))[RR] == 0.0


def test_dev_016_both_orders():
    assert _grades(_case("agent-dev-016"), _answer([DP, HEAP]))[RR] == 1.0
    assert _grades(_case("agent-dev-016"), _answer([HEAP, DP]))[RR] == 0.0


def test_all_tied_top_items_in_reverse_order_pass():
    tied = {"reference_sql": "-", "reference_result": {
        "columns": ["label", "problems", "solved", "passed_in_time"],
        "rows": [["greedy", 5, 3, 3], ["stack", 5, 3, 3], ["dynamic_programming", 10, 4, 4]]}}
    c = _case("agent-dev-016", ranking_reference=tied)
    stack, greedy = _topic("stack", 5, 3, 3), _topic("greedy", 5, 3, 3)
    assert _grades(c, _answer([stack, greedy, DP]))[RR] == 1.0
    assert _grades(c, _answer([stack, DP, greedy]))[RR] == 0.0          # a top-tied item after a lower one


def test_an_out_of_reference_topic_on_a_strict_ranking_is_precision_not_ranked_right():
    """dev-001 is a strict ranking: an extra topic is wrong (precision), not a ranking error."""
    heap = _topic("heap", 6, 6, 6, "strength")
    g = _grades(_case("agent-dev-001"), _answer([heap, BS, DP]))
    assert g[RR] == 1.0 and g["claims.precision"] < 1.0


def test_an_empty_claim_and_no_answer_score_zero_on_dev_016():
    assert _grades(_case("agent-dev-016"), _answer([]))[RR] == 0.0
    no = AgentClaims().grade(_case("agent-dev-016"), {"answer": None, "stop_reason": "step_cap"}, GradeContext())
    assert {g.metric: g.value for g in no}[RR] == 0.0


def test_dev_016_ranking_reference_adds_only_ranked_right():
    """The judgment case keeps its other claims metrics: the ranking block adds one metric and nothing else."""
    with_rr = set(_grades(_case("agent-dev-016"), _answer([DP, HEAP])))
    e = {k: v for k, v in DEV["agent-dev-016"]["expected"].items() if k != "ranking_reference"}
    without = set(_grades(SimpleNamespace(case_id="x", expected=e, question=""), _answer([DP, HEAP])))
    assert with_rr - without == {RR} and without <= with_rr


# ------------------------------------------------------------------ rubric §4.3 words vs the cases code ranks

def _order_words() -> list[str]:
    section = RUBRIC.read_text().split("### 4.3 worst_first", 1)[1].split("\n---", 1)[0]
    para = section.split("**Applies only**", 1)[1].split("**N/A**", 1)[0]
    return [w.lower() for w in re.findall(r'"([^"]+)"', para)]


def _asks_for_a_severity_or_time_ranking(q: str) -> bool:
    q = q.lower()
    words = [w for w in _order_words() if w not in ("oldest first", "most recent")]   # date order is claims.order
    hit = any(re.search(r"\b" + re.escape(w.replace(" n", "")) + r"\b", q) for w in words)
    choice = " or " in q and bool(re.search(r"\b(should i|which)\b", q))
    return hit or choice


def test_the_rubric_lists_the_order_words_this_check_reads():
    words = _order_words()
    for w in ("weakest", "slowest", "longest", "which first", "oldest first"):
        assert w in words


@pytest.mark.parametrize("cid", sorted(DEV))
def test_ranked_right_applies_exactly_where_the_rubric_says_a_ranking_is_asked_for(cid):
    g = _grades(_case(cid), {"answer": None, "stop_reason": "step_cap"})      # every metric that applies
    assert (RR in g) == _asks_for_a_severity_or_time_ranking(DEV[cid]["question"]), cid
