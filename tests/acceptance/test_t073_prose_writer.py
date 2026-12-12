"""T-073: the prose writer (D-108, architecture §17.9).

The agent's `final_answer` sends the claims only; after the loop, the harness makes one `structured` call (field
`agent_prose`, prompt `agent_prose`) whose input is the question and the claims, and the run returns
`FinalAnswer` = that prose + the claims. The input boundary itself is the contract test
(`tests/contract/test_t073_prose_boundary.py`); these check the Done-when conditions. The writer's reply is
scripted (`_agent_harness`): no LLM in tests/. Whether the prose is good is the dev eval's job.

Done when 1: Claims / FinalAnswer(Claims) / ProseOutput; FINAL_ANSWER takes Claims (an `answer` is rejected).
Done when 2: write_prose: one structured call, field agent_prose, the pinned agent_prose prompt.
Done when 3: the loop calls it once after a valid final_answer, not as a step; failure → error; step_cap skips
             it; a `prose` event; end and usage include its cost.
Done when 4: agent/v5 (= v4 minus the instructions to write `answer`) and agent_prose/v1 in the manifest and
             pinned; the record names both.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from _agent_harness import (COST_PER_STEP, DEFAULT_PROSE, WRITER_COST, final, make_world, sql, text,
                            valid_answer, valid_claims)
from _agent_suite import agent_case, agent_world, run_suite, write_root

REPO = Path(__file__).resolve().parents[2]
PROMPTS = REPO / "prompts"
OK = "SELECT COUNT(*) AS n FROM problems"
V4_SHA256 = "8744020bf6953689ae25676a394e60d44d95f3220244d563b1eeaa6a44b37cce"   # agent/v4.md as committed (T-072)


def _split(path: Path) -> tuple[list[str], str]:
    _, front, body = path.read_text().split("---\n", 2)
    return front.splitlines(), body


# ================================================================== Done when 1: models and the tool

def test_dw1_claims_is_final_answer_without_answer():
    from tutor.agent.answer import FINAL_ANSWER, Claims, FinalAnswer, ProseOutput

    assert list(Claims.model_fields) == ["lookback_days", "topics", "problems", "gaps"]
    assert issubclass(FinalAnswer, Claims)
    assert set(FinalAnswer.model_fields) == set(Claims.model_fields) | {"answer"}
    assert list(ProseOutput.model_fields) == ["answer"]
    assert FINAL_ANSWER.name == "final_answer"
    assert FINAL_ANSWER.parameters == Claims.model_json_schema()
    assert "answer" not in FINAL_ANSWER.parameters["properties"]


def test_dw1_an_answer_argument_is_rejected_and_the_loop_continues(tmp_path):
    w = make_world(tmp_path, [sql(OK), final(answer="the agent wrote prose"), final()])
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 3)
    (err,) = [e for e in w.events(r) if e["type"] == "tool_result" and not e["ok"]]
    assert err["error"]["type"] == "invalid_answer"


# ================================================================== Done when 2: write_prose

def test_dw2_write_prose_is_one_structured_call_on_the_agent_prose_field(tmp_path):
    from tutor.agent.answer import Claims
    from tutor.agent.prose import write_prose

    w = make_world(tmp_path, [], prose=["Two mistakes repeat."])
    res = write_prose("What do I keep missing?", Claims.model_validate(valid_claims()), client=w.client,
                      settings=w.settings, run_id="r1")
    assert res.output.answer == "Two mistakes repeat."
    assert len(w.fake.calls) == 1 and not w.fake.chat_calls
    (logged,) = [json.loads(x) for x in (w.settings.paths.logs / "llm_calls.jsonl").read_text().splitlines()]
    assert logged["field"] == "agent_prose"
    assert (logged["prompt_name"], logged["prompt_version"]) == ("agent_prose", w.settings.prompts["agent_prose"])
    assert logged["run_id"] == "r1"


# ================================================================== Done when 3: the loop

def test_dw3_the_run_returns_the_writers_prose_with_the_agents_claims(tmp_path):
    from tutor.agent.answer import FinalAnswer

    w = make_world(tmp_path, [sql(OK), final(prose="DP repeats one mistake.")])
    r = w.run()
    assert (r.stop_reason, r.steps) == ("answered", 2), "the writer is not a step"
    assert r.answer == FinalAnswer.model_validate(valid_answer(prose="DP repeats one mistake."))
    assert len(w.fake.calls) == 1


def test_dw3_the_trajectory_has_one_prose_event_before_end_and_end_sums_it(tmp_path):
    w = make_world(tmp_path, [sql(OK), text(), final()])
    r = w.run()
    ev = w.events(r)
    assert [e["type"] for e in ev][-2:] == ["prose", "end"]
    prose = ev[-2]
    assert set(prose) == {"type", "call_id", "prompt_version", "provider", "model", "text", "input_tokens",
                          "output_tokens", "cost_usd", "latency_ms", "error"}
    assert prose["prompt_version"] == f"agent_prose-{w.settings.prompts['agent_prose']}"
    assert (prose["text"], prose["error"]) == (DEFAULT_PROSE, None)
    assert prose["cost_usd"] == pytest.approx(WRITER_COST)
    end = ev[-1]
    assert end["answer"]["answer"] == DEFAULT_PROSE
    assert end["steps"] == 3
    assert end["cost_usd"] == pytest.approx(3 * COST_PER_STEP + WRITER_COST)
    assert (end["input_tokens"], end["output_tokens"]) == (4000, 2000)
    assert r.usage.cost_usd == pytest.approx(3 * COST_PER_STEP + WRITER_COST)


def test_dw3_a_writer_failure_ends_the_run_as_an_error_with_no_answer(tmp_path):
    from tutor.llm import LLMProviderError

    w = make_world(tmp_path, [sql(OK), final()], prose=[LLMProviderError("writer down", retryable=False)])
    r = w.run()
    assert (r.stop_reason, r.answer) == ("error", None)
    end = w.events(r)[-1]
    assert end["answer"] is None and end["error"] and "writer down" in end["error"]
    calls = [e for e in w.events(r) if e["type"] == "model_call"]
    assert calls[-1]["tool_calls"][0]["name"] == "final_answer", "the claims stay in the trajectory"


def test_dw3_a_step_cap_run_never_calls_the_writer(tmp_path):
    w = make_world(tmp_path, [sql(OK), text(), text()])
    r = w.run(max_steps=3)
    assert r.stop_reason == "step_cap" and r.answer is None
    assert not w.fake.calls
    assert "prose" not in [e["type"] for e in w.events(r)]


# ================================================================== Done when 4: prompts, pins, record

def test_dw4_both_prompts_are_in_the_manifest_and_pinned():
    from tutor.config import load_settings
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    assert "agent/v5.md" in manifest and "agent_prose/v1.md" in manifest
    assert manifest["agent/v4.md"] == V4_SHA256, "agent/v4.md must stay as committed"
    assert not check_manifest()
    pins = load_settings().prompts
    # T-075 corrected: later writer versions build on v1, so the pin is v1 or later
    assert pins["agent"] == "v5" and pins["agent_prose"] >= "v1"
    writer = load_prompt("agent_prose", pins["agent_prose"])
    assert sorted(writer.variables) == ["claims", "question"]


def test_dw4_v5_is_v4_minus_the_instructions_to_write_the_answer():
    f4, b4 = _split(PROMPTS / "agent" / "v4.md")
    f5, b5 = _split(PROMPTS / "agent" / "v5.md")
    assert [x for x in f4 if not x.startswith("version:")] == [x for x in f5 if not x.startswith("version:")]
    assert "version: v5" in f5
    l4, l5 = b4.splitlines(), b5.splitlines()
    assert all(line in l4 for line in l5), "v5 only removes lines from v4 (one change: who writes the prose)"
    removed = [line for line in l4 if line not in l5]
    assert removed, "v5 removes nothing"
    assert all("answer" in line.lower() or "lookback you used" in line.lower() or not line.strip()
               or line.startswith("  ") for line in removed), f"v5 removes more than the prose instructions: {removed}"
    assert "`answer`" not in b5, "v5 still tells the agent to write `answer`"


def test_dw4_the_record_names_both_prompts(tmp_path):
    root = write_root(tmp_path, [agent_case(1)])
    w, predictor = agent_world(tmp_path, [sql(OK), final()])
    record = run_suite(tmp_path, root, predictor, w.settings)
    manifest = json.loads((PROMPTS / "manifest.json").read_text())
    pins = w.settings.prompts
    assert record["prompt_versions"] == {"agent": pins["agent"], "agent_prose": pins["agent_prose"]}
    assert record["prompt_sha256"] == {"agent": manifest[f"agent/{pins['agent']}.md"],
                                       "agent_prose": manifest[f"agent_prose/{pins['agent_prose']}.md"]}
