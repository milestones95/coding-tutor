"""Contract: one failure-type list in the pipeline (D-079, D-081). Tester-owned (`/test write T-047`,
2026-11-18). Kept for the project's life.

The tester-owned copies (remap script, spec checker, skill, judge) are checked in test_failure_types_v2.py.
These are the pipeline's copies, which must agree with them:

- `tutor.models.FailureType`                 what code stores
- the migrated `session_analysis` CHECK      what analysis.db accepts
- `FailureLLMOutput`                          what the model may choose (the two LLM types only)
- the rule table                              which types the verdict decides
- architecture §17.5 `FailureKey`            Part 2's failure keys: every failure type, plus over_time
- architecture §3.x / §4                     name the migration that holds the list
- the eval's `rule_decided` tag              which cases count as rule-decided in `by_decider`

Test cases are only counted here, never printed.
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "evals" / "build"))

from remap_failure_types import FAILURE_TYPES_V2, LLM_TYPES  # noqa: E402

ARCH = (REPO / "docs" / "architecture.md").read_text()


def _enum():
    from tutor.models import FailureType

    return {f.value for f in FailureType}


def _rule_types():
    from tutor.fields.failure import failure_rule
    from tutor.models import Status

    return {failure_rule(s).value for s in Status if failure_rule(s) is not None}


def test_the_enum_is_the_tester_list():
    assert _enum() == FAILURE_TYPES_V2


def test_the_rule_table_decides_every_type_but_the_two_llm_types():
    assert _rule_types() == FAILURE_TYPES_V2 - LLM_TYPES


def test_the_model_output_allows_exactly_the_llm_types():
    from tutor.fields.failure import FailureLLMOutput

    schema = json.dumps(FailureLLMOutput.model_json_schema())
    assert {t for t in FAILURE_TYPES_V2 | {"edge_case_missed"} if f'"{t}"' in schema} == LLM_TYPES


def test_the_migrated_database_accepts_exactly_the_enum(tmp_path):
    from tutor.config import load_settings
    from tutor.db.migrate import migrate

    settings = load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "c.db"),
                                  "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "f.db")},
                             dotenv_path=tmp_path / "none.env")
    path = tmp_path / "a.db"
    migrate(path, settings=settings)
    con = sqlite3.connect(path)
    con.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES ('p', 'P', 'Easy', '[]')")
    con.execute("INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min,"
                " status, status_source, run_count, submit_count, loaded_at) VALUES ('s', 'p', 'x', 'x', 1, 'unknown',"
                " 'not_captured', 0, 0, 't')")
    accepted = set()
    for ft in FAILURE_TYPES_V2 | {"edge_case_missed"}:
        try:
            con.execute("INSERT INTO session_analysis (session_id, failure_type, condenser_version, updated_at)"
                        " VALUES ('s', ?, 'c1', 't')", (ft,))
            accepted.add(ft)
            con.execute("DELETE FROM session_analysis")
        except sqlite3.IntegrityError:
            pass
    assert accepted == _enum()


def test_architecture_failure_key_is_every_failure_type_plus_over_time():
    """§17.5: `none` is not a failure and `unknown` has no verdict (D-079), so neither is a failure key."""
    m = re.search(r"FailureKey = Literal\[(.*?)\]", ARCH, re.S)
    assert m, "§17.5 defines FailureKey"
    keys = set(re.findall(r'"([a-z_]+)"', m.group(1)))
    assert keys == (FAILURE_TYPES_V2 - {"none", "unknown"}) | {"over_time"}


def test_architecture_names_the_failure_type_migration_and_part2_moved_to_0005():
    name = next((REPO / "src" / "tutor" / "db" / "migrations").glob("0004_*.sql")).name
    schema = ARCH[ARCH.index("## 3. Database schema"):ARCH.index("## 5. Condenser contract")]   # §3 and §4
    assert name in schema, "§3 / §4 name the migration that changes the failure_type CHECK"
    assert "unknown" in schema
    assert "0004_part2_scoring" not in ARCH, "D-081: Part 2's scoring migration is 0005"


def test_the_rule_decided_tag_follows_the_rule_table():
    """`by_decider` reads the case's tag (T-025), so the tag must say what the code does: a case is
    rule-decided exactly when its label is a type the verdict decides."""
    rule = _rule_types()
    n = 0
    for path in sorted((REPO / "evals" / "data").glob("failure/*/cases.jsonl")):
        rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
        off = sum(("rule_decided" in c["tags"]) != (c["expected"]["failure_type"] in rule) for c in rows)
        assert not off, f"{path.parent.name}: {off} case(s) tagged unlike the rule table"   # counts only (rule 2)
        n += len(rows)
    assert n == 43
