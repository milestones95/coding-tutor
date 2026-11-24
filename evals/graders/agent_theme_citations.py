"""`theme_citations` grader for the agent suite (T-065; architecture §17.7; D-076, D-099). Tester-owned, deterministic.

Every theme in the answer's `gaps` must rest on sessions that really show a problem in that topic, inside the
window the question asked for (the case's `reference_params`: today and its lookback; null = all time).

A cited session qualifies when it
    exists in the fixture,
    is in the gap's topic (`problem_topics`),
    is inside the window, and
    failed with a failure type, or passed over its difficulty's time target (`over_time`). Retries count.
A theme is valid when every cited session qualifies and there are at least two distinct ones.

    theme_citations.valid   valid themes ÷ themes. No answer, or an answer with no themes: no grade (D-099).
"""

import sqlite3
from pathlib import Path

from evals.graders.base import Grade, GradeContext

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "evals" / "fixtures" / "progress.db"
MIN_CITED = 2
FAILURE_TYPES = ("wrong_approach", "implementation_bug", "too_slow", "did_not_finish")

SESSIONS = f"""SELECT s.session_id, s.attempted_date_local, pt.label,
       (a.failure_type IN {FAILURE_TYPES} OR (s.status = 'passed' AND s.time_to_finish_min > t.target_min))
FROM sessions s JOIN session_analysis a ON a.session_id = s.session_id
JOIN problems p ON p.slug = s.slug JOIN time_targets t ON t.difficulty = p.difficulty
JOIN problem_topics pt ON pt.slug = s.slug"""


def _sessions() -> dict[str, dict]:
    con = sqlite3.connect(f"file:{FIXTURE}?mode=ro", uri=True)
    try:
        out: dict[str, dict] = {}
        for sid, day, label, qualifies in con.execute(SESSIONS):
            s = out.setdefault(sid, {"date": day, "labels": set(), "qualifies": bool(qualifies)})
            s["labels"].add(label)
        return out
    finally:
        con.close()


def _window_start(today: str, lookback: int | None) -> str | None:
    if lookback is None:
        return None
    con = sqlite3.connect(":memory:")
    try:
        return con.execute("SELECT date(?, '-' || ? || ' days')", (today, lookback)).fetchone()[0]
    finally:
        con.close()


class AgentThemeCitations:
    name = "theme_citations"
    version = "v1"
    kind = "deterministic"

    def grade(self, case, output: dict, ctx: GradeContext) -> list[Grade]:
        answer = (output or {}).get("answer")
        if answer is None:
            return []
        themes = [(g.get("label"), t) for g in answer.get("gaps") or [] for t in g.get("themes") or []]
        if not themes:
            return []

        params = case.expected["reference_params"]
        today, start = params["today"], _window_start(params["today"], params["lookback_days"])
        sessions = _sessions()

        def problem(label: str, sid: str) -> str | None:
            s = sessions.get(sid)
            if s is None:
                return "no such session"
            if label not in s["labels"]:
                return "not in the topic"
            if s["date"] > today or (start is not None and s["date"] < start):
                return "outside the window"
            if not s["qualifies"]:
                return "passed in time"
            return None

        invalid = []
        for label, t in themes:
            cited = list(dict.fromkeys(t.get("session_ids") or []))
            bad = [(sid, why) for sid in cited if (why := problem(label, sid))]
            if bad or len(cited) < MIN_CITED:
                invalid.append(f"{label} / {t.get('theme')!r}: "
                               + (", ".join(f"{sid} {why}" for sid, why in bad) or f"{len(cited)} distinct session"))
        valid = len(themes) - len(invalid)
        return [Grade(metric="theme_citations.valid", value=valid / len(themes),
                      detail="; ".join(invalid) if invalid else None)]
