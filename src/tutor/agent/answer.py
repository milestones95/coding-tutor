"""The `final_answer` tool and its claims block (architecture §17.5; D-077, D-088).

The agent ends a run by calling `final_answer`. Its arguments are two things at once: the prose the
user reads (`answer`) and structured claims the M6 graders check against reference SQL. Rates are
never claimed, only counts, so the grader computes rates itself and rounding can't fail a right answer.

Every model here forbids unknown keys, and `failure_types` is a fixed five-field object rather than a
dict: OpenAI's strict mode can't express a dict, so it would have forced the counts to `{}` (D-088).
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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


class Theme(_Model):
    theme: str                        # one short phrase
    session_ids: list[str] = Field(min_length=2)


class GapClaim(_Model):
    label: AlgorithmLabel
    failure_types: FailureCounts      # counts over the topic's sessions in the lookback
    themes: list[Theme] = []          # one topic can hold several themes


class FinalAnswer(_Model):
    answer: str                       # prose shown to the user
    lookback_days: int | None         # None = all time
    topics: list[TopicClaim] = []     # in ranked order for ranking questions
    problems: list[ProblemClaim] = [] # oldest first for "not seen" questions
    gaps: list[GapClaim] = []


FINAL_ANSWER = ToolSpec(
    name="final_answer",
    description="Finish the run: the answer to show the user, plus the claims it rests on.",
    parameters=FinalAnswer.model_json_schema(),
)
