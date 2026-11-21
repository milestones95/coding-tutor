"""The Progress Agent's read-only connection (architecture §10; CLAUDE.md rule 4; D-084).

Three independent layers, so that no single mistake or bypass opens a write:

1. The file is opened `mode=ro`: SQLite itself won't write to it.
2. `PRAGMA query_only = ON`: the connection refuses any write, temp tables included.
3. An authorizer: SQLite asks it about every action while *planning* a statement, so a write is refused
   however the SQL text is dressed up (lowercase, a leading comment, a write after a `WITH` clause).
   Only reading is allowed; everything else, including ATTACH and every PRAGMA, is denied.

The path is checked before any connection is made, so a refused path is never created or opened.
"""

import sqlite3
from pathlib import Path

from tutor.config import Settings

# SQLite authorizer actions the agent may use: read tables and views, call functions, run a SELECT,
# and use WITH RECURSIVE (the counted_attempts view needs it). Everything else is denied.
ALLOWED_ACTIONS = frozenset({sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ,
                             sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE})


class ReadOnlyPathError(ValueError):
    """The path isn't the configured analysis DB or fixture DB."""


def _authorize(action: int, *_: object) -> int:
    return sqlite3.SQLITE_OK if action in ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def allowed_paths(settings: Settings) -> set[Path]:
    return {Path(settings.paths.analysis_db).resolve(), Path(settings.paths.fixture_db).resolve()}


def open_readonly(db_path: Path, *, settings: Settings) -> sqlite3.Connection:
    """Open the analysis DB or the fixture DB for reading only. Any other path raises before connecting."""
    resolved = Path(db_path).resolve()   # follows symlinks and `..`, so neither can point elsewhere
    if resolved not in allowed_paths(settings):
        raise ReadOnlyPathError(f"{db_path} is not the analysis DB or the fixture DB; the agent reads only those")
    conn = sqlite3.connect(f"{resolved.as_uri()}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only = ON")   # before the authorizer, which would deny this PRAGMA too
    conn.set_authorizer(_authorize)
    return conn
