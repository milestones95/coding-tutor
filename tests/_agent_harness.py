"""Scripted agent runs for T-059's tests — tester-owned (`/test write T-059`, 2026-11-21).

Builds a throwaway world: a copy of the frozen fixture as the configured fixture DB, a log dir, a
pricing file, and an `LLMClient` whose OpenAI adapter is `tests/_llm_fake.py`'s FakeAdapter. Each
script item is one model reply (one step):

    sql("SELECT 1")          -> a run_sql call
    final(**overrides)       -> a final_answer call (valid claims unless overridden)
    text("…")                -> a text-only reply
    calls(sql(...), final()) -> one reply holding several calls

T-073 (D-108, §17.9; `/test write T-073`, 2026-12-04): the agent's `final_answer` sends the claims only, and
the prose is written after the loop by the writer, a `structured` call on the same fake adapter. So:
    final(prose="…", **overrides) -> claims for the tool; `prose` (if given) is queued as the writer's reply
    final(answer=…)               -> sends an `answer` argument, which the claims schema now rejects
    valid_claims(**over)          -> what the agent sends; valid_answer(**over) -> the FinalAnswer a run returns
The writer's replies play in order from the queued proses; past the queue it returns DEFAULT_PROSE. A
rejected final's prose is still queued, so scripts that assert prose text use valid finals.
"""

import itertools
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from _llm_fake import FakeAdapter

REPO = Path(__file__).resolve().parents[1]
FIX = REPO / "evals" / "fixtures"
AS_OF = json.loads((FIX / "fixture.json").read_text())["as_of"]
PRICING = """
[models."openai:gpt-5.5"]
input_per_mtok = 1.00
output_per_mtok = 2.00
as_of = "2026-11-21"
"""
COST_PER_STEP = 0.002      # FakeAdapter: 1000 in + 500 out at the prices above
WRITER_COST = 0.002        # the prose writer's one structured call: the same tokens and prices (T-073)
DEFAULT_PROSE = "Over the last 60 days, nothing stands out."
QUESTION = "What are my weakest topics?"
_ids = itertools.count(1)


def _call(name, arguments):
    return {"id": f"call_{next(_ids)}", "name": name, "arguments": arguments}


def valid_claims(**over):
    a = {"lookback_days": 60, "topics": [],
         "problems": [], "gaps": [{"label": "dynamic_programming",
                                   "failure_types": {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0,
                                                     "did_not_finish": 0, "over_time": 0},
                                   "themes": [{"theme": "a short phrase", "session_ids": ["a", "b"]}]}]}
    a.update(over)
    return a


def valid_answer(**over):
    """The FinalAnswer a run returns for `final(**over)`: the claims plus the writer's prose (T-073)."""
    prose = over.pop("prose", DEFAULT_PROSE)
    return {"answer": prose, **valid_claims(**over)}


def sql(query):
    return {"text": None, "tool_calls": [_call("run_sql", {"query": query})]}


def final(prose=None, **over):
    item = {"text": None, "tool_calls": [_call("final_answer", valid_claims(**over))]}
    if prose is not None:
        item["_prose"] = prose
    return item


def text(t="Your weakest topic is DP."):
    return {"text": t, "tool_calls": []}


def calls(*replies):
    return {"text": None, "tool_calls": [c for r in replies for c in r["tool_calls"]]}


class _WriterFake(FakeAdapter):
    """FakeAdapter whose `structured` calls (the prose writer, T-073) answer {"answer": <prose>}: the queued
    proses in order, then DEFAULT_PROSE. An exception queued as a prose is raised (writer failure)."""

    def __init__(self, *, prose=(), **kw):
        super().__init__(**kw)
        self.prose = list(prose)

    def structured(self, **kw):
        nxt = self.prose.pop(0) if self.prose else DEFAULT_PROSE
        self.script = [nxt if isinstance(nxt, BaseException) else {"answer": nxt}]
        return super().structured(**kw)


@dataclass
class World:
    tmp: Path
    settings: object
    fake: FakeAdapter
    client: object
    db: Path

    def run(self, question=QUESTION, *, db_path=None, question_id="q1", **kw):
        from tutor.agent.loop import run_agent

        return run_agent(question, db_path=db_path or self.db, run_id="r1", question_id=question_id,
                         client=self.client, settings=self.settings, **kw)

    def events(self, result):
        return [json.loads(line) for line in result.trajectory_path.read_text().splitlines()]

    def sent(self, step):
        """What the model was sent on `step` (1-based): messages, tools, tool_choice."""
        return self.fake.chat_calls[step - 1]


def make_world(tmp: Path, script, *, prose=None, **env) -> World:
    from tutor.config import load_settings
    from tutor.llm import LLMClient

    shutil.copy(FIX / "progress.db", tmp / "progress.db")
    (tmp / "pricing.toml").write_text(PRICING)
    base = {"TUTOR__PATHS__CAPTURE_DB": str(tmp / "capture.db"),
            "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp / "frozen.db"),
            "TUTOR__PATHS__ANALYSIS_DB": str(tmp / "analysis.db"),
            "TUTOR__PATHS__FIXTURE_DB": str(tmp / "progress.db"),
            "TUTOR__PATHS__LOGS": str(tmp / "logs"),
            "TUTOR__LLM__DEFAULT": "openai:gpt-5.5",
            "TUTOR__AGENT__TODAY": AS_OF}
    settings = load_settings(env={**base, **env}, dotenv_path=tmp / "none.env")
    queued = [i["_prose"] for i in script if isinstance(i, dict) and "_prose" in i]
    fake = _WriterFake(prose=queued if prose is None else list(prose),
                       chat_script=list(script))
    client = LLMClient(settings, adapters={"openai": fake}, pricing_path=tmp / "pricing.toml",
                       sleep=lambda _s: None)
    return World(tmp=tmp, settings=settings, fake=fake, client=client, db=tmp / "progress.db")


def pinned_agent() -> str:
    """The agent prompt version `tutor.toml` pins (T-070): wiring tests read it instead of naming a version,
    so a prompt bump changes the pin, not every test that checks the version is recorded."""
    from tutor.config import load_settings

    return load_settings().prompts["agent"]
