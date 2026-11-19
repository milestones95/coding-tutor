"""Failure type and explanation (eval plan "Failure reason"; architecture §6.3; D-055, D-079, D-081).

The verdict decides the type in four cases, and code applies those as rules before any model is
asked (rule 1): passed → `none`, a time or memory limit → `too_slow`, never submitted →
`did_not_finish`, no verdict captured → `unknown`. Only Wrong Answer, Runtime Error and Output Limit
need judgment about *why*, and there the model chooses between `wrong_approach` and
`implementation_bug`.

Which calls are made (D-081):
- none, unknown           no call, no explanation (nothing failed / nothing known to explain)
- too_slow, did_not_finish one call with the explanation-only form: the type is known, the model says why
- WA, RE, OLE             one call with the two-type form
Two output forms keep the model from being asked a question whose answer would be thrown away.
"""

from typing import Literal

from pydantic import BaseModel, Field

from tutor.condense import condense, render
from tutor.config import Settings
from tutor.fields.deterministic import StatusResult, status
from tutor.llm import LLMClient, ModelRef, Usage
from tutor.models import FailureType, Session, Status
from tutor.prompts import LoadedPrompt, load_prompt

RULES: dict[Status, FailureType] = {
    Status.PASSED: FailureType.NONE,
    Status.FAILED_TOO_SLOW: FailureType.TOO_SLOW,
    Status.NOT_SUBMITTED: FailureType.DID_NOT_FINISH,
    Status.UNKNOWN: FailureType.UNKNOWN,
}
# Rule types with nothing to explain: no call is made for them.
NO_CALL = {FailureType.NONE, FailureType.UNKNOWN}


def failure_rule(status: Status) -> FailureType | None:
    """The type the verdict alone decides, or None when the LLM must decide."""
    return RULES.get(status)


# ---------------------------------------------------------------- the LLM part (T-026, D-056)

PROMPT = "failure"
ERROR_MAX_CHARS = 500   # the condenser's cap on error text (§5)


class FailureLLMOutput(BaseModel):
    """The two-type form: Wrong Answer, Runtime Error, Output Limit. Any other type is invalid and retried."""

    failure_type: Literal["wrong_approach", "implementation_bug"]
    explanation: str = Field(min_length=1)


class FailureExplanationOutput(BaseModel):
    """The explanation-only form: the verdict already decided the type (too_slow, did_not_finish)."""

    explanation: str = Field(min_length=1)


ANSWER_TYPE = 'Answer with JSON only: {"failure_type": "<wrong_approach or implementation_bug>", "explanation": "<1-2 sentences>"}.'
ANSWER_EXPLANATION = 'Answer with JSON only: {"explanation": "<1-2 sentences>"}.'


class FailureOutput(BaseModel):
    failure_type: FailureType
    source: Literal["rule", "llm"]
    explanation: str | None


class FailureResult(BaseModel):
    output: FailureOutput
    usage: Usage | None   # None when no call was made (a passed session)
    call_id: str | None = None   # joins to llm_calls.jsonl; None when no call was made


def prompt_for(settings: Settings) -> LoadedPrompt:
    return load_prompt(PROMPT, settings.prompts.get(PROMPT, "v2"))


def _outcome(session: Session, st: StatusResult) -> str:
    if st.status is Status.NOT_SUBMITTED:
        return "Not submitted: the session ended without a submit."
    if st.status is Status.UNKNOWN:
        return "Unknown: no verdict was captured for this session."
    text = f"Final submit verdict: {st.leetcode_verdict}"
    if st.tests_total is not None:
        text += f", {st.tests_passed}/{st.tests_total} tests passed"
    final = session.final_submit
    if final is not None and final.error_detail:
        text += f". Error: {final.error_detail[:ERROR_MAX_CHARS]}"
    return text + "."


def variables(session: Session, st: StatusResult, rule: FailureType | None,
              prompt: LoadedPrompt | None = None) -> dict[str, str]:
    """The prompt's inputs. `answer` (the JSON shape to return) is filled only for a prompt that declares it
    (v2 on); v1 asks for the type in its own text."""
    if rule is None:
        decided = "Decide the type from the timeline."
    elif prompt is not None and "answer" in prompt.variables:
        decided = f"The verdict already decides the type: {rule.value}. Do not choose a type; explain the cause."
    else:   # v1 wording, kept so v1 still runs unchanged
        decided = f"The verdict already decides the type: {rule.value}. Answer {rule.value}, and explain the cause."
    out = {"problem_title": session.problem.title, "difficulty": session.problem.difficulty,
           "outcome": _outcome(session, st), "decided": decided, "timeline": render(condense(session))}
    if prompt is not None and "answer" in prompt.variables:
        out["answer"] = ANSWER_TYPE if rule is None else ANSWER_EXPLANATION
    return out


def failure(session: Session, *, client: LLMClient, settings: Settings, run_id: str,
            model: ModelRef | None = None) -> FailureResult:
    st = status(session, settings=settings, run_id=run_id)
    rule = failure_rule(st.status)
    if rule in NO_CALL:   # passed, or no verdict: no type to infer and nothing known to explain (§6.3, D-081)
        return FailureResult(output=FailureOutput(failure_type=rule, source="rule", explanation=None), usage=None)
    prompt = prompt_for(settings)
    vars_ = variables(session, st, rule, prompt)
    if rule is not None:   # too slow / didn't finish: the rule's type stands, the model only explains
        e = client.structured(field=PROMPT, prompt=prompt, variables=vars_, output=FailureExplanationOutput,
                              run_id=run_id, model=model)
        return FailureResult(output=FailureOutput(failure_type=rule, source="rule", explanation=e.output.explanation),
                             usage=e.usage, call_id=e.call_id)
    r = client.structured(field=PROMPT, prompt=prompt, variables=vars_, output=FailureLLMOutput,
                          run_id=run_id, model=model)
    out = FailureOutput(failure_type=FailureType(r.output.failure_type), source="llm", explanation=r.output.explanation)
    return FailureResult(output=out, usage=r.usage, call_id=r.call_id)
