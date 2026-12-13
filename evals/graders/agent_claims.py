"""`claims` grader for the agent suite (T-064; architecture §17.7; D-091, D-093, D-096). Tester-owned, deterministic.

Compares the `FinalAnswer` claims block with the case's frozen `reference_result`, and checks every claimed item
against the fixture itself. One grade per metric that applies to the case's `check`; a metric that doesn't apply
is left out, so it never lifts an average. A run with no answer scores 0 on every metric that applies.

    claims.precision       claimed items that are true ÷ claimed items, over the topics, problems and gaps blocks.
                           An item is true when every number, verdict and date it claims matches the fixture for
                           the case's window (an extra but true item is fine, D-096), except that ranking and
                           problem-list answers must name only reference items ("two best" answered with three
                           is wrong).
    claims.recall          reference items the answer claims ÷ reference items. For `gaps`, the required topics
                           are those with a planted theme that recurs (≥ 2 of its sessions) inside the window,
                           read from evals/fixtures/themes.json; none required → no recall grade.
    claims.counts_exact    of the reference items claimed, those whose counts equal the reference (problems /
                           solved / passed_in_time, the five failure counts, or median minutes to one decimal).
                           A median is over the counted problems in the window that were solved (D-097).
    claims.verdicts_exact  of the reference items claimed, those whose verdict equals the reference; a missing
                           verdict is wrong.
    claims.ranked_right    "ranked right" (T-087, D-117 (4); the computable half of the rubric's `worst_first`).
                           Applies only when the case carries a severity ranking: a `topic_ranking` reference
                           (D-075: rate ascending, or median descending; ties at the cutoff included), or an
                           `expected.ranking_reference` block on any other case. Passes (1.0) when the answer's
                           topics hold a top-ranked reference item and the reference items it claims never go
                           backwards in rank; tied items may come in either order. A dropped top item scores 0,
                           even when the rest are in order (the rubric's worst case); a missed lower item is
                           recall's job. An item outside the reference is precision's job.
    claims.order           problem-list answers only (T-087: the date order, which is not a severity ranking,
                           keeps this name so its history lines up): the reference items claimed appear in
                           reference order; items tied in the reference may come in either order.

An optional `expected.ranking_reference` (T-087) has the shape of `topics_reference`: `reference_sql` plus a
frozen `reference_result` with `label`, `problems` and `passed_in_time` columns, rows in D-075 rank order.

A judgment case may carry a second reference, `expected.topics_reference` (D-109, T-074): the topics a right
answer must claim, with the verdict the fixture computes. It adds two metrics (only for those cases):

    claims.topic_recall           reference topics claimed in `topics` ÷ reference topics.
    claims.topic_verdicts_exact   reference topics claimed with the reference verdict ÷ reference topics.

A wrong claimed verdict or count already fails claims.precision for every case; these two add what precision
can't: that the answer states the conclusion at all.
"""

import json
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from evals.build.build_agent_cases import LATEST, LATEST_ALL_TIME, gaps, topic_counts
from evals.graders.base import Grade, GradeContext

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "evals" / "fixtures" / "progress.db"
THEMES = REPO / "evals" / "fixtures" / "themes.json"
STRICT = {"topic_ranking", "problem_list"}      # answers must name only reference items
FAILURE_KEYS = ("wrong_approach", "implementation_bug", "too_slow", "did_not_finish", "over_time")
COUNT_KEYS = ("problems", "solved", "passed_in_time")


def _medians(latest: str) -> str:
    """Median minutes over each topic's counted problems in the window that were solved (D-097)."""
    return f"""WITH {latest},
t AS (SELECT pt.label, c.time_to_finish_min AS m
      FROM latest c JOIN problem_topics pt ON pt.slug = c.slug WHERE c.solved = 1),
o AS (SELECT label, m, ROW_NUMBER() OVER (PARTITION BY label ORDER BY m) AS rn,
             COUNT(*) OVER (PARTITION BY label) AS n FROM t)
SELECT label, ROUND(AVG(m), 1) FROM o WHERE rn IN ((n + 1) / 2, (n + 2) / 2) GROUP BY label"""


class _Truth:
    """What the fixture says for one window: every label's counts, verdict, median and gap counts; every
    problem's last session. The same SQL the reference queries use (evals/build/build_agent_cases.py)."""

    def __init__(self, today: str, lookback: int | None):
        params = {"today": today, "lookback_days": lookback}
        latest = LATEST if lookback is not None else LATEST_ALL_TIME
        con = sqlite3.connect(f"file:{FIXTURE}?mode=ro", uri=True)
        try:
            self.topics = {r[0]: {"verdict": r[1], "problems": r[2], "solved": r[3], "passed_in_time": r[4]}
                           for r in con.execute(topic_counts("1 = 1", latest=latest), params)}
            self.medians = dict(con.execute(_medians(latest), params).fetchall())
            self.gaps = {r[0]: dict(zip(FAILURE_KEYS, r[1:]))
                         for r in con.execute(gaps("1 = 1", all_time=lookback is None), params)}
            self.last_seen = dict(con.execute(
                "SELECT slug, MAX(attempted_date_local) FROM sessions WHERE attempted_date_local <= :today "
                "GROUP BY slug", params).fetchall())
            self.recurring = self._recurring(con, today, lookback)
        finally:
            con.close()

    @staticmethod
    def _recurring(con: sqlite3.Connection, today: str, lookback: int | None) -> set[str]:
        """Labels of planted themes with ≥ 2 sessions inside the window (D-076's "keeps happening")."""
        dates: dict[str, str] = {}
        seen: dict[str, int] = {}
        for slug, day in con.execute("SELECT slug, attempted_date_local FROM sessions "
                                     "ORDER BY slug, attempted_at_utc, session_id"):
            seen[slug] = seen.get(slug, 0) + 1
            dates[f"{slug}#{seen[slug]}"] = day     # the key texts.json and themes.json use (T-057)
        start = None
        if lookback is not None:
            start = con.execute("SELECT date(:today, '-' || :n || ' days')", {"today": today, "n": lookback}).fetchone()[0]
        out = set()
        for theme in json.loads(THEMES.read_text())["themes"].values():
            inside = [k for k in theme["sessions"] if dates[k] <= today and (start is None or dates[k] >= start)]
            if len(inside) >= 2:
                out.add(theme["label"])
        return out

    def topic_true(self, t: dict) -> bool:
        truth = self.topics.get(t.get("label"))
        if truth is None or any(t.get(k) != truth[k] for k in COUNT_KEYS):
            return False
        if t.get("verdict") is not None and t["verdict"] != truth["verdict"]:
            return False
        if t.get("median_min") is not None and not _same_minutes(t["median_min"], self.medians.get(t["label"])):
            return False
        return True

    def problem_true(self, p: dict) -> bool:
        return self.last_seen.get(p.get("slug")) == str(p.get("last_seen"))

    def gap_true(self, g: dict) -> bool:
        truth = self.gaps.get(g.get("label"))
        claimed = g.get("failure_types") or {}
        return truth is not None and all(claimed.get(k) == truth[k] for k in FAILURE_KEYS)


def _tenths(x: float) -> Decimal:
    """`x` to one decimal, half away from zero, as SQLite's ROUND does for the references (T-071). Python's
    round() goes half to even (14.25 -> 14.2) and would fail a median the reference rounds to 14.3. repr()
    gives the shortest decimal that reads back as `x`, so 14.25 is 14.25 and not its binary neighbour."""
    return Decimal(repr(float(x))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _same_minutes(claimed, reference) -> bool:
    return (reference is not None and isinstance(claimed, (int, float)) and not isinstance(claimed, bool)
            and _tenths(claimed) == _tenths(reference))


def _ratio(hits: int, n: int) -> float:
    return hits / n


class AgentClaims:
    name = "claims"
    version = "v4"                  # T-087: claims.ranked_right (ranking cases, drop-the-top fails; + ranking_reference),
                                    # claims.order kept for problem lists only. v3 T-074: + topics_reference; T-071: rounding
    kind = "deterministic"

    def grade(self, case, output: dict, ctx: GradeContext) -> list[Grade]:
        e = case.expected
        check = e["check"]
        ref = e["reference_result"]
        cols = ref["columns"]
        ref_rows = [dict(zip(cols, r)) for r in ref["rows"]]
        params = e["reference_params"]
        truth = _Truth(params["today"], params["lookback_days"])
        key = "slug" if check == "problem_list" else "label"
        ref_by_key = {r[key]: r for r in ref_rows}
        block = {"problem_list": "problems", "gaps": "gaps"}.get(check, "topics")

        required = list(ref_by_key)
        if check == "gaps":
            required = [k for k in required if k in truth.recurring]
        # a metric applies when a perfect answer would earn it: a gap question with nothing recurring has no
        # gap counts to get right
        applies = {"precision": True, "recall": bool(required),
                   "counts_exact": (check == "gaps" and bool(required))
                                   or any(c in cols for c in COUNT_KEYS + ("median_min",)),
                   "verdicts_exact": "verdict" in cols, "order": check == "problem_list"}
        ranking = _ranking_rows(e, check, ref_rows)
        applies["ranked_right"] = bool(ranking and ranking[0])    # an empty ranking has no order to get right

        topics_ref = e.get("topics_reference")
        if topics_ref:
            applies["topic_recall"] = applies["topic_verdicts_exact"] = True

        answer = (output or {}).get("answer")
        if answer is None:     # step cap or error: nothing answered
            return [Grade(metric=f"claims.{m}", value=0.0, detail="no answer") for m, ok in applies.items() if ok]

        grades: list[Grade] = []
        claimed = {"topics": answer.get("topics") or [], "problems": answer.get("problems") or [],
                   "gaps": answer.get("gaps") or []}

        # precision: every claimed item, in every block, against the fixture
        checks = {"topics": truth.topic_true, "problems": truth.problem_true, "gaps": truth.gap_true}
        items = [(b, it) for b in ("topics", "problems", "gaps") for it in claimed[b]]
        if items:
            def ok(b: str, it: dict) -> bool:
                if b == block and check in STRICT and it.get(key) not in ref_by_key:
                    return False
                return checks[b](it)
            false = [it.get("label") or it.get("slug") for b, it in items if not ok(b, it)]
            grades.append(Grade(metric="claims.precision", value=_ratio(len(items) - len(false), len(items)),
                                detail=f"not true or not asked: {false}" if false else None))

        mine = {it.get(key): it for it in claimed[block]}
        if applies["recall"]:
            missing = [k for k in required if k not in mine]
            grades.append(Grade(metric="claims.recall", value=_ratio(len(required) - len(missing), len(required)),
                                detail=f"missing: {missing}" if missing else None))

        matched = [k for k in ref_by_key if k in mine]
        if applies["counts_exact"] and matched:
            def counts_ok(k: str) -> bool:
                r, it = ref_by_key[k], mine[k]
                if check == "gaps":
                    return all((it.get("failure_types") or {}).get(f) == r[f] for f in FAILURE_KEYS)
                if "median_min" in cols:
                    return _same_minutes(it.get("median_min"), r["median_min"])
                return all(it.get(c) == r[c] for c in COUNT_KEYS if c in cols)
            wrong = [k for k in matched if not counts_ok(k)]
            grades.append(Grade(metric="claims.counts_exact", value=_ratio(len(matched) - len(wrong), len(matched)),
                                detail=f"wrong counts: {wrong}" if wrong else None))

        if applies["verdicts_exact"] and matched:
            wrong = [k for k in matched if mine[k].get("verdict") != ref_by_key[k]["verdict"]]
            grades.append(Grade(metric="claims.verdicts_exact", value=_ratio(len(matched) - len(wrong), len(matched)),
                                detail=f"wrong verdicts: {wrong}" if wrong else None))

        if applies["order"] and matched:       # problem lists: date order, unchanged since v1
            group = _tie_groups(ref_rows, key, cols)
            seq = [group[it.get(key)] for it in claimed[block] if it.get(key) in group]
            in_order = all(a <= b for a, b in zip(seq, seq[1:]))
            grades.append(Grade(metric="claims.order", value=1.0 if in_order else 0.0,
                                detail=None if in_order else f"claimed order {[it.get(key) for it in claimed[block]]}"))

        if ranking and applies["ranked_right"]:      # T-087: ranked right
            rank_rows, rank_cols = ranking
            group = _tie_groups(rank_rows, "label", rank_cols)
            order = [t.get("label") for t in claimed["topics"]]
            seq = [group[k] for k in order if k in group]
            top = [r["label"] for r in rank_rows if group[r["label"]] == 0]
            if 0 not in seq:
                value, detail = 0.0, f"top item missing: {top}; claimed {order}"
            elif any(a > b for a, b in zip(seq, seq[1:])):
                value, detail = 0.0, f"claimed order {order}"
            else:
                value, detail = 1.0, None
            grades.append(Grade(metric="claims.ranked_right", value=value, detail=detail))

        if topics_ref:      # D-109: the computable conclusion, checked against the second reference
            rcols = topics_ref["reference_result"]["columns"]
            want = {r["label"]: r for r in (dict(zip(rcols, row)) for row in topics_ref["reference_result"]["rows"])}
            said = {t.get("label"): t for t in claimed["topics"]}
            got = [k for k in want if k in said]
            missing = [k for k in want if k not in said]
            grades.append(Grade(metric="claims.topic_recall", value=_ratio(len(got), len(want)),
                                detail=f"missing: {missing}" if missing else None))
            wrong = [k for k in want if k not in said or said[k].get("verdict") != want[k]["verdict"]]
            grades.append(Grade(metric="claims.topic_verdicts_exact", value=_ratio(len(want) - len(wrong), len(want)),
                                detail=f"wrong or missing verdict: {wrong}" if wrong else None))
        return grades


def _ranking_rows(e: dict, check: str, ref_rows: list[dict]) -> tuple[list[dict], list[str]] | None:
    """The severity ranking "ranked right" grades against, or None when the case has none (T-087)."""
    rr = e.get("ranking_reference")
    if rr:
        rcols = rr["reference_result"]["columns"]
        return [dict(zip(rcols, row)) for row in rr["reference_result"]["rows"]], rcols
    if check == "topic_ranking":
        return ref_rows, e["reference_result"]["columns"]
    return None


def _tie_groups(rows: list[dict], key: str, cols: list[str]) -> dict:
    """Reference position → tie group: rows with equal rate (or median, or last_seen) share a group."""
    def tie(r: dict):
        if "passed_in_time" in cols:
            return r["passed_in_time"] / r["problems"] if r["problems"] else None
        if "median_min" in cols:
            return r["median_min"]
        return r.get("last_seen")
    out, g, prev = {}, -1, object()
    for r in rows:
        t = tie(r)
        if t != prev:
            g, prev = g + 1, t
        out[r[key]] = g
    return out
