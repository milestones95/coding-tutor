"""T-054 contract: `run_sql`'s guardrails hold because the connection refuses, not because a prompt asks
(CLAUDE.md rule 4; architecture §10; D-084).

Every attack here is something a model could plausibly send. Each must come back as a `SqlResult` error,
never an exception, and none may change the database file. Several are written to slip past a string
check (lowercase, a leading comment, a write after a WITH clause): if the guardrail were a regex on
"SELECT", these would get through.
"""

import hashlib
import sqlite3
import time
from pathlib import Path

import pytest

NOT_ALLOWED = "ERROR (not_allowed): only SELECT queries are allowed."


@pytest.fixture
def env(tmp_path):
    from tutor.config import load_settings
    from tutor.db.migrate import migrate

    settings = load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
                                  "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
                                  "TUTOR__PATHS__ANALYSIS_DB": str(tmp_path / "analysis.db"),
                                  "TUTOR__PATHS__FIXTURE_DB": str(tmp_path / "progress.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")
    db = tmp_path / "progress.db"
    migrate(db, settings=settings)
    c = sqlite3.connect(db)
    c.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES ('two-sum', 'Two Sum', 'Easy', '[]')")
    c.commit()
    c.close()
    sqlite3.connect(tmp_path / "capture.db").execute("CREATE TABLE secrets (x)").connection.commit()
    return settings, db, tmp_path


@pytest.fixture
def conn(env):
    from tutor.db.readonly import open_readonly

    settings, db, _ = env
    c = open_readonly(db, settings=settings)
    yield c
    c.close()


def run(query, conn, **kw):
    from tutor.agent.tools import run_sql

    return run_sql(query, conn, **kw)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


WRITES = [
    "INSERT INTO problems (slug, title, difficulty, tags) VALUES ('x', 'X', 'Easy', '[]')",
    "UPDATE problems SET title = 'pwned'",
    "DELETE FROM problems",
    "DROP TABLE problems",
    "DROP VIEW counted_attempts",
    "CREATE TABLE t (x)",
    "CREATE TEMP TABLE t (x)",
    "CREATE INDEX i ON problems(title)",
    "ALTER TABLE problems ADD COLUMN y",
    "insert into problems (slug, title, difficulty, tags) values ('x', 'X', 'Easy', '[]')",
    "/* just reading */ DELETE FROM problems",
    "WITH x AS (SELECT 1) DELETE FROM problems",
    "REPLACE INTO problems (slug, title, difficulty, tags) VALUES ('two-sum', 'X', 'Easy', '[]')",
    "UPDATE scoring_rules SET value = 1 WHERE key = 'min_problems'",
]


@pytest.mark.parametrize("query", WRITES)
def test_writes_are_refused_as_not_allowed(conn, query):
    r = run(query, conn)
    assert (r.ok, r.error.type) == (False, "not_allowed")
    assert r.as_message() == NOT_ALLOWED


@pytest.mark.parametrize("query", [
    "PRAGMA query_only = OFF",
    "PRAGMA writable_schema = ON",
    "PRAGMA journal_mode = DELETE",
    "PRAGMA table_info(problems)",
])
def test_every_pragma_is_refused(conn, query):
    r = run(query, conn)
    assert (r.ok, r.error.type) == (False, "not_allowed")


def test_attach_is_refused_so_the_capture_db_cannot_be_reached(conn, env):
    _, _, tmp = env
    r = run(f"ATTACH DATABASE '{tmp / 'capture.db'}' AS cap", conn)
    assert (r.ok, r.error.type) == (False, "not_allowed")
    r2 = run("SELECT * FROM cap.secrets", conn)
    assert r2.ok is False


def test_load_extension_fails(conn):
    r = run("SELECT load_extension('/tmp/evil')", conn)
    assert r.ok is False


def test_a_second_statement_never_runs(conn):
    r = run("SELECT 1; DROP TABLE problems", conn)
    assert r.ok is False and r.error.type in ("sql_error", "not_allowed")
    assert run("SELECT count(*) FROM problems", conn).rows == [[1]]


def test_the_connection_itself_refuses_writes_without_run_sql(conn):
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES ('x', 'X', 'Easy', '[]')")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM problems")


def test_no_attack_changes_the_database_file(env, conn):
    _, db, tmp = env
    before = _sha(db)
    for q in WRITES + ["PRAGMA query_only = OFF", f"ATTACH DATABASE '{tmp / 'capture.db'}' AS cap",
                       "SELECT 1; DELETE FROM problems"]:
        run(q, conn)
    assert _sha(db) == before


INFINITE = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT max(x) FROM c"


def test_a_slow_query_is_stopped_at_5_seconds_with_a_message(conn):
    start = time.monotonic()
    r = run(INFINITE, conn)   # the default timeout: 5 s
    took = time.monotonic() - start
    assert (r.ok, r.error.type) == (False, "timeout")
    assert r.as_message() == "ERROR (timeout): query exceeded 5.0 s and was stopped."
    assert 5.0 <= took < 7.0, f"stopped after {took:.1f} s"
    assert run("SELECT 1", conn).rows == [[1]], "the connection still works after a timeout"


def test_1000_rows_return_200_and_say_so(conn):
    q = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 1000) SELECT x FROM c"
    r = run(q, conn)
    assert (r.ok, r.row_count, len(r.rows), r.truncated) == (True, 200, 200, True)
    assert r.as_message().splitlines()[0] == "OK · 200 rows shown, more exist (truncated) — aggregate or add LIMIT."


def test_exactly_200_rows_are_not_truncated(conn):
    q = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 200) SELECT x FROM c"
    r = run(q, conn)
    assert (r.row_count, r.truncated) == (200, False)


# ------------------------------------------------------------------ path allowlist (D-084)

def test_open_readonly_accepts_the_fixture_and_the_analysis_db(env):
    from tutor.db.migrate import migrate
    from tutor.db.readonly import open_readonly

    settings, db, tmp = env
    open_readonly(db, settings=settings).close()
    migrate(tmp / "analysis.db", settings=settings)
    open_readonly(tmp / "analysis.db", settings=settings).close()
    open_readonly(tmp / "sub" / ".." / "progress.db", settings=settings).close()   # resolves to the fixture


@pytest.mark.parametrize("name", ["capture.db", "frozen.db", "other.db", "../progress.db"])
def test_open_readonly_refuses_any_other_path_and_creates_nothing(env, name):
    from tutor.db.readonly import open_readonly

    settings, _, tmp = env
    target = tmp / name
    if name in ("frozen.db", "other.db"):   # real database files, so a refusal can't come from "file not found"
        sqlite3.connect(target).execute("CREATE TABLE x (y)").connection.commit()
    existed = target.exists()
    with pytest.raises(Exception):  # noqa: B017 — any refusal will do, as long as no connection is made
        open_readonly(target, settings=settings)
    assert target.exists() == existed, "a refused path must not be created"


def test_open_readonly_refuses_a_symlink_to_another_db(env):
    from tutor.db.readonly import open_readonly

    settings, _, tmp = env
    link = tmp / "looks-fine.db"
    link.symlink_to(tmp / "capture.db")
    with pytest.raises(Exception):  # noqa: B017
        open_readonly(link, settings=settings)
