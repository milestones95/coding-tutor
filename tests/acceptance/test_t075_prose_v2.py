"""T-075: prose writer v2 states rankings and comparisons as the claims hold them (D-108, §17.9).

agent_prose-v1 mis-stated comparisons the claims got right (dev-001: binary search left out of "three weakest",
"lowest solved count" 4 vs 3). v2 = v1 plus general rules for order and comparisons, nothing else changed. Whether
the writer follows them is the writer replay's job at `/test run T-075` (no LLM in tests/).

Done when 1: v2 in the manifest, v1 unchanged; v2 only adds lines to v1; the same variables; names no topic,
             problem or case (rule 9); pinned.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROMPTS = REPO / "prompts"
V1_SHA256 = "3a536cbb4bfca3ec53931cebb2551656df89fdaf1450aa2a0107f35789bf59bf"   # agent_prose/v1.md as committed (T-073)


def _lines(v):
    _, front, body = (PROMPTS / "agent_prose" / f"{v}.md").read_text().split("---\n", 2)
    return front.splitlines(), body.splitlines()


def _added():
    _, b1 = _lines("v1")
    _, b2 = _lines("v2")
    return "\n".join(line for line in b2 if line not in b1)


def test_dw1_v2_is_in_the_manifest_and_v1_is_unchanged():
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    assert "agent_prose/v2.md" in manifest
    assert manifest["agent_prose/v1.md"] == V1_SHA256, "agent_prose/v1.md must stay as committed"
    assert not check_manifest()
    v1, v2 = load_prompt("agent_prose", "v1"), load_prompt("agent_prose", "v2")
    assert v2.variables == v1.variables == ("question", "claims")


def test_dw1_v2_only_adds_lines_to_v1():
    f1, b1 = _lines("v1")
    f2, b2 = _lines("v2")
    assert [x for x in f1 if not x.startswith("version:")] == [x for x in f2 if not x.startswith("version:")]
    assert "version: v2" in f2
    assert [line for line in b2 if line in b1] == b1, "v2 keeps every v1 line, in order"
    added = _added().lower()
    assert added.strip(), "v2 adds nothing"
    assert re.search(r"\border\b|\brank", added), "v2 states how to keep the claims' order / ranking"
    assert re.search(r"compar", added), "v2 states how to compare topics"


def test_dw1_the_rules_are_general():
    added = _added().lower()
    db = sqlite3.connect(f"file:{REPO / 'evals/fixtures/progress.db'}?mode=ro", uri=True)
    labels = [r[0] for r in db.execute("SELECT label FROM algorithm_labels")]
    slugs = [r[0] for r in db.execute("SELECT slug FROM problems")]
    db.close()
    forms = {x.lower() for x in labels + slugs} | {x.lower().replace("_", " ") for x in labels} \
        | {x.lower().replace("-", " ") for x in slugs}
    named = sorted(x for x in forms if re.search(rf"\b{re.escape(x)}\b", added))
    assert not named, f"v2 names a topic or problem (rule 9): {named}"
    assert not re.search(r"\b(agent-)?dev-\d+|cal-aa-\d+", added), "v2 names an eval case (rule 9)"


def test_dw1_v2_is_pinned():
    from tutor.config import load_settings

    assert load_settings().prompts["agent_prose"] == "v2"
