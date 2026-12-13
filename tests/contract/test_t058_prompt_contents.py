"""T-058 contract: what the Progress Agent's system prompt may contain (architecture §7, §17.5; D-088;
CLAUDE.md rules 1, 4, 6, 9).

The prompt is the agent's first input on every run, so it's the place a leak would be cheapest:
- **No data.** It's built from the schema and the rule rows only. Rendered on an empty database and on
  the fixture, it's the same text; a sentinel planted in every data column never appears. So no session,
  verdict or explanation (and no human label, which never reaches the DB) can enter it.
- **No planted pattern.** Rule 9: it names no fixture problem and no planted theme.
- **No false guardrail hints.** It doesn't suggest PRAGMA, which `run_sql` refuses (T-054).
- **Registered.** `prompts/agent/v1.md` is in the manifest, and the pinned agent version is too, like every prompt (rule 6).
- **Strict-mode safe.** After OpenAI's strict rewrite, every object in `final_answer`'s schema still has
  fields, so no part of the answer is forced to `{}` (the reason for D-088).
"""

import json
import re
import shutil
import sqlite3
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "evals" / "fixtures"
AS_OF = json.loads((FIX / "fixture.json").read_text())["as_of"]
THEMES = json.loads((FIX / "themes.json").read_text())


def _settings(tmp: Path, **extra):
    from tutor.config import load_settings

    env = {"TUTOR__PATHS__CAPTURE_DB": str(tmp / "capture.db"),
           "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp / "frozen.db"),
           "TUTOR__PATHS__ANALYSIS_DB": str(tmp / "analysis.db"),
           "TUTOR__PATHS__FIXTURE_DB": str(tmp / "progress.db"),
           "TUTOR__PATHS__LOGS": str(tmp / "logs"),
           "TUTOR__AGENT__TODAY": AS_OF, **extra}
    return load_settings(env=env, dotenv_path=tmp / "none.env")


def _render(db: Path, settings) -> str:
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.db.readonly import open_readonly

    conn = open_readonly(db, settings=settings)
    try:
        return build_system_prompt(conn, settings=settings).text
    finally:
        conn.close()


@pytest.fixture(scope="module")
def tmp(tmp_path_factory):
    return tmp_path_factory.mktemp("t058c")


@pytest.fixture(scope="module")
def settings(tmp):
    return _settings(tmp)


@pytest.fixture(scope="module")
def fixture_text(tmp, settings):
    shutil.copy(FIX / "progress.db", tmp / "progress.db")
    return _render(tmp / "progress.db", settings)


@pytest.fixture(scope="module")
def empty_text(tmp, settings):
    from tutor.db.migrate import migrate

    migrate(tmp / "analysis.db", settings=settings)
    return _render(tmp / "analysis.db", settings)


def _template() -> str:
    return (REPO / "prompts" / "agent" / "v1.md").read_text()


# ------------------------------------------------------------------ registered like every prompt

def test_agent_v1_is_in_the_manifest_and_pinned():
    """v1 stays registered after later versions; the pin names a registered agent version. (T-070: the pin
    moved to v2, so the pin check no longer names a version: which one is pinned is the latest task's test.)"""
    from tutor.config import load_settings
    from tutor.prompts import check_manifest

    manifest = json.loads((REPO / "prompts" / "manifest.json").read_text())
    assert "agent/v1.md" in manifest
    assert check_manifest() == []
    assert f"agent/{load_settings().prompts.get('agent')}.md" in manifest


def test_agent_v1_declares_exactly_its_four_variables():
    from tutor.prompts import load_prompt

    p = load_prompt("agent", "v1")
    assert set(p.variables) == {"today", "schema", "definitions", "limits"}


# ------------------------------------------------------------------ no data reaches the prompt

def test_the_prompt_is_the_same_on_an_empty_db_and_on_the_fixture(fixture_text, empty_text):
    # Same migrations, same rule rows; only the data differs. Identical text means no row data is read.
    assert fixture_text == empty_text


def test_no_fixture_value_appears_in_the_prompt(tmp, fixture_text):
    con = sqlite3.connect(tmp / "progress.db")
    ddl = "\n".join(r[0] for r in con.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"))
    values = set()
    for table in ("sessions", "problems", "session_analysis", "session_algorithms", "condensed_timelines",
                  "field_provenance"):
        for row in con.execute(f"SELECT * FROM {table}"):
            values |= {v for v in row if isinstance(v, str) and len(v) >= 8 and v not in ddl}
    con.close()
    assert len(values) > 100, "the fixture's text values were not collected"
    leaked = sorted(v for v in values if v in fixture_text)
    assert not leaked, f"{len(leaked)} fixture values reached the prompt, e.g. {leaked[:3]}"


def test_a_sentinel_in_every_data_column_never_reaches_the_prompt(tmp_path):
    from tutor.db.migrate import migrate

    s = _settings(tmp_path)
    db = tmp_path / "analysis.db"
    migrate(db, settings=s)
    w = sqlite3.connect(db)
    w.execute("INSERT INTO problems (slug, title, difficulty, tags)"
              " VALUES ('zz-sentinel-slug', 'ZZ SENTINEL TITLE', 'Medium', '[\"zz-sentinel-tag\"]')")
    w.execute("INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min,"
              " status, status_source, run_count, submit_count, loaded_at)"
              " VALUES ('zz-sentinel-session', 'zz-sentinel-slug', '2026-11-30T10:00:00.000Z', '2026-11-30', 31.0,"
              " 'failed_wrong_answer', 'capture_submit', 1, 1, 'zz-sentinel-loaded')")
    w.execute("INSERT INTO session_analysis (session_id, condenser_version, updated_at, failure_type,"
              " failure_explanation, timeline_summary)"
              " VALUES ('zz-sentinel-session', 'zz-sentinel-cv', 'zz-sentinel-upd', 'wrong_approach',"
              " 'ZZ SENTINEL EXPLANATION', 'ZZ SENTINEL SUMMARY')")
    w.execute("INSERT INTO session_algorithms (session_id, label) VALUES ('zz-sentinel-session', 'hash_map')")
    w.commit()
    w.close()
    text = _render(db, s)
    assert "zz-sentinel" not in text.lower() and "zz sentinel" not in text.lower()


# ------------------------------------------------------------------ rule 9: no fixture problem, no planted pattern

def _labels_as_words() -> set[str]:
    from tutor.models import AlgorithmLabel

    return {a.value.replace("_", " ") for a in AlgorithmLabel}


@pytest.mark.parametrize("which", ["template", "rendered"])
def test_no_fixture_problem_is_named(tmp, fixture_text, which):
    text = (_template() if which == "template" else fixture_text).lower()
    con = sqlite3.connect(FIX / "progress.db")
    problems = con.execute("SELECT slug, title FROM problems").fetchall()
    con.close()
    # A title that is also an algorithm name ("Binary Search") is vocabulary the prompt may use;
    # one-word titles ("Candy") are too generic to search for. Every slug is checked.
    titles = {t.lower() for _, t in problems if " " in t and t.lower() not in _labels_as_words()}
    hits = [s for s, _ in problems if re.search(rf"(?<![\w-]){re.escape(s)}(?![\w-])", text)]
    hits += [t for t in titles if re.search(rf"\b{re.escape(t)}\b", text)]
    assert not hits, f"the agent prompt names fixture problems: {hits}"


PLANTED_PHRASES = ("one choice", "comparing all options", "loop boundar", "lo <= hi", "lo < hi",
                   "min-heap", "max-heap", "min heap", "max heap")


@pytest.mark.parametrize("which", ["template", "rendered"])
def test_no_planted_theme_is_hinted(fixture_text, which):
    text = (_template() if which == "template" else fixture_text).lower()
    phrases = [t["theme"].lower() for t in THEMES["themes"].values()] + list(PLANTED_PHRASES)
    hits = [p for p in phrases if p in text]
    assert not hits, f"the agent prompt mirrors a planted theme: {hits}"


# ------------------------------------------------------------------ guardrails: stated, not suggested around

def test_the_prompt_does_not_suggest_pragma(fixture_text):
    assert "pragma" not in fixture_text.lower()


# ------------------------------------------------------------------ strict mode keeps every part of the answer usable

def _objects(node, path="$"):
    if isinstance(node, dict):
        if node.get("type") == "object" or "properties" in node:
            yield path, node
        for k, v in node.items():
            yield from _objects(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _objects(v, f"{path}[{i}]")


def test_every_object_in_final_answer_keeps_its_fields_under_strict_mode():
    from tutor.agent.answer import FINAL_ANSWER
    from tutor.llm.adapters.schema import strict_schema

    strict = strict_schema(FINAL_ANSWER.parameters)
    objects = list(_objects(strict))
    assert len(objects) >= 6, "FinalAnswer, TopicClaim, ProblemClaim, Theme, GapClaim, FailureCounts"
    empty = [p for p, o in objects if not o.get("properties")]
    assert not empty, f"objects strict mode would force to {{}}: {empty}"
    assert all(o["required"] == list(o["properties"]) for _, o in objects)


def test_final_answer_has_no_open_ended_map():
    # A dict field is what broke strict mode (D-088). None may come back.
    from tutor.agent.answer import FINAL_ANSWER

    for path, o in _objects(FINAL_ANSWER.parameters):
        assert "propertyNames" not in o and not isinstance(o.get("additionalProperties"), dict), path
