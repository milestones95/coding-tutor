"""Builder's unit tests for `run_sql` internals (T-054). No network, no LLM."""

import sqlite3

import pytest

from tutor.agent.tools import SqlResult, run_sql
from tutor.db.readonly import ALLOWED_ACTIONS, ReadOnlyPathError, _authorize


class _Raising:
    """A stand-in connection whose execute raises the given error."""

    def __init__(self, error):
        self.error = error

    def set_progress_handler(self, *_):
        pass

    def execute(self, _):
        raise self.error


def _err(message, code):
    e = sqlite3.DatabaseError(message)
    e.sqlite_errorcode = code
    return e


def test_not_allowed_is_decided_by_the_error_code_not_the_text():
    r = run_sql("SELECT 1", _Raising(_err("whatever the text says", sqlite3.SQLITE_AUTH)))
    assert r.error.type == "not_allowed"
    r2 = run_sql("SELECT 1", _Raising(_err("not authorized", sqlite3.SQLITE_ERROR)))
    assert r2.error.type == "sql_error", "text that looks like a refusal isn't one"


def test_an_unexpected_value_error_is_a_result():
    r = run_sql("SELECT 1", _Raising(ValueError("odd input")))
    assert (r.ok, r.error.type, r.error.message) == (False, "sql_error", "odd input")


def test_the_deadline_does_not_outlive_its_query():
    conn = sqlite3.connect(":memory:")
    slow = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT max(x) FROM c"
    assert run_sql(slow, conn, timeout_s=0.05).error.type == "timeout"
    # A query well past the first deadline's moment must not be stopped by it.
    work = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 300000) SELECT max(x) FROM c"
    r = run_sql(work, conn, timeout_s=10)
    assert (r.ok, r.rows) == (True, [[300000]])


def test_an_integer_timeout_still_reads_as_seconds_with_a_decimal():
    conn = sqlite3.connect(":memory:")
    slow = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT max(x) FROM c"
    r = run_sql(slow, conn, timeout_s=0)
    assert r.as_message() == "ERROR (timeout): query exceeded 0.0 s and was stopped."


def test_cells_are_written_with_str_and_null():
    r = SqlResult(ok=True, columns=["a", "b", "c"], rows=[[1, 2.5, None]], row_count=1)
    assert r.as_message().splitlines()[-1] == "1 | 2.5 | NULL"


def test_the_authorizer_allows_only_reading():
    assert _authorize(sqlite3.SQLITE_SELECT) == sqlite3.SQLITE_OK
    assert _authorize(sqlite3.SQLITE_READ, "problems", "slug", "main", None) == sqlite3.SQLITE_OK
    for action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_PRAGMA,
                   sqlite3.SQLITE_CREATE_TEMP_TABLE, sqlite3.SQLITE_TRANSACTION):
        assert _authorize(action) == sqlite3.SQLITE_DENY
    assert len(ALLOWED_ACTIONS) == 4


def test_a_refused_path_is_a_value_error():
    assert issubclass(ReadOnlyPathError, ValueError)


@pytest.mark.parametrize("q", ["SELECT 1", "  SELECT 1  "])
def test_surrounding_whitespace_is_fine(q):
    assert run_sql(q, sqlite3.connect(":memory:")).rows == [[1]]
