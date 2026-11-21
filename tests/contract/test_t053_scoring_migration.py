"""T-053 contract: migration 0005 is exactly the architecture's §17.4 DDL, and the scoring numbers live
in its two rule tables (D-073 – D-075; architecture §17.4).

Why a contract test: the views are what every Part 2 answer is scored through, and the agent's
`$definitions` are rendered from `scoring_rules` / `time_targets` (§17.4). If the migration drifted from
the design, the fixture's expected answers and the agent's definitions would move with it unseen.
Changing a number is a new migration with a written reason (rule 10), not an edit here.
"""

import re
import sqlite3
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MIGRATIONS = REPO / "src" / "tutor" / "db" / "migrations"
ARCH = (REPO / "docs" / "architecture.md").read_text()

RULES = {"retry_window_days": 14, "min_problems": 5, "strength_pass_rate": 0.8,
         "default_lookback_days": 60, "not_seen_days": 60, "recurring_min_sessions": 2}
TARGETS = {"Easy": 15, "Medium": 25, "Hard": 40}


def _normalise(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", "", sql)
    return re.sub(r"\s+", " ", sql).replace("( ", "(").replace(" )", ")").strip()


def _the_migration() -> Path:
    found = sorted(MIGRATIONS.glob("0005_*.sql"))
    assert len(found) == 1, "exactly one migration numbered 0005"
    return found[0]


def test_0005_is_named_part2_scoring():
    assert _the_migration().name == "0005_part2_scoring.sql", "the name §17.4 gives it"


def test_0005_is_the_architecture_ddl():
    section = ARCH.split("### 17.4", 1)[1].split("### 17.5", 1)[0]
    ddl = re.search(r"```sql\n(.*?)```", section, re.S).group(1)
    assert _normalise(_the_migration().read_text()) == _normalise(ddl), \
        "0005 must be §17.4's DDL statement for statement (comments and whitespace aside)"


def test_0005_is_in_the_migrations_manifest():
    import json

    assert _the_migration().name in json.loads((MIGRATIONS / "manifest.json").read_text())


@pytest.fixture
def con(tmp_path):
    from tutor.config import load_settings
    from tutor.db.migrate import migrate

    settings = load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
                                  "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")
    path = tmp_path / "analysis.db"
    migrate(path, settings=settings)
    c = sqlite3.connect(path)
    yield c
    c.close()


def test_scoring_rules_hold_exactly_the_decided_numbers(con):
    assert dict(con.execute("SELECT key, value FROM scoring_rules")) == RULES


def test_time_targets_hold_exactly_the_decided_minutes(con):
    assert dict(con.execute("SELECT difficulty, target_min FROM time_targets")) == TARGETS


def test_time_targets_refuse_an_unknown_difficulty(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO time_targets VALUES ('Extreme', 60)")
