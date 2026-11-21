"""Builder unit tests: the agent system prompt's internals (tutor/agent/system_prompt.py)."""

import hashlib
import sqlite3

import pytest

from tutor.agent.system_prompt import (DIFFICULTIES, SCHEMA_OBJECTS, _num, _pct, render_definitions,
                                       render_schema)


def _db(rules=None, targets=None, objects=SCHEMA_OBJECTS):
    con = sqlite3.connect(":memory:")
    for name in objects:
        if name not in ("scoring_rules", "time_targets"):
            con.execute(f"CREATE TABLE {name} (x)")
    con.execute("CREATE TABLE scoring_rules (key TEXT PRIMARY KEY, value REAL)")
    con.execute("CREATE TABLE time_targets (difficulty TEXT PRIMARY KEY, target_min REAL)")
    rules = rules if rules is not None else {"retry_window_days": 14, "min_problems": 5, "strength_pass_rate": 0.8,
                                             "default_lookback_days": 60, "not_seen_days": 60,
                                             "recurring_min_sessions": 2}
    targets = targets if targets is not None else {"Hard": 40, "Easy": 15, "Medium": 25}   # stored out of order
    con.executemany("INSERT INTO scoring_rules VALUES (?, ?)", rules.items())
    con.executemany("INSERT INTO time_targets VALUES (?, ?)", targets.items())
    return con


@pytest.mark.parametrize(("value", "text"), [(14.0, "14"), (5, "5"), (2.5, "2.5"), (0.0, "0")])
def test_numbers_read_as_a_person_would_write_them(value, text):
    assert _num(value) == text


@pytest.mark.parametrize(("rate", "text"), [(0.8, "80%"), (0.73, "73%"), (0.755, "75.5%"), (1.0, "100%")])
def test_rates_are_percentages(rate, text):
    assert _pct(rate) == text


def test_time_targets_are_listed_easy_medium_hard_whatever_the_storage_order():
    text = render_definitions(_db())
    assert "Easy 15 min, Medium 25 min, Hard 40 min" in text
    assert DIFFICULTIES == ("Easy", "Medium", "Hard")


def test_a_missing_rule_row_is_an_error_naming_it():
    with pytest.raises(ValueError, match="not_seen_days"):
        render_definitions(_db(rules={"retry_window_days": 14, "min_problems": 5, "strength_pass_rate": 0.8,
                                      "default_lookback_days": 60, "recurring_min_sessions": 2}))


def test_a_missing_time_target_is_an_error_naming_it():
    with pytest.raises(ValueError, match="Hard"):
        render_definitions(_db(targets={"Easy": 15, "Medium": 25}))


def test_a_missing_schema_object_is_an_error_naming_it():
    with pytest.raises(ValueError, match="counted_attempts"):
        render_schema(_db(objects=[n for n in SCHEMA_OBJECTS if n != "counted_attempts"]))


def test_schema_lists_objects_in_order_each_ending_with_a_semicolon():
    text = render_schema(_db())
    positions = [text.index(f"CREATE TABLE {n} ") if n not in ("scoring_rules", "time_targets")
                 else text.index(f"CREATE TABLE {n} (") for n in SCHEMA_OBJECTS]
    assert positions == sorted(positions)
    assert text.count(";") == len(SCHEMA_OBJECTS)


def test_schema_hash_covers_only_the_schema(tmp_path):
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.config import load_settings

    con = _db()
    s = load_settings(env={"TUTOR__AGENT__TODAY": "2026-12-01"}, dotenv_path=tmp_path / "none.env")
    a = build_system_prompt(con, settings=s)
    con.execute("UPDATE scoring_rules SET value = 21 WHERE key = 'retry_window_days'")
    b = build_system_prompt(con, settings=s)
    assert a.text != b.text and a.schema_sha256 == b.schema_sha256
    assert a.schema_sha256 == hashlib.sha256(render_schema(con).encode()).hexdigest()
