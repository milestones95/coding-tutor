"""Answer judge for the agent suite (T-067; architecture §17.7 `answer_judge`; rule 8; D-101). Tester-owned.

An `llm_judge` grader: one structured call per answered run through `ctx.client`, with
`prompts/judges/agent_answer/vN.md`. Three checks code can't make:

    answer_judge.themes     every theme names a mistake its cited sessions really show (only when there are themes)
    answer_judge.findings   every expected finding present, every forbidden one absent (only when the case has any)
    answer_judge.prose      every statement about the person's data is in the claims block (strict)

The judge rules on each theme and each finding with a reason; (a) and (b) are all or nothing (D-101). A run with
no answer gets no call and no grade. The judge is sent the question, the answer, its claims, the cited sessions'
`failure_explanation` and `timeline_summary` from the fixture, and the findings' text: never the reference SQL or
result, the case's notes or tags, or a finding's source. Uncalibrated until T-068.
"""

import json
import sqlite3
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from evals.graders.base import Grade, GradeContext

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "evals" / "fixtures" / "progress.db"


class ThemeVerdict(BaseModel):
    id: str                      # T1, T2, … in the order the answer lists them
    reason: str = Field(min_length=1)
    matches: bool


class FindingVerdict(BaseModel):
    id: str                      # E1, … expected; F1, … forbidden
    reason: str = Field(min_length=1)
    present: bool


class ProseVerdict(BaseModel):
    reason: str = Field(min_length=1)
    met: bool


class AgentAnswerJudgeOutput(BaseModel):
    themes: list[ThemeVerdict]
    findings: list[FindingVerdict]
    prose: ProseVerdict


SESSION = """SELECT s.slug, s.attempted_date_local, s.status, a.failure_type, s.time_to_finish_min, t.target_min,
       a.failure_explanation, a.timeline_summary
FROM sessions s JOIN session_analysis a ON a.session_id = s.session_id
JOIN problems p ON p.slug = s.slug JOIN time_targets t ON t.difficulty = p.difficulty
WHERE s.session_id = ?"""


def _outcome(status: str, failure_type: str | None, minutes: float, target: float) -> str:
    if status == "passed":
        return f"passed in {minutes:g} min ({'over' if minutes > target else 'within'} the {target:g}-min target)"
    return f"{status} ({failure_type}) after {minutes:g} min"


def themes_text(answer: dict) -> tuple[str, list[str]]:
    """Each theme with its cited sessions, as the judge reads them; and the theme ids in order."""
    con = sqlite3.connect(f"file:{FIXTURE}?mode=ro", uri=True)
    try:
        blocks: list[str] = []
        ids: list[str] = []
        for g in answer.get("gaps") or []:
            for t in g.get("themes") or []:
                tid = f"T{len(ids) + 1}"
                ids.append(tid)
                lines = [f"{tid}. Topic {g.get('label')}: \"{t.get('theme')}\""]
                for sid in dict.fromkeys(t.get("session_ids") or []):
                    row = con.execute(SESSION, (sid,)).fetchone()
                    if row is None:
                        lines.append(f"   - session {sid}: not in the database")
                        continue
                    slug, day, status, ft, mins, target, expl, summary = row
                    lines.append(f"   - {slug}, {day}, {_outcome(status, ft, mins, target)}\n"
                                 f"     failure explanation: {expl or '(none: the session passed)'}\n"
                                 f"     timeline summary: {summary or '(none)'}")
                blocks.append("\n".join(lines))
        return ("\n\n".join(blocks) if blocks else "(no themes)"), ids
    finally:
        con.close()


def findings_text(case: Any, findings: dict | None) -> tuple[str, str, dict[str, str]]:
    """The expected and forbidden findings' text, labelled E1… and F1…; and label → finding id."""
    e = case.expected
    wanted = list(e.get("expected_findings") or []), list(e.get("forbidden_findings") or [])
    if (wanted[0] or wanted[1]) and findings is None:
        raise ValueError("the answer judge needs ctx.findings for a case with findings")
    known: dict = findings or {}
    labels: dict[str, str] = {}
    out = []
    for prefix, ids in zip(("E", "F"), wanted):
        lines = []
        for n, fid in enumerate(ids, 1):
            if fid not in known:
                raise ValueError(f"finding {fid} is not in this split's findings")
            labels[f"{prefix}{n}"] = fid
            lines.append(f"{prefix}{n}. {known[fid]['text']}")      # the text only, never the source
        out.append("\n".join(lines) or "(none)")
    return out[0], out[1], labels


def variables(case: Any, answer: dict, findings: dict | None) -> tuple[dict[str, str], list[str], dict[str, str]]:
    themes, theme_ids = themes_text(answer)
    expected, forbidden, labels = findings_text(case, findings)
    claims = {k: answer.get(k) for k in ("lookback_days", "topics", "problems", "gaps")}
    return ({"question": case.question, "answer": answer.get("answer") or "", "claims": json.dumps(claims, indent=1),
             "themes": themes, "expected_findings": expected, "forbidden_findings": forbidden},
            theme_ids, labels)


def score(out: AgentAnswerJudgeOutput, theme_ids: list[str], labels: dict[str, str]) -> list[Grade]:
    """All or nothing per check (D-101); a theme or finding the judge skipped counts against it."""
    grades = []
    if theme_ids:
        got = {v.id: v for v in out.themes}
        bad = [t for t in theme_ids if t not in got or not got[t].matches]
        grades.append(Grade(metric="answer_judge.themes", value=0.0 if bad else 1.0,
                            detail="; ".join(f"{t}: {got[t].reason if t in got else 'no verdict'}" for t in bad) or None))
    if labels:
        got_f = {v.id: v for v in out.findings}
        bad = [lab for lab in labels
               if lab not in got_f or got_f[lab].present != lab.startswith("E")]
        grades.append(Grade(metric="answer_judge.findings", value=0.0 if bad else 1.0,
                            detail="; ".join(f"{labels[lab]}: {got_f[lab].reason if lab in got_f else 'no verdict'}"
                                             for lab in bad) or None))
    grades.append(Grade(metric="answer_judge.prose", value=1.0 if out.prose.met else 0.0,
                        detail=None if out.prose.met else out.prose.reason))
    return grades


class AgentAnswerJudge:
    name, version, kind, field = "agent-answer-judge", "v2", "llm_judge", "agent_answer_judge"

    def __init__(self) -> None:
        self.run_id = "unset"
        self.last_usage: Any = None
        self.last_output: AgentAnswerJudgeOutput | None = None

    def grade(self, case: Any, output: dict, ctx: GradeContext) -> list[Grade]:
        from tutor.prompts import load_prompt

        self.last_usage = None
        answer = (output or {}).get("answer")
        if answer is None:
            return []
        if ctx is None or ctx.client is None:
            raise ValueError("the answer judge needs ctx.client")
        vars_, theme_ids, labels = variables(case, answer, ctx.findings)
        r = ctx.client.structured(field=self.field, prompt=load_prompt("judges/agent_answer", self.version),
                                  variables=vars_, output=AgentAnswerJudgeOutput, run_id=self.run_id)
        self.last_usage, self.last_output = r.usage, r.output
        return score(r.output, theme_ids, labels)
