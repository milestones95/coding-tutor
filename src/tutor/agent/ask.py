"""The one ask path (architecture §18.1, D-116): `tutor ask` and the ask page both call `ask()`.

It runs the Progress Agent once and returns everything a caller could want to show: the prose, the claims,
the run's numbers and every trajectory event. Setup problems (config, a refused db path, a prompt, a bad
model string) come back as one exception type, `AskSetupError`, whose message is safe to show.
"""

import json
from datetime import date
from typing import Any, Literal

from tutor.agent.loop import run_agent
from tutor.config import REPO_ROOT, ConfigError, load_settings
from tutor.db.readonly import ReadOnlyPathError
from tutor.llm import LLMClient, LLMConfigError, ModelRef
from tutor.logs import new_run_id
from tutor.prompts import PromptError


class AskSetupError(Exception):
    """The agent couldn't start: config, read-only path, prompt, or a bad model string."""


def fixture_as_of() -> date:
    """The fixture's "today" (§17.6): `evals/fixtures/fixture.json`'s `as_of`, the date its answers hold on."""
    return date.fromisoformat(json.loads((REPO_ROOT / "evals" / "fixtures" / "fixture.json").read_text())["as_of"])


def ask(question: str, *, db: Literal["fixture", "analysis"] = "analysis", model: str | None = None,
        question_id: str = "ask") -> dict[str, Any]:
    if db not in ("fixture", "analysis"):
        raise AskSetupError(f"unknown db {db!r}: use 'fixture' or 'analysis'")
    run_id = new_run_id()
    try:
        settings = load_settings()
        if db == "fixture":   # D-090: the fixture's date always, whatever agent.today says
            agent = settings.agent.model_copy(update={"today": fixture_as_of()})
            settings = settings.model_copy(update={"agent": agent})
        db_path = settings.paths.fixture_db if db == "fixture" else settings.paths.analysis_db
        if not db_path.exists():   # sqlite's own "unable to open database file" doesn't say which or why
            hint = "run `tutor migrate`, then `tutor analyze --llm`" if db == "analysis" else "build the fixture first"
            raise AskSetupError(f"the {db} database {db_path} doesn't exist: {hint}")
        ref = ModelRef.parse(model) if model else None
        result = run_agent(question, db_path=db_path, run_id=run_id, question_id=question_id,
                           client=LLMClient(settings), settings=settings, model=ref)
    except (LLMConfigError, ConfigError, ReadOnlyPathError, PromptError, ValueError) as e:
        raise AskSetupError(str(e)) from e

    events = [json.loads(line) for line in result.trajectory_path.read_text().splitlines() if line.strip()]
    answer = json.loads(result.answer.model_dump_json()) if result.answer else None
    return {
        "run_id": run_id,
        "question_id": question_id,
        "stop_reason": result.stop_reason,
        "steps": result.steps,
        "cost_usd": result.usage.cost_usd,
        "latency_ms": events[-1]["latency_ms"],   # the "end" event
        "trajectory": str(result.trajectory_path),
        "prose": answer["answer"] if answer else None,
        "claims": {k: v for k, v in answer.items() if k != "answer"} if answer else None,
        "answer": answer,
        "events": events,
    }
