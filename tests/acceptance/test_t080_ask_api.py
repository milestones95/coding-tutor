"""T-080 acceptance: `tutor.agent.ask` and the HTTP API (architecture §18.1–18.2, D-116).

The production path runs with no network: the real OpenAI adapter points at the loopback fake
(tests/_fake_openai.py), and the app server runs in a thread on a free loopback port.
Tester-owned (`/test write T-080`, 2026-12-12).
"""

import json
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from _fake_openai import function_call_item, start_fake_openai

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "evals" / "fixtures"
KEY = "sk-SENTINEL-t080-web-5b0e"
QUESTION = "What are my three weakest topics?"
PROSE = "Your weakest topics are A, B and C."
CLAIMS = {"lookback_days": 60, "topics": [], "problems": [], "gaps": []}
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
def llm(monkeypatch, env):
    s = start_fake_openai(monkeypatch, key=KEY, output={"answer": PROSE})
    yield s
    s.close()


@pytest.fixture
def app(env):
    from tutor.web.server import make_server

    httpd = make_server(host="127.0.0.1", port=0)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def answered(llm):
    llm.outputs = [[function_call_item("c1", "run_sql", OK_SQL)],
                   [function_call_item("c2", "final_answer", json.dumps(CLAIMS))]]


def llm_calls(llm):
    return [r for r in llm.requests if r["path"].endswith("/responses")]


def call(url, method="GET", body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=30) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read().decode()


# ------------------------------------------------------------------ §18.1 the one ask path

def test_ask_returns_prose_claims_and_events(llm, env):
    from tutor.agent.ask import ask

    answered(llm)
    r = ask(QUESTION, db="fixture", question_id="q-web")
    assert (r["stop_reason"], r["steps"], r["question_id"]) == ("answered", 2, "q-web")
    assert r["prose"] == PROSE and r["claims"] == CLAIMS and r["answer"] == {"answer": PROSE, **CLAIMS}
    assert [e["type"] for e in r["events"]][0] == "start" and r["events"][-1]["type"] == "end"
    assert "prose" in [e["type"] for e in r["events"]]
    assert Path(r["trajectory"]).exists() and isinstance(r["cost_usd"], float) and r["run_id"]


def test_ask_setup_error_is_an_ask_setup_error(llm, env):
    from tutor.agent.ask import AskSetupError, ask

    with pytest.raises(AskSetupError):
        ask(QUESTION, db="analysis")          # no analysis.db in tmp: the read-only open refuses it
    with pytest.raises(AskSetupError):
        ask(QUESTION, db="fixture", model="not-a-model")
    assert llm_calls(llm) == []


def test_tutor_ask_still_prints_the_same_summary(llm, env, capsys):
    from tutor.cli import main

    answered(llm)
    assert main(["ask", QUESTION, "--db", "fixture"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == PROSE
    summary = json.loads(lines[-1])
    assert set(summary) == {"run_id", "question_id", "stop_reason", "steps", "cost_usd", "latency_ms",
                            "trajectory", "answer"}


# ------------------------------------------------------------------ §18.2 the server

def test_the_page_is_served_at_root(app):
    status, ctype, body = call(app + "/")
    assert status == 200 and ctype.startswith("text/html") and "<html" in body.lower()


def test_health(app):
    status, ctype, body = call(app + "/api/health")
    assert status == 200 and ctype.startswith("application/json") and json.loads(body) == {"ok": True}


def test_post_ask_answers_on_the_fixture(llm, app, env):
    answered(llm)
    status, ctype, body = call(app + "/api/ask", "POST", {"question": QUESTION, "db": "fixture"})
    assert status == 200 and ctype.startswith("application/json")
    r = json.loads(body)
    assert (r["stop_reason"], r["steps"], r["question_id"]) == ("answered", 2, "web")
    assert r["prose"] == PROSE and r["claims"] == CLAIMS
    types = [e["type"] for e in r["events"]]
    assert types[0] == "start" and types[-1] == "end" and "tool_result" in types
    assert (env / "logs" / "trajectories" / r["run_id"] / "web.jsonl").exists()
    assert KEY not in body


def test_analysis_is_the_default_db(llm, app, env):
    status, _, body = call(app + "/api/ask", "POST", {"question": QUESTION})
    assert status == 500 and "error" in json.loads(body), "no analysis.db here: a setup error, not the fixture"
    assert KEY not in body and llm_calls(llm) == []


@pytest.mark.parametrize("raw", [
    b"{not json", b"[]", json.dumps({}).encode(), json.dumps({"question": "   "}).encode(),
    json.dumps({"question": 5}).encode(), json.dumps({"question": "x" * 1001}).encode(),
    json.dumps({"question": QUESTION, "db": "prod"}).encode(),
    json.dumps({"question": QUESTION, "db": "fixture", "model": 3}).encode(),
])
def test_bad_requests_are_400_and_call_no_model(llm, app, raw):
    status, ctype, body = call(app + "/api/ask", "POST", raw=raw)
    assert status == 400 and ctype.startswith("application/json") and json.loads(body)["error"]
    assert llm_calls(llm) == []


def test_an_unparseable_model_is_400_or_500_never_a_call(llm, app):
    status, _, body = call(app + "/api/ask", "POST", {"question": QUESTION, "db": "fixture", "model": "nope"})
    assert status in (400, 500) and json.loads(body)["error"] and llm_calls(llm) == []


def test_a_big_body_is_413(llm, app):
    status, _, body = call(app + "/api/ask", "POST", raw=json.dumps({"question": "x" * 20000}).encode())
    assert status == 413 and json.loads(body)["error"] and llm_calls(llm) == []


def test_unknown_path_404_and_wrong_method_405(app):
    assert call(app + "/nope")[0] == 404
    assert call(app + "/api/ask")[0] == 405


def test_only_loopback_hosts():
    from tutor.web.server import make_server

    for host in ("0.0.0.0", "192.168.1.5", "example.com"):
        with pytest.raises(ValueError):
            make_server(host=host, port=0)


def test_tutor_serve_exists():
    from tutor.cli import main

    with pytest.raises(SystemExit) as e:
        main(["serve", "--help"])
    assert e.value.code == 0
