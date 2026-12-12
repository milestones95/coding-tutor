"""T-062 contract: the agent suite's judgment cases (CLAUDE.md rules 2, 10, 11; architecture §17.7, §17.8;
D-076, D-087, D-093).

A judgment case has two parts. Its factual part (gap counts or verdicts) is a reference query's result, re-run
and hash-checked by the T-061 contract test like every other case. Its findings are the yes/no items the answer
judge (T-067) checks: each case lists finding ids, and the human-approved sentences sit in the same split's
`findings.json`. These checks keep the findings tied to what the fixture actually plants (Done-when 2) and the
test split's findings out of every dev file.

Reads the test split's files only to count and cross-check ids; nothing here prints a test case or finding.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AGENT = REPO / "evals" / "data" / "agent"
THEMES = json.loads((REPO / "evals" / "fixtures" / "themes.json").read_text())
MANIFEST = json.loads((REPO / "evals" / "data" / "manifest.json").read_text())
SPLITS = ("dev", "test")

# §17.8's planted patterns a finding may name (the table's rows, by short name).
PATTERNS = {"dp_struggle", "two_pointers_strength", "binary_search_timed_pass", "heap_old_fails",
            "graphs_not_seen", "thin_topic", "retry_window_fail", "ties_at_cutoff", "recurring_theme",
            "labels_no_problems"}
GAP_COLUMNS = ["label", "wrong_approach", "implementation_bug", "too_slow", "did_not_finish", "over_time"]  # D-088
VERDICT_COLUMNS = {"topic_set": ["label", "verdict"],
                   "topic_counts": ["label", "verdict", "problems", "solved", "passed_in_time"]}
# T-079 (D-115): the 2 read sealed questions moved to dev (one per group), 2 new ones sealed (one per group)
JUDGMENT_SPLIT = {"dev": Counter({"gaps": 5, "verdict": 3}), "test": Counter({"gaps": 1, "verdict": 1})}


def _cases(split: str) -> list[dict]:
    return [json.loads(x) for x in (AGENT / split / "cases.jsonl").read_text().splitlines() if x.strip()]


def _judgment(split: str) -> list[dict]:
    return [c for c in _cases(split) if c["expected"]["kind"] == "judgment"]


def _findings(split: str) -> dict:
    return json.loads((AGENT / split / "findings.json").read_text())


def test_both_findings_files_match_their_frozen_hashes():
    for split in SPLITS:
        rel = f"evals/data/agent/{split}/findings.json"
        assert rel in MANIFEST, f"{rel} isn't in the manifest"
        assert hashlib.sha256((REPO / rel).read_bytes()).hexdigest() == MANIFEST[rel], (
            f"{rel} changed: a finding changes only with a written reason (rule 10)")


def test_the_judgment_split_is_6_dev_2_test_by_group():
    for split in SPLITS:
        groups = Counter("gaps" if c["expected"]["check"] == "gaps" else "verdict" for c in _judgment(split))
        assert groups == JUDGMENT_SPLIT[split], split
    # with T-061's factual cases, the human's 14 / 6 overall
    assert (len(_cases("dev")), len(_cases("test"))) == (16, 6)   # T-079: 14 + 2 moved from test


def test_every_judgment_case_has_findings_and_each_resolves_in_its_own_split():
    for split in SPLITS:
        findings = _findings(split)
        used = []
        for c in _judgment(split):
            e = c["expected"]
            # T-074 (D-109): a judgment case whose conclusions code computes may have no findings; it is
            # still graded by its reference (claims) and by the judge's prose grade
            assert e["expected_findings"] or e["forbidden_findings"] or e["reference_result"]["rows"] is not None, (
                f"{c['case_id']}: a judgment case needs findings or a code-checked reference")
            for kind, ids in (("must", e["expected_findings"]), ("must_not", e["forbidden_findings"])):
                for fid in ids:
                    assert fid in findings, f"{c['case_id']}: {fid} isn't in {split}/findings.json"
                    f = findings[fid]
                    assert f["case_id"] == c["case_id"] and f["kind"] == kind, fid
                    used.append(fid)
        assert sorted(used) == sorted(findings), f"{split}/findings.json holds ids no case uses"


def test_no_test_finding_or_case_id_appears_in_a_dev_file():
    dev_text = (AGENT / "dev" / "cases.jsonl").read_text() + (AGENT / "dev" / "findings.json").read_text()
    for fid, f in _findings("test").items():
        assert fid not in dev_text and f["text"] not in dev_text, "a test finding leaked into a dev file (rule 2)"


def test_every_finding_names_a_planted_theme_decoy_or_pattern():
    """Done-when 2: no finding is free text the fixture doesn't contain."""
    for split in SPLITS:
        for fid, f in _findings(split).items():
            kind, _, name = f["source"].partition(":")
            if kind == "theme":
                assert name in THEMES["themes"], f"{fid}: no theme {name!r} in themes.json"
            elif kind == "decoy":
                assert name in THEMES["decoys"], f"{fid}: no decoys for {name!r} in themes.json"
            else:
                assert kind == "pattern" and name in PATTERNS, f"{fid}: {f['source']!r} isn't a §17.8 pattern"
            # >= 4 since D-111: the human approved "DP is a weakness." (4 words), a complete, checkable conclusion
            assert len(f["text"].split()) >= 4, f"{fid}: a finding is a sentence the judge can check"


def test_findings_leave_counting_to_code():
    """Citations, session counts and the lookback are graded by code (T-064, T-065), not by the judge."""
    for split in SPLITS:
        for fid, f in _findings(split).items():
            assert "cite" not in f["text"].lower() and "session_id" not in f["text"], fid


def test_each_judgment_case_carries_a_code_checkable_factual_part():
    """Done-when 3: gap counts per D-088's five fields, or verdicts, from a reference query."""
    for split in SPLITS:
        for c in _judgment(split):
            e = c["expected"]
            cols = e["reference_result"]["columns"]
            if e["check"] == "gaps":
                assert cols == GAP_COLUMNS, c["case_id"]
            else:
                assert cols == VERDICT_COLUMNS[e["check"]], c["case_id"]
            assert e["reference_result"]["rows"], f"{c['case_id']}: no factual part to grade"
            assert e["reference_sql"].strip(), c["case_id"]
