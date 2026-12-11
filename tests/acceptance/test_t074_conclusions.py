"""T-074: computable judgment conclusions graded by code (D-109). Tester-owned.

Two judgment cases carry a second reference (`expected.topics_reference`): the topic and the verdict the fixture
computes ("binary search is a weakness", "heap is a strength"). `claims` v3 grades it, so the conclusion is checked
exactly instead of by the judge reading a sentence. Findings a code check covers were removed (dev-v6); the rest
are mistake themes, which need reading session text. Scores here are worked out by hand.

Done when 1: the new metrics; a wrong verdict fails (precision and the new metric); a missing one fails recall.
Done when 2: dev-v6's findings are only theme / decoy findings; nothing was added; the test split is unchanged.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_claims import AgentClaims  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

DEV = {json.loads(x)["case_id"]: json.loads(x) for x in (REPO / "evals/data/agent/dev/cases.jsonl").read_text().splitlines()}
FINDINGS = json.loads((REPO / "evals/data/agent/dev/findings.json").read_text())
BS_SLOW, HEAP_LATELY, NOT_READY, GRAPHS = "agent-dev-011", "agent-dev-012", "agent-dev-013", "agent-dev-014"
ZERO = {"wrong_approach": 0, "implementation_bug": 0, "too_slow": 0, "did_not_finish": 0, "over_time": 0}
BS_GAP = {"label": "binary_search", "failure_types": {**ZERO, "over_time": 4}, "themes": []}


def grades(cid, **answer):
    a = {"answer": "prose", "lookback_days": 60, "topics": [], "problems": [], "gaps": [], **answer}
    c = DEV[cid]
    out = AgentClaims().grade(SimpleNamespace(case_id=cid, expected=c["expected"], question=c["question"]),
                              {"answer": a, "stop_reason": "answered", "steps": 2}, GradeContext())
    return {g.metric: g.value for g in out}


def topic(label, problems, solved, in_time, verdict):
    return {"label": label, "problems": problems, "solved": solved, "passed_in_time": in_time, "verdict": verdict}


# ================================================================== Done when 1: the code checks

def test_dw1_the_two_cases_carry_a_topics_reference_computed_from_the_fixture():
    bs = DEV[BS_SLOW]["expected"]["topics_reference"]["reference_result"]
    heap = DEV[HEAP_LATELY]["expected"]["topics_reference"]["reference_result"]
    assert bs["rows"] == [["binary_search", "struggle", 6, 6, 2]]
    assert heap["rows"] == [["heap", "strength", 6, 6, 6]]
    assert "topics_reference" in DEV[BS_SLOW]["expected"] and DEV[BS_SLOW]["dataset_version"] == "dev-v6"


def test_dw1_the_right_verdict_passes():
    g = grades(BS_SLOW, topics=[topic("binary_search", 6, 6, 2, "struggle")], gaps=[BS_GAP])
    assert (g["claims.topic_recall"], g["claims.topic_verdicts_exact"], g["claims.precision"]) == (1.0, 1.0, 1.0)


def test_dw1_a_wrong_verdict_fails_twice():
    g = grades(BS_SLOW, topics=[topic("binary_search", 6, 6, 2, "strength")], gaps=[BS_GAP])
    assert g["claims.topic_verdicts_exact"] == 0.0
    assert g["claims.precision"] == 0.5, "the false topic claim also fails precision (1 of 2 items true)"
    g = grades(HEAP_LATELY, topics=[topic("heap", 6, 6, 6, "struggle")])
    assert (g["claims.topic_verdicts_exact"], g["claims.precision"]) == (0.0, 0.0)


def test_dw1_a_missing_conclusion_fails_recall_and_verdict():
    g = grades(HEAP_LATELY, gaps=[{"label": "heap", "failure_types": ZERO, "themes": []}])
    assert (g["claims.topic_recall"], g["claims.topic_verdicts_exact"]) == (0.0, 0.0)
    assert g["claims.precision"] == 1.0, "what it did say is true: only the conclusion is missing"


def test_dw1_no_answer_scores_zero_on_the_new_metrics():
    c = DEV[HEAP_LATELY]
    out = AgentClaims().grade(SimpleNamespace(case_id=HEAP_LATELY, expected=c["expected"], question=c["question"]),
                              {"answer": None, "stop_reason": "step_cap", "steps": 10}, GradeContext())
    vals = {g.metric: g.value for g in out}
    assert vals["claims.topic_recall"] == 0.0 and vals["claims.topic_verdicts_exact"] == 0.0


def test_dw1_cases_without_a_topics_reference_get_no_new_metric():
    g = grades(GRAPHS, topics=[topic(x, 0, 0, 0, "not_practiced")
                               for x in ("bfs", "dfs_backtracking", "graph_topological_sort", "union_find")])
    assert "claims.topic_recall" not in g and "claims.topic_verdicts_exact" not in g
    assert g["claims.verdicts_exact"] == 1.0, "dev-014's conclusion was already code-checked by its reference"


def test_dw1_trie_called_a_strength_fails_dev_013_by_code():
    rows = DEV[NOT_READY]["expected"]["reference_result"]
    assert ["trie", "needs_more_reps"] in rows["rows"]
    g = grades(NOT_READY, topics=[topic("trie", 3, 3, 3, "strength")])
    assert g["claims.verdicts_exact"] == 0.0 and g["claims.precision"] == 0.0


# ================================================================== Done when 2: the findings that are left

def test_dw2_only_theme_and_decoy_findings_remain():
    sources = {f["source"].split(":")[0] for f in FINDINGS.values()}
    assert sources <= {"theme", "decoy"}, f"a finding code can compute is still judged: {sources}"
    assert not [k for k, c in DEV.items() if c["case_id"] in (NOT_READY, GRAPHS, HEAP_LATELY)
                and (c["expected"]["expected_findings"] or c["expected"]["forbidden_findings"])]


def test_dw2_no_finding_text_was_added_or_changed():
    import subprocess

    old = json.loads(subprocess.run(["git", "show", "69df944:evals/data/agent/dev/findings.json"], cwd=REPO,
                                    capture_output=True, text=True, check=True).stdout)
    old_texts = {f["text"] for f in old.values()}
    assert all(f["text"] in old_texts for f in FINDINGS.values()), "D-109 removes findings; it never writes new ones"


def test_dw2_the_test_split_is_untouched():
    import subprocess

    for rel in ("evals/data/agent/test/cases.jsonl", "evals/data/agent/test/findings.json"):
        old = subprocess.run(["git", "show", f"69df944:{rel}"], cwd=REPO, capture_output=True, check=True).stdout
        assert (REPO / rel).read_bytes() == old, f"{rel} changed (rule 2)"
