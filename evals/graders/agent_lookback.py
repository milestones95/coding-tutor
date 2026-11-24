"""`lookback` grader for the agent suite (T-064; architecture §17.3, §17.7). Tester-owned, deterministic.

The answer must state the window the question asked for: the case's `expected_lookback_days` (60 when the question
names none, `None` for all time). Exact match only; a run with no answer scores 0.
"""

from evals.graders.base import Grade, GradeContext


class AgentLookback:
    name = "lookback"
    version = "v1"
    kind = "deterministic"

    def grade(self, case, output: dict, ctx: GradeContext) -> list[Grade]:
        want = case.expected["expected_lookback_days"]
        answer = (output or {}).get("answer")
        if answer is None:
            return [Grade(metric="lookback.exact", value=0.0, detail="no answer")]
        got = answer.get("lookback_days")
        return [Grade(metric="lookback.exact", value=1.0 if got == want else 0.0,
                      detail=None if got == want else f"used {got}, asked {want}")]
