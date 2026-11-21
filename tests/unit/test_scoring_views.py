"""Builder's unit tests for migration 0005's views (architecture §17.4 lists the windowing cases).

The acceptance tests (T-053) check the rules; these check internals the agent will rely on: windows are
numbered without gaps, an unscorable latest window is still the latest, and the views take their numbers
from `scoring_rules` / `time_targets` rather than having them written into the SQL.
"""

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

DAY0 = datetime(2026, 9, 1, 9, 0, tzinfo=UTC)


@pytest.fixture
def con(tmp_path):
    from tutor.config import load_settings
    from tutor.db.migrate import migrate

    settings = load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
                                  "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")
    path = tmp_path / "a.db"
    migrate(path, settings=settings)
    c = sqlite3.connect(path)
    c.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES ('p', 'P', 'Medium', '[]')")
    yield c
    c.close()


def _add(con, sid, day, status="passed", minutes=10.0):
    when = DAY0 + timedelta(days=day)
    con.execute(
        "INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min, status,"
        " status_source, run_count, submit_count, loaded_at) VALUES (?, 'p', ?, ?, ?, ?, 'capture_submit', 1, 1, 't')",
        (sid, when.strftime("%Y-%m-%dT%H:%M:%S.000Z"), when.date().isoformat(), minutes, status))


def _windows(con):
    return con.execute("SELECT window_no, cold_session_id, sessions_in_window, is_latest, scorable"
                       " FROM counted_attempts WHERE slug = 'p' ORDER BY window_no").fetchall()


def test_window_numbers_run_without_gaps_over_a_long_chain(con):
    for i, day in enumerate((0, 14, 28, 42, 56, 70)):
        _add(con, f"s{i}", day)
    assert [w[0] for w in _windows(con)] == [1, 2, 3, 4, 5, 6]


def test_sessions_in_window_counts_each_window_separately(con):
    for sid, day in (("a", 0), ("b", 1), ("c", 2), ("d", 20), ("e", 21)):
        _add(con, sid, day)
    assert [(w[1], w[2]) for w in _windows(con)] == [("a", 3), ("d", 2)]


def test_an_unknown_latest_window_is_still_latest_but_not_scorable(con):
    # The agent must filter on `scorable`, not expect `is_latest` to skip a missing verdict.
    _add(con, "old", 0, status="passed")
    _add(con, "new", 30, status="unknown")
    assert [(w[1], w[3], w[4]) for w in _windows(con)] == [("old", 0, 1), ("new", 1, 0)]


def test_the_window_length_comes_from_scoring_rules(con):
    _add(con, "a", 0)
    _add(con, "b", 8)
    assert [w[1] for w in _windows(con)] == ["a"], "8 days is inside the 14-day window"
    con.execute("UPDATE scoring_rules SET value = 7 WHERE key = 'retry_window_days'")
    assert [w[1] for w in _windows(con)] == ["a", "b"], "with a 7-day window, day 8 opens a new one"


def test_the_time_target_comes_from_time_targets(con):
    _add(con, "a", 0, minutes=20)

    def in_time():
        return con.execute("SELECT passed_in_time, target_min FROM counted_attempts WHERE slug = 'p'").fetchone()

    assert in_time() == (1, 25.0)
    con.execute("UPDATE time_targets SET target_min = 18 WHERE difficulty = 'Medium'")
    assert in_time() == (0, 18.0)


def test_a_problem_with_one_session_has_one_cold_latest_window(con):
    _add(con, "only", 0, status="failed_wrong_answer")
    assert _windows(con) == [(1, "only", 1, 1, 1)]
