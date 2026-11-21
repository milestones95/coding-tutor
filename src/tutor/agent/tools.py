"""`run_sql`, the Progress Agent's one data tool (architecture §10; CLAUDE.md rule 4; D-084).

`run_sql` never raises. Every failure becomes a `SqlResult` with an error, because the loop sends the
result back to the model as a message (§9): a bad query is something the model can fix, not a crash.

What the guardrails are made of:
- read-only and statement allowlist: the connection from `tutor.db.readonly.open_readonly`
- one statement: `sqlite3` refuses a string with two statements
- timeout: a progress handler stops the query once a deadline passes (it covers fetching too)
- row cap: fetch `max_rows + 1` rows; if the extra one exists, more rows existed
"""

import sqlite3
import time
from typing import Any, Literal

from pydantic import BaseModel

from tutor.llm.messages import ToolSpec

PROGRESS_EVERY = 1_000   # SQLite VM instructions between deadline checks: cheap, and well under 1 ms apart


class SqlError(BaseModel):
    type: Literal["sql_error", "not_allowed", "timeout", "empty_query"]
    message: str


class SqlResult(BaseModel):
    ok: bool
    columns: list[str] = []
    rows: list[list[Any]] = []
    row_count: int = 0              # rows returned (≤ max_rows)
    truncated: bool = False         # more rows existed
    error: SqlError | None = None
    elapsed_ms: int = 0

    def as_message(self) -> str:
        """Exactly what the model sees (§10, D-084)."""
        if self.error is not None:
            return f"ERROR ({self.error.type}): {self.error.message}"
        if self.truncated:
            head = f"OK · {self.row_count} rows shown, more exist (truncated) — aggregate or add LIMIT."
        else:
            noun = "row" if self.row_count == 1 else "rows"
            head = f"OK · {self.row_count} {noun} · columns: {', '.join(self.columns)}"
        lines = [head, " | ".join(self.columns)]
        lines += [" | ".join(_cell(v) for v in row) for row in self.rows]
        return "\n".join(lines)


def _cell(value: Any) -> str:
    return "NULL" if value is None else str(value)


RUN_SQL = ToolSpec(
    name="run_sql",
    description="Run one read-only SQLite SELECT against the practice database.",
    parameters={"type": "object", "properties": {"query": {"type": "string"}},
                "required": ["query"], "additionalProperties": False},
)

NOT_ALLOWED = "only SELECT queries are allowed."


def run_sql(query: str, conn: sqlite3.Connection, *,
            timeout_s: float = 5.0, max_rows: int = 200) -> SqlResult:
    start = time.monotonic()

    def failed(kind: Literal["sql_error", "not_allowed", "timeout", "empty_query"], message: str) -> SqlResult:
        return SqlResult(ok=False, error=SqlError(type=kind, message=message), elapsed_ms=_ms_since(start))

    if not query.strip():
        return failed("empty_query", "the query is empty.")

    deadline = start + timeout_s
    timed_out = False

    def past_deadline() -> int:
        nonlocal timed_out
        if time.monotonic() > deadline:
            timed_out = True
            return 1   # non-zero tells SQLite to abort the statement
        return 0

    try:
        conn.set_progress_handler(past_deadline, PROGRESS_EVERY)
        try:
            cursor = conn.execute(query)
            fetched = cursor.fetchmany(max_rows + 1)
            columns = [d[0] for d in cursor.description or []]
        finally:
            conn.set_progress_handler(None, 0)   # a later query must not inherit this deadline
    except (sqlite3.Error, sqlite3.Warning, ValueError) as e:
        if timed_out:   # SQLite only says "interrupted"; the deadline is why
            return failed("timeout", f"query exceeded {float(timeout_s)} s and was stopped.")
        if getattr(e, "sqlite_errorcode", None) == sqlite3.SQLITE_AUTH:   # the authorizer said no
            return failed("not_allowed", NOT_ALLOWED)
        return failed("sql_error", str(e))

    truncated = len(fetched) > max_rows
    rows = [list(r) for r in fetched[:max_rows]]
    return SqlResult(ok=True, columns=columns, rows=rows, row_count=len(rows), truncated=truncated,
                     elapsed_ms=_ms_since(start))


def _ms_since(start: float) -> int:
    return int((time.monotonic() - start) * 1000)
