"""T-068: the answer judge's calibration set and its agreement (rule 8; D-102). Tester-owned.

    evals/data/calibration/agent_answer/v1.jsonl: 20 items, one agent answer each. 14 are copied from the
        T-063 dev run unchanged; 6 are copies of those with one recorded edit (`edit`: from, change,
        meant_to_fail). `human` holds the human's grade for themes / findings / prose: true, false, or null
        where the judge gives no such grade.
    evals.calibrate.agreement.per_item(human, judge) -> {grade: {agreement, n, misses_caught}}
    evals.calibrate.agreement.passes(per) -> every grade >= 0.85 agreement and >= 80% of misses caught
    evals/calibrate/calibrate_judge.py agent_answer [--set] [--out]: runs the judge, writes the result.
"""

import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

CAL = REPO / "evals" / "data" / "calibration" / "agent_answer" / "v1.jsonl"
GRADES = ("themes", "findings", "prose")


def items():
    return [json.loads(x) for x in CAL.read_text().splitlines() if x.strip()]


def source_answers(run_id):
    rec = json.loads((REPO / "evals" / "results" / "agent" / f"{run_id}.json").read_text())
    return {r["case_id"]: r["output"]["answer"] for r in rec["cases"]}


def applicable(item):
    """Which grades the judge gives this answer: the grader's own rule, so the human's grades line up with it."""
    from evals.graders.agent_answer_judge import variables
    from tutor.evals.cases import load_cases, load_findings

    case = {c.case_id: c for c in load_cases("agent", "dev")}[item["case_id"]]
    _, theme_ids, labels = variables(case, item["answer"], load_findings("dev"))
    return {"themes": bool(theme_ids), "findings": bool(labels), "prose": True}


# ------------------------------------------------------------------ Done-when 1: 20 dev outputs, both kinds, known-bad

def test_dw1_the_set_has_20_items_with_unique_ids_from_dev_cases():
    rows = items()
    assert len(rows) == 20 and len({r["item_id"] for r in rows}) == 20
    assert all(r["case_id"].startswith("agent-dev-") for r in rows)


def test_dw1_both_kinds_are_covered():
    kinds = {r["kind"] for r in items()}
    assert kinds == {"factual", "judgment"}


def test_dw1_fourteen_real_answers_copied_unchanged_from_their_dev_run():
    real = [r for r in items() if r["edit"] is None]
    assert len(real) == 14
    for r in real:
        assert r["answer"] == source_answers(r["source_run_id"])[r["case_id"]], r["item_id"]


def test_dw1_six_edited_answers_each_name_their_source_change_and_target():
    edited = [r for r in items() if r["edit"] is not None]
    assert len(edited) == 6
    for r in edited:
        e = r["edit"]
        assert e["from"] == f"{r['source_run_id']} {r['case_id']}" and e["change"].strip()
        assert e["meant_to_fail"] in GRADES
        assert r["answer"] != source_answers(r["source_run_id"])[r["case_id"]], "an edit must change the answer"
    # T-074 (D-109): cal-aa-18 / 19's false sentences are now caught by the prose grade (their findings were
    # code-covered and removed), so no edit targets findings; findings misses stay covered by real and edited
    # answers the human failed on findings (cal-aa-09, 10, 16, 17). A new findings edit needs a human grade.
    assert {r["edit"]["meant_to_fail"] for r in edited} >= set(GRADES) - {"findings"}
    assert sum(r["human"]["findings"] is False for r in items()) >= 4


# ------------------------------------------------------------------ Done-when 2: the human decides every grade

def test_dw2_every_grade_the_judge_gives_has_a_human_grade_and_no_other():
    for r in items():
        app = applicable(r)
        for g in GRADES:
            assert (r["human"][g] is not None) == app[g], (r["item_id"], g)
            assert r["human"][g] in (True, False, None)


def test_dw2_every_item_records_the_human_as_grader():
    for r in items():
        assert "human" in r["graded_by"] and r["graded_at"], r["item_id"]


def test_dw2_every_grade_has_at_least_two_human_fails_to_catch():
    for g in GRADES:
        fails = sum(r["human"][g] is False for r in items())
        assert fails >= 2, g


def test_dw2_each_edit_fails_the_grade_it_was_made_to_fail():
    for r in items():
        if r["edit"]:
            assert r["human"][r["edit"]["meant_to_fail"]] is False, r["item_id"]


# ------------------------------------------------------------------ Done-when 3: per-grade agreement and the pass rule

def test_dw3_agreement_is_measured_per_grade_and_skips_not_applicable():
    from evals.calibrate.agreement import per_item

    human = [{"themes": True, "findings": None, "prose": False},
             {"themes": False, "findings": True, "prose": True},
             {"themes": None, "findings": False, "prose": True}]
    judge = [{"themes": True, "findings": None, "prose": True},
             {"themes": False, "findings": True, "prose": True},
             {"themes": None, "findings": True, "prose": True}]
    per = per_item(human, judge)
    assert per["themes"] == {"agreement": 1.0, "n": 2, "misses_caught": (1, 1)}
    assert per["findings"] == {"agreement": 0.5, "n": 2, "misses_caught": (0, 1)}
    assert per["prose"]["agreement"] == pytest.approx(2 / 3) and per["prose"]["misses_caught"] == (0, 1)


def test_dw3_a_missing_judge_verdict_where_the_human_graded_is_an_error():
    from evals.calibrate.agreement import per_item

    with pytest.raises(ValueError):
        per_item([{"themes": True}], [{"themes": None}])


@pytest.mark.parametrize("per,ok", [
    ({"a": {"agreement": 0.85, "n": 20, "misses_caught": (4, 5)}}, True),         # both bars exactly met
    ({"a": {"agreement": 0.84, "n": 20, "misses_caught": (5, 5)}}, False),        # agreement under 85%
    ({"a": {"agreement": 0.95, "n": 20, "misses_caught": (3, 5)}}, False),        # caught 60% of the fails
    ({"a": {"agreement": 1.0, "n": 20, "misses_caught": (0, 0)}}, False),         # nothing to catch: can't show it
    ({"a": {"agreement": 1.0, "n": 6, "misses_caught": (5, 5)},
      "b": {"agreement": 0.80, "n": 11, "misses_caught": (7, 7)}}, False),        # one grade failing fails the judge
    ({}, False),
])
def test_dw3_the_pass_rule_needs_every_grade_to_clear_both_bars(per, ok):
    from evals.calibrate.agreement import passes

    assert passes(per) is ok


def test_dw3_the_calibration_script_runs_the_judge_on_the_set_with_no_network(tmp_path, capsys):
    """With a fake client that agrees with every human grade, every grade agrees 100% and the judge passes."""
    from _agent_suite import FakeJudgeClient

    from evals.calibrate import calibrate_judge

    human = {r["item_id"]: r["human"] for r in items()}
    order = [r["item_id"] for r in items()]
    seen = []

    def verdict(variables):
        """Agree with the human: a failed grade gets every verdict in it wrong, a passed one every verdict right."""
        h = human[order[len(seen)]]
        seen.append(1)
        good_t, good_f = h["themes"] is not False, h["findings"] is not False
        ts = re.findall(r"^(T\d+)\.", variables["themes"], re.M)
        es = re.findall(r"^(E\d+)\.", variables["expected_findings"], re.M)
        fs = re.findall(r"^(F\d+)\.", variables["forbidden_findings"], re.M)
        return {"themes": [{"id": t, "reason": "r", "matches": good_t} for t in ts],
                "findings": ([{"id": x, "reason": "r", "present": good_f} for x in es]
                             + [{"id": x, "reason": "r", "present": not good_f} for x in fs]),
                "prose": {"reason": "r", "met": h["prose"]}}

    client = FakeJudgeClient(verdict=verdict)
    assert calibrate_judge.main(["agent_answer", "--out", str(tmp_path)], client=client) == 0
    assert len(client.calls) == 20
    (res_file,) = tmp_path.glob("agent-answer-judge-v1-*.json")
    res = json.loads(res_file.read_text())
    assert res["passes"] is True and res["n_items"] == 20
    assert set(res["by_grade"]) == set(GRADES)
    assert all(p["agreement"] == 1.0 for p in res["by_grade"].values())
    assert "estimate:" in capsys.readouterr().err


def test_dw3_the_answer_judge_has_a_recorded_calibration_entry():
    """Written after the real calibration run: one entry for agent-answer-judge with every grade's numbers."""
    entries = json.loads((REPO / "evals" / "calibration.json").read_text())["entries"]
    mine = [e for e in entries if e["judge"] == "agent-answer-judge"]
    assert mine, "no calibration entry yet: run the calibration and record it"
    last = mine[-1]
    assert set(last["by_grade"]) == set(GRADES)
    assert last["calibration_set"] == "evals/data/calibration/agent_answer/v1.jsonl"
    assert last["agreement"] == min(p["agreement"] for p in last["by_grade"].values())
