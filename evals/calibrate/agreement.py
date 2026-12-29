"""Judge-vs-human agreement (eval plan "Checking the judge"; rule 8; D-062). Tester-owned, deterministic.

Agreement is measured item by item: every (summary, item) pair the human graded counts once, and
an item the human marked not applicable (None) is skipped. Two numbers sit beside it, because a
calibration set where most items are met flatters a judge that always says yes:
  - `always_yes`: the agreement a judge answering "met" to everything would get;
  - `misses_caught`: of the items the human marked not met, how many the judge also marked not met.
"""


def agreement(human: list[dict], judge: list[dict]) -> dict:
    if len(human) != len(judge):
        raise ValueError("human and judge grade lists differ in length")
    pairs = [(h[i], j[i]) for h, j in zip(human, judge, strict=True) for i in h if h[i] is not None]
    if not pairs:
        raise ValueError("no graded items")
    agree = sum(h == j for h, j in pairs)
    misses = [(h, j) for h, j in pairs if h is False]
    return {"agreement": agree / len(pairs), "n": len(pairs),
            "always_yes": sum(h is True for h, _ in pairs) / len(pairs),
            "misses_caught": (sum(j is False for _, j in misses), len(misses))}


def by_item(human: list[dict], judge: list[dict]) -> dict[str, tuple[int, int]]:
    out: dict[str, list[int]] = {}
    for h, j in zip(human, judge, strict=True):
        for i, v in h.items():
            if v is not None:
                a = out.setdefault(i, [0, 0])
                a[0] += v == j[i]
                a[1] += 1
    return {i: (a, n) for i, (a, n) in out.items()}


def per_item(human: list[dict], judge: list[dict]) -> dict[str, dict]:
    """Agreement and misses caught for each item on its own (T-068: the answer judge is measured per grade).
    An item the human left as None (not applicable) is skipped; one the human graded must have a judge verdict."""
    if len(human) != len(judge):
        raise ValueError("human and judge grade lists differ in length")
    out: dict[str, dict] = {}
    for h, j in zip(human, judge, strict=True):
        for i, v in h.items():
            if v is None:
                continue
            if j.get(i) is None:
                raise ValueError(f"the judge gave no {i} verdict where the human graded one")
            a = out.setdefault(i, {"agree": 0, "n": 0, "caught": 0, "misses": 0})
            a["agree"] += v == j[i]
            a["n"] += 1
            if v is False:
                a["misses"] += 1
                a["caught"] += j[i] is False
    return {i: {"agreement": a["agree"] / a["n"], "n": a["n"], "misses_caught": (a["caught"], a["misses"])}
            for i, a in out.items()}


def passes(per: dict[str, dict], *, at: float = 0.85, caught: float = 0.80) -> bool:
    """The answer judge's pass rule (D-102): every grade agrees with the human on >= 85% of items AND catches
    >= 80% of the items the human failed. A grade with no human fails can't show it catches any, so it fails."""
    return bool(per) and all(p["agreement"] >= at and p["misses_caught"][1] > 0
                             and p["misses_caught"][0] / p["misses_caught"][1] >= caught for p in per.values())


# ---------------------------------------------------------------------------------------------- rubric-v1 (T-086)
# Judge v3 grades each answer with pass/fail checks and 0–3 scores (D-117 (3); evals/graders/agent_answer_rubric.md).
# A record, the human's and the judge's alike, is {"checks": {name: bool|None}, "scores": {name: 0..3|None},
# "reasons": {name: str}} (labelling guide §6). The names come from the records, not from this file.
#
# N/A rule (the human's decision, 2026-12-13, T-086): N/A (None) on BOTH sides is left out of n. N/A on ONE side
# counts as a disagreement, either way round: it is in n and counts against agreement, exact and within 1, and
# where the human failed a check or scored <= 1 and the judge said N/A, it is a miss (not caught). Otherwise a
# judge could dodge hard answers by calling them N/A. One-sided N/As are also counted (`na_human_only`,
# `na_judge_only`) and listed in `na_mismatches`; `disagreements` lists the items both sides graded differently.

LOW = 1                 # "caught": the human scored <= LOW and the judge did too
SCORE_LEVELS = (0, 1, 2, 3)


def _check_value(v, where: str):
    if v is not None and not isinstance(v, bool):
        raise ValueError(f"{where}: a check is true, false or null, got {v!r}")
    return v


def _score_value(v, where: str):
    if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v not in SCORE_LEVELS):
        raise ValueError(f"{where}: a score is 0, 1, 2, 3 or null, got {v!r}")
    return v


def _pairs(kind: str, human: list[dict], judge: list[dict], ids: list[str] | None, valid):
    """Line up every item's grades of one kind ("checks" or "scores"): {name: [(id, h, j, judge reason)]},
    plus the N/A counts. Both sides must grade the same names; a name missing on one side is an error."""
    if len(human) != len(judge):
        raise ValueError("human and judge record lists differ in length")
    ids = ids if ids is not None else [str(i) for i in range(len(human))]
    if len(ids) != len(human):
        raise ValueError("ids and records differ in length")
    out: dict[str, list] = {}
    na: dict[str, dict] = {}
    for item, h, j in zip(ids, human, judge, strict=True):
        hg, jg = h.get(kind) or {}, j.get(kind) or {}
        if set(hg) != set(jg):
            raise ValueError(f"{item}: human and judge {kind} differ: {sorted(set(hg) ^ set(jg))}")
        reasons = j.get("reasons") or {}
        for name in hg:
            hv, jv = valid(hg[name], f"{item} human {name}"), valid(jg[name], f"{item} judge {name}")
            out.setdefault(name, [])
            m = na.setdefault(name, {"na_human_only": 0, "na_judge_only": 0, "na_mismatches": []})
            if hv is None and jv is None:
                continue
            if hv is None or jv is None:
                m["na_human_only" if hv is None else "na_judge_only"] += 1
                m["na_mismatches"].append({"item": item, "criterion": name, "human": hv, "judge": jv,
                                           "judge_reason": reasons.get(name)})
            out[name].append((item, hv, jv, reasons.get(name)))
    return out, na


def check_agreement(human: list[dict], judge: list[dict], ids: list[str] | None = None) -> dict[str, dict]:
    """Per check: agreement, n, misses_caught (judge fails among the human's fails), each disagreement and the N/A
    counts. The shape `passes` reads, so the checks keep D-102's bar. A one-sided N/A is in n and never agrees;
    a human fail the judge called N/A is a miss not caught (module note above)."""
    pairs, na = _pairs("checks", human, judge, ids, _check_value)
    out = {}
    for name, ps in pairs.items():
        n = len(ps)
        misses = [p for p in ps if p[1] is False]
        out[name] = {"agreement": sum(h == j for _, h, j, _ in ps) / n if n else None, "n": n,
                     "misses_caught": (sum(j is False for _, _, j, _ in misses), len(misses)),
                     "disagreements": [{"item": i, "criterion": name, "human": h, "judge": j, "judge_reason": r}
                                       for i, h, j, r in ps if h != j and h is not None and j is not None],
                     **na[name]}
    return out


def score_agreement(human: list[dict], judge: list[dict], ids: list[str] | None = None) -> dict[str, dict]:
    """Per 0–3 score:
      exact, within_1     share of items where |human - judge| is 0, and is <= 1;
      caught (c, m)       of the m items the human scored <= 1, the c the judge also scored <= 1;
      constant            exact agreement of a judge always giving the human's most common score (`most_common`;
                          the lowest score wins a tie, the share is the same either way);
      disagreements       every item both sides scored, differently, with the judge's reason;
    plus n, `human_counts` and the N/A counts. A one-sided N/A is in n and is never exact, never within 1 and
    never caught (module note above); the constant judge never matches an item the human left N/A."""
    pairs, na = _pairs("scores", human, judge, ids, _score_value)
    out = {}
    for name, ps in pairs.items():
        n = len(ps)
        both = [p for p in ps if p[1] is not None and p[2] is not None]
        counts = {s: sum(h == s for _, h, _, _ in ps) for s in SCORE_LEVELS}
        most = max(SCORE_LEVELS, key=lambda s: (counts[s], -s)) if any(counts.values()) else None
        low = [p for p in ps if p[1] is not None and p[1] <= LOW]
        out[name] = {"n": n,
                     "exact": sum(h == j for _, h, j, _ in both) / n if n else None,
                     "within_1": sum(abs(h - j) <= 1 for _, h, j, _ in both) / n if n else None,
                     "caught": (sum(j is not None and j <= LOW for _, _, j, _ in low), len(low)),
                     "most_common": most,
                     "constant": (counts[most] if most is not None else 0) / n if n else None,
                     "human_counts": counts,
                     "disagreements": [{"item": i, "criterion": name, "human": h, "judge": j, "judge_reason": r}
                                       for i, h, j, r in both if h != j],
                     **na[name]}
    return out


def score_passes(p: dict, *, exact: float = 0.70, within: float = 0.90, caught: float = 0.80) -> bool:
    """D-117 (8) for one score: >= 70% exact, >= 90% within 1, >= 80% of the human's <= 1 scores caught, and exact
    strictly above the constant-judge baseline. A score with n = 0, or with no human score <= 1 to catch, can't
    show it passes, so it fails."""
    c, m = p["caught"]
    return bool(p["n"] > 0 and m > 0 and p["exact"] >= exact and p["within_1"] >= within and c / m >= caught
                and p["exact"] > p["constant"])


def check_passes(p: dict, *, at: float = 0.85, caught: float = 0.80) -> bool:
    """D-119 for one gate: >= 85% agreement and >= 80% of the human's fails caught. D-122 (the human, 2026-12-29):
    a gate with no human fail in the set is judged on agreement alone here; its catch check moves to the
    planted-error test (D-112), and `catch_deferred` lists it so the deferral is never silent."""
    c, m = p["misses_caught"]
    return bool(p["n"] > 0 and p["agreement"] >= at and (m == 0 or c / m >= caught))


def catch_deferred(checks: dict[str, dict]) -> list[str]:
    """Gates whose catch check D-122 moves to the planted-error test: no human fail in this set."""
    return [name for name, p in checks.items() if p["misses_caught"][1] == 0]


def rubric_passes(checks: dict[str, dict], scores: dict[str, dict]) -> bool:
    """One run passes when every check clears `check_passes` and every score clears `score_passes`; a run with
    no checks, no scores, or a grade with n = 0 fails."""
    ok_checks = bool(checks) and all(check_passes(p) for p in checks.values())
    return bool(ok_checks and scores and all(score_passes(p) for p in scores.values()))


def rubric_agreement(human: list[dict], judge: list[dict], ids: list[str] | None = None) -> dict:
    """One calibration run on rubric records: {"checks": per check, "scores": per score, "passes": bool}.
    `passes` covers this run only; D-117 (8) needs it on 3 of 3 runs, which the caller checks."""
    checks = check_agreement(human, judge, ids)
    scores = score_agreement(human, judge, ids)
    return {"checks": checks, "scores": scores, "passes": rubric_passes(checks, scores),
            "catch_deferred": catch_deferred(checks)}


def report_lines(res: dict) -> list[str]:
    """Plain-text lines for a `rubric_agreement` result: one per check and score, then every disagreement and
    N/A mismatch with the judge's reason."""
    lines = []
    for name, p in res["checks"].items():
        c, m = p["misses_caught"]
        ag = "-" if p["agreement"] is None else f"{p['agreement']:.2f}"
        lines.append(f"  check {name}: agreement {ag} (n={p['n']}), fails caught {c}/{m}, "
                     f"N/A only human {p['na_human_only']}, only judge {p['na_judge_only']}")
    for name, p in res["scores"].items():
        c, m = p["caught"]
        if p["n"]:
            lines.append(f"  score {name}: exact {p['exact']:.2f}, within 1 {p['within_1']:.2f} (n={p['n']}), "
                         f"<=1 caught {c}/{m}, constant judge ({p['most_common']}) {p['constant']:.2f}, "
                         f"N/A only human {p['na_human_only']}, only judge {p['na_judge_only']}")
        else:
            lines.append(f"  score {name}: n=0, N/A only human {p['na_human_only']}, only judge {p['na_judge_only']}")
    for part in ("checks", "scores"):
        for p in res[part].values():
            for d in p["disagreements"] + p["na_mismatches"]:
                lines.append(f"    {d['item']} {d['criterion']}: human {d['human']}, judge {d['judge']} "
                             f"({d['judge_reason'] or 'no reason given'})")
    return lines
