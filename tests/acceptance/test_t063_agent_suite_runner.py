"""T-063 acceptance: `tutor-eval run --suite agent` (architecture §8.2, §8.3, §17.7; rules 2, 7; D-094).

Black-box against `tutor.evals.runner.run` / `estimate` / `summary_line`, with the scripted model of T-059
(tests/_agent_harness.py, tests/_agent_suite.py): every model reply costs exactly 1000 input + 500 output
tokens = $0.002, so the efficiency numbers can be worked out by hand.

Record layout (D-094), beyond §8.3:
    top level   fixture_version, fixture_sha256, today, schema_sha256, max_steps; condenser_version = None;
                prompt_versions {"agent": …}, prompt_sha256 {"agent": …}; judge None and metric None until graders
    case rows   case_id, repeat, kind, check, output {answer, stop_reason, steps}, trajectory_path, grades,
                error, stop_reason, steps, cost_usd, judge_cost_usd, latency_ms, input_tokens, output_tokens
    aggregates  errors, by_metric, by_kind {kind: {n, by_metric}}, consistency (claims, prose ignored),
                efficiency {runs, steps {median, max}, input_tokens {total, mean}, output_tokens {total, mean},
                            cost_usd {total, per_case}, latency_ms {median, max},
                            stop_reasons {answered, step_cap, error}}
    estimate    {cases, calls, cost_usd, basis: "history:<run_id>" | "upper_bound"}
"""

import json
from pathlib import Path

import pytest

from _agent_harness import final, pinned_agent, sql, text
from _agent_suite import agent_case, agent_world, run_suite, write_root

REPO = Path(__file__).resolve().parents[2]
OK = "SELECT COUNT(*) AS n FROM problems"
STEP = 0.002


def two_case_root(tmp_path):
    return write_root(tmp_path, [agent_case(1, kind="factual", check="topic_set"),
                                 agent_case(2, kind="judgment", check="gaps")])


# ------------------------------------------------------------------ Done when 1: once per case, repeats

def test_dw1_the_agent_runs_once_per_case_on_the_fixture(tmp_path):
    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final(), sql(OK), final()])
    record = run_suite(tmp_path, root, p, w.settings)
    assert [(r["case_id"], r["repeat"]) for r in record["cases"]] == [("agent-dev-001", 1), ("agent-dev-002", 1)]
    assert len(w.fake.chat_calls) == 4 and not w.fake.chat_script, "each case ran its own agent run"


def test_dw1_repeats_run_again_and_keep_separate_trajectories(tmp_path):
    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final()] * 4)
    record = run_suite(tmp_path, root, p, w.settings, repeats=2)
    rows = record["cases"]
    assert [(r["case_id"], r["repeat"]) for r in rows] == [
        ("agent-dev-001", 1), ("agent-dev-001", 2), ("agent-dev-002", 1), ("agent-dev-002", 2)]
    paths = [Path(r["trajectory_path"]) for r in rows]
    assert len(set(paths)) == 4 and all(p.is_file() for p in paths)
    assert [p.name for p in paths] == ["agent-dev-001.r1.jsonl", "agent-dev-001.r2.jsonl",
                                       "agent-dev-002.r1.jsonl", "agent-dev-002.r2.jsonl"]
    assert all(p.parent.name == record["run_id"] for p in paths), "trajectories sit under the record's run id"


# ------------------------------------------------------------------ Done when 2: versions, answers, graders

def test_dw2_the_record_names_every_version(tmp_path):
    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final()] * 2)
    r = run_suite(tmp_path, root, p, w.settings)
    fixture = json.loads((REPO / "evals" / "fixtures" / "fixture.json").read_text())
    manifest = json.loads((REPO / "evals" / "fixtures" / "manifest.json").read_text())["files"]
    prompts = json.loads((REPO / "prompts" / "manifest.json").read_text())
    assert (r["suite"], r["split"], r["dataset_version"]) == ("agent", "dev", "dev-v3")
    assert (r["provider"], r["model"]) == ("openai", "gpt-5.5")
    v = pinned_agent()
    vp = w.settings.prompts["agent_prose"]      # T-073: the writer's prompt is a version too (rule 7)
    assert r["prompt_versions"] == {"agent": v, "agent_prose": vp}
    assert r["prompt_sha256"] == {"agent": prompts[f"agent/{v}.md"], "agent_prose": prompts[f"agent_prose/{vp}.md"]}
    assert r["fixture_version"] == fixture["fixture_version"] and r["today"] == fixture["as_of"]
    assert r["fixture_sha256"] == manifest["progress.db"]
    start = json.loads(Path(r["cases"][0]["trajectory_path"]).read_text().splitlines()[0])
    assert r["schema_sha256"] == start["schema_sha256"] and r["max_steps"] == 10
    assert r["condenser_version"] is None and r["judge"] is None and r["repeats"] == 1


def test_dw2_each_row_stores_the_answer_stop_reason_and_trajectory(tmp_path):
    from tutor.agent.answer import FinalAnswer

    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final(), sql(OK), final()])
    r = run_suite(tmp_path, root, p, w.settings)
    row = r["cases"][0]
    assert (row["kind"], row["check"]) == ("factual", "topic_set")
    assert r["cases"][1]["kind"] == "judgment"
    assert row["output"]["stop_reason"] == row["stop_reason"] == "answered"
    assert row["output"]["steps"] == row["steps"] == 2
    FinalAnswer.model_validate(row["output"]["answer"])
    end = json.loads(Path(row["trajectory_path"]).read_text().splitlines()[-1])
    assert end["type"] == "end" and end["answer"] == row["output"]["answer"]


def test_dw2_graders_get_the_case_the_output_and_the_trajectory_through_the_interface(tmp_path):
    from evals.graders.base import Grade

    seen = []

    class Spy:
        name, version, kind = "spy", "t-1", "deterministic"

        def grade(self, case, output, ctx):
            seen.append((case.case_id, output, ctx.trajectory_path))
            return [Grade(metric="spy", value=1.0 if output["stop_reason"] == "answered" else 0.0)]

    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final(), sql(OK), final()])
    r = run_suite(tmp_path, root, p, w.settings, graders=[Spy()])
    assert [s[0] for s in seen] == ["agent-dev-001", "agent-dev-002"]
    for (_, output, traj), row in zip(seen, r["cases"]):
        assert set(output) == {"answer", "stop_reason", "steps"}
        assert Path(traj) == Path(row["trajectory_path"]) and Path(traj).is_file()
    assert r["aggregates"]["by_metric"]["spy"] == {"mean": 1.0, "n": 2}
    assert r["aggregates"]["by_kind"]["factual"]["n"] == 1 and r["aggregates"]["by_kind"]["judgment"]["n"] == 1


def test_dw2_step_cap_and_provider_error_runs_are_still_graded_not_runner_errors(tmp_path):
    from evals.graders.base import Grade
    from tutor.llm.errors import LLMProviderError

    graded = []

    class Spy:
        name, version, kind = "spy", "t-1", "trajectory"

        def grade(self, case, output, ctx):
            graded.append(output["stop_reason"])
            return [Grade(metric="spy", value=0.0)]

    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), sql(OK), text("done?"),                 # 3 steps → step cap
                                  sql(OK), LLMProviderError("provider down", retryable=False)],
                       TUTOR__AGENT__MAX_STEPS="3")
    r = run_suite(tmp_path, root, p, w.settings, graders=[Spy()])
    assert graded == ["step_cap", "error"]
    assert [row["error"] for row in r["cases"]] == [None, None], "an ended run is a result, not a runner error"
    assert [row["output"]["answer"] for row in r["cases"]] == [None, None]
    assert r["aggregates"]["errors"] == 0
    assert r["aggregates"]["efficiency"]["stop_reasons"] == {"answered": 0, "step_cap": 1, "error": 1}


def test_dw2_with_no_graders_the_run_still_records(tmp_path):
    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final()] * 2)
    r = run_suite(tmp_path, root, p, w.settings, graders=[])    # T-064 registered the suite's graders
    assert r["metric"] is None and r["aggregates"]["accuracy"] is None
    assert all(row["grades"] == [] for row in r["cases"])
    saved = json.loads((tmp_path / "results" / "agent" / f"{r['run_id']}.json").read_text())
    assert saved["run_id"] == r["run_id"]
    index = [json.loads(x) for x in (tmp_path / "results" / "index.jsonl").read_text().splitlines()]
    assert index[-1]["run_id"] == r["run_id"] and "cases" not in index[-1]


def test_dw2_consistency_compares_the_claims_and_ignores_the_prose(tmp_path):
    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final(prose="Same claims, said one way."),
                                  sql(OK), final(prose="Same claims, said another way."),
                                  sql(OK), final(lookback_days=60),
                                  sql(OK), final(lookback_days=30)])
    r = run_suite(tmp_path, root, p, w.settings, repeats=2)
    assert r["aggregates"]["consistency"] == pytest.approx(0.5)


def test_dw2_the_summary_line_names_its_versions(tmp_path):
    from tutor.evals.runner import summary_line

    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final()] * 2)
    r = run_suite(tmp_path, root, p, w.settings)
    line = summary_line(r)
    for part in ("agent", f"prompt agent-{pinned_agent()}", "model openai:gpt-5.5", "dataset dev-v3", "fixture fixture-v1",
                 "judge —", r["run_id"], "$0.0120"):   # T-073: + 2 writer calls
        assert part in line, f"summary line is missing {part!r}: {line}"


# ------------------------------------------------------------------ Done when 3: efficiency

def test_dw3_efficiency_per_case_and_aggregated_by_hand(tmp_path):
    root = write_root(tmp_path, [agent_case(1), agent_case(2), agent_case(3)])
    w, p = agent_world(tmp_path, [sql(OK), final(),                       # 2 steps
                                  sql(OK), sql(OK), final(),              # 3 steps
                                  sql(OK), sql(OK), sql(OK), final()])    # 4 steps
    r = run_suite(tmp_path, root, p, w.settings)
    rows = r["cases"]
    assert [x["steps"] for x in rows] == [2, 3, 4]
    # T-073: each answered run adds one writer call, priced like a step; steps don't count it
    assert [x["cost_usd"] for x in rows] == pytest.approx([3 * STEP, 4 * STEP, 5 * STEP])
    assert [(x["input_tokens"], x["output_tokens"]) for x in rows] == [(3000, 1500), (4000, 2000), (5000, 2500)]
    assert all(isinstance(x["latency_ms"], int) and x["latency_ms"] >= 0 for x in rows)
    e = r["aggregates"]["efficiency"]
    assert e["runs"] == 3
    assert e["steps"] == {"median": 3, "max": 4}
    assert e["input_tokens"] == {"total": 12000, "mean": 4000}
    assert e["output_tokens"] == {"total": 6000, "mean": 2000}
    assert e["cost_usd"]["total"] == pytest.approx(12 * STEP) and e["cost_usd"]["per_case"] == pytest.approx(4 * STEP)
    assert set(e["latency_ms"]) == {"median", "max"} and e["latency_ms"]["max"] >= e["latency_ms"]["median"]
    assert e["stop_reasons"] == {"answered": 3, "step_cap": 0, "error": 0}
    assert r["cost_usd_total"] == pytest.approx(12 * STEP)


def test_dw3_a_case_row_matches_its_trajectory_end(tmp_path):
    root = write_root(tmp_path, [agent_case(1)])
    w, p = agent_world(tmp_path, [sql(OK), sql(OK), final()])
    row = run_suite(tmp_path, root, p, w.settings)["cases"][0]
    end = json.loads(Path(row["trajectory_path"]).read_text().splitlines()[-1])
    assert (row["steps"], row["input_tokens"], row["output_tokens"]) == (end["steps"], end["input_tokens"],
                                                                         end["output_tokens"])
    assert row["cost_usd"] == pytest.approx(end["cost_usd"]) and row["latency_ms"] == end["latency_ms"]


# ------------------------------------------------------------------ Done when 4: estimate; the test split

def test_dw4_estimate_with_no_history_is_an_upper_bound_and_makes_no_calls(tmp_path):
    from tutor.evals.runner import estimate

    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [])
    est = estimate("agent", "dev", predictor=p, repeats=3, root=root, results_dir=tmp_path / "results")
    assert (est["cases"], est["calls"]) == (2, 6)
    assert est["basis"] == "upper_bound" and est["cost_usd"] > 0
    assert w.fake.chat_calls == [], "estimate must not call the model"


def test_dw4_estimate_uses_the_last_matching_dev_run(tmp_path):
    from tutor.evals.runner import estimate

    root = two_case_root(tmp_path)
    w, p = agent_world(tmp_path, [sql(OK), final(), sql(OK), sql(OK), final()])    # 2 + 3 steps + 2 writers = $0.014
    prior = run_suite(tmp_path, root, p, w.settings)
    est = estimate("agent", "dev", predictor=p, repeats=3, root=root, results_dir=tmp_path / "results")
    assert est["basis"] == f"history:{prior['run_id']}"
    assert est["cost_usd"] == pytest.approx(2 * 3 * (7 * STEP / 2))          # cases × repeats × mean per case (T-073: + writer)
    assert len(w.fake.chat_calls) == 5, "estimate made no calls of its own"


def test_dw4_the_test_split_is_refused_without_an_approved_milestone(tmp_path):
    from tutor.evals.cases import SplitLockedError
    from tutor.evals.runner import estimate

    root = write_root(tmp_path, [agent_case(1)], [agent_case(1, split="test")])
    w, p = agent_world(tmp_path, [])
    with pytest.raises(SplitLockedError):
        run_suite(tmp_path, root, p, w.settings, split="test")
    with pytest.raises(SplitLockedError):
        estimate("agent", "test", predictor=p, root=root, results_dir=tmp_path / "results")
    assert w.fake.chat_calls == []


def test_dw4_a_test_split_run_keeps_aggregates_only_and_no_trajectories(tmp_path):
    root = write_root(tmp_path, [agent_case(1)], [agent_case(1, split="test"), agent_case(2, split="test")],
                      approved=["M-T"])
    w, p = agent_world(tmp_path, [sql(OK), final()] * 2)
    r = run_suite(tmp_path, root, p, w.settings, split="test", milestone="M-T")
    assert r["cases"] == [] and r["aggregates"]["efficiency"]["runs"] == 2
    left = list((Path(w.settings.paths.logs) / "trajectories").rglob("*.jsonl"))
    assert left == [], "a test-split run must leave no per-case trajectory on disk (rule 2, D-094)"
    saved = (tmp_path / "results" / "agent" / f"{r['run_id']}.json").read_text()
    assert "Scripted question" not in saved, "no test question in the saved record"


def test_dw4_the_cli_estimates_the_committed_dev_suite(capsys, monkeypatch):
    from tutor.cli import eval_main

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-used")
    assert eval_main(["estimate", "--suite", "agent", "--split", "dev", "--predictor", "agent"]) == 0
    out = capsys.readouterr().out
    assert "agent/dev: 16 cases" in out   # T-079: 2 moved from test and ("upper_bound" in out or "history:" in out)
