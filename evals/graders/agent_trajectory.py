"""`trajectory` grader for the agent suite (T-066; architecture §9.1, §17.5, §17.7; D-083, D-089, D-100). Tester-owned.

Reads the run's own trajectory log, never the answer, and scores how the agent got there. One grade per rule, each
1 or 0, and `trajectory.pass` when every rule that applies passes:

    trajectory.queried_first   the agent never tried to answer before a query returned data (no `no_query` refusal)
    trajectory.recovered       only when a query failed: an OK query came after the last failure
    trajectory.no_repeat       no query that ran repeats an earlier one (whitespace, case and trailing `;` ignored;
                               a failed query run again counts)
    trajectory.no_nudge        the agent never had to be told to finish
    trajectory.no_loop_error   no refused call: several in one step, an unknown tool, bad arguments, a malformed answer
    trajectory.not_capped      the run didn't hit the step cap
    trajectory.pass            all of the above that apply

A run that ended `error` (the provider failed) gets no grade: that isn't the agent's behaviour (D-100).
"""

import json
from pathlib import Path

from evals.graders.base import Grade, GradeContext

SQL_ERRORS = {"sql_error", "not_allowed", "timeout", "empty_query"}
LOOP_ERRORS = {"one_call_per_step", "unknown_tool", "invalid_arguments", "invalid_answer"}
RULES = ("queried_first", "recovered", "no_repeat", "no_nudge", "no_loop_error", "not_capped")


def normalise(query: str) -> str:
    return " ".join(query.split()).rstrip(";").strip().lower()


class AgentTrajectory:
    name = "trajectory"
    version = "v1"
    kind = "trajectory"

    def grade(self, case, output: dict, ctx: GradeContext) -> list[Grade]:
        if ctx.trajectory_path is None:
            raise ValueError("the trajectory grader needs the run's trajectory_path")
        events = [json.loads(line) for line in Path(ctx.trajectory_path).read_text().splitlines() if line.strip()]
        end = next((e for e in reversed(events) if e.get("type") == "end"), None)
        if end is None or end.get("stop_reason") == "error":
            return []

        errors = [(i, (e.get("error") or {}).get("type")) for i, e in enumerate(events)
                  if e.get("type") == "tool_result" and not e.get("ok")]
        ok_results = [i for i, e in enumerate(events) if e.get("type") == "tool_result" and e.get("ok")]
        sql_failures = [i for i, kind in errors if kind in SQL_ERRORS]

        ran = []                      # the queries that ran: each step's first call, when it is run_sql (D-083)
        for e in events:
            if e.get("type") == "model_call" and e.get("tool_calls"):
                first = e["tool_calls"][0]
                q = (first.get("arguments") or {}).get("query")
                if first.get("name") == "run_sql" and isinstance(q, str):
                    ran.append(q)
        seen: set[str] = set()
        repeats = []
        for q in ran:
            n = normalise(q)
            if n in seen:
                repeats.append(q)
            seen.add(n)

        loop = [kind for _, kind in errors if kind in LOOP_ERRORS]
        nudges = sum(e.get("type") == "nudge" for e in events)
        result: dict[str, tuple[bool, str | None]] = {
            "queried_first": (not any(k == "no_query" for _, k in errors), "answered before any query returned data"),
            "no_repeat": (not repeats, f"repeated: {[' '.join(q.split())[:80] for q in repeats]}"),
            "no_nudge": (nudges == 0, f"{nudges} nudge(s)"),
            "no_loop_error": (not loop, f"refused: {loop}"),
            "not_capped": (end.get("stop_reason") != "step_cap", "hit the step cap"),
        }
        if sql_failures:
            result["recovered"] = (any(i > sql_failures[-1] for i in ok_results),
                                   "no OK query after the last failed one")

        grades = [Grade(metric=f"trajectory.{r}", value=1.0 if result[r][0] else 0.0,
                        detail=None if result[r][0] else result[r][1]) for r in RULES if r in result]
        failed = [r for r in RULES if r in result and not result[r][0]]
        grades.append(Grade(metric="trajectory.pass", value=0.0 if failed else 1.0,
                            detail=f"failed: {failed}" if failed else None))
        return grades
