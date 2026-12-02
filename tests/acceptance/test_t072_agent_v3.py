"""T-072: agent-v3 states what one mistake theme is (D-105).

agent-v2's definitions say when a theme recurs (D-076, >= 2 sessions) but not what makes two sessions show the
same mistake; in the agent-v2 run every themes failure was that grouping error. D-105 (the human, 2026-12-02):
(1) sessions share a theme when the same fix would have prevented each failure; (2) a theme is specific enough to
name the fix; (3) one theme per session, for now. The rule goes in the prompt file under `## Definitions`, after
v2's median rule, nothing else changed (one change per run). Whether the agent follows it is the dev eval's job
at `/test run T-072` (no LLM in tests/).

Done when 3: v3 in the manifest, v2 unchanged; v3 = v2 plus the definition, inside the definitions only;
             general (names no topic, problem or case); pinned, and the built prompt and the record name it.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
from pathlib import Path

from _agent_harness import final, sql
from _agent_suite import agent_case, agent_world, run_suite, write_root

REPO = Path(__file__).resolve().parents[2]
PROMPTS = REPO / "prompts"
FIX = REPO / "evals" / "fixtures"
V2_SHA256 = "81678da8ef7f6d936c71a8897feb398000a7be2561240aaa5608ea7d6902da69"   # agent/v2.md as committed (T-070)


def _split(path: Path) -> tuple[list[str], str, str, str]:
    """(front-matter lines, body before `## Definitions`, the Definitions section, body from `## Answering`)."""
    text = path.read_text()
    _, front, body = text.split("---\n", 2)
    head, rest = body.split("## Definitions\n", 1)
    defs, tail = rest.split("## Answering\n", 1)
    return front.splitlines(), head, defs, tail


def _added() -> str:
    """The text v3's Definitions section adds to v2's (v2's section must survive whole, at the start)."""
    _, _, d2, _ = _split(PROMPTS / "agent" / "v2.md")
    _, _, d3, _ = _split(PROMPTS / "agent" / "v3.md")
    base = d2.rstrip()
    assert d3.startswith(base), "v3's definitions must keep v2's (rendered definitions and median rule) unchanged"
    return d3[len(base):].strip()


# ================================================================== the prompt

def test_dw3_v3_is_in_the_manifest_and_v2_is_unchanged():
    import hashlib

    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    assert "agent/v3.md" in manifest, "prompts/agent/v3.md needs a manifest entry"
    assert manifest["agent/v2.md"] == V2_SHA256, "agent/v2.md must stay as committed"
    assert hashlib.sha256((PROMPTS / "agent" / "v2.md").read_bytes()).hexdigest() == V2_SHA256
    assert not [x for x in check_manifest() if "agent/v" in x or x.startswith(str(PROMPTS / "agent"))]
    v2, v3 = load_prompt("agent", "v2"), load_prompt("agent", "v3")
    assert (v3.name, v3.version) == ("agent", "v3")
    assert v3.variables == v2.variables


def test_dw3_v3_differs_from_v2_only_inside_the_definitions():
    f2, h2, _, t2 = _split(PROMPTS / "agent" / "v2.md")
    f3, h3, _, t3 = _split(PROMPTS / "agent" / "v3.md")
    assert [x for x in f2 if not x.startswith("version:")] == [x for x in f3 if not x.startswith("version:")]
    assert "version: v3" in f3
    assert h2 == h3, "v3 changes the text before `## Definitions`: one change per run (T-072)"
    assert t2 == t3, "v3 changes the text from `## Answering` on: one change per run (T-072)"


def test_dw3_the_definitions_state_d105():
    added = _added().lower()
    assert added, "v3 adds nothing to the definitions"
    assert "theme" in added
    assert re.search(r"\bfix|\bcorrection", added), "D-105 (1): sessions share a theme when the same fix applies"
    assert "specific" in added, "D-105 (2): a theme is specific enough to name the fix"
    assert re.search(r"\bone theme\b|\bsingle theme\b|\bonly one\b", added), "D-105 (3): one theme per session"


def test_dw3_the_rule_is_general_naming_no_topic_or_case():
    added = _added().lower()
    db = sqlite3.connect(f"file:{FIX / 'progress.db'}?mode=ro", uri=True)
    labels = [r[0] for r in db.execute("SELECT label FROM algorithm_labels")]
    slugs = [r[0] for r in db.execute("SELECT slug FROM problems")]
    db.close()
    named = [x for x in labels + slugs if re.search(rf"\b{re.escape(x.lower())}\b", added)]
    assert not named, f"the rule names a topic or problem (rule 9): {named}"
    assert not re.search(r"\b(agent-)?dev-\d+|cal-aa-\d+", added), "the rule names an eval case (rule 9)"


# ================================================================== pinned and recorded

def test_dw3_tutor_toml_pins_v3_and_the_built_prompt_carries_the_rule(tmp_path):
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.config import load_settings
    from tutor.db.readonly import open_readonly

    settings = load_settings(env={"TUTOR__PATHS__FIXTURE_DB": str(tmp_path / "progress.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")},
                             dotenv_path=tmp_path / "none.env")
    assert settings.prompts["agent"] == "v3", "tutor.toml must pin agent = \"v3\""
    shutil.copy(FIX / "progress.db", tmp_path / "progress.db")
    conn = open_readonly(tmp_path / "progress.db", settings=settings)
    try:
        sp = build_system_prompt(conn, settings=settings)
    finally:
        conn.close()
    assert (sp.prompt.name, sp.prompt.version) == ("agent", "v3")
    defs = sp.text.split("## Definitions\n", 1)[1].split("## Answering\n", 1)[0]
    assert "- Topic: an algorithm label." in defs
    assert _added() in defs


def test_dw3_the_runners_record_names_agent_v3(tmp_path):
    root = write_root(tmp_path, [agent_case(1)])
    w, predictor = agent_world(tmp_path, [sql("SELECT COUNT(*) AS n FROM problems"), final()])
    record = run_suite(tmp_path, root, predictor, w.settings)
    prompts = json.loads((PROMPTS / "manifest.json").read_text())
    assert record["prompt_versions"] == {"agent": "v3"}
    assert record["prompt_sha256"] == {"agent": prompts["agent/v3.md"]}
    start = json.loads(Path(record["cases"][0]["trajectory_path"]).read_text().splitlines()[0])
    assert start["prompt_version"] == "agent-v3"
