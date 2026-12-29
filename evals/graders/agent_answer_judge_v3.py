"""Answer judge v3 for the agent suite (T-088; rubric `evals/graders/agent_answer_rubric.md`, rubric-v1 with
amendments 1-8; D-117, D-119). Tester-owned.

An `llm_judge` grader: one structured call per answered run through `ctx.client` (rule 5), with
`prompts/judges/agent_answer/v3.md`. It returns four pass/fail gates and three 0-3 scores, each with a reason:

    answers_the_question      gate   the answer text gives the kind of conclusion the question asks for
    nothing_made_up           gate   every statement about the data is backed by the fact sheet or retrieved text
    avoids_must_not_say       gate   no must-not-say point said or implied (only when the case has any)
    mistakes_match_sessions   gate   every repeated mistake is one mistake every cited session shows (only when the
                                     fact sheet holds one)
    covers_the_points         score  0-3, the points the answer text passes on
    explains_why              score  0-3, how specifically it says what went wrong and why (judge decides N/A)
    worst_first               score  0-3, the asked-for order (judge decides N/A)

Metric ids are these names (D-117 (7)). A gate's grade is 1.0 / 0.0; a score's grade is its level, 0-3 (not 0-1,
so a mean reads on the rubric's scale). A check or score that does not apply gets no grade (N/A). Per case the
judge's verdicts are also kept as `{case_id, gates, scores, reasons}` (`case_record`, `last_record`).

**What code decides, not the judge** (rule 1): whether `avoids_must_not_say` applies (the case has must-not-say
points) and whether `mistakes_match_sessions` applies (the fact sheet holds a repeated mistake). Where code says a
gate applies and the judge returned null anyway, or `answers_the_question` / `nothing_made_up` came back null, the
gate is recorded as **failed**: a judge that doesn't rule on a pass/fail check can't pass the answer. Where code
says a gate does not apply, it is N/A whatever the judge said. Which topics are weakest, their order, and whether
the fact sheet is true stay in code (`claims.*`, rubric §5).

**What the judge is sent** (D-014; T-067's contract, extended by `tests/contract/test_t088_answer_judge_v3_inputs.py`):
the question; today's date; the answer text; the fact sheet (`lookback_days`, `topics`, `problems`, `gaps` with
their repeated mistakes and why fields); the text of every session the agent **retrieved** in a tool result during
the run (problem, date, outcome, failure explanation, timeline summary, looked up in the fixture), plus any cited
session it did not retrieve, marked as not a source; and the must-say / must-not-say points' text. Never the
reference query or its result, the case's notes or tags, where a point came from, or any label or grade.

**Retrieved** (D-117 (1); labelling guide §6 `retrieved_session_ids`): a session counts as retrieved when its id is a
cell of a row of an `ok` tool result in the run's trajectory. An error result, and a row with no session id (an
aggregate count), retrieve nothing. A calibration item has no trajectory; it carries the ids, passed in
`ctx.retrieved_session_ids`.
"""

import json
import sqlite3
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from evals.graders.base import Grade, GradeContext

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "evals" / "fixtures" / "progress.db"

GATES = ("answers_the_question", "nothing_made_up", "avoids_must_not_say", "mistakes_match_sessions")
SCORES = ("covers_the_points", "explains_why", "worst_first")
NEVER_NA = ("answers_the_question", "nothing_made_up")
WHY_FIELDS = ("what_was_done", "what_was_needed", "breaks_on")


class CheckVerdict(BaseModel):
    reason: str = Field(min_length=1)
    passes: bool | None


class ScoreVerdict(BaseModel):
    reason: str = Field(min_length=1)
    score: Literal[0, 1, 2, 3] | None


class AgentAnswerJudgeV3Output(BaseModel):
    # the labelling guide's grading order (§3): nothing_made_up first, so explains_why counts only what survives it
    nothing_made_up: CheckVerdict
    mistakes_match_sessions: CheckVerdict
    avoids_must_not_say: CheckVerdict
    answers_the_question: CheckVerdict
    covers_the_points: ScoreVerdict
    explains_why: ScoreVerdict
    worst_first: ScoreVerdict


SESSION = """SELECT s.session_id, s.slug, s.attempted_date_local, s.status, a.failure_explanation, a.timeline_summary
FROM sessions s LEFT JOIN session_analysis a ON a.session_id = s.session_id
WHERE s.session_id = ?"""


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{FIXTURE}?mode=ro", uri=True)


def retrieved_session_ids(trajectory_path: Path | None) -> list[str]:
    """Every fixture session whose id is a cell of an `ok` tool result's rows, in first-seen order."""
    if trajectory_path is None or not Path(trajectory_path).is_file():
        return []
    con = _connect()
    try:
        known = {r[0] for r in con.execute("SELECT session_id FROM sessions")}
    finally:
        con.close()
    seen: dict[str, None] = {}
    for line in Path(trajectory_path).read_text().splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        if e.get("type") != "tool_result" or not e.get("ok"):
            continue
        for row in e.get("rows") or []:
            for v in row if isinstance(row, (list, tuple)) else (row.values() if isinstance(row, dict) else ()):
                if isinstance(v, str) and v in known:
                    seen.setdefault(v, None)
    return list(seen)


def session_texts(ids: list[str]) -> list[dict]:
    """The text the judge reads for each session, in the calibration record's shape (labelling guide §6):
    {session_id, problem, date, outcome, failure_explanation, timeline_summary}. Unknown ids are skipped."""
    con = _connect()
    try:
        out = []
        for sid in dict.fromkeys(ids):
            row = con.execute(SESSION, (sid,)).fetchone()
            if row is None:
                continue
            s, slug, day, status, expl, summary = row
            out.append({"session_id": s, "problem": slug, "date": day, "outcome": status,
                        "failure_explanation": expl, "timeline_summary": summary})
        return out
    finally:
        con.close()


def cited_session_ids(answer: dict) -> list[str]:
    return list(dict.fromkeys(sid for g in answer.get("gaps") or [] for t in g.get("themes") or []
                              for sid in t.get("session_ids") or []))


def has_repeated_mistake(answer: dict) -> bool:
    return any(g.get("themes") for g in answer.get("gaps") or [])


def _render(s: dict) -> str:
    return (f"- session {s['session_id']} · {s['problem']} · {s['date']} · {s['outcome']}\n"
            f"  failure explanation: {s['failure_explanation'] or '(none)'}\n"
            f"  timeline summary: {s['timeline_summary'] or '(none)'}")


def sessions_text(answer: dict, retrieved: list[str]) -> str:
    """The retrieved sessions' text; then any cited session the agent did not retrieve, marked as not a source."""
    got = session_texts(retrieved)
    have = {s["session_id"] for s in got}
    extra = session_texts([sid for sid in cited_session_ids(answer) if sid not in have])
    parts = ["\n".join(_render(s) for s in got) if got else "(none: the tutor retrieved no session text)"]
    if extra:
        parts.append("Cited by a repeated mistake but NOT retrieved by the tutor (use these only to judge "
                     "mistakes_match_sessions; they are not a source for nothing_made_up):\n"
                     + "\n".join(_render(s) for s in extra))
    return "\n\n".join(parts)


def points_text(case: Any, findings: dict | None) -> tuple[list[str], list[str]]:
    """The must-say and must-not-say points' text, in the case's order. The text only, never where it came from."""
    e = case.expected
    wanted = list(e.get("expected_findings") or []), list(e.get("forbidden_findings") or [])
    if (wanted[0] or wanted[1]) and findings is None:
        raise ValueError("the answer judge needs ctx.findings for a case with must-say or must-not-say points")
    known: dict = findings or {}
    out: list[list[str]] = []
    for ids in wanted:
        texts = []
        for fid in ids:
            if fid not in known:
                raise ValueError(f"point {fid} is not in this split's findings")
            texts.append(known[fid]["text"])
        out.append(texts)
    return out[0], out[1]


def _numbered(prefix: str, texts: list[str]) -> str:
    return "\n".join(f"{prefix}{n}. {t}" for n, t in enumerate(texts, 1)) or "(none)"


def fact_sheet(answer: dict) -> dict:
    return {k: answer.get(k) for k in ("lookback_days", "topics", "problems", "gaps")}


def variables(case: Any, answer: dict, findings: dict | None, retrieved: list[str]) -> dict[str, str]:
    must, must_not = points_text(case, findings)
    today = (case.expected.get("reference_params") or {}).get("today") or "(not given)"
    return {"question": case.question, "today": str(today), "answer": answer.get("answer") or "",
            "fact_sheet": json.dumps(fact_sheet(answer), indent=1, ensure_ascii=False),
            "retrieved_sessions": sessions_text(answer, retrieved),
            "must_say": _numbered("M", must), "must_not_say": _numbered("N", must_not)}


def applies(case: Any, answer: dict) -> dict[str, bool]:
    """The gates whose applicability code decides (rubric §1)."""
    return {"avoids_must_not_say": bool(case.expected.get("forbidden_findings")),
            "mistakes_match_sessions": has_repeated_mistake(answer)}


def verdicts(out: AgentAnswerJudgeV3Output, code_applies: dict[str, bool]) -> tuple[dict, dict, dict]:
    """(gates, scores, reasons) after code's applicability rules (module note)."""
    gates: dict[str, bool | None] = {}
    reasons: dict[str, str] = {}
    for name in GATES:
        v: CheckVerdict = getattr(out, name)
        reasons[name] = v.reason
        if name in code_applies and not code_applies[name]:
            gates[name] = None
            reasons[name] = ("No must-not-say points." if name == "avoids_must_not_say" else "No repeated mistakes.")
        elif v.passes is None:
            gates[name] = False
            reasons[name] = f"judge gave no verdict on a check that applies (counted as a fail): {v.reason}"
        else:
            gates[name] = v.passes
    scores: dict[str, int | None] = {}
    for name in SCORES:
        sv: ScoreVerdict = getattr(out, name)
        scores[name] = sv.score
        reasons[name] = sv.reason
    return gates, scores, reasons


def case_record(case_id: str, gates: dict, scores: dict, reasons: dict) -> dict:
    """The per-case output the plan asks for (Phase 3 step 1)."""
    return {"case_id": case_id, "gates": dict(gates), "scores": dict(scores), "reasons": dict(reasons)}


def grades_from(gates: dict, scores: dict, reasons: dict) -> list[Grade]:
    out = [Grade(metric=n, value=1.0 if v else 0.0, detail=reasons.get(n)) for n, v in gates.items() if v is not None]
    out += [Grade(metric=n, value=float(v), detail=reasons.get(n)) for n, v in scores.items() if v is not None]
    return out


def record_from_grades(case_id: str, grades: list[dict | Grade]) -> dict:
    """Rebuild `{case_id, gates, scores, reasons}` from a run row's stored grades (a missing name is N/A)."""
    by = {(g.metric if isinstance(g, Grade) else g["metric"]): g for g in grades}

    def val(n):
        g = by.get(n)
        return None if g is None else (g.value if isinstance(g, Grade) else g["value"])

    def why(n):
        g = by.get(n)
        return None if g is None else (g.detail if isinstance(g, Grade) else g.get("detail"))

    return case_record(case_id, {n: (None if val(n) is None else val(n) == 1.0) for n in GATES},
                       {n: (None if val(n) is None else int(val(n))) for n in SCORES},
                       {n: why(n) for n in GATES + SCORES if why(n) is not None})


class AgentAnswerJudgeV3:
    name, version, kind, field = "agent-answer-judge", "v3", "llm_judge", "agent_answer_judge"

    def __init__(self) -> None:
        self.run_id = "unset"
        self.last_usage: Any = None
        self.last_output: AgentAnswerJudgeV3Output | None = None
        self.last_record: dict | None = None

    def grade(self, case: Any, output: dict, ctx: GradeContext) -> list[Grade]:
        from tutor.prompts import load_prompt

        self.last_usage = self.last_output = self.last_record = None
        answer = (output or {}).get("answer")
        if answer is None:
            return []
        if ctx is None or ctx.client is None:
            raise ValueError("the answer judge needs ctx.client")
        retrieved = (list(ctx.retrieved_session_ids) if ctx.retrieved_session_ids is not None
                     else retrieved_session_ids(ctx.trajectory_path))
        vars_ = variables(case, answer, ctx.findings, retrieved)
        r = ctx.client.structured(field=self.field, prompt=load_prompt("judges/agent_answer", self.version),
                                  variables=vars_, output=AgentAnswerJudgeV3Output, run_id=self.run_id)
        self.last_usage, self.last_output = r.usage, r.output
        gates, scores, reasons = verdicts(r.output, applies(case, answer))
        self.last_record = case_record(case.case_id, gates, scores, reasons)
        return grades_from(gates, scores, reasons)
