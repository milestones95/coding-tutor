"""The `final_answer` tool, its claims block, and the run's answer (architecture §17.5, §17.9; D-077, D-088, D-108).

The agent ends a run by calling `final_answer` with the claims: structured counts, verdicts and themes the M6
graders check against reference SQL. It no longer writes the prose (D-108): after the loop a separate call,
the prose writer, turns the question and the claims into the text the user reads. The run's result,
`FinalAnswer`, is that prose plus the claims. Rates are never claimed, only counts, so the grader computes
rates itself and rounding can't fail a right answer.

Every model here forbids unknown keys, and `failure_types` is a fixed five-field object rather than a
dict: OpenAI's strict mode can't express a dict, so it would have forced the counts to `{}` (D-088).
"""

import copy
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from tutor.llm.messages import ToolSpec
from tutor.models import AlgorithmLabel

# D-079: every failure type, plus over_time. `none` is not a failure and `unknown` has no verdict.
FailureKey = Literal["wrong_approach", "implementation_bug", "too_slow", "did_not_finish", "over_time"]


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FailureCounts(_Model):
    """A topic's failed and over-time sessions in the lookback, by type. All five always present."""

    wrong_approach: int = Field(ge=0)
    implementation_bug: int = Field(ge=0)
    too_slow: int = Field(ge=0)
    did_not_finish: int = Field(ge=0)
    over_time: int = Field(ge=0)          # passed, but over the time target


class TopicClaim(_Model):
    label: AlgorithmLabel
    verdict: Literal["strength", "struggle", "needs_more_reps", "not_practiced"] | None = None
    problems: int                     # scorable problems counted in the lookback
    solved: int                       # of those, cold attempt passed (any time)
    passed_in_time: int               # of those, passed within target
    median_min: float | None = None   # for time questions


class ProblemClaim(_Model):
    slug: str
    last_seen: date                   # attempted_date_local of the latest session


def _not_blank(value: str) -> str:
    """None means "not given"; a string that is present must say something."""
    if not value.strip():
        raise ValueError("must not be blank; give null when there is nothing to say")
    return value


def _not_code(value: str) -> str:
    """`what_was_needed` names a technique, never code (D-117 (5); the eval plan rules out an expected approach
    with code). A deliberately simple static check: no code fence and no line break. Multi-line code can't get
    through; a one-line snippet can, and the answer judge covers what this can't."""
    if "```" in value or "\n" in value or "\r" in value:
        raise ValueError("name a technique in one line of words, not code (no code fence, no line break)")
    return value


WhyText = Annotated[str, AfterValidator(_not_blank)]
Technique = Annotated[str, AfterValidator(_not_blank), AfterValidator(_not_code)]


# A mistake that repeats across ≥ 2 sessions, and why it happens (D-107, D-117 (5)). The three why fields carry
# the explanation on the fact sheet, so the answer writer can explain the mistake while reading only the question
# and the claims (D-108). Each is optional: answers stored before agent-v6 have none and must still load (rule 7).
# (A comment, not a docstring: a docstring would become a `description` in the tool schema and change what
# agent-v5 is sent; see `final_answer_tool`.)
class Theme(_Model):
    theme: str                        # one short phrase
    session_ids: list[str] = Field(min_length=2)
    what_was_done: WhyText | None = None      # the technique or step the cited sessions used
    what_was_needed: Technique | None = None  # the technique the problem needed: words, never code
    breaks_on: WhyText | None = None          # the kind of input the mistake breaks on


class GapClaim(_Model):
    label: AlgorithmLabel
    failure_types: FailureCounts      # counts over the topic's sessions in the lookback
    themes: list[Theme] = []          # one topic can hold several themes


class Claims(_Model):
    """What the agent sends to `final_answer`: every fact the answer rests on, and nothing else."""

    lookback_days: int | None         # None = all time
    topics: list[TopicClaim] = []     # in ranked order for ranking questions
    problems: list[ProblemClaim] = [] # oldest first for "not seen" questions
    gaps: list[GapClaim] = []


class FinalAnswer(Claims):
    """The run's answer: the agent's claims plus the prose the writer wrote from them (§17.9)."""

    answer: str                       # prose shown to the user


class ProseOutput(_Model):
    """The prose writer's structured output."""

    answer: str


WHY_FIELDS = ("what_was_done", "what_was_needed", "breaks_on")
WHY_FROM_AGENT_VERSION = 6     # the first agent prompt that asks for the why fields (T-090, D-118)

FINAL_ANSWER = ToolSpec(
    name="final_answer",
    description="Finish the run: the claims your answer rests on (topics, problems, gaps and their themes).",
    parameters=Claims.model_json_schema(),
)


def _without_why(schema: dict) -> dict:
    """The claims schema as it was before T-090: `Theme` offers only `theme` and `session_ids`."""
    out = copy.deepcopy(schema)
    theme = out["$defs"]["Theme"]
    theme["properties"] = {k: v for k, v in theme["properties"].items() if k not in WHY_FIELDS}
    return out


# What agent-v1 … v5 were measured with: byte-identical to the pre-T-090 tool, so a pinned v5 run is the same
# configuration it was at T-083 (rule 7). `Claims` still parses the call either way.
FINAL_ANSWER_NO_WHY = FINAL_ANSWER.model_copy(update={"parameters": _without_why(FINAL_ANSWER.parameters)})


def final_answer_tool(agent_version: str) -> ToolSpec:
    """The `final_answer` tool the agent is offered at this agent prompt version (`v5`, `v6`, ...): the why
    fields only from agent-v6 on (D-118). The tool a prompt version sees is part of that version."""
    number = int(agent_version.removeprefix("v"))
    return FINAL_ANSWER if number >= WHY_FROM_AGENT_VERSION else FINAL_ANSWER_NO_WHY
