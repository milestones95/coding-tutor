"""Display names for agent-suite metric ids (T-088; D-117 (7); `docs/eval-upgrade-plan.md`, "Names used in this
plan"). Tester-owned, deterministic.

Metric ids, file paths and history keep their old names, so old results still compare; reports print the plain
name beside the id. New metrics (judge v3's gates and scores, why fields filled) use the new names as ids.
An id with no entry is printed as itself.
"""

DISPLAY: dict[str, str] = {
    # code checks (old ids, unchanged)
    "claims.precision": "facts correct",
    "claims.recall": "weaknesses found",
    "claims.topic_recall": "weaknesses found",
    "claims.ranked_right": "ranked right",          # T-087
    "claims.order": "date order",                   # T-087 (the human, 2026-12-13)
    "grounding.grounded": "numbers traced",
    "lookback.exact": "time window right",
    "theme_citations.valid": "mistakes cite enough sessions",
    "trajectory.pass": "tool use sound",
    # judge v2 (old ids; replaced by judge v3's gates, D-117 (3))
    "answer_judge.prose": "nothing made up (judge v2)",
    "answer_judge.themes": "mistakes match sessions (judge v2)",
    "answer_judge.findings": "must-say and must-not-say points (judge v2)",
    # judge v3: pass/fail gates
    "answers_the_question": "answers the question",
    "nothing_made_up": "nothing made up",
    "avoids_must_not_say": "avoids must-not-say points",
    "mistakes_match_sessions": "mistakes match sessions",
    # judge v3: 0-3 scores
    "covers_the_points": "covers the points",
    "explains_why": "explains why",
    "worst_first": "worst first",
    # new code check (T-088, the human 2026-12-13)
    "why_fields.filled": "why fields filled",
}


def display(metric: str) -> str:
    return DISPLAY.get(metric, metric)


def label(metric: str) -> str:
    """'facts correct [claims.precision]'; an id with no display name, or whose name is the id, prints once."""
    name = display(metric)
    return metric if name == metric else f"{name} [{metric}]"
