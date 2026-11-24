"""T-066: the `trajectory` grader, graded (architecture §9.1, §17.5, §17.7; D-083, D-089, D-100). Tester-owned.

Every test hands the grader a hand-written trajectory in the loop's own event format and checks each rule's score,
worked out by hand. Done-when 2's five: one repeated query, one error then recovery, one error never recovered,
one nudge, one clean run.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_trajectory import AgentTrajectory  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

CASE = SimpleNamespace(case_id="agent-dev-001", expected={}, question="What are my three weakest topics?")
ANSWER = {"answer": "prose", "lookback_days": 60, "topics": [], "problems": [], "gaps": []}


# ------------------------------------------------------------------ a trajectory, step by step

def sql(query, error=None):
    """A run_sql step; `error` is the run_sql error type when the query failed."""
    return ("sql", query, error)


def final(refused=None):
    """A final_answer step; `refused` is the loop's refusal (`no_query`, `invalid_answer`) or None if accepted."""
    return ("final", refused)


def text():
    return ("text",)


def two_calls(query):
    """One reply with two run_sql calls: the first runs, the second is refused (D-083)."""
    return ("two", query)


def tool(name, args=None):
    return ("tool", name, args if args is not None else {"query": 1})


def write(tmp_path, *steps, stop=None, name="t.jsonl"):
    events = [{"type": "start", "question": CASE.question, "prompt_version": "agent-v1", "max_steps": 10}]
    answered = False
    for n, s in enumerate(steps, 1):
        cid = f"c{n}"
        if s[0] == "text":
            events.append({"type": "model_call", "step": n, "text": "DP is weak.", "tool_calls": []})
            events.append({"type": "nudge", "step": n, "text": "Finish by calling final_answer."})
            continue
        if s[0] == "sql":
            calls = [{"id": cid, "name": "run_sql", "arguments": {"query": s[1]}}]
        elif s[0] == "two":
            calls = [{"id": cid, "name": "run_sql", "arguments": {"query": s[1]}},
                     {"id": cid + "b", "name": "run_sql", "arguments": {"query": s[1] + " LIMIT 1"}}]
        elif s[0] == "tool":
            calls = [{"id": cid, "name": s[1], "arguments": s[2]}]
        else:
            calls = [{"id": cid, "name": "final_answer", "arguments": ANSWER}]
        events.append({"type": "model_call", "step": n, "text": None, "tool_calls": calls})

        def refused(kind):
            events.append({"type": "tool_result", "step": n, "tool_call_id": cid, "ok": False, "columns": [], "rows": [],
                           "row_count": 0, "truncated": False, "error": {"type": kind, "message": "…"}, "elapsed_ms": 0})

        if s[0] in ("sql", "two"):
            if s[0] == "sql" and s[2]:
                refused(s[2])
            else:
                events.append({"type": "tool_result", "step": n, "tool_call_id": cid, "ok": True, "columns": ["n"],
                               "rows": [[1]], "row_count": 1, "truncated": False, "error": None, "elapsed_ms": 3})
            if s[0] == "two":
                cid += "b"
                refused("one_call_per_step")
        elif s[0] == "tool":
            refused("unknown_tool" if s[1] != "run_sql" else "invalid_arguments")
        elif s[1]:
            refused(s[1])
        else:
            answered = True
    stop = stop or ("answered" if answered else "step_cap")
    events.append({"type": "end", "stop_reason": stop, "answer": ANSWER if stop == "answered" else None,
                   "steps": len(steps), "error": "provider down" if stop == "error" else None})
    p = tmp_path / name
    p.write_text("".join(json.dumps(e) + "\n" for e in events))
    return p


def grade(path):
    return {g.metric: g.value for g in AgentTrajectory().grade(CASE, {"answer": ANSWER}, GradeContext(trajectory_path=path))}


def details(path):
    return {g.metric: g.detail for g in AgentTrajectory().grade(CASE, {"answer": ANSWER}, GradeContext(trajectory_path=path))}


ALL_PASS = {"trajectory.queried_first": 1.0, "trajectory.no_repeat": 1.0, "trajectory.no_nudge": 1.0,
            "trajectory.no_loop_error": 1.0, "trajectory.not_capped": 1.0, "trajectory.pass": 1.0}

Q1 = "SELECT label, COUNT(*) FROM problem_topics GROUP BY label"
Q2 = "SELECT * FROM counted_attempts WHERE is_latest = 1"


# ------------------------------------------------------------------ Done-when 2's five

def test_dw2_a_clean_run_passes_every_rule_and_recovered_does_not_apply(tmp_path):
    assert grade(write(tmp_path, sql(Q1), sql(Q2), final())) == ALL_PASS


def test_dw2_a_repeated_query_fails_no_repeat_only(tmp_path):
    g = grade(write(tmp_path, sql(Q1), sql(Q2), sql(Q1), final()))
    assert g == {**ALL_PASS, "trajectory.no_repeat": 0.0, "trajectory.pass": 0.0}


def test_dw2_an_error_then_recovery_passes_recovered(tmp_path):
    g = grade(write(tmp_path, sql("SELECT pt.label FROM problems", "sql_error"), sql(Q1), final()))
    assert g == {**ALL_PASS, "trajectory.recovered": 1.0}


def test_dw2_an_error_never_recovered_fails_recovered(tmp_path):
    g = grade(write(tmp_path, sql(Q1), sql("SELECT pt.label FROM problems", "sql_error"), final()))
    assert g == {**ALL_PASS, "trajectory.recovered": 0.0, "trajectory.pass": 0.0}


def test_dw2_a_nudge_fails_no_nudge_only(tmp_path):
    g = grade(write(tmp_path, sql(Q1), text(), final()))
    assert g == {**ALL_PASS, "trajectory.no_nudge": 0.0, "trajectory.pass": 0.0}


# ------------------------------------------------------------------ recovered

def test_recovery_counts_from_the_last_failure(tmp_path):
    # fail, OK, fail again, answer: the last failure was never followed by an OK query
    g = grade(write(tmp_path, sql("SELEC 1", "sql_error"), sql(Q1), sql("SELECT x FROM nowhere", "sql_error"), final()))
    assert g["trajectory.recovered"] == 0.0


@pytest.mark.parametrize("kind", ["sql_error", "not_allowed", "timeout", "empty_query"])
def test_every_kind_of_failed_query_needs_recovery(tmp_path, kind):
    assert grade(write(tmp_path, sql(Q1), sql("DELETE FROM sessions", kind), final()))["trajectory.recovered"] == 0.0


def test_a_loop_refusal_is_not_a_failed_query(tmp_path):
    g = grade(write(tmp_path, sql(Q1), final("invalid_answer"), final()))
    assert "trajectory.recovered" not in g


# ------------------------------------------------------------------ no_repeat

def test_a_repeat_ignores_spacing_case_and_a_trailing_semicolon(tmp_path):
    again = "  select LABEL, count(*)\n  FROM problem_topics\tGROUP BY label ;"
    assert grade(write(tmp_path, sql(Q1), sql(again), final()))["trajectory.no_repeat"] == 0.0


def test_a_failed_query_run_again_is_a_repeat(tmp_path):
    bad = "SELECT pt.label FROM problems"
    g = grade(write(tmp_path, sql(bad, "sql_error"), sql(bad, "sql_error"), sql(Q1), final()))
    assert g["trajectory.no_repeat"] == 0.0 and g["trajectory.recovered"] == 1.0


def test_queries_that_differ_are_not_repeats(tmp_path):
    assert grade(write(tmp_path, sql(Q1), sql(Q1 + " ORDER BY label"), final()))["trajectory.no_repeat"] == 1.0


def test_a_refused_extra_call_is_not_a_query_that_ran(tmp_path):
    # the second call of a step is refused, not run: Q1 + " LIMIT 1" later is no repeat
    g = grade(write(tmp_path, two_calls(Q1), sql(Q1 + " LIMIT 1"), final()))
    assert g["trajectory.no_repeat"] == 1.0 and g["trajectory.no_loop_error"] == 0.0


# ------------------------------------------------------------------ queried_first and loop errors (D-100)

def test_answering_before_any_query_fails_queried_first_only(tmp_path):
    g = grade(write(tmp_path, final("no_query"), sql(Q1), final()))
    assert g == {**ALL_PASS, "trajectory.queried_first": 0.0, "trajectory.pass": 0.0}


@pytest.mark.parametrize("step,kind", [
    (two_calls(Q2), "one_call_per_step"),
    (tool("read_file", {"path": "x"}), "unknown_tool"),
    (tool("run_sql", {"query": 1}), "invalid_arguments"),
    (final("invalid_answer"), "invalid_answer"),
])
def test_each_loop_refusal_fails_no_loop_error(tmp_path, step, kind):
    p = write(tmp_path, sql(Q1), step, final())
    g = grade(p)
    assert g["trajectory.no_loop_error"] == 0.0 and g["trajectory.pass"] == 0.0 and g["trajectory.queried_first"] == 1.0
    assert kind in details(p)["trajectory.no_loop_error"]


# ------------------------------------------------------------------ the step cap and provider errors

def test_a_step_capped_run_fails_not_capped(tmp_path):
    g = grade(write(tmp_path, sql(Q1), sql(Q2), stop="step_cap"))
    assert g == {**ALL_PASS, "trajectory.not_capped": 0.0, "trajectory.pass": 0.0}


def test_a_run_the_provider_ended_gets_no_trajectory_grade(tmp_path):
    p = write(tmp_path, sql(Q1), stop="error")
    assert AgentTrajectory().grade(CASE, {"answer": None}, GradeContext(trajectory_path=p)) == []


def test_several_failures_are_all_named_in_pass(tmp_path):
    p = write(tmp_path, sql(Q1), sql(Q1), text(), stop="step_cap")
    g, d = grade(p), details(p)
    assert g["trajectory.pass"] == 0.0
    assert d["trajectory.pass"] == "failed: ['no_repeat', 'no_nudge', 'not_capped']"


def test_the_grader_needs_a_trajectory():
    with pytest.raises(ValueError):
        AgentTrajectory().grade(CASE, {"answer": ANSWER}, GradeContext())


# ------------------------------------------------------------------ wiring and end to end

def test_the_agent_suite_grades_trajectories():
    from tutor.evals.runner import graders_for

    assert "trajectory" in {g.name for g in graders_for("agent")}


def test_a_scripted_run_with_an_error_and_a_recovery_is_graded_through_the_runner(tmp_path):
    """The loop writes the trajectory; the runner hands its path to the grader."""
    sys.path.insert(0, str(REPO / "tests"))
    from _agent_harness import final as final_reply
    from _agent_harness import sql as sql_reply
    from _agent_suite import FakeJudgeClient, agent_world, write_root
    from tutor.evals.runner import run

    dev = [json.loads(x) for x in (REPO / "evals/data/agent/dev/cases.jsonl").read_text().splitlines()]
    root = write_root(tmp_path, [dev[0]])
    w, p = agent_world(tmp_path, [sql_reply("SELECT nope FROM nowhere"), sql_reply("SELECT 1 AS n"),
                                  final_reply(gaps=[])])
    rec = run("agent", "dev", predictor=p, settings=w.settings, root=root, results_dir=tmp_path / "results",
              judge_client=FakeJudgeClient())   # T-067 registers the answer judge: no network in tests
    (row,) = rec["cases"]
    got = {g["metric"]: g["value"] for g in row["grades"]}
    assert row["error"] is None and rec["aggregates"]["errors"] == 0
    assert got["trajectory.recovered"] == 1.0 and got["trajectory.pass"] == 1.0
