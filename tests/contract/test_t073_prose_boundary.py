"""T-073 contract: the prose writer sees the question and the claims, nothing else (D-108, §17.9).

The point of the writer is a boundary enforced by code, not by a prompt line: the agent's loop has every query
row in context, the writer must not. So a sentinel string is planted where only the loop can see it, in a
session explanation no theme cites (which the agent reads through `run_sql`) and in the system prompt's world,
and the writer's request (what the fake adapter was sent, and the body the client logged) must not contain it.
Kept forever, like verdict isolation.

T-090 (`/test write T-090`, 2026-12-13; D-117 (5)): the why fields on each repeated mistake (`what_was_done`,
`what_was_needed`, `breaks_on`) reach the writer only through the claims. The writer's inputs don't widen: the same
signature, the same sentinel kept out, under the pinned writer and under agent_prose v3.
"""
from __future__ import annotations

import inspect
import json
import sqlite3

import pytest
from _agent_harness import final, make_world, sql

SENTINEL = "ZZ-SENTINEL-t073-uncited-one-off"
QUESTION = "What do I keep missing in dynamic programming?"


def _plant(db, n_cited=2):
    """Put SENTINEL in one failed session's explanation; return (cited ids, the planted id)."""
    con = sqlite3.connect(db)
    ids = [r[0] for r in con.execute("SELECT session_id FROM session_analysis ORDER BY session_id LIMIT ?",
                                     (n_cited + 1,))]
    con.execute("UPDATE session_analysis SET failure_explanation = ? WHERE session_id = ?", (SENTINEL, ids[-1]))
    con.commit()
    con.close()
    return ids[:n_cited], ids[-1]


def test_write_prose_takes_only_the_question_and_the_claims():
    from tutor.agent.prose import write_prose

    params = list(inspect.signature(write_prose).parameters)
    assert params[:2] == ["question", "claims"]
    assert set(params[2:]) <= {"client", "settings", "run_id", "model"}, (
        f"the writer may take no other input (no connection, messages, rows): {params}")


def test_the_writer_never_sees_an_uncited_session_or_the_loops_context(tmp_path):
    w = make_world(tmp_path, [])
    cited, planted = _plant(w.db)
    w.fake.chat_script = [
        sql(f"SELECT session_id, failure_explanation FROM session_analysis WHERE session_id = '{planted}'"),
        final(gaps=[{"label": "dynamic_programming",
                     "failure_types": {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0,
                                       "did_not_finish": 0, "over_time": 0},
                     "themes": [{"theme": "commits to one choice", "session_ids": cited}]}]),
    ]
    r = w.run(QUESTION)
    assert r.stop_reason == "answered"
    tool_rows = json.dumps([e for e in w.events(r) if e["type"] == "tool_result"])
    assert SENTINEL in tool_rows, "the loop must have seen the sentinel, or this test proves nothing"

    assert len(w.fake.calls) == 1, "the writer is one structured call"
    sent = json.dumps([m.model_dump() for m in w.fake.calls[0]["messages"]])
    assert SENTINEL not in sent, "an uncited session's text reached the writer"
    assert "## Definitions" not in sent and "CREATE TABLE" not in sent, "the agent's system prompt reached the writer"
    assert QUESTION in sent and "commits to one choice" in sent, "the writer gets the question and the claims"
    (prose,) = [e for e in w.events(r) if e["type"] == "prose"]
    body = (w.settings.paths.logs / "llm_bodies" / f"{prose['call_id']}.json").read_text()
    assert SENTINEL not in body, "the writer's logged request holds the sentinel"
    assert QUESTION in body


WHY = {"what_was_done": "ZZ-done-took the best-looking option at each step",
       "what_was_needed": "ZZ-needed-compare every option with a table of best results",
       "breaks_on": "ZZ-breaks-inputs where an early cheap choice blocks a better total"}


@pytest.mark.parametrize("writer", [None, "v3"], ids=["pinned_writer", "agent_prose_v3"])
def test_why_fields_reach_the_writer_only_through_the_claims(tmp_path, writer):
    env = {} if writer is None else {"TUTOR__PROMPTS__AGENT_PROSE": writer}
    w = make_world(tmp_path, [], **env)
    cited, planted = _plant(w.db)
    w.fake.chat_script = [
        sql(f"SELECT session_id, failure_explanation FROM session_analysis WHERE session_id = '{planted}'"),
        final(gaps=[{"label": "dynamic_programming",
                     "failure_types": {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0,
                                       "did_not_finish": 0, "over_time": 0},
                     "themes": [{"theme": "commits to one choice", "session_ids": cited, **WHY}]}]),
    ]
    r = w.run(QUESTION)
    assert r.stop_reason == "answered", "a final_answer whose themes carry the why fields must be accepted"
    (theme,) = r.answer.gaps[0].themes
    assert {k: getattr(theme, k, None) for k in WHY} == WHY, "the run's answer keeps the why fields"

    assert len(w.fake.calls) == 1, "the writer is still one structured call"
    sent = json.dumps([m.model_dump() for m in w.fake.calls[0]["messages"]])
    for k, v in WHY.items():
        assert k in sent and v in sent, f"{k} didn't reach the writer through the claims"
    assert SENTINEL not in sent, "an uncited session's text reached the writer"
    assert "## Definitions" not in sent and "CREATE TABLE" not in sent, "the agent's system prompt reached the writer"
