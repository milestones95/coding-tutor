"""Unit tests for the agent suite's runner internals (T-063, builder-owned). No network, no LLM calls."""

import json
from pathlib import Path

import pytest

import tutor.evals.runner as r


# ------------------------------------------------------------------ consistency compares claims only

def test_claims_drop_the_prose_and_sort_keys():
    a = {"answer": "one way", "lookback_days": 60, "topics": []}
    b = {"topics": [], "answer": "another way", "lookback_days": 60}
    assert r._claims(a) == r._claims(b)
    assert r._claims(a) != r._claims({**a, "lookback_days": 30})


def test_no_answer_has_its_own_claims_value():
    assert r._claims(None) == "null"
    assert r._claims(None) != r._claims({"answer": "x"})


# ------------------------------------------------------------------ efficiency

def _row(steps, cost=0.0, stop="answered", tin=0, tout=0, lat=0):
    return {"steps": steps, "cost_usd": cost, "stop_reason": stop, "input_tokens": tin, "output_tokens": tout,
            "latency_ms": lat}


def test_efficiency_median_of_an_even_count_is_the_midpoint():
    e = r._efficiency([_row(2, lat=10), _row(3, lat=30)])
    assert e["steps"] == {"median": 2.5, "max": 3} and e["latency_ms"] == {"median": 20, "max": 30}


def test_efficiency_skips_rows_that_never_ran():
    e = r._efficiency([_row(2, cost=0.1), _row(0, stop=None)])
    assert e["runs"] == 1 and e["cost_usd"] == {"total": 0.1, "per_case": 0.1}


def test_efficiency_with_no_runs_is_explicitly_empty():
    e = r._efficiency([])
    assert e["runs"] == 0 and e["steps"] is None
    assert e["stop_reasons"] == {"answered": 0, "step_cap": 0, "error": 0}


def test_efficiency_counts_each_stop_reason():
    e = r._efficiency([_row(2), _row(10, stop="step_cap"), _row(1, stop="error"), _row(3)])
    assert e["stop_reasons"] == {"answered": 2, "step_cap": 1, "error": 1}


# ------------------------------------------------------------------ estimate: history, then the upper bound

class _Ref:
    model = "gpt-5.5"


class _Price:
    def cost(self, tokens_in, tokens_out):
        return tokens_in * 1e-6 + tokens_out * 2e-6


class _Pred:
    """Just what `_agent_cost_per_case` and `upper_bound_per_case` read."""
    provider, ref, prompt_versions = "openai", _Ref(), {"agent": "v1"}
    system_tokens, max_steps, price = 4000, 3, _Price()
    upper_bound_per_case = r.AgentPredictor.upper_bound_per_case

    def __init__(self):
        pass


def _index(tmp_path, *records):
    (tmp_path / "index.jsonl").write_text("".join(json.dumps(x) + "\n" for x in records) + "not json\n")


def _rec(run_id, *, split="dev", model="gpt-5.5", prompt="v1", total=1.0, runs=10, suite="agent"):
    return {"run_id": run_id, "suite": suite, "split": split, "provider": "openai", "model": model,
            "prompt_versions": {"agent": prompt}, "cost_usd_total": total,
            "aggregates": {"efficiency": {"runs": runs}}}


def test_history_uses_the_last_matching_dev_run(tmp_path):
    _index(tmp_path, _rec("old", total=5.0), _rec("new", total=1.0))
    assert r._agent_cost_per_case(_Pred(), tmp_path) == (0.1, "history:new")


@pytest.mark.parametrize("other", [_rec("t", split="test"), _rec("m", model="gpt-other"),
                                   _rec("p", prompt="v2"), _rec("s", suite="failure"), _rec("z", runs=0)])
def test_history_ignores_runs_that_dont_match(tmp_path, other):
    _index(tmp_path, other)
    assert r._agent_cost_per_case(_Pred(), tmp_path)[1] == "upper_bound"


def test_the_upper_bound_charges_every_step_its_whole_conversation():
    # steps 1..3 read 4000, 5500, 7000 tokens = 16,500 in; 3 × 500 = 1,500 out
    assert _Pred().upper_bound_per_case() == pytest.approx(16500 * 1e-6 + 1500 * 2e-6)


# ------------------------------------------------------------------ pairing and the scratch directory

def test_the_agent_predictor_only_pairs_with_the_agent_suite():
    with pytest.raises(ValueError):
        r._check_pairing("failure", object.__new__(r.AgentPredictor))
    with pytest.raises(ValueError):
        r._check_pairing("agent", object())
    r._check_pairing("agent", object.__new__(r.AgentPredictor))


def test_a_test_split_scratch_directory_is_removed_even_when_a_run_raises(tmp_path, monkeypatch):
    from _agent_suite import agent_case, agent_world, write_root

    root = write_root(tmp_path, [], [agent_case(1, split="test")], approved=["M-T"])
    w, p = agent_world(tmp_path, [])
    made = []
    real = r.tempfile.mkdtemp
    monkeypatch.setattr(r.tempfile, "mkdtemp", lambda **kw: made.append(real(**kw)) or made[-1])

    def boom(question, *, question_id, logs=None):
        assert logs is not None and Path(logs) == Path(made[0]), "a test run writes trajectories to scratch"
        raise RuntimeError("bug mid-run")

    monkeypatch.setattr(r.AgentPredictor, "__call__", lambda self, q, **kw: boom(q, **kw))
    rec = r.run("agent", "test", predictor=p, settings=w.settings, milestone="M-T", root=root,
                results_dir=tmp_path / "results")
    assert rec["aggregates"]["errors"] == 1 and rec["cases"] == []
    assert made and not Path(made[0]).exists()


def test_a_run_that_raises_is_a_scored_error_and_the_record_is_still_written(tmp_path, monkeypatch):
    from _agent_suite import agent_case, agent_world, write_root

    root = write_root(tmp_path, [agent_case(1)])
    w, p = agent_world(tmp_path, [])
    monkeypatch.setattr(r.AgentPredictor, "__call__", lambda self, q, **kw: (_ for _ in ()).throw(KeyError("x")))
    rec = r.run("agent", "dev", predictor=p, settings=w.settings, root=root, results_dir=tmp_path / "results")
    (row,) = rec["cases"]
    assert row["error"] == "KeyError: 'x'" and row["stop_reason"] is None
    assert rec["aggregates"]["efficiency"]["runs"] == 0
    assert (tmp_path / "results" / "agent" / f"{rec['run_id']}.json").is_file()


# ------------------------------------------------------------------ T-064: graded runs report metric by metric

def _graded_run(tmp_path, script, judge=None):
    from _agent_suite import FakeJudgeClient, agent_case, agent_world, write_root

    root = write_root(tmp_path, [agent_case(1, check="topic_set", rows=[["trie", "needs_more_reps"]])])
    for line in (root / "data" / "agent" / "dev" / "cases.jsonl").read_text().splitlines():
        c = json.loads(line)
    c["expected"]["reference_result"] = {"columns": ["label", "verdict"], "rows": [["trie", "needs_more_reps"]]}
    (root / "data" / "agent" / "dev" / "cases.jsonl").write_text(json.dumps(c) + "\n")
    w, p = agent_world(tmp_path, script)
    return r.run("agent", "dev", predictor=p, settings=w.settings, root=root, results_dir=tmp_path / "results",
                 judge_client=judge or FakeJudgeClient())   # the answer judge (T-067) never calls out in a unit test


def test_a_graded_agent_run_has_no_blended_accuracy_and_prints_each_metric(tmp_path):
    from _agent_harness import final, sql

    trie = {"label": "trie", "verdict": "needs_more_reps", "problems": 3, "solved": 3, "passed_in_time": 3}
    rec = _graded_run(tmp_path, [sql("SELECT 1 AS x"), final(topics=[trie], gaps=[])])
    assert rec["aggregates"]["accuracy"] is None and rec["metric"] == "claims"
    assert rec["aggregates"]["by_metric"]["claims.precision"] == {"mean": 1.0, "n": 1}
    assert rec["aggregates"]["by_metric"]["lookback.exact"] == {"mean": 1.0, "n": 1}
    line = r.summary_line(rec)
    assert "claims.precision 1.00 (n=1)" in line and "lookback.exact 1.00 (n=1)" in line
    assert " — @ " not in line and "agent claims" not in line, "no single headline number"


def test_the_summary_says_when_a_suite_has_no_graders():
    rec = {"suite": "agent", "prompt_versions": {"agent": "v1"}, "provider": "openai", "model": "m",
           "dataset_version": "dev-v5", "fixture_version": "fixture-v1", "judge": None, "run_id": "x",
           "cost_usd_total": 0.0,
           "aggregates": {"by_metric": {}, "errors": 0, "consistency": None, "accuracy": None,
                          "efficiency": {"runs": 0, "stop_reasons": {"answered": 0, "step_cap": 0, "error": 0}}}}
    assert "no graders" in r.summary_line(rec) and "no runs" in r.summary_line(rec)


# ------------------------------------------------------------------ T-065: four graders, claims still named first

def test_more_graders_keep_claims_as_the_record_metric_and_print_in_the_summary(tmp_path):
    from _agent_harness import final, sql

    trie = {"label": "trie", "verdict": "needs_more_reps", "problems": 3, "solved": 3, "passed_in_time": 3}
    rec = _graded_run(tmp_path, [sql("SELECT 3 AS n"), final(topics=[trie], gaps=[])])
    assert [g.name for g in r.graders_for("agent")][:2] == ["claims", "lookback"]
    assert rec["metric"] == "claims"
    assert "grounding.grounded" in rec["aggregates"]["by_metric"]
    assert "grounding.grounded" in r.summary_line(rec)


# ------------------------------------------------------------------ T-066: test-split trajectories are graded before removal

def test_a_test_split_run_is_trajectory_graded_before_its_scratch_directory_goes(tmp_path, monkeypatch):
    from _agent_harness import final, sql
    from _agent_suite import agent_case, agent_world, write_root

    root = write_root(tmp_path, [], [agent_case(1, split="test")], approved=["M-T"])
    w, p = agent_world(tmp_path, [sql("SELECT 1 AS n"), final(gaps=[])])
    made = []
    real = r.tempfile.mkdtemp
    monkeypatch.setattr(r.tempfile, "mkdtemp", lambda **kw: made.append(real(**kw)) or made[-1])
    (trajectory,) = [g for g in r.graders_for("agent") if g.name == "trajectory"]
    rec = r.run("agent", "test", predictor=p, settings=w.settings, milestone="M-T", root=root,
                results_dir=tmp_path / "results", graders=[trajectory])
    assert rec["aggregates"]["by_metric"]["trajectory.pass"] == {"mean": 1.0, "n": 1}
    assert rec["aggregates"]["errors"] == 0
    assert made and not Path(made[0]).exists()


# ------------------------------------------------------------------ T-067: the answer judge's cost is the judge's

def test_the_answer_judges_cost_is_counted_as_judge_cost_and_in_the_total(tmp_path):
    from _agent_harness import final, sql
    from _agent_suite import FakeJudgeClient

    judge = FakeJudgeClient()
    trie = {"label": "trie", "verdict": "needs_more_reps", "problems": 3, "solved": 3, "passed_in_time": 3}
    rec = _graded_run(tmp_path, [sql("SELECT 1 AS x"), final(topics=[trie], gaps=[])], judge=judge)
    (row,) = rec["cases"]
    assert len(judge.calls) == 1
    assert row["judge_cost_usd"] == pytest.approx(FakeJudgeClient.COST)
    assert rec["cost_usd_total"] == pytest.approx(row["cost_usd"] + FakeJudgeClient.COST)
    assert rec["metric"] == "claims" and rec["judge"]["name"] == "agent-answer-judge"


# ------------------------------------------------------------------ T-088: the why-fields grader is in the suite

def test_the_agent_suite_runs_why_fields_once_after_trajectory_and_before_the_judge():
    names = [g.name for g in r.graders_for("agent")]
    assert names.count("why_fields") == 1
    assert names[:2] == ["claims", "lookback"]
    assert names.index("trajectory") < names.index("why_fields") < names.index("agent-answer-judge")
    assert names[-1] == "agent-answer-judge"
