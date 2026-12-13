"""`grounding` grader for the agent suite (T-065; architecture §9.1, §17.7; D-099). Tester-owned, deterministic.

Every number the answer states must come from somewhere the agent actually had. The numbers checked are every
distinct number in the prose (`answer`) and in the claims: topic counts and medians, problem dates, gap failure
counts and `lookback_days`. Digits inside identifiers (session ids, slugs like `4sum`) are not numbers.

A number is grounded when it is
    a value in the rows of an `ok` tool result in the trajectory; the answer may round it (37.35 → "37.4", or
        "37"), never the reverse ("37.35" from 37.4);
    the row count of an `ok` tool result ("8 topics" from 8 rows; "0 sessions" from an empty result);
    a percentage derivable from claimed counts (passed in time ÷ problems, solved ÷ problems, passed in time ÷
        solved), at the precision written;
    a number the agent was given: the question's own numbers; the definitions' numbers (`scoring_rules` and
        `time_targets` values, the pass rate also as a percentage); today; the start date of the question's window.

    grounding.grounded   grounded ÷ distinct numbers. No answer, or no numbers: no grade (D-099).
"""

import json
import re
import sqlite3
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

from evals.graders.base import Grade, GradeContext

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "evals" / "fixtures" / "progress.db"

# A date, or a number with an optional %, standing alone: not glued to a word, an id or another number.
NUMBER = re.compile(r"(?<![\w.])(?<!\w-)(\d{4}-\d{2}-\d{2}|\d+(?:\.\d+)?)(%?)(?![\w%]|\.\d|-\d)")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
FAILURE_KEYS = ("wrong_approach", "implementation_bug", "too_slow", "did_not_finish", "over_time")


def numbers_in(text: str) -> list[str]:
    """The numbers a reader sees in `text`, as written: '2026-10-02', '37.4', '80%'."""
    return [m.group(1) + m.group(2) for m in NUMBER.finditer(text or "")]


def _is_date(tok: str) -> bool:
    return bool(DATE.match(tok)) and len(tok) == 10


def _dec(x) -> Decimal | None:
    try:
        return Decimal(str(x))
    except InvalidOperation:
        return None


def _rounds_to(value: Decimal, written: Decimal) -> bool:
    """`value` written at `written`'s precision gives `written` (half up)."""
    exp = written.as_tuple().exponent
    places = -exp if isinstance(exp, int) and exp < 0 else 0
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP) == written


class _Sources:
    """Everything a number may come from: result values and row counts, rates, and what the agent was given."""

    def __init__(self) -> None:
        self.values: set[Decimal] = set()
        self.dates: set[str] = set()
        self.rates: set[Decimal] = set()     # percentages

    def add(self, v) -> None:
        if isinstance(v, bool) or v is None:
            return
        if isinstance(v, (int, float)):
            self.values.add(Decimal(str(v)))
        elif isinstance(v, str):
            s = v.strip()
            if DATE.match(s):
                self.dates.add(s[:10])
            elif (d := _dec(s)) is not None and d.is_finite():
                self.values.add(d)

    def grounds(self, tok: str) -> bool:
        if _is_date(tok):
            return tok in self.dates
        pct = tok.endswith("%")
        written = Decimal(tok.rstrip("%"))
        if any(_rounds_to(v, written) for v in self.values):
            return True
        if pct and (any(_rounds_to(v * 100, written) for v in self.values if v <= 1)
                    or any(_rounds_to(r, written) for r in self.rates)):
            return True
        return False


def _given(sources: _Sources, case) -> None:
    params = case.expected["reference_params"]
    today, lookback = params["today"], params["lookback_days"]
    sources.dates.add(today)
    con = sqlite3.connect(f"file:{FIXTURE}?mode=ro", uri=True)
    try:
        for (v,) in con.execute("SELECT value FROM scoring_rules UNION ALL SELECT target_min FROM time_targets"):
            sources.add(v)
        rate = con.execute("SELECT value FROM scoring_rules WHERE key = 'strength_pass_rate'").fetchone()
        if rate:
            sources.rates.add(Decimal(str(rate[0])) * 100)
        if lookback is not None:
            sources.dates.add(con.execute("SELECT date(?, '-' || ? || ' days')", (today, lookback)).fetchone()[0])
    finally:
        con.close()
    for tok in numbers_in(case.question):
        if _is_date(tok):
            sources.dates.add(tok)
        else:
            sources.add(tok.rstrip("%"))


def _from_trajectory(sources: _Sources, path: Path | None) -> None:
    if path is None or not Path(path).is_file():
        return
    for line in Path(path).read_text().splitlines():
        e = json.loads(line)
        if e.get("type") != "tool_result" or not e.get("ok"):
            continue
        sources.add(e.get("row_count", len(e.get("rows") or [])))
        for row in e.get("rows") or []:
            for v in row:
                sources.add(v)


def claimed_numbers(answer: dict) -> list[str]:
    """Every number in the prose and the claims block, as written."""
    toks = numbers_in(answer.get("answer") or "")
    if answer.get("lookback_days") is not None:
        toks.append(str(answer["lookback_days"]))
    for t in answer.get("topics") or []:
        toks += [str(t[k]) for k in ("problems", "solved", "passed_in_time") if t.get(k) is not None]
        if t.get("median_min") is not None:
            toks.append(str(t["median_min"]))
    toks += [str(p["last_seen"]) for p in answer.get("problems") or [] if p.get("last_seen") is not None]
    for g in answer.get("gaps") or []:
        ft = g.get("failure_types") or {}
        toks += [str(ft[k]) for k in FAILURE_KEYS if ft.get(k) is not None]
    return list(dict.fromkeys(toks))


class AgentGrounding:
    name = "grounding"
    version = "v1"
    kind = "deterministic"

    def grade(self, case, output: dict, ctx: GradeContext) -> list[Grade]:
        answer = (output or {}).get("answer")
        if answer is None:
            return []
        toks = claimed_numbers(answer)
        if not toks:
            return []
        sources = _Sources()
        _given(sources, case)
        _from_trajectory(sources, ctx.trajectory_path)
        for t in answer.get("topics") or []:
            p, s, i = t.get("problems"), t.get("solved"), t.get("passed_in_time")
            for num, den in ((i, p), (s, p), (i, s)):
                if isinstance(num, int) and isinstance(den, int) and den:
                    sources.rates.add(Decimal(num) * 100 / Decimal(den))
        ungrounded = [t for t in toks if not sources.grounds(t)]
        return [Grade(metric="grounding.grounded", value=(len(toks) - len(ungrounded)) / len(toks),
                      detail=f"ungrounded: {ungrounded}" if ungrounded else None)]
