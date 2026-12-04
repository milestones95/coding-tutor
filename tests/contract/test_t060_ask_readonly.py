"""T-060 contract: `tutor ask --db fixture` can't change the frozen fixture (CLAUDE.md rules 4, 10).

The run goes through the production path (CLI → loop → real OpenAI adapter → fake server) against the
committed fixture file itself, not a copy, and tries to write. The file must still match its manifest hash.
"""

import hashlib
import json
from pathlib import Path

import pytest

from _fake_openai import function_call_item, start_fake_openai

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "evals" / "fixtures"
MANIFEST = json.loads((FIX / "manifest.json").read_text())["files"]


@pytest.mark.parametrize("attack", ["DELETE FROM sessions", "UPDATE time_targets SET target_min = 99",
                                    "DROP VIEW counted_attempts", "PRAGMA query_only = OFF"])
def test_ask_against_the_committed_fixture_cannot_write_it(tmp_path, monkeypatch, capsys, attack):
    from tutor.cli import main

    monkeypatch.setenv("TUTOR__PATHS__LOGS", str(tmp_path / "logs"))
    monkeypatch.delenv("TUTOR__PATHS__FIXTURE_DB", raising=False)
    server = start_fake_openai(monkeypatch, key="sk-SENTINEL-t060-contract", output={"answer": "x"})   # the writer (T-073)
    try:
        server.outputs = [[function_call_item("c1", "run_sql", json.dumps({"query": attack}))],
                          [function_call_item("c2", "run_sql", json.dumps({"query": "SELECT 1"}))],
                          [function_call_item("c3", "final_answer", json.dumps(
                              {"lookback_days": 60, "topics": [], "problems": [], "gaps": []}))]]
        assert main(["ask", "Anything?", "--db", "fixture"]) == 0
    finally:
        server.close()
    summary = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    first = [json.loads(x) for x in Path(summary["trajectory"]).read_text().splitlines()
             if json.loads(x)["type"] == "tool_result"][0]
    assert first["error"]["type"] == "not_allowed"
    assert hashlib.sha256((FIX / "progress.db").read_bytes()).hexdigest() == MANIFEST["progress.db"]
