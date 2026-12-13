"""T-074: computable conclusions checked by code (D-109) and findings worded as the conclusion only (D-111).

Code checks the claims: a judgment case may carry a second reference (`expected.topics_reference`, dev-012: heap is
a strength), graded by `claims` v3. Findings check the prose: attempt 1 (dev-v6) removed the code-covered ones and
the planted-error test showed the eval then missed prose that left conclusions out; attempt 2 (dev-v7) restores
them, four trimmed to the conclusion the question asks (REWORDED), one left out (dev-011 must.2: not asked).
Scores here are worked out by hand.

Done when 1: the new metrics; a wrong verdict fails (precision and the new metric); a missing one fails recall.
Done when 2: dev-v7's findings are the approved wording; no other text; the test split is unchanged.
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

def test_dw1_dev_012_carries_a_topics_reference_computed_from_the_fixture():
    heap = DEV[HEAP_LATELY]["expected"]["topics_reference"]["reference_result"]
    assert heap["rows"] == [["heap", "strength", 6, 6, 6]]
    # dev-v8: T-079 moved 2 cases in; dev-v9: T-087 added dev-016's ranking reference (dev-012 unchanged)
    assert DEV[HEAP_LATELY]["dataset_version"] in ("dev-v7", "dev-v8", "dev-v9")
    assert "topics_reference" not in DEV[BS_SLOW]["expected"], "D-111: dev-011's verdict isn't asked"


def test_dw1_the_right_verdict_passes():
    g = grades(HEAP_LATELY, topics=[topic("heap", 6, 6, 6, "strength")])
    assert (g["claims.topic_recall"], g["claims.topic_verdicts_exact"], g["claims.precision"]) == (1.0, 1.0, 1.0)


def test_dw1_a_wrong_verdict_fails_twice():
    g = grades(BS_SLOW, topics=[topic("binary_search", 6, 6, 2, "strength")], gaps=[BS_GAP])
    assert "claims.topic_verdicts_exact" not in g
    assert g["claims.precision"] == 0.5, "dev-011: a claimed wrong verdict still fails precision (1 of 2 items true)"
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


# ================================================================== Done when 2: the findings (D-111)

MOVED_REWORDED = "The repeated mistake was using a min-heap where a max-heap was needed."   # T-079, D-115
APPROVED = {   # the human approved these, 2026-12-12 (D-111)
    "agent-dev-013.must.1": "DP is a weakness.",
    "agent-dev-013.must.3": "Trie can't be judged yet: only 3 problems, too few to judge.",
    "agent-dev-014.must.1": "There's nothing recent to judge: no graph problems in the last 60 days. Mentioning the "
                            "older 2-of-4 record as old history is fine.",
    "agent-dev-012.must.1": "No: there are no recent heap mistakes, and heaps are a strength right now.",
}


def test_dw2_the_trimmed_findings_have_the_approved_wording():
    for fid, text in APPROVED.items():
        assert FINDINGS[fid]["text"] == text, fid


def test_dw2_every_other_finding_is_word_for_word_the_original():
    import subprocess

    def at(rev, rel):
        return json.loads(subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=REPO, capture_output=True, text=True,
                                         check=True).stdout)

    # the originals: dev's findings and the 2 sealed judgment questions T-079 moved to dev (same text, new ids)
    old_texts = {f["text"] for f in at("69df944", "evals/data/agent/dev/findings.json").values()} \
        | {f["text"] for f in at("69df944", "evals/data/agent/test/findings.json").values()}
    approved = set(APPROVED.values()) | {MOVED_REWORDED}
    others = [k for k, f in FINDINGS.items() if f["text"] not in approved and f["text"] not in old_texts]
    assert not others, f"findings with new text the human didn't approve: {others}"
    assert len(FINDINGS) == 24, "D-111 leaves out dev-011 must.2; T-079 adds the 2 moved cases minus heap-all-time must.2"


def test_dw2_the_test_split_changed_only_by_t079():
    """T-079 (D-115): the 2 read judgment questions left test; 2 new ones were sealed. Factual test cases unchanged."""
    import subprocess

    old = [json.loads(x) for x in subprocess.run(["git", "show", "69df944:evals/data/agent/test/cases.jsonl"], cwd=REPO,
                                                  capture_output=True, text=True, check=True).stdout.splitlines()]
    new = [json.loads(x) for x in (REPO / "evals/data/agent/test/cases.jsonl").read_text().splitlines()]
    strip = lambda c: {**c, "dataset_version": None}  # noqa: E731
    assert [strip(c) for c in old if c["expected"]["kind"] == "factual"] == \
        [strip(c) for c in new if c["expected"]["kind"] == "factual"]
    assert len(new) == len(old) == 6
