"""T-054 acceptance: `run_sql` never raises, reads what the agent needs, and shows the model exactly
§10's text (architecture §10; D-084).

`as_message()` is the model's whole view of a query, so its format is pinned character for character:
a change there changes what every agent run sees, and needs a prompt-level eval run like any prompt edit.
"""

import sqlite3

import pytest


@pytest.fixture
def conn(tmp_path):
    from tutor.config import load_settings
    from tutor.db.migrate import migrate
    from tutor.db.readonly import open_readonly

    settings = load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
                                  "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
                                  "TUTOR__PATHS__ANALYSIS_DB": str(tmp_path / "analysis.db"),
                                  "TUTOR__PATHS__FIXTURE_DB": str(tmp_path / "progress.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")
    db = tmp_path / "progress.db"
    migrate(db, settings=settings)
    w = sqlite3.connect(db)
    w.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES ('two-sum', 'Two Sum', 'Easy', '[]')")
    for sid, at, status, minutes in (("s1", "2026-10-01T10:00:00.000Z", "failed_wrong_answer", 20.0),
                                     ("s2", "2026-10-03T10:00:00.000Z", "passed", 9.0),
                                     ("s3", "2026-11-01T10:00:00.000Z", "passed", 12.0)):
        w.execute("INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min,"
                  " status, status_source, run_count, submit_count, loaded_at)"
                  " VALUES (?, 'two-sum', ?, substr(?, 1, 10), ?, ?, 'capture_submit', 1, 1, 't')",
                  (sid, at, at, minutes, status))
        w.execute("INSERT INTO session_analysis (session_id, condenser_version, updated_at) VALUES (?, 'c1', 'u')", (sid,))
        w.execute("INSERT INTO session_algorithms (session_id, label) VALUES (?, 'hash_map')", (sid,))
    w.commit()
    w.close()
    c = open_readonly(db, settings=settings)
    yield c
    c.close()


def run(query, conn, **kw):
    from tutor.agent.tools import run_sql

    return run_sql(query, conn, **kw)


# ------------------------------------------------------------------ Done when 2: never raises

@pytest.mark.parametrize(("query", "kind"), [
    ("SELEC slug FROM problems", "sql_error"),
    ("SELECT * FROM no_such_table", "sql_error"),
    ("SELECT nosuch FROM problems", "sql_error"),
    ("SELECT 'unclosed", "sql_error"),
    ("", "empty_query"),
    ("   \n\t ", "empty_query"),
])
def test_dw2_a_bad_query_is_a_result_not_an_exception(conn, query, kind):
    r = run(query, conn)
    assert (r.ok, r.error.type) == (False, kind)
    assert (r.rows, r.row_count, r.truncated) == ([], 0, False)
    assert r.as_message().startswith(f"ERROR ({kind}): ")


def test_dw2_unicode_and_a_huge_query_do_not_raise(conn):
    assert run("SELECT 'café ✓' AS s", conn).rows == [["café ✓"]]
    assert run("SELECT " + " + ".join(["1"] * 500), conn).rows == [[500]]


def test_dw2_a_closed_connection_is_a_result_not_an_exception(conn):
    conn.close()
    r = run("SELECT 1", conn)
    assert r.ok is False and r.error is not None


def test_dw2_a_short_timeout_is_honoured(conn):
    r = run("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT max(x) FROM c", conn, timeout_s=0.3)
    assert r.as_message() == "ERROR (timeout): query exceeded 0.3 s and was stopped."


def test_dw2_max_rows_is_a_parameter(conn):
    r = run("SELECT session_id FROM sessions ORDER BY session_id", conn, max_rows=2)
    assert (r.rows, r.row_count, r.truncated) == ([["s1"], ["s2"]], 2, True)


# ------------------------------------------------------------------ what the agent must be able to read

def test_the_scoring_views_are_readable_through_run_sql(conn):
    r = run("SELECT cold_session_id, window_no, is_latest FROM counted_attempts ORDER BY window_no", conn)
    assert r.ok, r.as_message()
    assert r.rows == [["s1", 1, 0], ["s3", 2, 1]]
    t = run("SELECT slug, label, topic_source FROM problem_topics", conn)
    assert t.rows == [["two-sum", "hash_map", "passed"]]


def test_the_schema_can_be_read_without_pragma(conn):
    r = run("SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name", conn)
    assert ["counted_attempts"] in r.rows and ["problem_topics"] in r.rows


def test_a_result_carries_columns_plain_lists_and_timing(conn):
    r = run("SELECT session_id, time_to_finish_min FROM sessions ORDER BY session_id", conn)
    assert r.columns == ["session_id", "time_to_finish_min"]
    assert r.rows == [["s1", 20.0], ["s2", 9.0], ["s3", 12.0]]
    assert all(type(row) is list for row in r.rows), "rows are lists, so the trajectory log can store them as JSON"
    assert (r.row_count, r.truncated, r.error) == (3, False, None)
    assert isinstance(r.elapsed_ms, int) and r.elapsed_ms >= 0


# ------------------------------------------------------------------ Done when 3: as_message() formats

def test_dw3_ok_format(conn):
    q = ("SELECT 'two-sum' AS slug, 2 AS attempts, 1.0 AS pass_rate"
         " UNION ALL SELECT 'a', 1, 0.5 UNION ALL SELECT 'b', 3, NULL")
    assert run(q, conn).as_message() == (
        "OK · 3 rows · columns: slug, attempts, pass_rate\n"
        "slug | attempts | pass_rate\n"
        "two-sum | 2 | 1.0\n"
        "a | 1 | 0.5\n"
        "b | 3 | NULL")


def test_dw3_one_row_reads_1_row(conn):
    assert run("SELECT 1 AS x", conn).as_message() == "OK · 1 row · columns: x\nx\n1"


def test_dw3_no_rows_shows_the_columns(conn):
    assert run("SELECT slug FROM problems WHERE 0", conn).as_message() == "OK · 0 rows · columns: slug\nslug"


def test_dw3_a_truncated_result_still_shows_its_rows(conn):
    q = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 250) SELECT x FROM c"
    lines = run(q, conn).as_message().splitlines()
    assert lines[0] == "OK · 200 rows shown, more exist (truncated) — aggregate or add LIMIT."
    assert lines[1] == "x"
    assert lines[2:] == [str(i) for i in range(1, 201)]


def test_dw3_error_formats(conn):
    assert run("SELECT nosuch FROM problems", conn).as_message() == "ERROR (sql_error): no such column: nosuch"
    assert run("DELETE FROM problems", conn).as_message() == "ERROR (not_allowed): only SELECT queries are allowed."


def test_dw3_the_tool_spec_is_section_10s():
    from tutor.agent.tools import RUN_SQL

    assert RUN_SQL.name == "run_sql"
    assert RUN_SQL.description == "Run one read-only SQLite SELECT against the practice database."
    assert RUN_SQL.parameters == {"type": "object", "properties": {"query": {"type": "string"}},
                                  "required": ["query"], "additionalProperties": False}
