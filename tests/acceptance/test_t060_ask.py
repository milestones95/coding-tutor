"""T-060 acceptance: `tutor ask`, the M5 checkpoint (architecture §9 "`tutor ask`"; D-090).

    tutor ask "<question>" [--db fixture|analysis] [--model PROVIDER:MODEL] [--question-id ID]
    stdout: the answer prose, then one JSON line {run_id, question_id, stop_reason, steps, cost_usd,
            latency_ms, trajectory, answer}
    exit 0 only when answered; 1 for step_cap / error / a setup error (message on stderr)

Default tests run `tutor.cli.main` in-process with the real OpenAI adapter pointed at the loopback fake
server (tests/_fake_openai.py), so the production path runs with no network. The one `llm` test asks
gpt-5.5 for real:
    uv run pytest -m llm tests/acceptance/test_t060_ask.py      # ≈ $0.02 – 0.05
"""

import json
import shutil
from pathlib import Path

import pytest

from _agent_harness import pinned_agent
from _fake_openai import function_call_item, start_fake_openai, text_item

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "evals" / "fixtures"
AS_OF = json.loads((FIX / "fixture.json").read_text())["as_of"]
KEY = "sk-SENTINEL-t060-ask-77c1"
QUESTION = "What are my three weakest topics?"
ANSWER = {"answer": "Your weakest topics are A, B and C.", "lookback_days": 60, "topics": [], "problems": [],
          "gaps": []}
CLAIMS = {k: v for k, v in ANSWER.items() if k != "answer"}   # T-073: the agent sends claims only
OK_SQL = json.dumps({"query": "SELECT COUNT(*) AS n FROM problems"})


@pytest.fixture
def env(tmp_path, monkeypatch):
    shutil.copy(FIX / "progress.db", tmp_path / "progress.db")
    for k, v in {"CAPTURE_DB": "capture.db", "EVAL_CAPTURE_DB": "frozen.db", "ANALYSIS_DB": "analysis.db",
                 "FIXTURE_DB": "progress.db", "LOGS": "logs"}.items():
        monkeypatch.setenv(f"TUTOR__PATHS__{k}", str(tmp_path / v))
    for k in ("TUTOR__AGENT__TODAY", "TUTOR__AGENT__MAX_STEPS", "TUTOR__LLM__DEFAULT"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path


@pytest.fixture
def server(monkeypatch, env):
    s = start_fake_openai(monkeypatch, key=KEY, output={"answer": ANSWER["answer"]})   # the writer (T-073)
    yield s
    s.close()


def script(server, *steps):
    server.outputs = [list(step) for step in steps]


def answered_script(server):
    script(server, [function_call_item("c1", "run_sql", OK_SQL)],
           [function_call_item("c2", "final_answer", json.dumps(CLAIMS))])


def ask(*args):
    from tutor.cli import main

    return main(["ask", *args])


def out(capsys):
    o = capsys.readouterr()
    lines = o.out.strip().splitlines()
    assert lines, "ask prints a JSON summary line last"
    return json.loads(lines[-1]), lines[:-1], o.err


def requests(server):
    return [r for r in server.requests if r["path"].endswith("/responses")]


def events(summary):
    return [json.loads(x) for x in Path(summary["trajectory"]).read_text().splitlines()]


# ------------------------------------------------------------------ Done when 1: --db fixture, read-only, fixture date

def test_dw1_db_fixture_opens_the_fixture_and_uses_its_date(server, env, capsys):
    answered_script(server)
    assert ask(QUESTION, "--db", "fixture") == 0
    summary, _, _ = out(capsys)
    start = events(summary)[0]
    assert start["db"] == "fixture" and start["question"] == QUESTION
    assert f"Today is {AS_OF}." in json.dumps(requests(server)[0]["body"])


def test_dw1_db_fixture_ignores_a_configured_today(server, env, capsys, monkeypatch):
    monkeypatch.setenv("TUTOR__AGENT__TODAY", "2030-01-01")
    answered_script(server)
    assert ask(QUESTION, "--db", "fixture") == 0
    body = json.dumps(requests(server)[0]["body"])
    assert f"Today is {AS_OF}." in body and "2030-01-01" not in body


def test_dw1_db_analysis_uses_the_analysis_db_and_the_configured_today(server, env, capsys, monkeypatch):
    from tutor.config import load_settings
    from tutor.db.migrate import migrate

    migrate(env / "analysis.db", settings=load_settings())
    monkeypatch.setenv("TUTOR__AGENT__TODAY", "2027-03-03")
    answered_script(server)
    assert ask(QUESTION, "--db", "analysis") == 0
    summary, _, _ = out(capsys)
    assert events(summary)[0]["db"] == "analysis"
    assert "Today is 2027-03-03." in json.dumps(requests(server)[0]["body"])


def test_dw1_analysis_is_the_default_db(server, env, capsys):
    from tutor.config import load_settings
    from tutor.db.migrate import migrate

    migrate(env / "analysis.db", settings=load_settings())
    answered_script(server)
    assert ask(QUESTION) == 0
    assert events(out(capsys)[0])[0]["db"] == "analysis"


def test_dw1_an_unknown_db_is_refused(server, env):
    with pytest.raises(SystemExit) as e:
        ask(QUESTION, "--db", "capture")
    assert e.value.code == 2 and requests(server) == []


def test_dw1_a_model_with_no_price_is_a_setup_error(server, env, capsys):
    # A model with no price is a setup error: stderr, exit 1, and no request is sent.
    assert ask(QUESTION, "--db", "fixture", "--model", "openai:gpt-no-such-price") == 1
    _, _, err = out_or_empty(capsys)
    assert "error" in err.lower() and requests(server) == []


def out_or_empty(capsys):
    o = capsys.readouterr()
    lines = o.out.strip().splitlines()
    return (json.loads(lines[-1]) if lines else None), lines, o.err


def test_dw1_the_model_flag_reaches_the_request(server, env, capsys):
    answered_script(server)
    assert ask(QUESTION, "--db", "fixture", "--model", "openai:gpt-5.5") == 0
    assert all(r["body"]["model"] == "gpt-5.5" for r in requests(server))
    assert events(out(capsys)[0])[0]["model"] == "gpt-5.5"


# ------------------------------------------------------------------ Done when 2: answered, trajectory written

def test_dw2_an_answered_run_prints_the_prose_and_the_summary(server, env, capsys):
    from tutor.agent.answer import FinalAnswer

    answered_script(server)
    assert ask(QUESTION, "--db", "fixture", "--question-id", "m5-checkpoint") == 0
    summary, prose, _ = out(capsys)
    assert set(summary) == {"run_id", "question_id", "stop_reason", "steps", "cost_usd", "latency_ms", "trajectory",
                            "answer"}
    assert (summary["question_id"], summary["stop_reason"], summary["steps"]) == ("m5-checkpoint", "answered", 2)
    assert Path(summary["trajectory"]).name == "m5-checkpoint.jsonl" and Path(summary["trajectory"]).exists()
    assert FinalAnswer.model_validate(summary["answer"]) == FinalAnswer.model_validate(ANSWER)
    assert ANSWER["answer"] in "\n".join(prose)
    assert summary["cost_usd"] > 0 and summary["latency_ms"] >= 0


def test_dw2_the_trajectory_is_under_logs_trajectories(server, env, capsys):
    answered_script(server)
    ask(QUESTION, "--db", "fixture")
    summary, _, _ = out(capsys)
    path = Path(summary["trajectory"])
    assert path == env / "logs" / "trajectories" / summary["run_id"] / "ask.jsonl"
    ev = events(summary)
    assert [ev[0]["type"], ev[-1]["type"]] == ["start", "end"]
    assert ev[-1]["stop_reason"] == "answered" and ev[-1]["cost_usd"] == pytest.approx(summary["cost_usd"])


def test_dw2_each_run_gets_its_own_run_id(server, env, capsys):
    answered_script(server)
    ask(QUESTION, "--db", "fixture")
    first = out(capsys)[0]["run_id"]
    answered_script(server)
    ask(QUESTION, "--db", "fixture")
    assert out(capsys)[0]["run_id"] != first


def test_dw2_a_step_cap_run_exits_1_but_still_reports(server, env, capsys, monkeypatch):
    monkeypatch.setenv("TUTOR__AGENT__MAX_STEPS", "2")
    script(server, [text_item("I think DP.")], [text_item("Still DP.")])
    assert ask(QUESTION, "--db", "fixture") == 1
    summary, _, _ = out(capsys)
    assert (summary["stop_reason"], summary["answer"], summary["steps"]) == ("step_cap", None, 2)
    assert Path(summary["trajectory"]).exists()


def test_dw2_a_provider_error_exits_1_and_reports(server, env, capsys):
    server.replies = [(400, None)]
    assert ask(QUESTION, "--db", "fixture") == 1
    summary, _, _ = out(capsys)
    assert summary["stop_reason"] == "error" and summary["answer"] is None


# ------------------------------------------------------------------ Done when 2, live: the real model answers

@pytest.mark.llm
def test_dw2_live_gpt_answers_the_checkpoint_question(env, capsys, monkeypatch):
    from tutor.agent.answer import FinalAnswer

    rc = ask(QUESTION, "--db", "fixture", "--model", "openai:gpt-5.5", "--question-id", "m5-checkpoint")
    summary, _, err = out(capsys)
    assert rc == 0 and summary["stop_reason"] == "answered", (summary, err)
    FinalAnswer.model_validate(summary["answer"])
    ev = events(summary)
    assert any(e["type"] == "tool_result" and e["ok"] for e in ev)
    assert ev[0]["db"] == "fixture" and ev[0]["prompt_version"] == f"agent-{pinned_agent()}"
