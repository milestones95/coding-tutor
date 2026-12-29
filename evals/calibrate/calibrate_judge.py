"""Run a judge on its calibration set and measure agreement with the human's grades (T-033; rule 8).
Tester-owned. Real LLM calls, through the one client (rule 5); prints the estimated cost first.

    uv run python evals/calibrate/calibrate_judge.py {timeline|failure_explanation|agent_answer} [--version v1]

Reads evals/data/calibration/<judge>/v1.jsonl (dev cases only; the human's grades), runs the judge
on each output (a summary or an explanation) with the case's dev session, and writes
evals/results/calibration/<judge>-<ver>-<run>.json
with the judge's per-item answers and reasons. It never writes evals/calibration.json: the tester
records the number there after reading the result.

agent_answer (T-068): each item is one agent answer (14 copied from a dev run, 6 edited copies, D-102). The
judge gets the dev case and the dev split's findings, as in a run; agreement and misses caught are measured
per grade (themes, findings, prose), and the pass rule needs every grade to pass.

agent_answer --version v3 (T-088; D-117 (8), D-119): reads calibration set v2
(evals/data/calibration/agent_answer/v2.jsonl, rubric-v1 records) unless --set names another. Each item's answer is
judged with its dev case, the dev split's must-say / must-not-say points and the item's `retrieved_session_ids`,
exactly as a run's would be with its trajectory. Before any call it checks that every item's question, points and
retrieved session text are what the dev case, the dev findings and the fixture give now, and refuses (exit 2) if
not: the human graded from those inputs, so the judge must see the same. Agreement per gate and per score comes from
`agreement.rubric_agreement`; the pass bar is D-119's for this one run (3 of 3 runs is the caller's). The result
file keeps, per item, `{item_id, case_id, gates, scores, reasons}` and the human's grades. For a holdout run
(`--set` outside the repo) only aggregates are printed: no item id, reason or disagreement.

Holdout guard (T-086; labelling guide §7): a `--set` outside the repo is the holdout. Then the script refuses
(exit 2, before any call) unless `--out` is outside the repo too, and, when it builds its own LLM client,
unless `paths.logs` (where the client writes every request body) is outside the repo as well. "The repo" is
this checkout and, from a git worktree, the main checkout that holds it.
"""

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))


def main(argv=None, client=None) -> int:
    from evals.calibrate.agreement import agreement, by_item
    from evals.graders import failure_explanation_judge, timeline_judge
    from tutor.condense import condense, render
    from tutor.config import load_settings
    from tutor.evals.cases import load_cases, load_case_session
    from tutor.llm import LLMClient
    from tutor.llm.pricing import DEFAULT_PRICING, price_for
    from tutor.logs import new_run_id

    ap = argparse.ArgumentParser()
    ap.add_argument("judge", choices=["timeline", "failure_explanation", "agent_answer"])
    ap.add_argument("--version", default="v1")
    ap.add_argument("--out", type=Path, default=REPO / "evals/results/calibration")
    ap.add_argument("--set", type=Path, default=None, help="agent_answer: the calibration set (default: v1.jsonl)")
    a = ap.parse_args(argv)
    # Resolve --out and --set once, here, and use these same values for the guard, the read and the write. A
    # literal `~` (zsh and bash don't expand it after `=`) would otherwise be judged as $HOME by the guard but
    # written to <cwd>/~/..., which can be inside the repo (T-086 verifier's finding).
    try:
        a.out = a.out.expanduser().resolve()
        a.set = a.set.expanduser().resolve() if a.set is not None else None
    except (OSError, RuntimeError) as e:             # fail closed: a path we can't resolve can't be guarded
        print(f"refused: couldn't resolve --out or --set to check them ({e}).", file=sys.stderr)
        return 2
    refused = holdout_refusal(a.set, a.out)
    if refused:
        print(refused, file=sys.stderr)
        return 2
    if a.judge == "agent_answer":
        return _agent_answer(a, client)

    # judge → (grader module, judge class, suite its cases come from, output key judged, est. tokens in/out)
    spec = {"timeline": (timeline_judge, timeline_judge.TimelineJudge, "timeline", "summary", 5000, 700),
            "failure_explanation": (failure_explanation_judge, failure_explanation_judge.FailureExplanationJudge,
                                    "failure", "explanation", 4500, 250)}
    mod, cls, suite, key, est_in, est_out = spec[a.judge]
    items = mod.ITEMS
    rows = [json.loads(x) for x in (REPO / f"evals/data/calibration/{a.judge}/v1.jsonl").read_text().splitlines()
            if x.strip()]
    cases = {c.case_id: c for c in load_cases(suite, "dev")}   # dev only: the loader refuses test anyway
    settings = load_settings()
    client = LLMClient(settings)
    judge = cls()
    judge.version = a.version
    judge.run_id = new_run_id()
    ref = client.model_for(judge.field)
    print(f"estimate: {len(rows)} calls, ${len(rows) * price_for(DEFAULT_PRICING, str(ref)).cost(est_in, est_out):.2f}",
          file=sys.stderr)

    human, judged, out, cost = [], [], [], 0.0
    for r in rows:
        case = cases[r["case_id"]]
        timeline = render(condense(load_case_session(case, settings=settings)))
        o = judge.judge(case.expected, timeline, r[key], client=client)
        cost += judge.last_usage.cost_usd if judge.last_usage else 0.0
        human.append(r["human"])
        judged.append({i: getattr(o, i).met for i in items})
        out.append({"item_id": r["item_id"], "human": r["human"], "judge": o.model_dump()})
    res = {"judge": judge.name, "version": a.version, "model": str(ref), "run_id": judge.run_id,
           **agreement(human, judged), "by_item": by_item(human, judged), "cost_usd": round(cost, 4), "items": out}
    dest = a.out / f"{judge.name}-{a.version}-{judge.run_id}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n")
    caught, misses = res["misses_caught"]
    print(f"{judge.name}-{a.version} @ {ref}: agreement {res['agreement']:.2f} (n={res['n']}), "
          f"always-yes would get {res['always_yes']:.2f}, misses caught {caught}/{misses}, "
          f"${res['cost_usd']:.2f} | {dest}")
    for i, (ag, n) in res["by_item"].items():
        print(f"  {i}: {ag}/{n}")
    return 0


def repo_roots(repo: Path = REPO) -> list[Path]:
    """This checkout, plus the main checkout when this one is a git worktree (`.git` is a file naming
    `<main>/.git/worktrees/<name>`)."""
    roots = [repo.resolve()]
    git = repo / ".git"
    if git.is_file():
        text = git.read_text().strip()
        if text.startswith("gitdir:"):
            gd = Path(text.split(":", 1)[1].strip())
            gd = (gd if gd.is_absolute() else repo / gd).resolve()
            if gd.parent.name == "worktrees" and gd.parent.parent.name == ".git":
                roots.append(gd.parent.parent.parent)
    return roots


def where(path: Path, roots: list[Path]) -> str:
    """"inside", "outside" or "unknown" (the guard couldn't check). Never raises OSError.

    Judges the path as Python opens it: no `~` expansion here, so a literal `~` is a folder under the cwd, exactly
    where a write to it lands. `main` expands `~` itself, once, before guarding and writing."""
    try:
        p = path.resolve()
        if any(p.is_relative_to(r) for r in roots):  # same spelling: inside, no need to touch the disk
            return "inside"
        # A different spelling can still be the same folder: APFS (macOS's default) is case- and normalisation-
        # insensitive, and `resolve()` normalises neither, so `.../REPO/x` passes a string check while the write
        # lands in `.../repo/x` (T-086 second verifier's finding). So decide by filesystem identity: from the
        # nearest existing ancestor of the target (its tail may not exist yet), is that folder or any parent the
        # same directory as a repo root?
        # Fail closed (T-086 third verifier's finding): any OSError here (an unsearchable folder makes
        # `exists()` and `stat()` raise on Python 3.13, a repo root may not be stat-able) means we can't show the
        # target is outside, so the answer is "unknown" and the caller refuses. A root we can't check is never
        # skipped: skipping it could let a write into that root through.
        ids = set()
        for r in roots:
            st = os.stat(r)
            ids.add((st.st_dev, st.st_ino))
        q = p
        while not q.exists() and q != q.parent:
            q = q.parent
        for a in (q, *q.parents):
            st = os.stat(a)
            if (st.st_dev, st.st_ino) in ids:
                return "inside"
        return "outside"
    except (OSError, RuntimeError):
        return "unknown"


def inside_repo(path: Path, roots: list[Path] | None = None) -> bool:
    """True when `path` is inside the repo, or when that can't be checked (fail closed: treat it as inside)."""
    return where(path, roots if roots is not None else repo_roots()) != "outside"


def holdout_refusal(set_path: Path | None, out: Path, logs: Path | None = None,
                    roots: list[Path] | None = None) -> str | None:
    """Why a run must not go ahead, or None. Only a label file outside the repo (the holdout) is guarded:
    its results, reasons and request bodies must not land inside the repo (labelling guide §7). Fails closed: a
    set whose place can't be checked is treated as the holdout, and an --out or logs folder that can't be shown
    to be outside the repo is refused."""
    if set_path is None:
        return None
    try:
        roots = roots if roots is not None else repo_roots()
    except (OSError, RuntimeError) as e:
        return f"refused: couldn't find the repo's folders to check the paths against ({e})."
    if where(set_path, roots) == "inside":
        return None
    for path, what, fix in ((out, "results and the judge's reasons", "Pass --out <a folder outside the repo>."),
                            (logs, "request bodies (<paths.logs>/llm_bodies/)",
                             "Set TUTOR__PATHS__LOGS to a folder outside the repo.")):
        if path is None:
            continue
        w = where(path, roots)
        if w == "unknown":
            return (f"refused: couldn't verify that {path} is outside the repo (a folder on the way can't be read, "
                    f"or a repo folder can't be checked), and the holdout's {what} must stay outside it. {fix}")
        if w == "inside":
            return (f"refused: the label file is outside the repo (the holdout), so its {what} must stay outside "
                    f"it too; {path} is inside. {fix}")
    return None


GRADES = ("themes", "findings", "prose")
EST_IN, EST_OUT = 4000, 600      # tokens per answer-judge call: question, answer, claims, cited sessions, findings


def _agent_answer(a, client=None) -> int:
    if a.version not in ("v1", "v2"):          # v3 on: rubric-v1 records (T-088)
        return _agent_answer_rubric(a, client)
    from evals.calibrate.agreement import passes, per_item
    from evals.graders.agent_answer_judge import AgentAnswerJudge
    from evals.graders.base import GradeContext
    from tutor.config import load_settings
    from tutor.evals.cases import load_cases, load_findings
    from tutor.llm import LLMClient
    from tutor.llm.errors import LLMConfigError
    from tutor.llm.pricing import DEFAULT_PRICING, price_for
    from tutor.logs import new_run_id

    path = a.set or REPO / "evals/data/calibration/agent_answer/v1.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    cases = {c.case_id: c for c in load_cases("agent", "dev")}     # dev only: the loader refuses test anyway
    findings = load_findings("dev")                                  # the dev answer key only
    if client is None:
        settings = load_settings()
        refused = holdout_refusal(a.set, a.out, logs=settings.paths.logs)
        if refused:
            print(refused, file=sys.stderr)
            return 2
        client = LLMClient(settings)
    judge = AgentAnswerJudge()
    judge.version = a.version
    judge.run_id = new_run_id()
    m = client.model_for(judge.field)
    ref = f"{m.provider}:{m.model}"
    try:
        est = f"${len(rows) * price_for(DEFAULT_PRICING, ref).cost(EST_IN, EST_OUT):.2f}"
    except LLMConfigError:
        est = f"unknown (no price for {ref})"
    print(f"estimate: {len(rows)} calls, {est}", file=sys.stderr)

    human, judged, out, cost = [], [], [], 0.0
    for r in rows:
        grades = judge.grade(cases[r["case_id"]], {"answer": r["answer"]}, GradeContext(client=client, findings=findings))
        cost += judge.last_usage.cost_usd if judge.last_usage else 0.0
        got = {g.metric.removeprefix("answer_judge."): g.value == 1.0 for g in grades}
        human.append(r["human"])
        judged.append({k: got.get(k) for k in GRADES})
        out.append({"item_id": r["item_id"], "human": r["human"], "judge": judged[-1],
                    "verdicts": judge.last_output.model_dump() if judge.last_output else None})
    per = per_item(human, judged)
    res = {"judge": judge.name, "version": a.version, "model": ref, "run_id": judge.run_id,
           "agreement": min(p["agreement"] for p in per.values()), "by_grade": per, "passes": passes(per),
           "n_items": len(rows), "cost_usd": round(cost, 4), "items": out}
    dest = a.out / f"{judge.name}-{a.version}-{judge.run_id}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n")
    print(f"{judge.name}-{a.version} @ {ref}: {'PASS' if res['passes'] else 'FAIL'} (D-102: each grade >= 0.85 and "
          f">= 80% of misses caught), ${res['cost_usd']:.2f} | {dest}")
    for g, p in per.items():
        c, m = p["misses_caught"]
        print(f"  {g}: agreement {p['agreement']:.2f} (n={p['n']}), misses caught {c}/{m}")
    return 0


EST_IN_V3, EST_OUT_V3 = 7000, 1500   # judge v3: + retrieved session text, 7 reasons


def check_item_inputs(rows: list[dict], cases: dict, findings: dict) -> list[str]:
    """Items whose question, points or retrieved session text differ from what the dev case, the dev findings and
    the fixture give now (or whose case is not a dev case). Empty means the judge sees what the human graded from."""
    from evals.graders.agent_answer_judge_v3 import points_text, session_texts

    bad = []
    for r in rows:
        case = cases.get(r.get("case_id"))
        if case is None:
            bad.append(f"{r.get('item_id')}: {r.get('case_id')} is not a dev case")
            continue
        if "question" in r and r["question"] != case.question:
            bad.append(f"{r.get('item_id')}: question differs from the dev case")
        if "points" in r:
            must, must_not = points_text(case, findings)
            if (r["points"].get("must_say") or []) != must or (r["points"].get("must_not_say") or []) != must_not:
                bad.append(f"{r.get('item_id')}: must-say / must-not-say points differ from the dev findings")
        if "retrieved_sessions" in r:
            ids = list(r.get("retrieved_session_ids") or [])
            if [x["session_id"] for x in r["retrieved_sessions"]] != ids or session_texts(ids) != r["retrieved_sessions"]:
                bad.append(f"{r.get('item_id')}: retrieved session text differs from the fixture")
    return bad


def _agent_answer_rubric(a, client=None) -> int:
    """Judge v3 on rubric-v1 records (module note)."""
    import hashlib

    from evals.calibrate.agreement import report_lines, rubric_agreement
    from evals.graders.agent_answer_judge_v3 import AgentAnswerJudgeV3
    from evals.graders.base import GradeContext
    from tutor.config import load_settings
    from tutor.evals.cases import load_cases, load_findings
    from tutor.llm import LLMClient
    from tutor.llm.errors import LLMConfigError
    from tutor.llm.pricing import DEFAULT_PRICING, price_for
    from tutor.logs import new_run_id

    path = a.set or REPO / "evals/data/calibration/agent_answer/v2.jsonl"
    holdout = a.set is not None and where(path, repo_roots()) != "inside"
    raw = path.read_bytes()
    rows = [json.loads(x) for x in raw.decode().splitlines() if x.strip()]
    cases = {c.case_id: c for c in load_cases("agent", "dev")}     # dev only: the loader refuses test anyway
    findings = load_findings("dev")
    bad = check_item_inputs(rows, cases, findings)
    if bad:
        print(f"refused: {len(bad)} item(s) don't match the inputs the judge would be given now"
              + ("." if holdout else ":\n  " + "\n  ".join(bad)), file=sys.stderr)
        return 2
    if client is None:
        settings = load_settings()
        refused = holdout_refusal(a.set, a.out, logs=settings.paths.logs)
        if refused:
            print(refused, file=sys.stderr)
            return 2
        client = LLMClient(settings)
    judge = AgentAnswerJudgeV3()
    judge.version = a.version
    judge.run_id = new_run_id()
    m = client.model_for(judge.field)
    ref = f"{m.provider}:{m.model}"
    try:
        est = f"${len(rows) * price_for(DEFAULT_PRICING, ref).cost(EST_IN_V3, EST_OUT_V3):.2f}"
    except LLMConfigError:
        est = f"unknown (no price for {ref})"
    print(f"estimate: {len(rows)} calls, {est}", file=sys.stderr)

    humans, judged, ids, items, cost, errors = [], [], [], [], 0.0, 0
    for r in rows:
        ctx = GradeContext(client=client, findings=findings,
                           retrieved_session_ids=list(r.get("retrieved_session_ids") or []))
        try:
            judge.grade(cases[r["case_id"]], {"answer": r["answer"]}, ctx)
            rec = judge.last_record
        except Exception as e:    # one failed call is an error item (all N/A), not a lost run
            errors += 1
            rec = {"case_id": r["case_id"], "gates": {n: None for n in r["human"]["checks"]},
                   "scores": {n: None for n in r["human"]["scores"]}, "reasons": {},
                   "error": f"{type(e).__name__}: {e}"}
        cost += judge.last_usage.cost_usd if judge.last_usage else 0.0
        humans.append({"checks": r["human"]["checks"], "scores": r["human"]["scores"]})
        judged.append({"checks": rec["gates"], "scores": rec["scores"], "reasons": rec["reasons"]})
        ids.append(r["item_id"])
        items.append({"item_id": r["item_id"], **rec, "human": r["human"]})
    res = rubric_agreement(humans, judged, ids)
    out = {"judge": judge.name, "version": a.version, "model": ref, "run_id": judge.run_id,
           "calibration_set": str(path.relative_to(REPO)) if path.is_relative_to(REPO) else "outside the repo",
           "set_sha256": hashlib.sha256(raw).hexdigest(), "n_items": len(rows), "errors": errors,
           "passes": res["passes"], "checks": res["checks"], "scores": res["scores"],
           "cost_usd": round(cost, 4), "items": items}
    dest = a.out / f"{judge.name}-{a.version}-{judge.run_id}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"{judge.name}-{a.version} @ {ref}, set sha256 {out['set_sha256'][:8]}: "
          f"{'PASS' if res['passes'] else 'FAIL'} for this run (D-119: gates >= 0.85 and >= 80% of fails caught; "
          f"scores >= 0.70 exact, >= 0.90 within 1, >= 80% of <= 1 caught, exact > constant judge), "
          f"{errors} error(s), ${out['cost_usd']:.2f} | {dest}")
    lines = report_lines(res)
    for line in (lines if not holdout else [x for x in lines if not x.startswith("    ")]):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
