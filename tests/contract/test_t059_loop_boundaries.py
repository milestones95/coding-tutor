"""T-059 contract: the boundaries M6's graders rely on (architecture §9, §9.1, §10; rules 4, 5; D-083, D-089).

- **Read-only, by the connection.** The loop opens the DB through `open_readonly`; a refused path stops
  the run before any model call, and a scripted write changes nothing on disk.
- **No answer without data.** Whatever the script, a run never ends `answered` unless a `run_sql` returned
  OK before the answer (D-083). The grounding grader assumes it.
- **One wrapper.** Every model call goes through `LLMClient.chat` and appears in the trajectory.
- **Replayable.** Each `tool_result` holds exactly the rows the query returns, and the model was shown
  exactly those, so grounding can be checked from the file alone.
"""

import hashlib
import json
import sqlite3

import pytest

from _agent_harness import calls, final, make_world, sql, text

OK = "SELECT slug, difficulty FROM problems ORDER BY slug"


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_a_path_that_is_not_the_analysis_or_fixture_db_is_refused_before_any_model_call(tmp_path):
    from tutor.db.readonly import ReadOnlyPathError

    w = make_world(tmp_path, [sql(OK), final()])
    capture = tmp_path / "capture.db"
    sqlite3.connect(capture).close()
    before = _sha(capture)
    with pytest.raises(ReadOnlyPathError):
        w.run(db_path=capture)
    assert w.fake.chat_calls == [] and _sha(capture) == before
    assert not (tmp_path / "logs" / "trajectories").exists() or not any((tmp_path / "logs" / "trajectories").rglob("*.jsonl"))


@pytest.mark.parametrize("attack", ["DELETE FROM sessions", "UPDATE scoring_rules SET value = 1",
                                    "DROP TABLE problems", "PRAGMA query_only = OFF",
                                    "ATTACH DATABASE 'x.db' AS x"])
def test_a_scripted_write_is_refused_and_the_db_is_unchanged(tmp_path, attack):
    w = make_world(tmp_path, [sql(attack), sql(OK), final()])
    before = _sha(w.db)
    r = w.run()
    first = [e for e in w.events(r) if e["type"] == "tool_result"][0]
    assert (first["ok"], first["error"]["type"]) == (False, "not_allowed")
    assert _sha(w.db) == before


SCRIPTS = {
    "answer-first": [final(), final(), final()],
    "only-failed-queries": [sql("SELEC 1"), final(), sql("SELECT * FROM nope"), final()],
    "answer-beside-a-query": [calls(final(), sql(OK)), final()],
    "query-beside-an-answer": [calls(sql("SELEC 1"), final()), final()],
    "text-then-answer": [text(), final(), text()],
}


@pytest.mark.parametrize("name", SCRIPTS)
def test_no_run_is_answered_without_an_ok_query(tmp_path, name):
    w = make_world(tmp_path, SCRIPTS[name], TUTOR__AGENT__MAX_STEPS=str(len(SCRIPTS[name])))
    r = w.run()
    assert r.stop_reason != "answered" and r.answer is None, name
    assert not any(e["type"] == "tool_result" and e["ok"] for e in w.events(r))


def test_every_model_call_goes_through_the_client_and_is_in_the_trajectory(tmp_path):
    w = make_world(tmp_path, [sql("SELEC 1"), text(), sql(OK), final()])
    r = w.run()
    model_calls = [e for e in w.events(r) if e["type"] == "model_call"]
    logged = [json.loads(x) for x in (tmp_path / "logs" / "llm_calls.jsonl").read_text().splitlines()]
    assert len(w.fake.chat_calls) == len(model_calls) == r.steps == 4
    assert [e["call_id"] for e in model_calls] == [x["call_id"] for x in logged if x["kind"] == "chat"]


def test_each_tool_result_is_exactly_what_the_query_returns_and_what_the_model_saw(tmp_path):
    from tutor.agent.tools import SqlResult

    queries = [OK, "SELECT label, COUNT(*) AS n FROM session_algorithms GROUP BY label ORDER BY label",
               "SELECT * FROM counted_attempts WHERE is_latest = 1 ORDER BY slug"]
    w = make_world(tmp_path, [sql(q) for q in queries] + [final()])
    r = w.run()
    results = [e for e in w.events(r) if e["type"] == "tool_result"]
    con = sqlite3.connect(w.db)
    for step, (q, tr) in enumerate(zip(queries, results, strict=True), start=1):
        cur = con.execute(q)
        rows = [list(x) for x in cur.fetchall()]
        assert tr["columns"] == [d[0] for d in cur.description] and tr["rows"] == rows[:200], q
        shown = [m for m in w.sent(step + 1)["messages"] if m.role == "tool"][-1].content
        rebuilt = SqlResult(ok=True, columns=tr["columns"], rows=tr["rows"], row_count=tr["row_count"],
                            truncated=tr["truncated"]).as_message()
        assert shown == rebuilt, "the trajectory must hold what the model saw"
    con.close()
