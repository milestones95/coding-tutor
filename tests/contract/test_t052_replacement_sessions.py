"""Contract: the 8 replacement test sessions (T-052; CLAUDE.md rule 2). Tester-owned (`/test write T-052`,
2026-11-18). Kept for the project's life.

They sit in the test split of every suite, carry their specs' labels, keep the mix the human fixed before
drafting (T-051), and each has a meta file naming the AI help and the human's LeetCode check. Test cases are
only counted here, never printed.
"""

import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "evals" / "data"
SYN = DATA / "sessions" / "synthetic"
IDS = [f"syn-0{n}" for n in range(31, 39)]
PATHS = {f"evals/data/sessions/synthetic/{i}.json" for i in IDS}


def _rows(suite, sp):
    return [json.loads(x) for x in (DATA / suite / sp / "cases.jsonl").read_text().splitlines() if x.strip()]


def _specs():
    rows = [json.loads(x) for x in (SYN / "specs.jsonl").read_text().splitlines() if x.strip()]
    return {r["id"]: r for r in rows if r["id"] in IDS}


def test_the_holding_file_is_gone_and_every_spec_is_in_specs_jsonl():
    assert not (SYN / "specs.t051.jsonl").exists()
    assert sorted(_specs()) == IDS


def test_each_is_in_test_in_every_suite_and_nowhere_in_dev():
    for suite in ("failure", "algorithm", "timeline"):
        test = [r for r in _rows(suite, "test") if r["session"].get("synthetic_path") in PATHS]
        dev = [r for r in _rows(suite, "dev") if r["session"].get("synthetic_path") in PATHS]
        assert len(test) == 8 and not dev, suite
        assert {r["dataset_version"] for r in test} == {"test-v5" if suite == "failure" else "test-v4"}   # T-047


def test_the_cases_carry_the_specs_labels():
    specs = {f"evals/data/sessions/synthetic/{i}.json": s for i, s in _specs().items()}
    for r in _rows("failure", "test"):
        p = r["session"].get("synthetic_path")
        if p in PATHS:
            assert r["expected"]["failure_type"] == specs[p]["labels"]["failure_type"]
            assert "rule_decided" not in r["tags"] or specs[p]["verdict"] is None


def test_the_mix_the_human_fixed():
    s = list(_specs().values())
    assert Counter(x["labels"]["failure_type"] for x in s) == {"implementation_bug": 4, "wrong_approach": 3, "did_not_finish": 1}
    assert Counter((x["verdict"] or {}).get("status", "not submitted") for x in s) == {
        "Wrong Answer": 4, "Runtime Error": 3, "not submitted": 1}
    assert Counter(x["problem"]["difficulty"] for x in s) == {"Medium": 6, "Easy": 1, "Hard": 1}
    cc = Counter("on track" if x["story"]["course_correction"]["first_approach_on_track"]
                 else "corrected" if x["story"]["course_correction"]["corrected"] else "not" for x in s)
    assert cc["corrected"] >= 2 and cc["on track"] >= 2


def test_each_has_a_meta_naming_the_ai_help_and_the_human_check():
    for i in IDS:
        m = json.loads((SYN / f"{i}.meta.json").read_text())
        assert m["split"] == "test" and m["reviewed_by"] == "human" and "Claude" in m["ai_assistance"]
        assert (SYN / "final_code" / f"{i}.py").exists()
