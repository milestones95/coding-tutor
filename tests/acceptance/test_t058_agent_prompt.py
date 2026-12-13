"""T-058 acceptance: the claims models, the `final_answer` tool and the agent's system prompt
(architecture §7, §17.5, §17.6; D-077, D-088).

One or more tests per Done-when condition:
1. The §17.5 models exist with their fields and rules; `final_answer`'s parameters are `FinalAnswer`'s schema.
2. The prompt fills `$schema` from the DB, `$definitions` from the rule rows (a changed row changes the
   text) and "Today is YYYY-MM-DD." from `agent.today`.
3. It states the guardrails with the numbers the code enforces, from config.
4. No label reaches the prompt: tests/contract/test_t058_agent_prompt.py.
"""

import json
import re
import shutil
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import get_args
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "evals" / "fixtures"
AS_OF = json.loads((FIX / "fixture.json").read_text())["as_of"]
FIVE = ("wrong_approach", "implementation_bug", "too_slow", "did_not_finish", "over_time")
SHOWN = ("sessions", "problems", "session_analysis", "session_algorithms", "algorithm_labels",
         "scoring_rules", "time_targets", "problem_topics", "counted_attempts")
HIDDEN = ("schema_migrations", "field_provenance", "condensed_timelines")


def _settings(tmp: Path, **extra):
    from tutor.config import load_settings

    env = {"TUTOR__PATHS__CAPTURE_DB": str(tmp / "capture.db"),
           "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp / "frozen.db"),
           "TUTOR__PATHS__ANALYSIS_DB": str(tmp / "analysis.db"),
           "TUTOR__PATHS__FIXTURE_DB": str(tmp / "progress.db"),
           "TUTOR__PATHS__LOGS": str(tmp / "logs"), **extra}
    return load_settings(env=env, dotenv_path=tmp / "none.env")


def _build(tmp: Path, settings, *, edit: str | None = None):
    """The system prompt for a copy of the fixture, optionally after a write to the copy."""
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.db.readonly import open_readonly

    db = tmp / "progress.db"
    if not db.exists():
        shutil.copy(FIX / "progress.db", db)
    if edit:
        w = sqlite3.connect(db)
        w.executescript(edit)
        w.close()
    conn = open_readonly(db, settings=settings)
    try:
        return build_system_prompt(conn, settings=settings)
    finally:
        conn.close()


@pytest.fixture(scope="module")
def sp(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("t058a")
    return _build(tmp, _settings(tmp, TUTOR__AGENT__TODAY=AS_OF))


def _has(text: str, number: str) -> bool:
    return re.search(rf"(?<![\d.]){re.escape(number)}(?![\d]|\.\d)", text) is not None


def _answer(**over):
    base = {
        "answer": "DP is your weakest topic.",
        "lookback_days": 60,
        "topics": [{"label": "dynamic_programming", "verdict": "struggle", "problems": 6, "solved": 3,
                    "passed_in_time": 2, "median_min": 31.5}],
        "problems": [{"slug": "some-problem", "last_seen": "2026-09-01"}],
        "gaps": [{"label": "dynamic_programming",
                  "failure_types": {"wrong_approach": 4, "implementation_bug": 1, "too_slow": 0,
                                    "did_not_finish": 0, "over_time": 0},
                  "themes": [{"theme": "a short phrase", "session_ids": ["s1", "s2"]},
                             {"theme": "another phrase", "session_ids": ["s3", "s4", "s5"]}]}],
    }
    base.update(over)
    return base


# ------------------------------------------------------------------ Done when 1: models and the tool

def test_dw1_the_models_have_the_fields_of_section_17_5():
    from tutor.agent import answer as a

    # T-073 (D-108): the agent sends Claims; the run's FinalAnswer adds the writer's prose
    assert list(a.Claims.model_fields) == ["lookback_days", "topics", "problems", "gaps"]
    assert set(a.FinalAnswer.model_fields) == {"answer", "lookback_days", "topics", "problems", "gaps"}
    assert list(a.TopicClaim.model_fields) == ["label", "verdict", "problems", "solved", "passed_in_time",
                                              "median_min"]
    assert list(a.ProblemClaim.model_fields) == ["slug", "last_seen"]
    # T-090 (D-117 (5); `/test write T-090`, 2026-12-13): each theme gains three optional why fields; the
    # contract is tests/contract/test_t090_theme_why_fields.py. Changed here so this pin doesn't block the build.
    assert list(a.Theme.model_fields)[:2] == ["theme", "session_ids"]
    assert set(a.Theme.model_fields) == {"theme", "session_ids", "what_was_done", "what_was_needed", "breaks_on"}
    assert list(a.GapClaim.model_fields) == ["label", "failure_types", "themes"]
    assert list(a.FailureCounts.model_fields) == list(FIVE)


def test_dw1_failure_keys_are_every_failure_type_plus_over_time():
    from tutor.agent.answer import FailureCounts, FailureKey
    from tutor.models import FailureType

    assert set(get_args(FailureKey)) == set(FIVE) == set(FailureCounts.model_fields)
    assert set(FIVE) == {f.value for f in FailureType} - {"none", "unknown"} | {"over_time"}


def test_dw1_final_answer_parameters_are_generated_from_the_model():
    from tutor.agent.answer import FINAL_ANSWER, Claims

    assert FINAL_ANSWER.name == "final_answer"
    assert FINAL_ANSWER.parameters == Claims.model_json_schema()      # T-073 (D-108): claims only
    assert FINAL_ANSWER.description


def test_dw1_a_full_answer_validates_and_round_trips():
    from tutor.agent.answer import FinalAnswer

    a = FinalAnswer.model_validate(_answer())
    assert a.gaps[0].failure_types.wrong_approach == 4 and len(a.gaps[0].themes) == 2
    assert a.problems[0].last_seen == date(2026, 9, 1)
    assert FinalAnswer.model_validate_json(a.model_dump_json()) == a


def test_dw1_a_minimal_answer_validates():
    from tutor.agent.answer import FinalAnswer

    a = FinalAnswer.model_validate({"answer": "No practice in that window.", "lookback_days": None})
    assert a.topics == a.problems == a.gaps == [] and a.lookback_days is None


def _counts(**over):
    return {**dict.fromkeys(FIVE, 0), **over}


@pytest.mark.parametrize("bad", [
    pytest.param({"themes": [{"theme": "x", "session_ids": ["only-one"]}]}, id="theme-with-one-session"),
    pytest.param({"label": "not_a_label"}, id="unknown-label"),
    pytest.param({"failure_types": {k: 0 for k in FIVE[:4]}}, id="failure-key-missing"),
    pytest.param({"failure_types": _counts(too_slow=-1)}, id="negative-count"),
    pytest.param({"failure_types": _counts(none=1)}, id="unknown-failure-key"),
])
def test_dw1_a_bad_gap_claim_is_rejected(bad):
    from tutor.agent.answer import FinalAnswer

    gap = {**_answer()["gaps"][0], **bad}
    with pytest.raises(ValidationError):
        FinalAnswer.model_validate(_answer(gaps=[gap]))


@pytest.mark.parametrize("bad", [
    pytest.param({"verdict": "great"}, id="unknown-verdict"),
    pytest.param({"label": "dp"}, id="unknown-label"),
])
def test_dw1_a_bad_topic_claim_is_rejected(bad):
    from tutor.agent.answer import FinalAnswer

    topic = {**_answer()["topics"][0], **bad}
    with pytest.raises(ValidationError):
        FinalAnswer.model_validate(_answer(topics=[topic]))


def test_dw1_every_verdict_of_section_17_3_is_accepted():
    from tutor.agent.answer import TopicClaim

    for v in ("strength", "struggle", "needs_more_reps", "not_practiced", None):
        TopicClaim.model_validate({"label": "heap", "verdict": v, "problems": 0, "solved": 0, "passed_in_time": 0})


# ------------------------------------------------------------------ Done when 2: filled from the DB and config

def test_dw2_the_prompt_is_the_pinned_agent_version(sp):
    from tutor.config import load_settings

    assert (sp.prompt.name, sp.prompt.version) == ("agent", load_settings().prompts["agent"])
    assert re.fullmatch(r"[0-9a-f]{64}", sp.schema_sha256)


def test_dw2_schema_is_the_ddl_of_the_objects_the_agent_queries(sp):
    from tutor.agent.system_prompt import SCHEMA_OBJECTS

    assert tuple(SCHEMA_OBJECTS) == SHOWN
    con = sqlite3.connect(FIX / "progress.db")
    ddl = dict(con.execute("SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL"))
    con.close()
    for name in SHOWN:
        assert ddl[name] in sp.text, f"{name}'s DDL is not in the prompt verbatim"
    for name in HIDDEN:
        assert ddl[name] not in sp.text and not re.search(rf"\b{name}\b", sp.text), f"{name} is shown"


def test_dw2_schema_follows_the_db_not_a_copy(tmp_path):
    s = _settings(tmp_path, TUTOR__AGENT__TODAY=AS_OF)
    before = _build(tmp_path, s)
    after = _build(tmp_path, s, edit="DROP VIEW problem_topics;"
                                     " CREATE VIEW problem_topics AS SELECT slug, 'zz_new_column' AS zz_new_column"
                                     " FROM problems;")
    assert "zz_new_column" in after.text and "zz_new_column" not in before.text
    assert after.schema_sha256 != before.schema_sha256


RULES = {"retry_window_days": 14, "min_problems": 5, "default_lookback_days": 60, "not_seen_days": 60,
         "recurring_min_sessions": 2}
TARGETS = {"Easy": 15, "Medium": 25, "Hard": 40}


def test_dw2_definitions_show_every_rule_and_target(sp):
    for value in [*RULES.values(), *TARGETS.values()]:
        assert _has(sp.text, str(value)), value
    assert _has(sp.text, "80%") or _has(sp.text, "0.8"), "strength_pass_rate"
    for difficulty in TARGETS:
        assert difficulty in sp.text


NEW_RULES = {"retry_window_days": 17, "min_problems": 7, "default_lookback_days": 47, "not_seen_days": 53,
             "recurring_min_sessions": 6}
NEW_TARGETS = {"Easy": 11, "Medium": 29, "Hard": 43}


def test_dw2_changing_a_rule_row_changes_the_text(sp, tmp_path):
    for v in [*NEW_RULES.values(), *NEW_TARGETS.values()]:
        assert not _has(sp.text, str(v)), f"pick another test value than {v}: the prompt already contains it"
    assert not (_has(sp.text, "73%") or _has(sp.text, "0.73"))

    edit = "".join(f"UPDATE scoring_rules SET value = {v} WHERE key = '{k}';" for k, v in NEW_RULES.items())
    edit += "UPDATE scoring_rules SET value = 0.73 WHERE key = 'strength_pass_rate';"
    edit += "".join(f"UPDATE time_targets SET target_min = {v} WHERE difficulty = '{d}';" for d, v in NEW_TARGETS.items())
    new = _build(tmp_path, _settings(tmp_path, TUTOR__AGENT__TODAY=AS_OF), edit=edit)
    assert new.text != sp.text
    for v in [*NEW_RULES.values(), *NEW_TARGETS.values()]:
        assert _has(new.text, str(v)), v
    assert _has(new.text, "73%") or _has(new.text, "0.73")
    assert new.schema_sha256 == sp.schema_sha256, "row values are not schema"


def test_dw2_today_comes_from_agent_today(sp):
    assert f"Today is {AS_OF}." in sp.text
    assert sp.today == date.fromisoformat(AS_OF)


def test_dw2_a_different_today_changes_only_that_line(sp, tmp_path):
    other = _build(tmp_path, _settings(tmp_path, TUTOR__AGENT__TODAY="2027-01-15"))
    assert "Today is 2027-01-15." in other.text
    assert other.text.replace("2027-01-15", AS_OF) == sp.text


def test_dw2_agent_today_is_a_config_date(tmp_path):
    from tutor.config import ConfigError

    assert _settings(tmp_path, TUTOR__AGENT__TODAY=AS_OF).agent.today == date.fromisoformat(AS_OF)
    assert _settings(tmp_path).agent.today is None
    with pytest.raises(ConfigError):
        _settings(tmp_path, TUTOR__AGENT__TODAY="not-a-date")


def test_dw2_unset_today_is_the_local_date_in_the_configured_timezone(tmp_path):
    from tutor.agent.system_prompt import agent_today

    for tz in ("America/New_York", "Pacific/Kiritimati"):
        s = _settings(tmp_path, TUTOR__TIME__TIMEZONE=tz)
        before = datetime.now(ZoneInfo(tz)).date()
        got = agent_today(s)
        assert got in {before, datetime.now(ZoneInfo(tz)).date()}, tz


# ------------------------------------------------------------------ Done when 3: guardrails stated, from config

def test_dw3_the_prompt_names_both_tools_and_the_guardrails(sp):
    low = sp.text.lower()
    assert "run_sql" in sp.text and "final_answer" in sp.text
    assert "read-only" in low or "read only" in low
    assert "select" in low
    assert _has(sp.text, "200") and _has(sp.text, "5")


def test_dw3_the_limits_follow_config(sp, tmp_path):
    assert not _has(sp.text, "137") and not _has(sp.text, "13")
    other = _build(tmp_path, _settings(tmp_path, TUTOR__AGENT__TODAY=AS_OF,
                                       TUTOR__SQL__MAX_ROWS="137", TUTOR__SQL__TIMEOUT_S="13"))
    assert _has(other.text, "137") and _has(other.text, "13")
    assert not _has(other.text, "200")
