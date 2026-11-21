"""T-053 acceptance: migration 0005 and the Part 2 scoring views (architecture §17.2 – §17.4; D-073 – D-075).

Black-box against the views' columns as §17.4 defines them. Every input is hand-built and small, so the
right answer can be worked out on paper: the comments next to each case show the arithmetic.

Rules being checked (the human's, D-073 – D-075):
- A problem's sessions group into 14-day retry windows, anchored at the window's first session. The first
  session at least 14 days after the window's *start* opens the next window; retries never extend one.
- A window is scored by its cold (first) attempt only. A problem is scored by its latest window.
- Pass = passed within the difficulty's target (Easy 15, Medium 25, Hard 40 min); `solved` = passed at
  any time. A cold attempt with no captured verdict (`unknown`) is not scorable.
- A problem's topics are the labels of its passed sessions; if it never passed, the labels of all of them.
"""

import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MIGRATIONS = REPO / "src" / "tutor" / "db" / "migrations"
DAY0 = datetime(2026, 10, 1, 10, 0, tzinfo=UTC)


@pytest.fixture
def settings(tmp_path):
    from tutor.config import load_settings

    return load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
                              "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
                              "TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")


def migrate(*a, **kw):
    from tutor.db.migrate import migrate as m

    return m(*a, **kw)


@pytest.fixture
def con(tmp_path, settings):
    path = tmp_path / "analysis.db"
    migrate(path, settings=settings)
    c = sqlite3.connect(path)
    yield c
    c.close()


def _problem(con, slug, difficulty="Medium"):
    con.execute("INSERT OR IGNORE INTO problems (slug, title, difficulty, tags) VALUES (?, ?, ?, '[]')",
                (slug, slug.title(), difficulty))


def _session(con, sid, slug, *, at, status="passed", minutes=10.0, labels=("hash_map",), difficulty="Medium"):
    """One session `at` = a timedelta after DAY0 (or a datetime)."""
    _problem(con, slug, difficulty)
    when = DAY0 + at if isinstance(at, timedelta) else at
    con.execute(
        "INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min, status,"
        " status_source, run_count, submit_count, loaded_at) VALUES (?, ?, ?, ?, ?, ?, 'capture_submit', 1, 1, 't')",
        (sid, slug, when.strftime("%Y-%m-%dT%H:%M:%S.000Z"), when.date().isoformat(), minutes, status))
    con.execute("INSERT INTO session_analysis (session_id, condenser_version, updated_at) VALUES (?, 'c1', 'u')", (sid,))
    for label in labels:
        con.execute("INSERT INTO session_algorithms (session_id, label) VALUES (?, ?)", (sid, label))


def _attempts(con, slug):
    """counted_attempts rows for one problem, as dicts, in window order."""
    cur = con.execute("SELECT * FROM counted_attempts WHERE slug = ? ORDER BY window_no", (slug,))
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def _cold(con, slug):
    return [(r["window_no"], r["cold_session_id"]) for r in _attempts(con, slug)]


# ------------------------------------------------------------------ Done when 1: 0005 applies, rows kept

def test_dw1_a_fresh_db_migrates_through_0005(tmp_path, settings):
    assert migrate(tmp_path / "fresh.db", settings=settings)[:5] == [1, 2, 3, 4, 5]


def test_dw1_0005_header_says_existing_rows_are_untouched():
    text = next(MIGRATIONS.glob("0005_*.sql")).read_text()
    header = " ".join(line for line in text.splitlines() if line.startswith("--")).lower()
    assert "existing rows" in header and "untouched" in header


def _dump(path):
    c = sqlite3.connect(path)
    tables = [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT IN ('schema_migrations') ORDER BY name")]
    out = {t: sorted(c.execute(f"SELECT * FROM {t}").fetchall(), key=repr) for t in tables}
    c.close()
    return out


def test_dw1_a_version_4_db_upgrades_and_keeps_every_row(tmp_path, settings):
    upto4 = tmp_path / "upto-0004"
    upto4.mkdir()
    for p in sorted(MIGRATIONS.glob("000[1234]_*.sql")):
        shutil.copy(p, upto4 / p.name)
    path = tmp_path / "v4.db"
    assert migrate(path, settings=settings, migrations_dir=upto4) == [1, 2, 3, 4]
    c = sqlite3.connect(path)
    _session(c, "a1", "alpha", at=timedelta(0), status="failed_wrong_answer", labels=("dynamic_programming",))
    _session(c, "a2", "alpha", at=timedelta(days=3), labels=("dynamic_programming", "greedy"))
    _session(c, "b1", "beta", at=timedelta(days=5), status="unknown", labels=())
    c.execute("UPDATE session_analysis SET failure_type = 'wrong_approach', failure_type_source = 'llm',"
              " failure_explanation = 'e', timeline_summary = 's' WHERE session_id = 'a1'")
    c.commit()
    c.close()
    before = _dump(path)

    assert migrate(path, settings=settings)[:1] == [5]
    after = _dump(path)
    for table, rows in before.items():
        assert after[table] == rows, f"{table} changed: 0005 must leave existing rows untouched"
    assert migrate(path, settings=settings) == [], "a second run applies nothing"


def test_dw1_the_views_exist(con):
    views = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'view'")}
    assert {"problem_topics", "counted_attempts"} <= views


# ------------------------------------------------------------------ Done when 3: counted_attempts

def test_dw3_a_same_day_retry_is_one_window_scored_by_the_first_session(con):
    _session(con, "s1", "p", at=timedelta(hours=0), status="failed_wrong_answer")
    _session(con, "s2", "p", at=timedelta(hours=2))
    rows = _attempts(con, "p")
    assert [(r["window_no"], r["cold_session_id"], r["sessions_in_window"]) for r in rows] == [(1, "s1", 2)]


def test_dw3_a_fail_then_a_pass_inside_one_window_is_scored_as_the_fail(con):
    _session(con, "s1", "p", at=timedelta(0), status="failed_wrong_answer", minutes=20)
    _session(con, "s2", "p", at=timedelta(days=4), status="passed", minutes=8)
    (row,) = _attempts(con, "p")
    assert (row["cold_session_id"], row["status"], row["solved"], row["passed_in_time"]) == \
        ("s1", "failed_wrong_answer", 0, 0)


def test_dw3_day_13_and_a_bit_is_a_retry_day_14_opens_a_window(con):
    # q: 13 days 23:59 after the start → same window. r: exactly 14 days → new window.
    _session(con, "q1", "q", at=timedelta(0))
    _session(con, "q2", "q", at=timedelta(days=13, hours=23, minutes=59))
    _session(con, "r1", "r", at=timedelta(0))
    _session(con, "r2", "r", at=timedelta(days=14))
    assert _cold(con, "q") == [(1, "q1")]
    assert _cold(con, "r") == [(1, "r1"), (2, "r2")]


def test_dw3_daily_retries_on_days_0_to_13_stay_one_window(con):
    for d in range(14):
        _session(con, f"d{d:02}", "daily", at=timedelta(days=d))
    rows = _attempts(con, "daily")
    assert [(r["cold_session_id"], r["sessions_in_window"]) for r in rows] == [("d00", 14)]


def test_dw3_retries_never_extend_a_window(con):
    # days 0, 10, 20: day 20 is 20 days after the window's start (day 0), not 10 after the retry → new window.
    _session(con, "w0", "w", at=timedelta(days=0))
    _session(con, "w10", "w", at=timedelta(days=10))
    _session(con, "w20", "w", at=timedelta(days=20))
    assert _cold(con, "w") == [(1, "w0"), (2, "w20")]
    assert [r["sessions_in_window"] for r in _attempts(con, "w")] == [2, 1]


def test_dw3_the_next_window_is_anchored_at_its_own_first_session(con):
    # days 0, 15, 28, 29: window 2 starts day 15; day 28 is 13 after it (retry), day 29 is 14 after (window 3).
    for sid, d in (("x0", 0), ("x15", 15), ("x28", 28), ("x29", 29)):
        _session(con, sid, "x", at=timedelta(days=d))
    assert _cold(con, "x") == [(1, "x0"), (2, "x15"), (3, "x29")]


def test_dw3_only_the_latest_window_is_latest(con):
    _session(con, "o1", "o", at=timedelta(days=0), status="failed_wrong_answer")
    _session(con, "o2", "o", at=timedelta(days=30))
    _session(con, "o3", "o", at=timedelta(days=31), status="failed_runtime_error")
    assert [(r["cold_session_id"], r["is_latest"]) for r in _attempts(con, "o")] == [("o1", 0), ("o2", 1)]


def test_dw3_an_unknown_cold_attempt_is_not_scorable(con):
    _session(con, "u1", "u", at=timedelta(0), status="unknown")
    _session(con, "k1", "k", at=timedelta(0), status="failed_wrong_answer")
    assert _attempts(con, "u")[0]["scorable"] == 0
    assert _attempts(con, "k")[0]["scorable"] == 1, "a failure is scorable; only a missing verdict isn't"


@pytest.mark.parametrize(("difficulty", "minutes", "in_time"), [
    ("Easy", 15.0, 1), ("Easy", 15.1, 0),
    ("Medium", 25.0, 1), ("Medium", 25.1, 0),
    ("Hard", 40.0, 1), ("Hard", 40.1, 0),
])
def test_dw3_passed_in_time_uses_the_difficulty_target_inclusive(con, difficulty, minutes, in_time):
    _session(con, "t1", "t", at=timedelta(0), minutes=minutes, difficulty=difficulty)
    (row,) = _attempts(con, "t")
    assert (row["solved"], row["passed_in_time"], row["target_min"], row["difficulty"]) == \
        (1, in_time, {"Easy": 15, "Medium": 25, "Hard": 40}[difficulty], difficulty)


def test_dw3_a_fast_failure_is_neither_solved_nor_passed_in_time(con):
    _session(con, "f1", "f", at=timedelta(0), status="failed_too_slow", minutes=5)
    (row,) = _attempts(con, "f")
    assert (row["solved"], row["passed_in_time"]) == (0, 0)


def test_dw3_the_row_carries_the_cold_sessions_facts(con):
    _session(con, "c1", "c", at=timedelta(days=2, hours=3), status="passed", minutes=12.5)
    (row,) = _attempts(con, "c")
    assert row["attempted_at_utc"] == "2026-10-03T13:00:00.000Z"
    assert row["attempted_date_local"] == "2026-10-03"
    assert (row["status"], row["time_to_finish_min"]) == ("passed", 12.5)


def test_dw3_sessions_at_the_same_instant_are_ordered_by_session_id(con):
    _session(con, "z-b", "z", at=timedelta(0), status="failed_wrong_answer")
    _session(con, "z-a", "z", at=timedelta(0), status="passed")
    assert _cold(con, "z") == [(1, "z-a")]


def test_dw3_problems_are_windowed_independently(con):
    _session(con, "m1", "m", at=timedelta(days=0))
    _session(con, "n1", "n", at=timedelta(days=5))
    _session(con, "m2", "m", at=timedelta(days=10))
    assert _cold(con, "m") == [(1, "m1")]
    assert _cold(con, "n") == [(1, "n1")]


def test_dw3_one_row_per_window_even_with_two_labels(con):
    _session(con, "l1", "l", at=timedelta(0), labels=("dynamic_programming", "greedy"))
    assert len(_attempts(con, "l")) == 1


# ------------------------------------------------------------------ Done when 4: problem_topics

def _topics(con, slug):
    return sorted(con.execute("SELECT label, topic_source FROM problem_topics WHERE slug = ?", (slug,)).fetchall())


def test_dw4_a_problem_that_passed_takes_only_its_passed_sessions_labels(con):
    _session(con, "a1", "a", at=timedelta(0), status="failed_wrong_answer", labels=("greedy",))
    _session(con, "a2", "a", at=timedelta(days=20), status="passed", labels=("dynamic_programming",))
    assert _topics(con, "a") == [("dynamic_programming", "passed")]


def test_dw4_a_pass_over_the_time_target_still_counts_as_passed_for_topics(con):
    # topic_source follows status = 'passed', not passed_in_time (§17.1).
    _session(con, "b1", "b", at=timedelta(0), status="passed", minutes=90, labels=("binary_search",))
    assert _topics(con, "b") == [("binary_search", "passed")]


def test_dw4_a_never_passed_problem_takes_all_its_labels(con):
    _session(con, "n1", "n", at=timedelta(0), status="failed_wrong_answer", labels=("greedy",))
    _session(con, "n2", "n", at=timedelta(days=1), status="not_submitted", labels=("dynamic_programming",))
    assert _topics(con, "n") == [("dynamic_programming", "unpassed"), ("greedy", "unpassed")]


def test_dw4_a_two_label_problem_counts_in_both_topics(con):
    _session(con, "t1", "t", at=timedelta(0), labels=("heap", "greedy"))
    assert _topics(con, "t") == [("greedy", "passed"), ("heap", "passed")]
    joined = con.execute("SELECT DISTINCT label FROM counted_attempts c JOIN problem_topics t ON t.slug = c.slug"
                         " WHERE c.slug = 't'").fetchall()
    assert sorted(r[0] for r in joined) == ["greedy", "heap"]


def test_dw4_a_label_repeated_across_sessions_appears_once(con):
    _session(con, "r1", "r", at=timedelta(0), labels=("stack",))
    _session(con, "r2", "r", at=timedelta(days=20), labels=("stack",))
    assert _topics(con, "r") == [("stack", "passed")]


def test_dw4_a_problem_with_no_labels_has_no_topics(con):
    _session(con, "e1", "e", at=timedelta(0), labels=())
    assert _topics(con, "e") == []
