"""Builder unit tests: `tutor ask` internals (tutor/cli.py)."""

import json
from datetime import date
from pathlib import Path

from _fake_openai import function_call_item, start_fake_openai

REPO = Path(__file__).resolve().parents[2]


def test_the_fixture_date_comes_from_the_repo_fixture_json():
    from tutor.cli import fixture_as_of

    want = json.loads((REPO / "evals" / "fixtures" / "fixture.json").read_text())["as_of"]
    assert fixture_as_of() == date.fromisoformat(want)


def _scripted_ask(tmp_path, monkeypatch, capsys, *args, env=None):
    from tutor.cli import main

    monkeypatch.setenv("TUTOR__PATHS__LOGS", str(tmp_path / "logs"))
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    # the default output answers the prose writer's structured call (T-073)
    server = start_fake_openai(monkeypatch, key="sk-SENTINEL-unit-ask", output={"answer": "ok"})
    server.outputs = [[function_call_item("c1", "run_sql", json.dumps({"query": "SELECT 1"}))],
                      [function_call_item("c2", "final_answer", json.dumps(
                          {"lookback_days": 60, "topics": [], "problems": [], "gaps": []}))]]
    try:
        rc = main(["ask", "q?", *args])
    finally:
        server.close()
    o = capsys.readouterr()
    return rc, json.loads(o.out.strip().splitlines()[-1]), server


def test_summary_latency_is_the_trajectorys(tmp_path, monkeypatch, capsys):
    rc, summary, _ = _scripted_ask(tmp_path, monkeypatch, capsys, "--db", "fixture")
    end = json.loads(Path(summary["trajectory"]).read_text().splitlines()[-1])
    assert rc == 0 and summary["latency_ms"] == end["latency_ms"]


def test_the_fixture_date_override_keeps_every_other_setting(tmp_path, monkeypatch, capsys):
    # max_steps and the sql limits survive the copy that replaces agent.today
    rc, summary, server = _scripted_ask(tmp_path, monkeypatch, capsys, "--db", "fixture",
                                        env={"TUTOR__AGENT__MAX_STEPS": "4", "TUTOR__SQL__MAX_ROWS": "37"})
    start = json.loads(Path(summary["trajectory"]).read_text().splitlines()[0])
    body = json.dumps([r["body"] for r in server.requests if r["path"].endswith("/responses")][0])
    assert start["max_steps"] == 4 and "at most 37 rows" in body


def test_an_unmigrated_analysis_db_is_a_one_line_error(tmp_path, monkeypatch, capsys):
    import sqlite3

    from tutor.cli import main

    db = tmp_path / "analysis.db"
    sqlite3.connect(db).close()
    monkeypatch.setenv("TUTOR__PATHS__ANALYSIS_DB", str(db))
    monkeypatch.setenv("TUTOR__PATHS__LOGS", str(tmp_path / "logs"))
    server = start_fake_openai(monkeypatch, key="sk-SENTINEL-unit-ask", output={})
    try:
        assert main(["ask", "q?"]) == 1
    finally:
        server.close()
    err = capsys.readouterr().err
    assert err.startswith("error: ") and "migrated" in err and len(err.strip().splitlines()) == 1
