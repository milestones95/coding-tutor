"""T-072: agent-v4 states which sessions share one mistake theme (D-107, with D-105 (2) and (3)).

agent-v3 (v2 + D-105's same-fix test) was measured and failed (run 20261203T173003Z-97c103d7): the same-fix
test stretched, and the one-off session was still grouped with the recurring one. The human revised the rule
(D-107, 2026-12-03): a wrong approach groups with the **same wrong algorithm or technique**; an implementation bug
with the **same kind of bug**; too slow or over time with the **same cause**; different failure types never share
a theme. D-105 (2) and (3) stand: a theme is specific, and a session is cited under one theme only.

v4 is built on **v2**, not v3 (one change per run against the last passing version). v2 and v3 stay as committed.
The rule goes in the prompt file under `## Definitions`, after v2's whole section. Whether the agent follows it is
the dev eval's job at `/test run T-072` (no LLM in tests/).

Done when 3: v4 in the manifest, v2 and v3 unchanged; v4 = v2 plus the definition, inside the definitions only;
             general (names no topic, algorithm label, problem or case: rule 9).
Done when 4 (wiring): pinned v4; the built prompt and the runner's record name it.
             Corrected at T-073 (`/test write`): later versions build on v4 (v5 = v4 minus the prose lines), so
             these check that the *pinned* prompt carries v4's rule and the record names the pin, not pin == v4.
"""
from __future__ import annotations

import hashlib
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
COMMITTED = {   # as committed: v2 at T-070, v3 at T-072's first build (measured ❌, kept as history)
    "agent/v2.md": "81678da8ef7f6d936c71a8897feb398000a7be2561240aaa5608ea7d6902da69",
    "agent/v3.md": "10602089da9634728f546b5750b063293517abd399a784a153412a9deffc4e9b",
}


def _split(path: Path) -> tuple[list[str], str, str, str]:
    """(front-matter lines, body before `## Definitions`, the Definitions section, body from `## Answering`)."""
    text = path.read_text()
    _, front, body = text.split("---\n", 2)
    head, rest = body.split("## Definitions\n", 1)
    defs, tail = rest.split("## Answering\n", 1)
    return front.splitlines(), head, defs, tail


def _added() -> str:
    """The text v4's Definitions section adds to v2's (v2's section must survive whole, at the start)."""
    _, _, d2, _ = _split(PROMPTS / "agent" / "v2.md")
    _, _, d4, _ = _split(PROMPTS / "agent" / "v4.md")
    base = d2.rstrip()
    assert d4.startswith(base), "v4's definitions must keep v2's (rendered definitions and median rule) unchanged"
    return d4[len(base):].strip()


# ================================================================== Done when 3: the prompt

def test_dw3_v4_is_in_the_manifest_and_v2_v3_are_unchanged():
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    assert "agent/v4.md" in manifest, "prompts/agent/v4.md needs a manifest entry"
    for rel, sha in COMMITTED.items():
        assert manifest[rel] == sha, f"{rel} must stay as committed"
        assert hashlib.sha256((PROMPTS / rel).read_bytes()).hexdigest() == sha, f"{rel} changed on disk"
    assert not [x for x in check_manifest() if "agent/v" in x or x.startswith(str(PROMPTS / "agent"))]
    v2, v4 = load_prompt("agent", "v2"), load_prompt("agent", "v4")
    assert (v4.name, v4.version) == ("agent", "v4")
    assert v4.variables == v2.variables


def test_dw3_v4_differs_from_v2_only_inside_the_definitions():
    f2, h2, _, t2 = _split(PROMPTS / "agent" / "v2.md")
    f4, h4, _, t4 = _split(PROMPTS / "agent" / "v4.md")
    assert [x for x in f2 if not x.startswith("version:")] == [x for x in f4 if not x.startswith("version:")]
    assert "version: v4" in f4
    assert h2 == h4, "v4 changes the text before `## Definitions`: one change per run against v2 (T-072)"
    assert t2 == t4, "v4 changes the text from `## Answering` on: one change per run against v2 (T-072)"


def test_dw3_the_definitions_state_d107_by_failure_type():
    added = _added().lower()
    assert added, "v4 adds nothing to the definitions"
    assert "theme" in added
    assert re.search(r"wrong approach", added), "D-107: the wrong-approach rule"
    assert re.search(r"\balgorithm|\btechnique", added), "D-107: a wrong approach groups by the same algorithm used"
    assert re.search(r"implementation bug", added), "D-107: the implementation-bug rule"
    assert re.search(r"kind of bug|type of bug|same bug", added), "D-107: an implementation bug groups by the same kind of bug"
    assert re.search(r"too slow|over the time|over time", added), "D-107: too slow / over time"
    assert "cause" in added, "D-107: too slow / over time groups by the same cause"
    assert "failure type" in added, "D-107: different failure types never share a theme"


def test_dw3_the_definitions_keep_d105_specific_and_one_theme_per_session():
    added = _added().lower()
    assert "specific" in added, "D-105 (2): a theme names the mistake specifically"
    assert re.search(r"\bone theme\b|\bsingle theme\b|\bonly one\b", added), "D-105 (3): one theme per session"


def test_dw3_the_rule_is_general_naming_no_topic_label_problem_or_case():
    added = _added().lower()
    db = sqlite3.connect(f"file:{FIX / 'progress.db'}?mode=ro", uri=True)
    labels = [r[0] for r in db.execute("SELECT label FROM algorithm_labels")]
    slugs = [r[0] for r in db.execute("SELECT slug FROM problems")]
    db.close()
    forms = {x.lower() for x in labels + slugs} | {x.lower().replace("_", " ") for x in labels} \
        | {x.lower().replace("-", " ") for x in slugs}
    named = sorted(x for x in forms if re.search(rf"\b{re.escape(x)}\b", added))
    assert not named, f"the rule names a topic, algorithm label or problem (rule 9): {named}"
    assert not re.search(r"\b(agent-)?dev-\d+|cal-aa-\d+", added), "the rule names an eval case (rule 9)"


# ================================================================== Done when 4: pinned and recorded

def test_dw4_the_pinned_prompt_carries_the_d107_rule(tmp_path):
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.config import load_settings
    from tutor.db.readonly import open_readonly

    settings = load_settings(env={"TUTOR__PATHS__FIXTURE_DB": str(tmp_path / "progress.db"),
                                  "TUTOR__PATHS__LOGS": str(tmp_path / "logs")},
                             dotenv_path=tmp_path / "none.env")
    pin = settings.prompts["agent"]
    assert pin >= "v4" and len(pin) == 2, f"the pin must be v4 or a later version built on it, got {pin}"
    shutil.copy(FIX / "progress.db", tmp_path / "progress.db")
    conn = open_readonly(tmp_path / "progress.db", settings=settings)
    try:
        sp = build_system_prompt(conn, settings=settings)
    finally:
        conn.close()
    assert (sp.prompt.name, sp.prompt.version) == ("agent", pin)
    defs = sp.text.split("## Definitions\n", 1)[1].split("## Answering\n", 1)[0]
    assert "- Topic: an algorithm label." in defs
    assert _added() in defs


def test_dw4_the_runners_record_names_the_pinned_agent(tmp_path):
    root = write_root(tmp_path, [agent_case(1)])
    w, predictor = agent_world(tmp_path, [sql("SELECT COUNT(*) AS n FROM problems"), final()])
    record = run_suite(tmp_path, root, predictor, w.settings)
    prompts = json.loads((PROMPTS / "manifest.json").read_text())
    pin = pinned_agent()
    assert record["prompt_versions"]["agent"] == pin
    assert record["prompt_sha256"]["agent"] == prompts[f"agent/{pin}.md"]
    start = json.loads(Path(record["cases"][0]["trajectory_path"]).read_text().splitlines()[0])
    assert start["prompt_version"] == f"agent-{pin}"
