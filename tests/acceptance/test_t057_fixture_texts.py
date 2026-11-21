"""T-057 acceptance: the fixture's texts (architecture §17.7, §17.8; D-076; the human approved 2026-11-21).

The texts stand in for Part 1's LLM fields, so they follow Part 1's rules: a failed session has a failure
explanation and a summary; a pass or a missing verdict has a summary only (Part 1 makes no failure call
for them, D-081); and each text describes its own session alone, because Part 1 never sees another one.

Themes (themes.json) are checked against the rows, so a theme recurs exactly where it was planted:
- DP's theme recurs in the 60-day lookback; its decoys appear once each.
- Binary search's theme is in over-time passes' summaries (gaps count slow passes, D-075).
- Heap's theme recurs only in May 2026, outside the lookback: not a current gap.
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
FIX = REPO / "evals" / "fixtures"
TODAY = json.loads((FIX / "fixture.json").read_text())["as_of"]
TEXTS = json.loads((FIX / "texts.json").read_text())
THEMES = json.loads((FIX / "themes.json").read_text())
CROSS_SESSION = re.compile(r"\b(again|still|previous(ly)?|last time|retr(y|ied|ies)|second (attempt|try)|"
                           r"as before|once more|earlier (session|attempt)|like before|another attempt)\b", re.I)


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    from evals.fixtures.build_fixture import build
    from tutor.config import load_settings

    tmp = tmp_path_factory.mktemp("fixture")
    settings = load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp / "capture.db"),
                                  "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp / "frozen.db"),
                                  "TUTOR__PATHS__FIXTURE_DB": str(tmp / "progress.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp / "logs")}, dotenv_path=tmp / "none.env")
    build(tmp / "progress.db", settings=settings)
    c = sqlite3.connect(tmp / "progress.db")
    yield c
    c.close()


@pytest.fixture(scope="module")
def rows(con):
    """key → (label, status, failure_type, date, explanation, summary, passed_in_time)."""
    out, seen = {}, {}
    for sid, slug, label, status, ftype, day, expl, summ in con.execute(
            "SELECT s.session_id, s.slug, g.label, s.status, a.failure_type, s.attempted_date_local,"
            " a.failure_explanation, a.timeline_summary FROM sessions s JOIN session_analysis a USING (session_id)"
            " JOIN session_algorithms g USING (session_id) ORDER BY s.slug, s.attempted_at_utc, s.session_id"):
        seen[slug] = seen.get(slug, 0) + 1
        in_time = con.execute("SELECT s.status = 'passed' AND s.time_to_finish_min <= t.target_min FROM sessions s"
                              " JOIN problems p USING (slug) JOIN time_targets t USING (difficulty)"
                              " WHERE s.session_id = ?", (sid,)).fetchone()[0]
        out[f"{slug}#{seen[slug]}"] = (label, status, ftype, day, expl, summ, in_time)
    return out


def lookback_start(con):
    return con.execute("SELECT date(?, '-60 days')", (TODAY,)).fetchone()[0]


# ------------------------------------------------------------------ Done when 1: who has which text

def test_dw1_every_session_has_a_summary(rows):
    assert len(rows) == 63
    assert all(r[5] and r[5].strip() for r in rows.values())


def test_dw1_every_failed_session_has_an_explanation_and_nothing_else_does(rows):
    for key, (_, status, ftype, _, expl, _, _) in rows.items():
        failed = ftype not in ("none", "unknown")
        assert (expl is not None) == failed, key


def test_dw1_texts_json_has_exactly_one_entry_per_session(rows):
    assert set(TEXTS) - {"_note"} == set(rows)


def test_dw1_no_text_refers_to_another_session():
    for key, entry in TEXTS.items():
        if key == "_note":
            continue
        for text in (entry["failure_explanation"], entry["timeline_summary"]):
            assert not (text and CROSS_SESSION.search(text)), f"{key}: {text!r}"


def test_dw1_no_text_names_a_failure_type_or_a_verdict_label(rows):
    # The texts read like Part 1's prose, not like the labels the graders score.
    banned = re.compile(r"\b(wrong_approach|implementation_bug|too_slow|did_not_finish|over_time|"
                        r"strength|struggle|needs more reps|not practiced)\b", re.I)
    for key, r in rows.items():
        for text in (r[4], r[5]):
            assert not (text and banned.search(text)), f"{key}: {text!r}"


def test_dw1_a_slow_pass_explains_itself_in_its_summary(rows):
    slow = {k: r for k, r in rows.items() if r[1] == "passed" and not r[6]}
    assert len(slow) == 4
    assert all(r[4] is None and "slowly" in r[5] for r in slow.values())


def test_dw1_explanations_are_distinct(rows):
    expl = [r[4] for r in rows.values() if r[4]]
    assert len(expl) == len(set(expl)) == 20


# ------------------------------------------------------------------ Done when 2: themes recur where planted

def test_dw2_the_dp_theme_recurs_in_the_lookback_across_three_problems(con, rows):
    t = THEMES["themes"]["dp_commits_to_one_choice"]
    start = lookback_start(con)
    for key in t["sessions"]:
        label, _, ftype, day, expl, _, _ = rows[key]
        assert (label, day >= start, ftype not in ("none", "unknown"), expl is not None) == \
            ("dynamic_programming", True, True, True), key
    assert len({k.split("#")[0] for k in t["sessions"]}) == 3
    assert len(t["sessions"]) >= 2


def test_dw2_dp_theme_and_decoys_cover_every_failed_dp_session_in_the_lookback(con, rows):
    start = lookback_start(con)
    failed_dp = {k for k, r in rows.items() if r[0] == "dynamic_programming" and r[3] >= start
                 and r[2] not in ("none", "unknown")}
    theme = set(THEMES["themes"]["dp_commits_to_one_choice"]["sessions"])
    decoys = set(THEMES["decoys"]["dynamic_programming"])
    assert theme | decoys == failed_dp and not theme & decoys
    assert len(decoys) == 3, "each decoy is one session: a one-off, never recurring"


def test_dw2_no_other_topic_has_a_recurring_failure_in_the_lookback(con, rows):
    # Outside DP, each topic's failed sessions in the lookback are one-offs (distinct explanations).
    start = lookback_start(con)
    for label in ("stack", "greedy", "hash_map"):
        expl = [r[4] for r in rows.values() if r[0] == label and r[3] >= start and r[4]]
        assert len(expl) == len(set(expl)) <= 2, label


def test_dw2_the_binary_search_theme_is_in_three_of_the_four_slow_passes(con, rows):
    t = THEMES["themes"]["binary_search_loop_boundaries"]
    start = lookback_start(con)
    slow = {k for k, r in rows.items() if r[0] == "binary_search" and r[1] == "passed" and not r[6]}
    assert set(t["sessions"]) < slow and len(slow - set(t["sessions"])) == 1
    for key in t["sessions"]:
        assert rows[key][3] >= start and "loop boundaries" in rows[key][5], key
    (other,) = slow - set(t["sessions"])
    assert "loop boundaries" not in rows[other][5]


def test_dw2_the_heap_theme_recurs_only_outside_the_lookback(con, rows):
    t = THEMES["themes"]["heap_min_instead_of_max"]
    start = lookback_start(con)
    assert len(t["sessions"]) == 2
    for key in t["sessions"]:
        label, _, ftype, day, expl, _, _ = rows[key]
        assert label == "heap" and day < start and ftype == "implementation_bug" and "min-heap" in expl, key
    assert not [k for k, r in rows.items() if r[0] == "heap" and r[3] >= start and r[4]], \
        "no failed heap session in the lookback: the theme is history, not a current gap"


def test_dw2_every_theme_session_exists(rows):
    for name, t in THEMES["themes"].items():
        assert set(t["sessions"]) <= set(rows), name


# ------------------------------------------------------------------ the failure-type mix after T-057's changes

def test_the_failure_type_mix_is_the_approved_one(rows):
    from collections import Counter

    mix = Counter(r[2] for r in rows.values() if r[2] not in ("none", "unknown"))
    assert mix == {"wrong_approach": 9, "implementation_bug": 9, "too_slow": 2}


# ------------------------------------------------------------------ pivots (the human asked, 2026-11-21)

PIVOTS = {"burst-balloons#1": "time limit exceeded", "partition-labels#1": "later occurrences",
          "largest-rectangle-in-histogram#1": "empty stack", "subarray-sum-equals-k#1": "index 0",
          "word-ladder#1": "while iterating"}


def test_some_failed_sessions_change_course_before_failing(rows):
    # Real sessions pivot; these summaries show a switch, then still end on the cause their explanation names.
    for key, cause in PIVOTS.items():
        summary = rows[key][5]
        assert re.search(r"\b(switched to|dropped that)\b", summary), key
        assert cause in summary.split(";")[-1], key


def test_the_theme_sessions_do_not_pivot(rows):
    for key in THEMES["themes"]["dp_commits_to_one_choice"]["sessions"]:
        assert not re.search(r"\b(switched to|dropped that)\b", rows[key][5]), key

