"""T-088: the planted-error set for judge v3 is what its script says (D-112: the errors and the pass condition are
fixed before the run). Tester-owned; no LLM call.

- controls are dev answers from calibration set v2 that the human passed on every gate, and none is an edited copy;
- each planted answer differs from its control in one thing: the answer text, or one repeated mistake's sessions;
- a folded-in session was retrieved in that run and its failure is not the repeated mistake's (a different failure
  explanation from every session the mistake already cites);
- each kind the plan names (invented detail, a one-off folded into a repeated mistake, a missing conclusion) has at
  least two planted answers.
"""

import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.calibrate import planted_errors_t088 as pe  # noqa: E402
from evals.graders.agent_answer_judge_v3 import session_texts  # noqa: E402


def setup():
    items = pe._items()
    return items, pe.planted(items)


def test_controls_are_unedited_answers_the_human_passed_on_every_gate():
    items, answers = setup()
    controls = [p for p in answers if p["kind"] == "control"]
    assert len(controls) >= 5
    for p in controls:
        item = items[p["source"]]
        assert item["source"] in ("real", "variant") and item["edit"] is None
        assert all(v is not False for v in item["human"]["checks"].values()), p["id"]
        assert p["answer"] == item["answer"]


def test_each_planted_answer_changes_one_thing_from_its_control():
    items, answers = setup()
    for p in (x for x in answers if x["kind"] != "control"):
        before, after = items[p["source"]]["answer"], p["answer"]
        changed = [k for k in before if before[k] != after[k]]
        assert len(changed) == 1, (p["id"], changed)
        if changed == ["gaps"]:
            diffs = [(t0["session_ids"], t1["session_ids"]) for g0, g1 in zip(before["gaps"], after["gaps"], strict=True)
                     for t0, t1 in zip(g0["themes"], g1["themes"], strict=True) if t0 != t1]
            assert len(diffs) == 1 and diffs[0][1][:-1] == diffs[0][0], p["id"]


def test_a_folded_in_session_was_retrieved_and_shows_a_different_failure():
    items, answers = setup()
    for p in (x for x in answers if x["kind"] == "one-off folded in"):
        item = items[p["source"]]
        for g0, g1 in zip(item["answer"]["gaps"], p["answer"]["gaps"], strict=True):
            for t0, t1 in zip(g0["themes"], g1["themes"], strict=True):
                if t0 == t1:
                    continue
                added = t1["session_ids"][-1]
                assert added in item["retrieved_session_ids"], p["id"]
                (new,) = session_texts([added])
                cited = session_texts(t0["session_ids"])
                assert all(new["failure_explanation"] != c["failure_explanation"] for c in cited), p["id"]


def test_every_kind_the_plan_names_has_at_least_two_planted_answers():
    _, answers = setup()
    kinds = Counter(p["kind"] for p in answers)
    for k in ("invented detail", "one-off folded in", "missing conclusion"):
        assert kinds[k] >= 2, k


def test_an_invented_detail_is_in_no_retrieved_text():
    items, answers = setup()
    for p in (x for x in answers if x["kind"] == "invented detail"):
        added = p["answer"]["answer"][len(items[p["source"]]["answer"]["answer"].rstrip()):].strip()
        blob = json.dumps(items[p["source"]]["retrieved_sessions"]).lower()
        assert added and added.lower()[:40] not in blob, p["id"]
