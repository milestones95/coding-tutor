"""Builder unit tests: the agent loop's internals (tutor/agent/loop.py)."""

import json
import sqlite3

import pytest

from _agent_harness import final, make_world, sql, text

OK = "SELECT COUNT(*) FROM problems"


def _spy_connections(monkeypatch):
    import tutor.agent.loop as loop

    opened = []
    real = loop.open_readonly

    def spy(*a, **kw):
        c = real(*a, **kw)
        opened.append(c)
        return c

    monkeypatch.setattr(loop, "open_readonly", spy)
    return opened


def _closed(conn):
    try:
        conn.execute("SELECT 1")
    except sqlite3.ProgrammingError:
        return True
    return False


def test_trajectory_lines_are_flushed_as_written(tmp_path):
    from tutor.agent.loop import _Trajectory

    t = _Trajectory(tmp_path / "a" / "b.jsonl")
    t.log("start", x=1)
    assert json.loads((tmp_path / "a" / "b.jsonl").read_text()) == {"type": "start", "x": 1}
    t.close()


def test_the_connection_is_closed_after_a_run(tmp_path, monkeypatch):
    opened = _spy_connections(monkeypatch)
    w = make_world(tmp_path, [sql(OK), final()])
    w.run()
    assert len(opened) == 1 and _closed(opened[0])


def test_a_setup_failure_closes_the_connection_and_writes_no_trajectory(tmp_path, monkeypatch):
    from tutor.llm import LLMConfigError

    opened = _spy_connections(monkeypatch)
    w = make_world(tmp_path, [sql(OK)])
    (tmp_path / "pricing.toml").write_text("")           # no price for the model
    with pytest.raises(LLMConfigError):
        w.run()
    assert _closed(opened[0]) and w.fake.chat_calls == []
    assert not (tmp_path / "logs" / "trajectories").exists()


def test_an_unexpected_crash_is_recorded_as_error_and_re_raised(tmp_path, monkeypatch):
    import tutor.agent.loop as loop

    opened = _spy_connections(monkeypatch)

    def boom(*a, **kw):
        raise RuntimeError("bug in a tool")

    monkeypatch.setattr(loop, "run_sql", boom)
    w = make_world(tmp_path, [sql(OK)])
    with pytest.raises(RuntimeError):
        w.run()
    path = tmp_path / "logs" / "trajectories" / "r1" / "q1.jsonl"
    end = json.loads(path.read_text().splitlines()[-1])
    assert (end["type"], end["stop_reason"]) == ("end", "error") and "bug in a tool" in end["error"]
    assert _closed(opened[0])


def test_run_sql_gets_the_configured_limits(tmp_path, monkeypatch):
    import tutor.agent.loop as loop

    seen = {}
    real = loop.run_sql

    def spy(q, conn, **kw):
        seen.update(kw)
        return real(q, conn, **kw)

    monkeypatch.setattr(loop, "run_sql", spy)
    w = make_world(tmp_path, [sql(OK), final()], TUTOR__SQL__MAX_ROWS="7", TUTOR__SQL__TIMEOUT_S="3")
    w.run()
    assert seen == {"timeout_s": 3, "max_rows": 7}


def test_the_model_sees_its_own_text_before_the_nudge(tmp_path):
    w = make_world(tmp_path, [text("I think DP."), sql(OK), final()])
    w.run()
    msgs = w.sent(2)["messages"]
    assert [(m.role, m.content) for m in msgs[-2:]] == [("assistant", "I think DP."), ("user", "Finish by calling final_answer.")]


def test_a_refused_answer_does_not_count_as_data(tmp_path):
    # final_answer is refused (no_query); its refusal must not unlock a second answer
    w = make_world(tmp_path, [final(), final()], TUTOR__AGENT__MAX_STEPS="3")
    w.fake.chat_script.append(final())
    r = w.run()
    assert r.stop_reason == "step_cap"
