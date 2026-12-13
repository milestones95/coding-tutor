"""T-061 contract: the agent suite's factual cases are frozen and computed by code (CLAUDE.md rules 2, 10, 11;
architecture §17.7, §17.8; D-078, D-091).

Every factual expected answer is the result of one reference query on the frozen fixture. If the fixture,
the query or the stored result drifts apart, an expected answer would change without anyone deciding it. So:
- each case's `reference_sql` re-run on `progress.db` (read-only, today = `fixture.json`'s `as_of`) gives
  exactly its stored `reference_result`;
- both cases files match their hashes in `evals/data/manifest.json`;
- the shape, the result columns per `check` (D-091 a) and the split (D-091 b) are what was decided;
- between them the cases exercise every §17.8 pattern a factual answer can show (T-061 Done-when 3).

Reads the test split's file only to hash and shape-check it; nothing here prints a test case.
"""

import hashlib
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))  # the rebuild check imports evals.build, whatever ran before it
AGENT = REPO / "evals" / "data" / "agent"
FIXTURE = REPO / "evals" / "fixtures"
MANIFEST = REPO / "evals" / "data" / "manifest.json"
FILES = {split: AGENT / split / "cases.jsonl" for split in ("dev", "test")}

COLUMNS = {  # D-091 (a): what the T-064 `claims` grader compares, per check
    "topic_ranking": [["label", "problems", "solved", "passed_in_time"], ["label", "median_min"]],
    "topic_set": [["label", "verdict"]],
    "topic_counts": [["label", "verdict", "problems", "solved", "passed_in_time"]],
    "problem_list": [["slug", "last_seen"]],
}
FACTUAL_SPLIT = {"dev": 8, "test": 4}  # D-091 (b)
VERSIONS = {"dev": "dev-v9", "test": "test-v4"}  # dev-v4: Q4, J8 (D-096); dev-v5: Q10 median (D-097); dev-v6: D-109, dev-v7: D-111 (T-074); dev-v8 / test-v4: T-079 (D-115); dev-v9: T-087 ranking_reference
TEST_PER_CHECK = {"topic_ranking": 1, "topic_set": 1, "topic_counts": 2, "problem_list": 0}
REQUIRED_PATTERNS = {  # T-061 Done-when 3 → the tag that marks it
    "ties at the cutoff": "ties_at_cutoff",
    "needs more reps": "min_problems",
    "not practiced": "no_problems",
    "the 70-day gap": "not_seen",
    "the old heap fails": "lookback_latest_window",
    "the retry-window fail": "cold_attempt_decides",
    "a non-default lookback": "non_default_lookback",
}
EXPECTED_KEYS = {"kind", "expected_lookback_days", "reference_sql", "reference_params", "reference_result",
                 "check", "expected_findings", "forbidden_findings"}


def _cases(split: str) -> list[dict]:
    return [json.loads(line) for line in FILES[split].read_text().splitlines() if line.strip()]


def _factual(split: str) -> list[dict]:
    return [c for c in _cases(split) if c["expected"]["kind"] == "factual"]


def _all() -> list[dict]:
    return _cases("dev") + _cases("test")


def _as_of() -> str:
    return json.loads((FIXTURE / "fixture.json").read_text())["as_of"]


def test_both_cases_files_exist_and_match_their_frozen_hashes():
    manifest = json.loads(MANIFEST.read_text())
    for split, path in FILES.items():
        rel = str(path.relative_to(REPO))
        assert rel in manifest, f"{rel} isn't in the manifest"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest[rel], (
            f"{rel} changed: an expected answer changes only with a written reason (rule 10)")


def test_every_reference_query_reproduces_its_stored_result_on_the_fixture():
    con = sqlite3.connect(f"file:{FIXTURE / 'progress.db'}?mode=ro", uri=True)
    try:
        for c in _all():
            e = c["expected"]
            cur = con.execute(e["reference_sql"], e["reference_params"])
            got = {"columns": [d[0] for d in cur.description], "rows": [list(r) for r in cur.fetchall()]}
            # a mismatch names the case id only, never its content (rule 2)
            assert got == e["reference_result"], f"{c['case_id']}: the fixture no longer gives the frozen answer"
    finally:
        con.close()


def test_every_query_runs_as_of_the_fixture_date_with_its_own_lookback():
    today = _as_of()
    for c in _all():
        e = c["expected"]
        assert e["reference_params"] == {"today": today, "lookback_days": e["expected_lookback_days"]}, c["case_id"]
        assert e["expected_lookback_days"] in (None, 30, 60) or isinstance(e["expected_lookback_days"], int)


def test_every_case_has_the_section_17_7_shape():
    for split in FILES:
        for c in _cases(split):
            assert c["suite"] == "agent" and c["split"] == split, c["case_id"]
            assert c["case_id"].startswith(f"agent-{split}-"), c["case_id"]
            assert c["dataset_version"] == VERSIONS[split], c["case_id"]  # D-093, D-096
            assert c["label_source"] == "human_approved", c["case_id"]
            # T-074 (D-109): a judgment case may add a code-checked topics_reference (dev only);
            # T-087 (dev-v9): or a ranking_reference, the order `claims.ranked_right` grades against
            extra = set(c["expected"]) - EXPECTED_KEYS
            assert EXPECTED_KEYS <= set(c["expected"]) and extra <= {"topics_reference", "ranking_reference"}, c["case_id"]
            assert not extra or (split == "dev" and c["expected"]["kind"] == "judgment"), c["case_id"]
            assert c["expected"]["kind"] in ("factual", "judgment"), c["case_id"]
            assert "fixture-v1" in c["notes"], c["case_id"]


def test_factual_cases_carry_no_findings_and_their_columns_fit_their_check():
    for c in _factual("dev") + _factual("test"):
        e = c["expected"]
        assert e["expected_findings"] == [] and e["forbidden_findings"] == [], c["case_id"]
        assert e["check"] in COLUMNS, c["case_id"]
        assert e["reference_result"]["columns"] in COLUMNS[e["check"]], c["case_id"]
        assert e["reference_result"]["rows"], f"{c['case_id']}: an empty expected answer proves nothing"


def test_case_ids_are_unique_and_no_question_is_in_both_splits():
    cases = _all()
    ids = [c["case_id"] for c in cases]
    assert len(ids) == len(set(ids))
    dev_q = {c["question"].strip().lower() for c in _cases("dev")}
    test_q = {c["question"].strip().lower() for c in _cases("test")}
    assert not dev_q & test_q, "a question is in both splits"


def test_the_factual_split_is_the_decided_one():
    assert {s: len(_factual(s)) for s in FILES} == FACTUAL_SPLIT
    test_checks = Counter(c["expected"]["check"] for c in _factual("test"))
    assert {k: test_checks.get(k, 0) for k in TEST_PER_CHECK} == TEST_PER_CHECK


def test_the_m5_checkpoint_question_is_never_sealed():
    """D-090's checkpoint question was answered at T-060 and its trajectory read by the human: seen, so dev (rule 2)."""
    seen = "what are my three weakest topics?"
    assert seen in {c["question"].strip().lower() for c in _cases("dev")}
    assert seen not in {c["question"].strip().lower() for c in _cases("test")}


@pytest.mark.parametrize("pattern, tag", sorted(REQUIRED_PATTERNS.items()))
def test_the_cases_exercise_every_factual_pattern(pattern, tag):
    tags = {t for c in _factual("dev") + _factual("test") for t in c["tags"]}
    assert tag in tags, f"no factual case exercises {pattern}"


def test_a_rebuild_writes_the_committed_files():
    """The cases are what build_agent_cases.py makes from the fixture: nobody edited them by hand."""
    import evals.build.build_agent_cases as b

    for rel, text in b.build_files().items():
        assert text == (REPO / rel).read_text(), f"{rel}: the committed file isn't what the script builds"
