"""T-090 acceptance: answer writer v3 and agent v6 explain each repeated mistake from its why fields (D-117 (5)).

Tester-owned (`/test write T-090`, 2026-12-13). Static checks on prompt files plus fake-client runs; no LLM calls.
The schema half of T-090 is `tests/contract/test_t090_theme_why_fields.py`; the D-108 boundary with the why fields
is `tests/contract/test_t073_prose_boundary.py`.

Done when (T-090, docs/tracker.md):
  2  `prompts/agent_prose/v3.md` is in the manifest, v1 and v2 unchanged; the same variables (question, claims),
     so the why fields arrive through the fact sheet; it tells the writer to explain each repeated mistake with
     the why fields; it still forbids facts not on the fact sheet; it no longer caps length for "why" and
     weakness questions. A fake-client call with v3 sends the fields in the writer's `claims` variable.
  3  `prompts/agent/v6.md` is in the manifest, v5 unchanged; the same variables as v5; it tells the agent to fill
     the why fields from the failure explanations and timeline summaries of the cited sessions, read in a tool
     result, and that `what_was_needed` names a technique, not code; D-107's grouping rule stays. A scripted run
     at agent-v6 + agent_prose-v3 is accepted and logs both versions.
  4  Rule 9: neither new prompt names a fixture problem (slug or title), an eval case, or 6 words in a row of a
     fixture session text or planted theme.
  5  Pins don't move: `tutor.toml`, the loaded settings and the agent eval predictor stay at agent-v5 +
     agent_prose-v2 until T-088 tags judge v3 (D-117: one tuner at a time; T-091 moves the pins).

Only the instruction's presence is checked here. Whether the agent and writer follow it is the dev eval's job
at T-091, scored by judge v3.
"""
from __future__ import annotations

import json
import re
import sqlite3
import tomllib
from pathlib import Path

import pytest
from _agent_harness import final, make_world, sql

REPO = Path(__file__).resolve().parents[2]
PROMPTS = REPO / "prompts"
FIX = REPO / "evals" / "fixtures"
WHY = ("what_was_done", "what_was_needed", "breaks_on")

# As committed before T-090: the old versions stay byte-for-byte (rule 6; D-117 "Reverse by").
PINNED_SHA = {"agent_prose/v1.md": "3a536cbb4bfca3ec53931cebb2551656df89fdaf1450aa2a0107f35789bf59bf",
              "agent_prose/v2.md": "df5aac33e15c8cbf51d8e1ffd9b42e36ff21ea8becbfbbfc4a38da4acabd50bf",
              "agent/v5.md": "5c3298d5f408ee09ee4ef33ebca0cb8b6193255e0cbea9279f79d161915bc7c7"}
PROSE_V3 = PROMPTS / "agent_prose" / "v3.md"
AGENT_V6 = PROMPTS / "agent" / "v6.md"
NEW = {"agent_prose/v3.md": PROSE_V3, "agent/v6.md": AGENT_V6}


def _read(path: Path) -> str:
    assert path.is_file(), f"{path.relative_to(REPO)} doesn't exist"
    return path.read_text()


def _body(path: Path) -> str:
    _, _front, body = _read(path).split("---\n", 2)
    return body


def _sentences(text: str) -> list[str]:
    """Bullets and sentences, so an instruction and its exception are read together."""
    out = []
    for block in re.split(r"\n\s*\n|\n(?=\s*[-*] )", text):
        out += [s for s in re.split(r"(?<=[.!?])\s+", " ".join(block.split())) if s]
    return out


def _added(old: Path, new: Path) -> list[str]:
    before = set(_body(old).splitlines())
    return [line for line in _body(new).splitlines() if line.strip() and line not in before]


# ------------------------------------------------------------------------------------------- both new prompts

@pytest.mark.parametrize("rel", list(NEW))
def test_the_new_prompt_is_in_the_manifest(rel):
    from tutor.prompts import check_manifest

    _read(NEW[rel])
    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    assert rel in manifest, f"{rel} isn't registered (rule 6)"
    assert not check_manifest(), check_manifest()


@pytest.mark.parametrize("rel", list(PINNED_SHA))
def test_the_old_versions_are_unchanged(rel):
    import hashlib

    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    assert manifest[rel] == PINNED_SHA[rel], f"{rel}'s manifest hash moved"
    assert hashlib.sha256((PROMPTS / rel).read_bytes()).hexdigest() == PINNED_SHA[rel], f"{rel} was edited"


# ---------------------------------------------------------------------------------------- answer writer v3

def test_prose_v3_keeps_the_writers_inputs_and_output():
    from tutor.prompts import load_prompt

    _read(PROSE_V3)
    v2, v3 = load_prompt("agent_prose", "v2"), load_prompt("agent_prose", "v3")
    assert v3.name == "agent_prose" and v3.version == "v3"
    assert v3.variables == v2.variables == ("question", "claims"), (
        "the why fields arrive through the claims; the writer gets no new input (D-108)")
    front = _read(PROSE_V3).split("---\n", 2)[1]
    assert re.search(r"^field:\s*agent_prose\s*$", front, re.M)
    assert re.search(r"^output_schema:\s*ProseOutput\s*$", front, re.M)


def test_prose_v3_explains_each_repeated_mistake_with_the_why_fields():
    body = _body(PROSE_V3)
    missing = [f for f in WHY if f not in body]
    assert not missing, f"v3 doesn't name the why fields: {missing}"
    low = body.lower()
    assert re.search(r"\b(each|every)\s+(theme|repeated mistake)", low), "v3 must say to explain each theme"
    assert re.search(r"\bexplain", low), "v3 must tell the writer to explain the mistake"


def test_prose_v3_still_forbids_facts_not_on_the_fact_sheet():
    low = " ".join(_body(PROSE_V3).lower().split())
    assert re.search(r"use only (the )?(claims|fact sheet)", low), "v3 must keep 'use only the claims'"
    assert re.search(r"(don't|do not|never) add", low), "v3 must still forbid adding facts"


def test_prose_v3_lifts_the_length_cap_for_why_and_weakness_questions():
    body = _body(PROSE_V3)
    assert "Keep it short: a few sentences, no headings." not in body, "v2's unconditional length cap is still there"
    cap = re.compile(r"keep it (short|brief)|a few sentences|be brief|at most \w+ sentences|\bconcise\b", re.I)
    for s in _sentences(body):
        if cap.search(s):
            assert re.search(r"\bwhy\b", s, re.I) and re.search(r"\bweak", s, re.I), (
                f"a length cap without the why / weakness exception in the same instruction: {s!r}")
    low = body.lower()
    assert re.search(r"\bwhy\b", low) and re.search(r"\bweak", low), "v3 must address why and weakness questions"


def test_with_prose_v3_the_why_fields_reach_the_writers_claims_variable(tmp_path):
    """A fake-client call to the writer at v3: the rendered request holds v3's own text and every why field."""
    from tutor.agent.answer import Claims
    from tutor.agent.prose import write_prose

    _read(PROSE_V3)
    w = make_world(tmp_path, [], TUTOR__PROMPTS__AGENT_PROSE="v3")
    why = {"what_was_done": "ZZ-done one pass that kept only the latest run",
           "what_was_needed": "ZZ-needed compare each element against every earlier one",
           "breaks_on": "ZZ-breaks inputs where the best sequence skips elements"}
    claims = Claims.model_validate({"lookback_days": 60, "gaps": [{
        "label": "dynamic_programming",
        "failure_types": {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0, "did_not_finish": 0,
                          "over_time": 0},
        "themes": [{"theme": "scans one run at a time", "session_ids": ["a", "b"], **why}]}]})
    write_prose("Why do I keep failing dynamic programming?", claims, client=w.client, settings=w.settings,
                run_id="r1")
    assert len(w.fake.calls) == 1
    sent = json.dumps([m.model_dump() for m in w.fake.calls[0]["messages"]])
    v3_only = _added(PROMPTS / "agent_prose" / "v2.md", PROSE_V3)
    assert v3_only and json.dumps(v3_only[0])[1:-1] in sent, "the writer wasn't sent agent_prose v3"
    for k, v in why.items():
        assert k in sent and v in sent, f"{k} isn't in the writer's claims variable"


# ------------------------------------------------------------------------------------------------- agent v6

def test_agent_v6_keeps_v5s_variables():
    from tutor.prompts import load_prompt

    _read(AGENT_V6)
    v5, v6 = load_prompt("agent", "v5"), load_prompt("agent", "v6")
    assert v6.name == "agent" and v6.version == "v6"
    assert v6.variables == v5.variables


def test_agent_v6_tells_the_agent_to_fill_the_why_fields_from_the_cited_sessions():
    body = _body(AGENT_V6)
    missing = [f for f in WHY if f not in body]
    assert not missing, f"v6 doesn't name the why fields: {missing}"
    low = " ".join(body.lower().split())
    assert re.search(r"failure[_ ]explanation", low), "v6 must point at the cited sessions' failure explanations"
    assert re.search(r"timeline[_ ]summar", low), "v6 must point at the cited sessions' timeline summaries"
    assert re.search(r"\bcit(e|es|ed)\b", low), "the why comes from the sessions the theme cites"
    assert re.search(r"\b(read|query|queried|retrieved?|tool result|run_sql)\b", low), (
        "v6 must say the text has to come from a tool result in this run")


def test_agent_v6_says_what_was_needed_is_a_technique_not_code():
    low = " ".join(_body(AGENT_V6).lower().split())
    assert "technique" in low
    assert re.search(r"\b(not|no|never|without)\s+(any\s+)?code\b", low), "v6 must say: a technique, never code"


def test_agent_v6_keeps_d107s_grouping_rule():
    low = " ".join(_body(AGENT_V6).lower().split())
    for rule in ("sessions with different failure types never share a theme",
                 "cite each session under one theme only"):
        assert rule in low, f"v6 dropped D-107's rule: {rule!r}"


def test_agent_v6_renders_on_the_fixture(tmp_path):
    from tutor.agent.system_prompt import build_system_prompt
    from tutor.db.readonly import open_readonly

    _read(AGENT_V6)
    w = make_world(tmp_path, [], TUTOR__PROMPTS__AGENT="v6")
    conn = open_readonly(w.db, settings=w.settings)
    try:
        system = build_system_prompt(conn, settings=w.settings)
    finally:
        conn.close()
    assert system.prompt.version == "v6"
    for var in ("$today", "$schema", "$definitions", "$limits"):
        assert var not in system.text, f"{var} left unrendered"
    assert "what_was_needed" in system.text


def test_a_run_at_agent_v6_and_prose_v3_carries_the_why_fields_and_logs_both_versions(tmp_path):
    _read(AGENT_V6)
    _read(PROSE_V3)
    why = {"what_was_done": "took the best-looking option at each step",
           "what_was_needed": "compare every option at each step",
           "breaks_on": "inputs where an early cheap choice blocks a better total"}
    w = make_world(tmp_path, [
        sql("SELECT session_id, failure_explanation, timeline_summary FROM session_analysis LIMIT 2"),
        final(prose="Two sessions took the best-looking option.", gaps=[{
            "label": "dynamic_programming",
            "failure_types": {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0, "did_not_finish": 0,
                              "over_time": 0},
            "themes": [{"theme": "takes the locally best option", "session_ids": ["a", "b"], **why}]}]),
    ], TUTOR__PROMPTS__AGENT="v6", TUTOR__PROMPTS__AGENT_PROSE="v3")
    r = w.run("Why do I keep failing dynamic programming?")
    assert r.stop_reason == "answered"
    (theme,) = r.answer.gaps[0].themes
    assert {k: getattr(theme, k, None) for k in why} == why
    events = json.dumps(w.events(r))
    assert "agent-v6" in events, "the trajectory must name agent-v6"
    assert "agent_prose-v3" in events, "the trajectory must name agent_prose-v3"


# ---------------------------------------------------------------------------------------------- rule 9

def _fixture_slugs() -> set[str]:
    con = sqlite3.connect(f"file:{FIX / 'progress.db'}?mode=ro", uri=True)
    try:
        slugs = {r[0] for r in con.execute("SELECT slug FROM problems")}
        slugs |= {r[0] for r in con.execute("SELECT DISTINCT slug FROM sessions")}
    finally:
        con.close()
    texts = json.loads((FIX / "texts.json").read_text())
    return slugs | {k.split("#")[0] for k in texts if not k.startswith("_")}


def _fixture_names() -> set[str]:
    """Slugs as written (`house-robber`) and as words / titles (`house robber`), except names that are also an
    algorithm label (a topic may be named; a problem may not)."""
    from tutor.models import AlgorithmLabel

    labels = {a.value.replace("_", " ") for a in AlgorithmLabel}
    names = set()
    for s in _fixture_slugs():
        names |= {s.lower(), s.lower().replace("-", " ")}
    return {n for n in names if n not in labels}


def _fixture_texts() -> list[str]:
    texts = json.loads((FIX / "texts.json").read_text())
    out = [v[k] for key, v in texts.items() if not key.startswith("_")
           for k in ("failure_explanation", "timeline_summary") if v.get(k)]
    themes = json.loads((FIX / "themes.json").read_text())
    return out + [t["theme"] for t in themes["themes"].values()]


def _ngrams(s: str, n: int = 6) -> set[tuple[str, ...]]:
    w = re.findall(r"[a-z0-9]+", s.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


@pytest.mark.parametrize("rel", list(NEW))
def test_rule9_no_fixture_problem_is_named(rel):
    low = _read(NEW[rel]).lower()
    named = sorted(n for n in _fixture_names() if re.search(rf"(?<![a-z0-9-]){re.escape(n)}(?![a-z0-9-])", low))
    assert not named, f"{rel} names a fixture problem (rule 9): {named}"


@pytest.mark.parametrize("rel", list(NEW))
def test_rule9_no_eval_case_is_named(rel):
    assert not re.search(r"\b(agent-)?(dev|test)-\d+\b|\bcal-aa-\d+\b", _read(NEW[rel])), f"{rel} names an eval case"


@pytest.mark.parametrize("rel", list(NEW))
def test_rule9_no_fixture_session_text_is_copied(rel):
    mine = _ngrams(_read(NEW[rel]))
    copied = sorted({" ".join(g) for t in _fixture_texts() for g in _ngrams(t) & mine})
    assert not copied, f"{rel} copies fixture text (rule 9): {copied[:5]}"


# ----------------------------------------------------------------------------------------- pins don't move

def test_tutor_toml_still_pins_agent_v5_and_prose_v2():
    pins = tomllib.loads((REPO / "tutor.toml").read_text())["prompts"]
    assert pins["agent"] == "v5", "agent-v6 isn't scored until T-088 tags judge v3 (D-117); T-091 moves the pin"
    assert pins["agent_prose"] == "v2", "agent_prose-v3 isn't scored until T-088 tags judge v3; T-091 moves the pin"


def test_the_loaded_settings_and_the_eval_predictor_still_use_v5_and_v2(tmp_path):
    from tutor.config import load_settings
    from tutor.evals.runner import AgentPredictor

    assert load_settings().prompts["agent"] == "v5"
    assert load_settings().prompts["agent_prose"] == "v2"
    w = make_world(tmp_path, [])
    assert AgentPredictor(w.settings, client=w.client).prompt_versions == {"agent": "v5", "agent_prose": "v2"}
