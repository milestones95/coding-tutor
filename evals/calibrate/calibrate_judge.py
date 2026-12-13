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


if __name__ == "__main__":
    raise SystemExit(main())
