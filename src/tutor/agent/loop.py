"""The Progress Agent's loop (architecture §9, §9.1, §17.5; D-009, D-077, D-083, D-089).

One step is one model call. The model sees the system prompt and the question, then everything it has
done so far. Each step it may call one tool:

- `run_sql`: run one read-only query; the rows (or an error) go back as a tool message.
- `final_answer`: end the loop, but only once a query has returned OK, and only if the arguments are
  valid `Claims`. Otherwise the reason goes back as a tool error and the loop goes on.

After a valid `final_answer`, the prose writer (`prose.py`, §17.9, D-108) makes one fresh call from the
question and the claims; the run's answer is its prose plus the claims. It is not a step, and the model in
the loop never sees it. If it fails, the run ends `error` with no answer: no half answer is returned.

A text-only reply gets a nudge. On the last step only `final_answer` is accepted (D-114: both tools stay offered, a
run_sql call is refused), so a run always ends:
`answered`, `step_cap` (no valid answer in time) or `error` (the provider failed).

Nothing the model does raises: every mistake becomes a message it can read and fix, and an event in the
trajectory the M6 graders read. Only setup mistakes (a refused DB path, a bad model config) raise, before
any trajectory is written, because they say nothing about the agent.
"""

import json
import time
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from tutor.agent.answer import Claims, FinalAnswer, final_answer_tool
from tutor.agent.prose import FIELD as PROSE_FIELD
from tutor.agent.prose import write_prose
from tutor.agent.system_prompt import build_system_prompt
from tutor.agent.tools import RUN_SQL, SqlResult, run_sql
from tutor.config import Settings
from tutor.db.readonly import open_readonly
from tutor.llm import LLMClient, LLMOutputInvalid, LLMProviderError, ModelRef, Usage
from tutor.llm.messages import Message, ToolCall

NUDGE = "Finish by calling final_answer."
PURPOSE = "agent"     # picks the model like a field name does (llm.fields.agent, else llm.default)


class AgentResult(BaseModel):
    answer: FinalAnswer | None
    stop_reason: Literal["answered", "step_cap", "error"]
    steps: int
    usage: Usage
    trajectory_path: Path


class _Trajectory:
    """`logs/trajectories/<run_id>/<question_id>.jsonl`, one event per line, flushed as written (§9.1)."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._file = path.open("w")

    def log(self, type: str, **fields: Any) -> None:
        self._file.write(json.dumps({"type": type, **fields}) + "\n")
        self._file.flush()

    def tool_result(self, step: int, call_id: str, result: SqlResult) -> None:
        self.log("tool_result", step=step, tool_call_id=call_id, ok=result.ok, columns=result.columns,
                 rows=result.rows, row_count=result.row_count, truncated=result.truncated,
                 error=result.error.model_dump() if result.error else None, elapsed_ms=result.elapsed_ms)

    def loop_error(self, step: int, call_id: str, kind: str, message: str) -> None:
        self.log("tool_result", step=step, tool_call_id=call_id, ok=False, columns=[], rows=[], row_count=0,
                 truncated=False, error={"type": kind, "message": message}, elapsed_ms=0)

    def close(self) -> None:
        self._file.close()


def run_agent(question: str, *, db_path: Path, run_id: str, question_id: str, client: LLMClient,
              settings: Settings, model: ModelRef | None = None, max_steps: int | None = None) -> AgentResult:
    max_steps = max_steps or settings.agent.max_steps
    conn = open_readonly(db_path, settings=settings)          # refuses any other path before we start
    try:
        system = build_system_prompt(conn, settings=settings)
        ref = client.model_for(PURPOSE, model)                # LLMConfigError here, before any trajectory
        client.price_for(PURPOSE, model)
        traj = _Trajectory(settings.paths.logs / "trajectories" / run_id / f"{question_id}.jsonl")
    except BaseException:
        conn.close()
        raise

    started = time.monotonic()
    is_fixture = Path(db_path).resolve() == Path(settings.paths.fixture_db).resolve()
    traj.log("start", question=question, provider=ref.provider, model=ref.model,
             prompt_version=f"{system.prompt.name}-{system.prompt.version}", schema_sha256=system.schema_sha256,
             db="fixture" if is_fixture else "analysis", max_steps=max_steps)

    messages = [Message(role="system", content=system.text), Message(role="user", content=question)]
    usage = Usage(input_tokens=0, output_tokens=0, cost_usd=0.0)
    claims: Claims | None = None
    answer: FinalAnswer | None = None
    stop: Literal["answered", "step_cap", "error"] = "step_cap"
    error: str | None = None
    has_data = False        # has any run_sql returned OK? (D-083: no answer without data)
    step = 0

    final_answer = final_answer_tool(system.prompt.version)   # why fields only from agent-v6 on (D-118)
    try:
        for step in range(1, max_steps + 1):
            last = step == max_steps
            tools = [RUN_SQL, final_answer]     # the same on every step (D-114); the last step refuses run_sql
            try:
                reply = client.chat(purpose=PURPOSE, messages=messages, tools=tools, tool_choice="auto",
                                    run_id=run_id, prompt=system.prompt, model=model)
            except (LLMProviderError, LLMOutputInvalid) as e:
                stop, error = "error", str(e)
                break
            usage = Usage(input_tokens=usage.input_tokens + reply.usage.input_tokens,
                          output_tokens=usage.output_tokens + reply.usage.output_tokens,
                          cost_usd=usage.cost_usd + reply.usage.cost_usd)
            traj.log("model_call", step=step, call_id=reply.call_id, text=reply.text,
                     tool_calls=[c.model_dump() for c in reply.tool_calls],
                     input_tokens=reply.usage.input_tokens, output_tokens=reply.usage.output_tokens,
                     cost_usd=reply.usage.cost_usd, latency_ms=reply.latency_ms)

            if not reply.tool_calls:                         # text only
                if last:
                    break                                    # no step left to nudge into: step_cap
                messages += [Message(role="assistant", content=reply.text or "",
                                     provider_content=reply.provider_content),
                             Message(role="user", content=NUDGE)]
                traj.log("nudge", step=step, text=NUDGE)
                continue

            messages.append(Message(role="assistant", content=reply.text or "", tool_calls=reply.tool_calls,
                                    provider_content=reply.provider_content))
            first, *extra = reply.tool_calls
            content, is_error, claims = _handle(first, step, traj, conn, settings, has_data, last)
            has_data = has_data or (first.name == "run_sql" and not is_error)
            messages.append(Message(role="tool", content=content, tool_call_id=first.id, is_error=is_error))
            for call in extra:                               # D-083: only the first call runs
                traj.loop_error(step, call.id, "one_call_per_step", "call one tool per step.")
                messages.append(Message(role="tool", content="ERROR (one_call_per_step): call one tool per step.",
                                        tool_call_id=call.id, is_error=True))
            if claims is not None:
                stop = "answered"
                break

        if claims is not None:                               # the writer: after the loop, never a step
            answer, prose_usage, error = _write(question, claims, traj, client, settings, run_id, model, ref)
            usage = Usage(input_tokens=usage.input_tokens + prose_usage.input_tokens,
                          output_tokens=usage.output_tokens + prose_usage.output_tokens,
                          cost_usd=usage.cost_usd + prose_usage.cost_usd)
            if answer is None:
                stop = "error"
    except BaseException as e:      # a bug, not agent behaviour: record it truthfully, then let it surface
        stop, error = "error", f"{type(e).__name__}: {e}"
        raise
    finally:
        conn.close()
        traj.log("end", stop_reason=stop, answer=json.loads(answer.model_dump_json()) if answer else None,
                 steps=step, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                 cost_usd=usage.cost_usd, latency_ms=int((time.monotonic() - started) * 1000), error=error)
        traj.close()

    return AgentResult(answer=answer, stop_reason=stop, steps=step, usage=usage, trajectory_path=traj.path)


def _write(question: str, claims: Claims, traj: _Trajectory, client: LLMClient, settings: Settings, run_id: str,
           model: ModelRef | None, agent_ref: ModelRef) -> tuple[FinalAnswer | None, Usage, str | None]:
    """The prose writer's one call, logged as a `prose` event. Returns (the answer, its usage, an error).
    With no writer model configured it uses the agent's, so `--model` and the comparison move both."""
    ref = model or (None if settings.llm.fields.get(PROSE_FIELD) else agent_ref)
    used = client.model_for(PROSE_FIELD, ref)
    version = f"agent_prose-{settings.prompts['agent_prose']}"
    try:
        res = write_prose(question, claims, client=client, settings=settings, run_id=run_id, model=ref)
    except (LLMProviderError, LLMOutputInvalid) as e:
        error = f"prose writer: {e}"
        traj.log("prose", call_id=None, prompt_version=version, provider=used.provider, model=used.model, text=None,
                 input_tokens=0, output_tokens=0, cost_usd=0.0, latency_ms=0, error=error)
        return None, Usage(input_tokens=0, output_tokens=0, cost_usd=0.0), error
    traj.log("prose", call_id=res.call_id, prompt_version=version, provider=used.provider, model=used.model,
             text=res.output.answer, input_tokens=res.usage.input_tokens, output_tokens=res.usage.output_tokens,
             cost_usd=res.usage.cost_usd, latency_ms=res.latency_ms, error=None)
    answer = FinalAnswer.model_validate({**claims.model_dump(), "answer": res.output.answer})
    return answer, res.usage, None


def _handle(call: ToolCall, step: int, traj: _Trajectory, conn: Any, settings: Settings,
            has_data: bool, last: bool = False) -> tuple[str, bool, Claims | None]:
    """Run one tool call. Returns (what the model sees, whether it's an error, the claims if this ended the loop)."""

    def refuse(kind: str, message: str) -> tuple[str, bool, None]:
        traj.loop_error(step, call.id, kind, message)
        return f"ERROR ({kind}): {message}", True, None

    if call.name == "final_answer":
        if not has_data:
            return refuse("no_query", "run at least one query before answering.")
        try:
            claims = Claims.model_validate(call.arguments)
        except ValidationError as e:
            return refuse("invalid_answer", str(e))
        return "", False, claims       # ends the loop; its arguments are in model_call, the answer in end

    if call.name == "run_sql" and last:     # D-114: tools stay fixed, so the last step's rule is enforced here
        return refuse("last_step", "only final_answer is allowed on the last step.")
    if call.name != "run_sql":
        return refuse("unknown_tool", f"there is no tool named {call.name!r}; use run_sql or final_answer.")
    query = call.arguments.get("query")
    if not isinstance(query, str):
        return refuse("invalid_arguments", "run_sql takes one argument, query, a string.")

    result = run_sql(query, conn, timeout_s=settings.sql.timeout_s, max_rows=settings.sql.max_rows)
    traj.tool_result(step, call.id, result)
    return result.as_message(), not result.ok, None
