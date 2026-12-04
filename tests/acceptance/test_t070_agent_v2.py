"""T-070: agent-v2 states how a median is computed: over the window's solved problems only (D-097).

agent-v1's definitions say nothing about medians, so its SQL took them over every counted problem: every median
miss in T-069's baseline (claims.precision 0.77 ±0.06). The rule goes in the prompt file, under `## Definitions`
after `$definitions`, not in `render_definitions`: a sentence added in code would change what the agent is told
while the record still said agent-v1 (rule 7). These tests check the prompt and the wiring; whether the agent
follows the rule is the dev eval's job at `/test run T-070` (no LLM in tests/).

Done when 1: v2 in the manifest, v1 unchanged; the rule stated once, in the definitions, as a general rule;
             nothing else in the prompt changed (one change per run).
Done when 2: tutor.toml pins v2; the built system prompt and the runner's record name it.
             Corrected at T-072 (`/test write`): later versions build on v2, so these check that the *pinned*
             prompt still carries the median rule and the record names the pin, not that the pin is v2.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
from pathlib import Path

from _agent_harness import final, pinned_agent, sql
from _agent_suite import agent_case, agent_world, run_suite, write_root

REPO = Path(__file__).resolve().parents[2]
PROMPTS = REPO / "prompts"
FIX = REPO / "evals" / "fixtures"
V1_SHA256 = "c4fbc6e66f395a1620535e1212a9dae8376a7ec05ccf10cb8e4c45996aef4f6e"   # agent/v1.md as committed (T-058)


def _split(path: Path) -> tuple[list[str], str, str, str]:
    """(front-matter lines, body before `## Definitions`, the Definitions section, body from `## Answering`)."""
    text = path.read_text()
    _, front, body = text.split("---\n", 2)
    head, rest = body.split("## Definitions\n", 1)
    defs, tail = rest.split("## Answering\n", 1)
    return front.splitlines(), head, defs, tail


def _added() -> str:
    """The text v2's Definitions section adds to v1's: v1's section is `$definitions` and a blank line."""
    _, _, d1, _ = _split(PROMPTS / "agent" / "v1.md")
    _, _, d2, _ = _split(PROMPTS / "agent" / "v2.md")
    assert d1.strip() == "$definitions"
    assert "$definitions" in d2, "v2 must keep the rendered definitions"
    return d2.replace("$definitions", "", 1).strip()


# ================================================================== Done when 1: the prompt

def test_dw1_v2_is_in_the_manifest_and_v1_is_unchanged():
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    assert "agent/v2.md" in manifest, "prompts/agent/v2.md needs a manifest entry"
    assert manifest["agent/v1.md"] == V1_SHA256, "agent/v1.md must stay as committed"
    assert not [x for x in check_manifest() if x.startswith(str(PROMPTS / "agent")) or "agent/v" in x]
    v1, v2 = load_prompt("agent", "v1"), load_prompt("agent", "v2")
    assert (v2.name, v2.version) == ("agent", "v2")
    assert v2.variables == v1.variables


def test_dw1_v2_differs_from_v1_only_inside_the_definitions():
    f1, h1, _, t1 = _split(PROMPTS / "agent" / "v1.md")
    f2, h2, _, t2 = _split(PROMPTS / "agent" / "v2.md")
    assert [x for x in f1 if not x.startswith("version:")] == [x for x in f2 if not x.startswith("version:")]
    assert "version: v2" in f2
    assert h1 == h2, "v2 changes the text before `## Definitions`: one change per run (T-070)"
    assert t1 == t2, "v2 changes the text from `## Answering` on: one change per run (T-070)"


def test_dw1_the_definitions_state_the_solved_only_median_rule():
    added = _added().lower()
    assert added, "v2 adds nothing to the definitions"
    assert "median" in added
    assert "solved" in added, "the rule must say medians are over solved problems"
    assert "null" in added, "the rule must say a topic with no solved problem has no median (null), not 0"


def test_dw1_the_rule_is_general_naming_no_topic_or_case():
    added = _added().lower()
    db = sqlite3.connect(f"file:{FIX / 'progress.db'}?mode=ro", uri=True)
    labels = [r[0] for r in db.execute("SELECT label FROM algorithm_labels")]
    slugs = [r[0] for r in db.execute("SELECT slug FROM problems")]
    db.close()
    named = [x for x in labels + slugs if re.search(rf"\b{re.escape(x.lower())}\b", added)]
    assert not named, f"the rule names a topic or problem (rule 9): {named}"
    assert not re.search(r"\b(agent-)?dev-\d+|cal-aa-\d+", added), "the rule names an eval case (rule 9)"


# ================================================================== Done when 2: pinned and recorded

def test_dw2_the_pinned_prompt_carries_the_median_rule(tmp_path):
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.config import load_settings
    from tutor.db.readonly import open_readonly

    settings = load_settings(env={"TUTOR__PATHS__FIXTURE_DB": str(tmp_path / "progress.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")},
                             dotenv_path=tmp_path / "none.env")
    pin = settings.prompts["agent"]
    assert pin >= "v2" and len(pin) == 2, f"the pin must be v2 or a later version built on it, got {pin}"
    shutil.copy(FIX / "progress.db", tmp_path / "progress.db")
    conn = open_readonly(tmp_path / "progress.db", settings=settings)
    try:
        sp = build_system_prompt(conn, settings=settings)
    finally:
        conn.close()
    assert (sp.prompt.name, sp.prompt.version) == ("agent", pin)
    defs = sp.text.split("## Definitions\n", 1)[1].split("## Answering\n", 1)[0]
    assert "- Topic: an algorithm label." in defs           # the rendered rules are still there
    assert _added() in defs                                   # and the median rule sits with them


def test_dw2_the_runners_record_names_the_pinned_agent(tmp_path):
    root = write_root(tmp_path, [agent_case(1)])
    w, predictor = agent_world(tmp_path, [sql("SELECT COUNT(*) AS n FROM problems"), final()])
    record = run_suite(tmp_path, root, predictor, w.settings)
    prompts = json.loads((PROMPTS / "manifest.json").read_text())
    pin = pinned_agent()
    assert record["prompt_versions"]["agent"] == pin                       # T-073: + agent_prose
    assert record["prompt_sha256"]["agent"] == prompts[f"agent/{pin}.md"]
    start = json.loads(Path(record["cases"][0]["trajectory_path"]).read_text().splitlines()[0])
    assert start["prompt_version"] == f"agent-{pin}"
