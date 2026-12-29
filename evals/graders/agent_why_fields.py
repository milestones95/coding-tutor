"""`why_fields` grader for the agent suite (T-088; the human's call 2026-12-13, T-088 notes; D-117 (5), D-118).
Tester-owned, deterministic.

    why_fields.filled   display name "why fields filled": the share of the fact sheet's repeated mistakes (themes)
                        with all three of `what_was_done`, `what_was_needed` and `breaks_on` filled.

Filled means a string with something other than whitespace in it; null, a missing key and a blank string are not
filled. No answer, or no repeated mistake on the fact sheet: no grade (N/A). In Phase 4 it shows whether the agent
isn't filling the fields or the answer writer isn't using them. It checks presence only: whether a field is true
to its cited sessions is the answer judge's job (D-118 (2), (5)).
"""

from evals.graders.base import Grade, GradeContext

WHY_FIELDS = ("what_was_done", "what_was_needed", "breaks_on")


def filled(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def missing_fields(theme: dict) -> list[str]:
    return [f for f in WHY_FIELDS if not filled(theme.get(f))]


class AgentWhyFields:
    name = "why_fields"
    version = "v1"
    kind = "deterministic"

    def grade(self, case, output: dict, ctx: GradeContext) -> list[Grade]:
        answer = (output or {}).get("answer")
        if answer is None:
            return []
        themes = [(g.get("label"), t) for g in answer.get("gaps") or [] for t in g.get("themes") or []]
        if not themes:
            return []
        short = [(label, t.get("theme"), missing_fields(t)) for label, t in themes]
        short = [s for s in short if s[2]]
        detail = "; ".join(f"{label}: {name!r} lacks {', '.join(m)}" for label, name, m in short) or None
        return [Grade(metric="why_fields.filled", value=(len(themes) - len(short)) / len(themes), detail=detail)]
