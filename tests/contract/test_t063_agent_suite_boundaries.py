"""T-063 contract: the agent suite's boundaries (CLAUDE.md rules 1, 2, 7, 11; architecture §8.2, §17.6, §17.7;
D-014, D-094).

Interfaces (D-094):
    tutor.evals.cases.AgentCase                                 the §17.7 case shape (extra fields refused)
    tutor.evals.cases.load_cases("agent", split, *, root=None, milestone=None) -> list[AgentCase]
    tutor.evals.cases.load_findings(split, *, root=None, milestone=None) -> dict[str, dict]
    tutor.evals.runner.AgentPredictor(settings, *, client=None, model=None)
    tutor.evals.runner.run("agent", split, *, predictor, settings, repeats=1, milestone=None, root=None,
                           results_dir=None, graders=None) -> dict

What these protect:
- the answer key (reference SQL and result, findings, notes, tags) never reaches the agent: it gets the question;
- the sealed test split's cases and findings load only behind the approved-milestone lock;
- the runner drives the one agent loop (§8.2 "never a copy"), on the fixture, as of the fixture's date.
"""

import json
from pathlib import Path

import pytest

from _agent_harness import AS_OF, final, pinned_agent, sql
from _agent_suite import agent_case, agent_world, run_suite, write_root

REPO = Path(__file__).resolve().parents[2]
SENTINEL = "ZZ-ANSWER-KEY-7f3a91"


# ------------------------------------------------------------------ loading and the lock

def test_the_committed_agent_cases_load_as_agent_cases():
    from tutor.evals.cases import AgentCase, load_cases

    cases = load_cases("agent", "dev")
    assert len(cases) == 16 and all(isinstance(c, AgentCase) for c in cases)   # T-079
    kinds = sorted(c.expected["kind"] for c in cases)
    assert kinds.count("factual") == 8 and kinds.count("judgment") == 8   # T-079: 2 moved from test
    assert all(c.question.strip() for c in cases)


def test_the_committed_dev_findings_load():
    from tutor.evals.cases import load_cases, load_findings

    findings = load_findings("dev")
    used = {f for c in load_cases("agent", "dev") for f in c.expected["expected_findings"] + c.expected["forbidden_findings"]}
    assert used == set(findings) and len(findings) == 24     # dev-v8: + 5 from the 2 moved cases (T-079)


@pytest.mark.parametrize("loader", ["cases", "findings"])
def test_the_test_split_is_locked_for_agent_cases_and_findings(loader):
    from tutor.evals.cases import SplitLockedError, load_cases, load_findings

    with pytest.raises(SplitLockedError):
        load_cases("agent", "test") if loader == "cases" else load_findings("test")
    with pytest.raises(SplitLockedError):
        load_cases("agent", "test", milestone="M-not-approved") if loader == "cases" else \
            load_findings("test", milestone="M-not-approved")


def test_an_approved_milestone_opens_the_test_split(tmp_path):
    from tutor.evals.cases import load_cases, load_findings

    root = write_root(tmp_path, [agent_case(1)], [agent_case(1, split="test")],
                      findings={"test": {"agent-test-001.must.1": {"case_id": "agent-test-001", "kind": "must",
                                                                   "source": "pattern:thin_topic", "text": "x y z w v"}}},
                      approved=["M-T"])
    assert len(load_cases("agent", "test", root=root, milestone="M-T")) == 1
    assert list(load_findings("test", root=root, milestone="M-T")) == ["agent-test-001.must.1"]


def test_an_agent_case_with_fields_outside_its_shape_is_refused(tmp_path):
    from tutor.evals.cases import CaseError, load_cases

    bad = {**agent_case(1), "session": {"synthetic_path": "x.json"}}
    root = write_root(tmp_path, [bad])
    with pytest.raises(CaseError):
        load_cases("agent", "dev", root=root)


# ------------------------------------------------------------------ the answer key never reaches the agent

def test_nothing_from_the_answer_key_reaches_the_model_or_the_trajectory(tmp_path):
    case = agent_case(1, kind="judgment", check="gaps", reference_sql=f"SELECT '{SENTINEL}' AS x",
                      rows=[[SENTINEL]], notes=f"note {SENTINEL}", tags=[SENTINEL],
                      must=["agent-dev-001.must.1"], must_not=["agent-dev-001.must-not.1"])
    findings = {"dev": {
        "agent-dev-001.must.1": {"case_id": "agent-dev-001", "kind": "must", "source": "pattern:thin_topic",
                                 "text": f"must say {SENTINEL} clearly"},
        "agent-dev-001.must-not.1": {"case_id": "agent-dev-001", "kind": "must_not",
                                     "source": "pattern:thin_topic", "text": f"must not say {SENTINEL} ever"}}}
    root = write_root(tmp_path, [case], findings=findings)
    w, predictor = agent_world(tmp_path, [sql("SELECT COUNT(*) AS n FROM problems"), final()])
    record = run_suite(tmp_path, root, predictor, w.settings)

    sent = json.dumps([{"messages": [m.model_dump() for m in c["messages"]],
                        "tools": [t.model_dump() for t in c["tools"]]} for c in w.fake.chat_calls], default=str)
    assert "Scripted question 1?" in sent, "the agent must get the case's question"
    assert SENTINEL not in sent, "part of the answer key was sent to the model (rule 1, D-014)"
    traj = Path(record["cases"][0]["trajectory_path"])
    assert SENTINEL not in traj.read_text(), "part of the answer key is in the trajectory"


# ------------------------------------------------------------------ one loop, on the fixture, as of its date

def test_the_runner_drives_the_one_agent_loop_and_never_calls_the_model_itself():
    import inspect

    import tutor.evals.runner as runner

    src = inspect.getsource(runner)
    assert "tutor.agent.loop" in src, "the runner must call run_agent from tutor.agent.loop (§8.2)"
    assert ".chat(" not in src, "the runner must not talk to the model itself: that is the loop's job"


def test_the_agent_always_runs_on_the_fixture_as_of_its_date(tmp_path):
    root = write_root(tmp_path, [agent_case(1)])
    w, predictor = agent_world(tmp_path, [sql("SELECT COUNT(*) AS n FROM problems"), final()],
                               TUTOR__AGENT__TODAY="2030-01-01")   # config says otherwise; the fixture wins
    record = run_suite(tmp_path, root, predictor, w.settings)
    system = w.fake.chat_calls[0]["messages"][0].content
    assert f"Today is {AS_OF}." in system and "2030-01-01" not in system
    assert record["today"] == AS_OF
    start = json.loads(Path(record["cases"][0]["trajectory_path"]).read_text().splitlines()[0])
    assert start["type"] == "start" and start["db"] == "fixture" and start["prompt_version"] == f"agent-{pinned_agent()}"
