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
