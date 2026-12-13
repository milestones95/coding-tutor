"""T-059 acceptance: the Progress Agent's loop and trajectory log (architecture §9, §9.1, §17.5; D-083, D-089).

Black-box against `run_agent`, with a scripted provider (tests/_agent_harness.py) and a copy of the frozen
fixture. One step = one model reply; each test scripts the replies and checks what the loop did with them:
what it sent back, how the run ended, and what the trajectory recorded.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from _agent_harness import COST_PER_STEP, QUESTION, WRITER_COST, valid_claims, calls, final, make_world, pinned_agent, sql, text, valid_answer

REPO = Path(__file__).resolve().parents[2]
OK = "SELECT COUNT(*) AS n FROM problems"
BAD = "SELEC nonsense"
NUDGE = "Finish by calling final_answer."
NO_QUERY = "ERROR (no_query): run at least one query before answering."
ONE_CALL = "ERROR (one_call_per_step): call one tool per step."


def world(tmp_path, *script, **env):
    return make_world(tmp_path, script, **env)


def tool_msgs(w, step):
    """The tool messages the model saw at the start of `step` that answer the previous step's calls."""
    msgs = w.sent(step)["messages"]
    out = []
    for m in reversed(msgs):
        if m.role != "tool":
            break
        out.insert(0, m)
    return out


def last_msg(w, step):
    return w.sent(step)["messages"][-1]


def tool_names(w, step):
    return [t.name for t in w.sent(step)["tools"]]


# ------------------------------------------------------------------ Done when 1: final_answer ends the run

def test_dw1_a_valid_final_answer_ends_the_run_answered(tmp_path):
    from tutor.agent.answer import FinalAnswer

    w = world(tmp_path, sql(OK), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 2)
    assert isinstance(r.answer, FinalAnswer) and r.answer == FinalAnswer.model_validate(valid_answer())


@pytest.mark.parametrize("bad", [
    pytest.param({"gaps": [{**valid_answer()["gaps"][0], "themes": [{"theme": "x", "session_ids": ["a"]}]}]},
                 id="theme-with-one-session"),
    pytest.param({"topics": [{"label": "dp", "problems": 1, "solved": 1, "passed_in_time": 1}]}, id="unknown-label"),
    pytest.param({"gaps": [{**valid_answer()["gaps"][0], "failure_types": {"wrong_approach": 1}}]},
                 id="failure-types-missing"),
    pytest.param({"answer": "prose"}, id="answer-argument-rejected-T-073"),
])
def test_dw1_an_invalid_answer_comes_back_as_an_error_and_the_loop_continues(tmp_path, bad):
    w = world(tmp_path, sql(OK), final(**bad), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 3)
    (m,) = tool_msgs(w, 3)
    assert m.is_error and m.content.startswith("ERROR (invalid_answer): ")
    assert m.tool_call_id == w.sent(3)["messages"][-2].tool_calls[0].id


# ------------------------------------------------------------------ Done when 2: SQL and provider errors

def test_dw2_a_sql_error_is_a_tool_message_and_the_run_recovers(tmp_path):
    w = world(tmp_path, sql(BAD), sql(OK), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 3)
    (m,) = tool_msgs(w, 2)
    assert m.is_error and m.content.startswith("ERROR (sql_error): ")
    (ok,) = tool_msgs(w, 3)
    assert not ok.is_error and ok.content.startswith("OK · 1 row")


def test_dw2_a_refused_write_is_a_tool_message(tmp_path):
    w = world(tmp_path, sql("DELETE FROM sessions"), sql(OK), final())
    r = w.run()
    assert r.stop_reason == "answered"
    assert tool_msgs(w, 2)[0].content.startswith("ERROR (not_allowed): ")


def test_dw2_a_provider_error_ends_the_run_error(tmp_path):
    from tutor.llm.errors import LLMProviderError

    w = world(tmp_path, sql(OK), LLMProviderError("bad request from provider", retryable=False))
    r = w.run()
    assert (r.stop_reason, r.answer, r.steps) == ("error", None, 2)
    end = w.events(r)[-1]
    assert end["type"] == "end" and end["stop_reason"] == "error" and end["error"]


def test_dw2_unreadable_arguments_after_retries_end_the_run_error(tmp_path):
    bad = {"text": None, "tool_calls": [{"id": "c1", "name": "run_sql", "arguments": "{not json"}]}
    w = world(tmp_path, sql(OK), bad, bad)        # max_output_retries = 1 → two attempts
    r = w.run()
    assert r.stop_reason == "error" and r.answer is None
    assert w.events(r)[-1]["error"]


# ------------------------------------------------------------------ Done when 3: nudge and step cap

def test_dw3_a_text_reply_is_nudged_and_uses_a_step(tmp_path):
    w = world(tmp_path, text(), sql(OK), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 3)
    m = last_msg(w, 2)
    assert (m.role, m.content) == ("user", NUDGE)
    nudges = [e for e in w.events(r) if e["type"] == "nudge"]
    assert nudges == [{"type": "nudge", "step": 1, "text": NUDGE}]


def test_dw3_both_tools_are_offered_on_every_step(tmp_path):
    # T-078 corrected (D-114): changing `tools` mid-conversation invalidates Claude's thinking blocks, so the
    # tool list no longer narrows on the last step; a run_sql call there is refused instead (below)
    w = world(tmp_path, sql(OK), text(), text())
    r = w.run(max_steps=3)
    assert (r.stop_reason, r.steps, r.answer) == ("step_cap", 3, None)
    assert sorted(tool_names(w, 1)) == sorted(tool_names(w, 2)) == sorted(tool_names(w, 3)) == ["final_answer", "run_sql"]
    assert [e["step"] for e in w.events(r) if e["type"] == "nudge"] == [2], "no nudge on the last step"


def test_dw3_the_default_step_cap_is_config_agent_max_steps(tmp_path):
    w = world(tmp_path, *[text()] * 10)
    r = w.run()
    assert (r.stop_reason, r.steps, len(w.fake.chat_calls)) == ("step_cap", 10, 10)


def test_dw3_changing_agent_max_steps_changes_the_cap(tmp_path):
    w = world(tmp_path, text(), text(), TUTOR__AGENT__MAX_STEPS="2")
    r = w.run()
    assert (r.stop_reason, r.steps, len(w.fake.chat_calls)) == ("step_cap", 2, 2)


def test_dw3_a_rejected_answer_on_the_last_step_ends_step_cap(tmp_path):
    w = world(tmp_path, sql(OK), final(lookback_days="sixty"))
    r = w.run(max_steps=2)
    assert (r.stop_reason, r.steps, r.answer) == ("step_cap", 2, None)


def test_dw3_a_query_on_the_last_step_is_refused_and_ends_step_cap(tmp_path):
    """T-078 (D-114): the last step still allows only an answer; a run_sql call there is refused, not run."""
    w = world(tmp_path, sql(OK), sql("SELECT 2"))
    r = w.run(max_steps=2)
    assert (r.stop_reason, r.steps, r.answer) == ("step_cap", 2, None)
    trs = [e for e in w.events(r) if e["type"] == "tool_result"]
    assert len(trs) == 2 and trs[1]["ok"] is False
    assert trs[1]["error"] == {"type": "last_step", "message": "only final_answer is allowed on the last step."}


def test_dw3_a_valid_answer_on_the_last_step_ends_answered(tmp_path):
    w = world(tmp_path, sql(OK), final())
    assert w.run(max_steps=2).stop_reason == "answered"


# ------------------------------------------------------------------ Done when 3a: no answer without data (D-083)

def test_dw3a_an_answer_on_step_one_is_refused(tmp_path):
    w = world(tmp_path, final(), sql(OK), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 3)
    (m,) = tool_msgs(w, 2)
    assert (m.is_error, m.content) == (True, NO_QUERY)
    refusals = [e for e in w.events(r) if e["type"] == "tool_result" and not e["ok"]]
    assert [(e["step"], e["error"]["type"]) for e in refusals] == [(1, "no_query")]


def test_dw3a_an_answer_after_only_failed_queries_is_refused(tmp_path):
    w = world(tmp_path, sql(BAD), sql("SELECT * FROM no_such_table"), final(), sql(OK), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 5)
    assert tool_msgs(w, 4)[0].content == NO_QUERY


def test_dw3a_a_truncated_result_counts_as_data(tmp_path):
    many = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 300) SELECT i FROM n"
    w = world(tmp_path, sql(many), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 2)


def test_dw3a_an_unqueried_answer_on_the_last_step_ends_step_cap(tmp_path):
    w = world(tmp_path, sql(BAD), final())
    r = w.run(max_steps=2)
    assert (r.stop_reason, r.answer) == ("step_cap", None)


# ------------------------------------------------------------------ Done when 3b: one call per step (D-083)

def test_dw3b_only_the_first_of_two_calls_runs(tmp_path):
    w = world(tmp_path, calls(sql(OK), sql("SELECT * FROM no_such_table")), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 2)
    first, second = tool_msgs(w, 2)
    asked = w.sent(2)["messages"][-3].tool_calls
    assert [first.tool_call_id, second.tool_call_id] == [c.id for c in asked]
    assert not first.is_error and first.content.startswith("OK")
    assert (second.is_error, second.content) == (True, ONE_CALL), "the second query must not run"


def test_dw3b_a_valid_answer_first_ends_the_run_and_the_extra_is_logged(tmp_path):
    w = world(tmp_path, sql(OK), calls(final(), sql(OK)))
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 2)
    extra = [e for e in w.events(r) if e["type"] == "tool_result" and e["step"] == 2]
    assert [e["error"]["type"] for e in extra] == ["one_call_per_step"]


def test_dw3b_an_unknown_tool_and_missing_query_are_tool_errors(tmp_path):
    unknown = {"text": None, "tool_calls": [{"id": "u1", "name": "drop_tables", "arguments": {}}]}
    noquery = {"text": None, "tool_calls": [{"id": "u2", "name": "run_sql", "arguments": {"sql": OK}}]}
    w = world(tmp_path, unknown, noquery, sql(OK), final())
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 4)
    assert tool_msgs(w, 2)[0].content.startswith("ERROR (unknown_tool): ")
    assert tool_msgs(w, 3)[0].content.startswith("ERROR (invalid_arguments): ")


# ------------------------------------------------------------------ Done when 4: the trajectory

def test_dw4_the_trajectory_file_is_where_section_9_1_says(tmp_path):
    w = world(tmp_path, sql(OK), final())
    r = w.run(question_id="agent-dev-001")
    assert r.trajectory_path == tmp_path / "logs" / "trajectories" / "r1" / "agent-dev-001.jsonl"


def test_dw4_events_are_in_order(tmp_path):
    w = world(tmp_path, sql(OK), text(), sql(BAD), final())
    r = w.run()
    assert [e["type"] for e in w.events(r)] == [
        "start", "model_call", "tool_result", "model_call", "nudge", "model_call", "tool_result", "model_call",
        "prose", "end"]                     # T-073 (D-108): the writer's event, after the loop
    assert [e.get("step") for e in w.events(r)[1:-2]] == [1, 1, 2, 2, 3, 3, 4]   # `prose` is not a step


def test_dw4_start_names_every_version(tmp_path):
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.db.readonly import open_readonly

    w = world(tmp_path, sql(OK), final())
    r = w.run()
    start = w.events(r)[0]
    conn = open_readonly(w.db, settings=w.settings)
    sp = build_system_prompt(conn, settings=w.settings)
    conn.close()
    assert start == {"type": "start", "question": QUESTION, "provider": "openai", "model": "gpt-5.5",
                     "prompt_version": f"agent-{pinned_agent()}", "schema_sha256": sp.schema_sha256, "db": "fixture",
                     "max_steps": 10}


def test_dw4_the_db_is_named_analysis_when_it_is(tmp_path):
    import shutil

    w = world(tmp_path, sql(OK), final())
    shutil.copy(w.db, tmp_path / "analysis.db")
    r = w.run(db_path=tmp_path / "analysis.db")
    assert w.events(r)[0]["db"] == "analysis"


def test_dw4_the_model_sees_the_system_prompt_then_the_question(tmp_path):
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.db.readonly import open_readonly

    w = world(tmp_path, sql(OK), final())
    w.run()
    conn = open_readonly(w.db, settings=w.settings)
    sp = build_system_prompt(conn, settings=w.settings)
    conn.close()
    first = w.sent(1)["messages"]
    assert [(m.role, m.content) for m in first] == [("system", sp.text), ("user", QUESTION)]


def test_dw4_model_call_events_carry_the_reply_and_its_cost(tmp_path):
    w = world(tmp_path, sql(OK), final())
    r = w.run()
    mc = [e for e in w.events(r) if e["type"] == "model_call"]
    assert set(mc[0]) == {"type", "step", "call_id", "text", "tool_calls", "input_tokens", "output_tokens",
                          "cost_usd", "latency_ms"}
    assert mc[0]["tool_calls"] == [{"id": w.sent(2)["messages"][-2].tool_calls[0].id, "name": "run_sql",
                                    "arguments": {"query": OK}}]
    assert (mc[0]["input_tokens"], mc[0]["output_tokens"]) == (1000, 500)
    assert mc[0]["cost_usd"] == pytest.approx(COST_PER_STEP)
    assert mc[1]["tool_calls"][0]["name"] == "final_answer"
    assert mc[1]["tool_calls"][0]["arguments"] == valid_claims()      # T-073: the agent sends claims only


def test_dw4_tool_result_events_hold_the_full_rows(tmp_path):
    q = "SELECT session_id, slug, status FROM sessions ORDER BY session_id"
    w = world(tmp_path, sql(q), final())
    r = w.run()
    (tr,) = [e for e in w.events(r) if e["type"] == "tool_result"]
    con = sqlite3.connect(w.db)
    want = [list(row) for row in con.execute(q)]
    con.close()
    assert set(tr) == {"type", "step", "tool_call_id", "ok", "columns", "rows", "row_count", "truncated", "error",
                       "elapsed_ms"}
    assert (tr["ok"], tr["columns"], tr["rows"], tr["row_count"], tr["truncated"], tr["error"]) == \
        (True, ["session_id", "slug", "status"], want, len(want), False, None)
    assert len(want) == 63


def test_dw4_a_truncated_result_logs_the_200_rows_shown(tmp_path):
    many = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 300) SELECT i FROM n"
    w = world(tmp_path, sql(many), final())
    (tr,) = [e for e in w.events(w.run()) if e["type"] == "tool_result"]
    assert (tr["row_count"], tr["truncated"], tr["rows"]) == (200, True, [[i] for i in range(1, 201)])


def test_dw4_loop_errors_are_tool_results_with_no_rows(tmp_path):
    w = world(tmp_path, final(), sql(OK), final())
    (tr, _) = [e for e in w.events(w.run()) if e["type"] == "tool_result"]
    assert tr == {"type": "tool_result", "step": 1, "tool_call_id": tr["tool_call_id"], "ok": False, "columns": [],
                  "rows": [], "row_count": 0, "truncated": False,
                  "error": {"type": "no_query", "message": "run at least one query before answering."},
                  "elapsed_ms": 0}


def test_dw4_end_sums_the_run_and_matches_the_result(tmp_path):
    w = world(tmp_path, sql(OK), text(), final())
    r = w.run()
    end = w.events(r)[-1]
    assert set(end) == {"type", "stop_reason", "answer", "steps", "input_tokens", "output_tokens", "cost_usd",
                        "latency_ms", "error"}
    assert (end["stop_reason"], end["steps"], end["error"]) == ("answered", 3, None)
    assert end["answer"] == json.loads(r.answer.model_dump_json())
    # T-073: the prose writer's call is part of the run (D-108): 3 steps + 1 writer call
    assert (end["input_tokens"], end["output_tokens"]) == (4000, 2000)
    assert end["cost_usd"] == pytest.approx(3 * COST_PER_STEP + WRITER_COST)
    assert (r.usage.input_tokens, r.usage.output_tokens) == (4000, 2000)
    assert r.usage.cost_usd == pytest.approx(3 * COST_PER_STEP + WRITER_COST)
    assert end["latency_ms"] >= 0


def test_dw4_every_model_call_is_logged_by_the_client_too(tmp_path):
    w = world(tmp_path, sql(OK), text(), final())
    r = w.run()
    lines = [json.loads(x) for x in (tmp_path / "logs" / "llm_calls.jsonl").read_text().splitlines()]
    chat = [x for x in lines if x["kind"] == "chat"]
    assert len(chat) == 3 and {x["run_id"] for x in chat} == {"r1"}
    assert {(x["field"], x["prompt_name"], x["prompt_version"]) for x in chat} == {("agent", "agent", pinned_agent())}
    assert [x["call_id"] for x in chat] == [e["call_id"] for e in w.events(r) if e["type"] == "model_call"]


# ------------------------------------------------------------------ Done when 5: one file

def test_dw5_the_loop_is_one_readable_file():
    import tutor.agent.loop as loop

    path = Path(loop.__file__)
    assert path == REPO / "src" / "tutor" / "agent" / "loop.py"
    assert loop.run_agent.__module__ == "tutor.agent.loop"
    assert len(path.read_text().splitlines()) < 250, "§9: the loop is readable in one sitting"
