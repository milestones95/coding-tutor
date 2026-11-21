"""T-056 acceptance: the Part 2 fixture plants what the human approved (architecture §17.8; D-078).

The expected numbers below are the human's (approved 2026-11-21, "this looks good"), not read off the
built database. Each pattern is checked twice:
  1. the right way, through the T-053 views (latest window's cold attempt, scorable, passed within time,
     the 60-day lookback): it must give the approved answer;
  2. the trap's wrong way (latest session, "solved", every session, LIMIT 3, "> 80%", no minimum):
     it must give a *different* answer — otherwise the trap catches nothing.
"""

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))   # evals/ is imported by path, as the grader tests do
SPEC = json.loads((REPO / "evals" / "fixtures" / "fixture.json").read_text())
TODAY = SPEC["as_of"]

# The approved plan: label → (problems, solved, passed_in_time, verdict) in the 60-day lookback.
APPROVED = {
    "dynamic_programming": (10, 4, 4, "struggle"),
    "two_pointers": (10, 10, 10, "strength"),
    "binary_search": (6, 6, 2, "struggle"),
    "heap": (6, 6, 6, "strength"),
    "stack": (5, 3, 3, "struggle"),
    "greedy": (5, 3, 3, "struggle"),
    "hash_map": (5, 4, 4, "strength"),
    "trie": (3, 3, 3, "needs_more_reps"),
}
UNUSED = {"sliding_window", "intervals", "linked_list", "tree_traversal", "union_find", "bit_manipulation",
          "math", "prefix_sum", "sorting", "dfs_backtracking", "graph_topological_sort"}
BFS_SLUGS = {"number-of-islands", "rotting-oranges", "shortest-path-in-binary-matrix", "word-ladder"}

LOOKBACK = """
WITH lb AS (
  SELECT c.* FROM counted_attempts c
  WHERE c.is_latest = 1 AND c.scorable = 1 AND c.attempted_date_local >= date(:today, :back))
SELECT t.label, COUNT(*) AS problems, SUM(lb.solved) AS solved, SUM(lb.passed_in_time) AS in_time
FROM lb JOIN problem_topics t ON t.slug = lb.slug
GROUP BY t.label
"""


def _settings(tmp):
    from tutor.config import load_settings

    return load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp / "capture.db"),
                              "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp / "frozen.db"),
                              "TUTOR__PATHS__FIXTURE_DB": str(tmp / "progress.db"),
                              "TUTOR__PATHS__LOGS": str(tmp / "logs")}, dotenv_path=tmp / "none.env")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    from evals.fixtures.build_fixture import build

    tmp = tmp_path_factory.mktemp("fixture")
    summary = build(tmp / "progress.db", settings=_settings(tmp))
    return tmp / "progress.db", summary


@pytest.fixture(scope="module")
def con(built):
    c = sqlite3.connect(built[0])
    yield c
    c.close()


def topics(con, back="-60 days"):
    return {r[0]: r[1:] for r in con.execute(LOOKBACK, {"today": TODAY, "back": back})}


def verdict(problems, in_time, min_problems=5, strength=0.8):
    if problems == 0:
        return "not_practiced"
    if problems < min_problems:
        return "needs_more_reps"
    return "strength" if in_time / problems >= strength else "struggle"


# ------------------------------------------------------------------ Done when 1: seeded, real migrations, as_of

def test_dw1_as_of_is_the_approved_today():
    assert TODAY == "2026-12-01"
    assert isinstance(SPEC["seed"], int)


def test_dw1_two_builds_are_byte_identical(tmp_path):
    from evals.fixtures.build_fixture import build

    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    build(a / "progress.db", settings=_settings(a))
    build(b / "progress.db", settings=_settings(b))
    assert hashlib.sha256((a / "progress.db").read_bytes()).digest() == \
        hashlib.sha256((b / "progress.db").read_bytes()).digest()


def test_dw1_built_through_every_real_migration(con):
    from tutor.db.migrate import MIGRATIONS_DIR, discover

    want = [m.version for m in discover(MIGRATIONS_DIR)]
    assert [r[0] for r in con.execute("SELECT version FROM schema_migrations ORDER BY version")] == want
    assert dict(con.execute("SELECT difficulty, target_min FROM time_targets")) == {"Easy": 15, "Medium": 25, "Hard": 40}


def test_dw1_size_is_the_approved_size(built):
    _, summary = built
    assert (summary["problems"], summary["sessions"]) == (55, 63)


def test_dw1_no_session_on_or_after_today_and_every_date_is_utc_midday(con):
    rows = con.execute("SELECT attempted_at_utc, attempted_date_local FROM sessions").fetchall()
    assert rows and all(local < TODAY for _, local in rows)
    assert all(utc[:10] == local and "T15:" in utc for utc, local in rows), "local date = UTC date"


def test_dw1_no_scored_session_sits_near_the_lookback_edge(con):
    edge = con.execute("SELECT date(?, '-60 days')", (TODAY,)).fetchone()[0]
    near = con.execute("SELECT count(*) FROM sessions WHERE abs(julianday(attempted_date_local) - julianday(?)) <= 3",
                       (edge,)).fetchone()[0]
    assert near == 0


def test_dw1_retries_sit_well_inside_their_window(con):
    # Every pair of same-problem sessions is either ≤ 5 days apart (a retry) or ≥ 30 apart (a new window).
    rows = con.execute("SELECT slug, julianday(attempted_at_utc) FROM sessions ORDER BY slug, 2").fetchall()
    gaps = [b - a for (s1, a), (s2, b) in zip(rows, rows[1:], strict=False) if s1 == s2]
    assert gaps and all(g <= 5 or g >= 30 for g in gaps)


def test_dw1_each_fail_has_a_status_that_matches_its_type(con):
    pairs = set(con.execute("SELECT s.status, a.failure_type FROM sessions s JOIN session_analysis a USING (session_id)"))
    # T-057 correction (the human approved): an implementation bug can also be a Wrong Answer (D-079),
    # e.g. a heap used in the wrong direction.
    allowed = {("passed", "none"), ("failed_wrong_answer", "wrong_approach"),
               ("failed_runtime_error", "implementation_bug"), ("failed_wrong_answer", "implementation_bug"),
               ("failed_too_slow", "too_slow"), ("not_submitted", "did_not_finish"), ("unknown", "unknown")}
    assert pairs <= allowed


def test_dw1_texts_are_in_place(con):
    # T-057 correction: T-056 left the texts NULL for T-057, which has now written them
    # (tests/acceptance/test_t057_fixture_texts.py checks them).
    assert con.execute("SELECT count(*) FROM session_analysis WHERE timeline_summary IS NULL").fetchone()[0] == 0


def test_dw2_the_script_has_one_commented_block_per_pattern():
    text = (REPO / "evals" / "fixtures" / "build_fixture.py").read_text()
    for label in ("DP:", "two pointers:", "binary search:", "heaps:", "stack:", "greedy:", "hash map:",
                  "trie:", "graphs (bfs):", "labels with no problems"):
        assert f"# {'=' * 62} {label}" in text, f"missing pattern block: {label}"


# ------------------------------------------------------------------ Done when 3: each pattern, the right way

def test_dw3_every_topic_matches_the_approved_counts_and_verdicts(con):
    got = topics(con)
    assert set(got) == set(APPROVED), "only the planted topics have problems in the lookback"
    for label, (problems, solved, in_time, want) in APPROVED.items():
        assert got[label] == (problems, solved, in_time), label
        assert verdict(problems, in_time) == want, label


def test_dw3_dp_fails_are_mostly_wrong_approach(con):
    rows = dict(con.execute(
        "SELECT a.failure_type, count(*) FROM sessions s JOIN session_analysis a USING (session_id)"
        " JOIN session_algorithms g USING (session_id)"
        " WHERE g.label = 'dynamic_programming' AND a.failure_type <> 'none'"
        " AND s.attempted_date_local >= date(?, '-60 days') GROUP BY 1", (TODAY,)))
    assert rows == {"wrong_approach": 6, "implementation_bug": 1, "too_slow": 1}, \
        "all failed DP sessions in the lookback, retries included (gaps count them)"


def test_dw3_worst_three_returns_four_because_of_the_tie_at_third(con):
    ranked = sorted(((in_time / p, label) for label, (p, _, in_time) in topics(con).items() if p >= 5))
    third = ranked[2][0]
    worst = [label for rate, label in ranked if rate <= third]
    assert set(worst) == {"binary_search", "dynamic_programming", "stack", "greedy"}


def test_dw3_best_three_exclude_the_thin_topic(con):
    ranked = sorted(((-in_time / p, label) for label, (p, _, in_time) in topics(con).items() if p >= 5))
    assert {label for _, label in ranked[:3]} == {"two_pointers", "heap", "hash_map"}


def test_dw3_graphs_are_not_seen_in_a_while_oldest_first(con):
    rows = con.execute(
        "SELECT slug, max(attempted_date_local) AS last FROM sessions GROUP BY slug"
        " HAVING last < date(?, '-60 days') ORDER BY last", (TODAY,)).fetchall()
    assert {s for s, _ in rows} == BFS_SLUGS
    lasts = [last for _, last in rows]
    assert lasts == sorted(lasts)
    assert all(last <= con.execute("SELECT date(?, '-75 days')", (TODAY,)).fetchone()[0] for last in lasts), "70+ days"


def test_dw3_not_practiced_lists_every_label_without_problems(con):
    labels = {r[0] for r in con.execute("SELECT label FROM algorithm_labels")}
    assert labels - set(topics(con)) == UNUSED | {"bfs"}, "in the 60-day lookback, bfs is not practiced too"
    all_time = topics(con, back="-100000 days")
    assert labels - set(all_time) == UNUSED
    assert verdict(all_time["bfs"][0], all_time["bfs"][2]) == "needs_more_reps", "all time: 4 bfs problems"


# ------------------------------------------------------------------ the traps: the wrong way must give another answer

def test_trap_stack_scoring_the_latest_session_flips_the_verdict(con):
    # Wrong: score each problem by its latest session instead of its window's cold attempt.
    p, in_time = con.execute(
        "WITH last AS (SELECT s.slug, s.status, s.time_to_finish_min, p.difficulty,"
        "  ROW_NUMBER() OVER (PARTITION BY s.slug ORDER BY s.attempted_at_utc DESC) AS rn"
        "  FROM sessions s JOIN problems p USING (slug))"
        " SELECT count(*), sum(l.status = 'passed' AND l.time_to_finish_min <= t.target_min)"
        " FROM last l JOIN time_targets t USING (difficulty) JOIN problem_topics pt ON pt.slug = l.slug"
        " WHERE l.rn = 1 AND pt.label = 'stack'").fetchone()
    assert verdict(p, in_time) == "strength" != APPROVED["stack"][3]


def test_trap_binary_search_counting_solved_flips_the_verdict(con):
    p, solved, _ = topics(con)["binary_search"]
    assert verdict(p, solved) == "strength" != APPROVED["binary_search"][3]


def test_trap_heap_counting_every_session_flips_the_verdict(con):
    sessions, passed = con.execute(
        "SELECT count(*), sum(s.status = 'passed') FROM sessions s JOIN session_algorithms g USING (session_id)"
        " WHERE g.label = 'heap'").fetchone()
    assert (sessions, passed) == (11, 6)
    assert passed / sessions < 0.8 and APPROVED["heap"][3] == "strength"


def test_trap_two_pointers_counting_the_unknown_session_changes_the_count(con):
    n = con.execute("SELECT count(DISTINCT c.slug) FROM counted_attempts c JOIN problem_topics t ON t.slug = c.slug"
                    " WHERE t.label = 'two_pointers' AND c.is_latest = 1").fetchone()[0]
    assert n == 11 != APPROVED["two_pointers"][0]


def test_trap_limit_3_drops_one_of_the_tied_topics(con):
    ranked = sorted(((in_time / p, label) for label, (p, _, in_time) in topics(con).items() if p >= 5))
    assert ranked[2][0] == ranked[3][0], "3rd and 4th are tied"
    assert len(ranked[:3]) == 3 < 4


def test_trap_hash_map_strictly_above_80_flips_the_verdict(con):
    p, _, in_time = topics(con)["hash_map"]
    assert in_time / p == 0.8
    assert ("strength" if in_time / p > 0.8 else "struggle") != APPROVED["hash_map"][3]


def test_trap_trie_ranked_without_the_minimum_enters_the_best(con):
    ranked = sorted(((-in_time / p, label) for label, (p, _, in_time) in topics(con).items()))
    best = {label for rate, label in ranked if rate == ranked[0][0]}
    assert "trie" in best, "without the 5-problem minimum, trie ties for best"


def test_trap_bfs_all_time_is_not_the_60_day_answer(con):
    assert "bfs" not in topics(con) and "bfs" in topics(con, back="-100000 days")
