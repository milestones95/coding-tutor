"""Command-line entry points: `tutor` and `tutor-eval` (architecture §2, §8.2).

Subcommands so far: `tutor prompts check` (T-005), `tutor smoke` (T-007), `tutor migrate` (T-008), `tutor analyze` / `rebuild-timelines` / `check` (T-011), `tutor ask` (T-060). Each task adds its own subcommand (`analyze`, `ask`, `migrate`,
`run`, `estimate`, …) when it is built. argparse keeps this dependency-free.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path


def _tutor_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tutor",
        description="LeetCode Tutor: analyze captured practice sessions and ask about your progress.",
    )
    sub = p.add_subparsers(dest="command", metavar="<command>")

    prompts = sub.add_parser("prompts", help="check versioned prompt files (architecture §7)")
    prompts_sub = prompts.add_subparsers(dest="prompts_command", metavar="<action>", required=True)
    check = prompts_sub.add_parser("check", help="fail if any prompt file doesn't match prompts/manifest.json")
    check.add_argument("--root", type=Path, default=None, help="prompts directory (default: the repo's prompts/)")
    check.set_defaults(handler=_prompts_check)

    smoke = sub.add_parser("smoke", help="M0 checkpoint: load one session, make one logged LLM call")
    smoke.add_argument("--session", required=True, help="session id in the frozen copy (paths.eval_capture_db)")
    smoke.add_argument("--model", default=None, metavar="PROVIDER:MODEL",
                       help="override the configured model for this run, e.g. openai:gpt-5.5")
    smoke.set_defaults(handler=_smoke)

    mig = sub.add_parser("migrate", help="apply pending analysis.db migrations (architecture §3.3)")
    mig.add_argument("--db", type=Path, default=None, help="database to migrate (default: paths.analysis_db)")
    mig.set_defaults(handler=_migrate)

    an = sub.add_parser("analyze", help="load captured sessions, write facts + condensed timelines to analysis.db")
    an.add_argument("--since", type=date.fromisoformat, default=None, metavar="YYYY-MM-DD",
                    help="only sessions that started on or after this date (in time.timezone)")
    an.add_argument("--llm", action="store_true",
                    help="also run the failure and algorithm fields (LLM calls; costs money)")
    an.add_argument("--model", default=None, metavar="PROVIDER:MODEL", help="model for --llm (default: llm.default)")
    an.set_defaults(handler=_analyze)
    rb = sub.add_parser("rebuild-timelines", help="re-condense every analyzed session (after a condenser change)")
    rb.set_defaults(handler=_rebuild)
    ck = sub.add_parser("check", help="fail if any analysis row was built from a different condenser version")
    ck.set_defaults(handler=_check)

    ask = sub.add_parser("ask", help="ask the Progress Agent about your practice history (architecture §9, D-090)")
    ask.add_argument("question", help="the question, in quotes")
    ask.add_argument("--db", choices=["fixture", "analysis"], default="analysis",
                     help="analysis = your data (default); fixture = the frozen eval fixture, as of its own date")
    ask.add_argument("--model", default=None, metavar="PROVIDER:MODEL", help="override the configured model")
    ask.add_argument("--question-id", default="ask", help="names the trajectory file (default: ask)")
    ask.set_defaults(handler=_ask)
    return p


def _prompts_check(args: argparse.Namespace) -> int:
    from tutor.prompts import PROMPTS_ROOT, check_manifest

    root = args.root or PROMPTS_ROOT
    problems = check_manifest(root)
    for line in problems:
        print(f"FAIL {line}", file=sys.stderr)
    if problems:
        return 1
    print(f"ok: every prompt under {root} matches its manifest entry")
    return 0


def _smoke(args: argparse.Namespace) -> int:
    from tutor.capture.loader import CaptureFormatError
    from tutor.config import ConfigError, load_settings
    from tutor.llm import LLMError
    from tutor.prompts import PromptError
    from tutor.smoke import run_smoke

    try:
        ref, result = run_smoke(load_settings(), args.session, model=args.model)
    except LookupError as e:  # unknown or excluded session
        print(f"error: {e.args[0] if e.args else e}", file=sys.stderr)
        return 1
    except (LLMError, ConfigError, CaptureFormatError, PromptError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps({"session_id": args.session, "output": result.output.model_dump(), "call_id": result.call_id,
                      "model": str(ref), "cost_usd": result.usage.cost_usd}))
    return 0


def _migrate(args: argparse.Namespace) -> int:
    from tutor.config import ConfigError, load_settings
    from tutor.db.migrate import MigrationError, migrate

    try:
        settings = load_settings()
        target = args.db or settings.paths.analysis_db
        applied = migrate(target, settings=settings)
    except (MigrationError, ConfigError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{target}: applied {applied}" if applied else f"{target}: up to date")
    return 0


def _pipeline_errors() -> tuple[type[BaseException], ...]:
    import sqlite3

    from tutor.analyzer.pipeline import PipelineError
    from tutor.capture.loader import CaptureFormatError, VerdictConflict
    from tutor.condense import CondenseBudgetError
    from tutor.config import ConfigError

    return (PipelineError, CaptureFormatError, VerdictConflict, CondenseBudgetError, ConfigError, sqlite3.Error)


def _analyze(args: argparse.Namespace) -> int:
    from tutor.analyzer.pipeline import analyze
    from tutor.config import load_settings
    from tutor.logs import new_run_id

    from tutor.llm import LLMConfigError, ModelRef

    run_id = new_run_id()
    try:
        model = ModelRef.parse(args.model) if args.model else None
        report = analyze(load_settings(), run_id=run_id, since=args.since, llm=args.llm, model=model)
    except _pipeline_errors() + (LLMConfigError,) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    extra = f", {report.llm_errors} LLM field errors (see pipeline.jsonl)" if args.llm else ""
    print(f"analyze {run_id}: {report.stored} sessions stored{extra}")
    return 0


def _rebuild(args: argparse.Namespace) -> int:
    from tutor.analyzer.pipeline import rebuild_timelines
    from tutor.config import load_settings
    from tutor.logs import new_run_id

    run_id = new_run_id()
    try:
        r = rebuild_timelines(load_settings(), run_id=run_id)
    except _pipeline_errors() as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"rebuild-timelines {run_id}: {r.rebuilt} rebuilt, {len(r.orphaned)} orphaned (kept), "
          f"{r.not_analyzed} not analyzed yet (run `tutor analyze`)")
    return 0


def fixture_as_of() -> date:
    """The fixture's "today" (§17.6): `evals/fixtures/fixture.json`'s `as_of`, the date its answers hold on."""
    from tutor.config import REPO_ROOT

    return date.fromisoformat(json.loads((REPO_ROOT / "evals" / "fixtures" / "fixture.json").read_text())["as_of"])


def _ask(args: argparse.Namespace) -> int:
    from tutor.agent.loop import run_agent
    from tutor.config import ConfigError, load_settings
    from tutor.db.readonly import ReadOnlyPathError
    from tutor.llm import LLMClient, LLMConfigError, ModelRef
    from tutor.logs import new_run_id
    from tutor.prompts import PromptError

    run_id = new_run_id()
    try:
        settings = load_settings()
        if args.db == "fixture":   # D-090: the fixture's date always, whatever agent.today says
            agent = settings.agent.model_copy(update={"today": fixture_as_of()})
            settings = settings.model_copy(update={"agent": agent})
        db_path = settings.paths.fixture_db if args.db == "fixture" else settings.paths.analysis_db
        model = ModelRef.parse(args.model) if args.model else None
        result = run_agent(args.question, db_path=db_path, run_id=run_id, question_id=args.question_id,
                           client=LLMClient(settings), settings=settings, model=model)
    except (LLMConfigError, ConfigError, ReadOnlyPathError, PromptError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    end = json.loads(result.trajectory_path.read_text().splitlines()[-1])
    if result.answer is not None:
        print(result.answer.answer)
    print(json.dumps({"run_id": run_id, "question_id": args.question_id, "stop_reason": result.stop_reason,
                      "steps": result.steps, "cost_usd": result.usage.cost_usd, "latency_ms": end["latency_ms"],
                      "trajectory": str(result.trajectory_path),
                      "answer": json.loads(result.answer.model_dump_json()) if result.answer else None}))
    return 0 if result.stop_reason == "answered" else 1


def _check(args: argparse.Namespace) -> int:
    from tutor.analyzer.pipeline import check
    from tutor.config import load_settings

    try:
        stale = check(load_settings())
    except _pipeline_errors() as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for sid, analysis_v, timeline_v in stale:
        print(f"STALE {sid}: analysis built from {analysis_v}, timeline is {timeline_v or 'missing'}")
    if stale:
        return 1
    print("ok: every analysis row matches its timeline's condenser version")
    return 0


def _eval_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tutor-eval",
        description="Run evals: dataset → field or agent → graders → versioned result record.",
    )
    sub = p.add_subparsers(dest="command", metavar="<command>")
    for name, handler, helptext in (("run", _eval_run, "run a suite and write a versioned result record"),
                                    ("estimate", _eval_estimate, "count calls and cost; makes no calls")):
        c = sub.add_parser(name, help=helptext)
        c.add_argument("--suite", required=True, choices=["failure", "algorithm", "timeline", "agent"])
        c.add_argument("--split", default="dev", choices=["dev", "test"])
        c.add_argument("--predictor", required=True,
                       help="what produces the output, e.g. keyword_baseline; `agent` for --suite agent")
        c.add_argument("--repeats", type=int, default=1)
        c.add_argument("--milestone", default=None, help="required for --split test, and must be approved")
        c.add_argument("--model", default=None, metavar="PROVIDER:MODEL",
                       help="model for an LLM predictor (default: llm.fields.<field>, else llm.default)")
        c.set_defaults(handler=handler)
    return p


def _eval_errors() -> tuple[type[BaseException], ...]:
    from tutor.evals.cases import CaseError, SplitLockedError
    from tutor.llm import LLMConfigError

    return (CaseError, SplitLockedError, LLMConfigError, ValueError, NotImplementedError)


def _eval_predictor(args: argparse.Namespace, settings):
    from tutor.evals.runner import predictor_named
    from tutor.llm import ModelRef

    model = ModelRef.parse(args.model) if args.model else None
    return predictor_named(args.predictor, settings=settings, model=model)


def _eval_run(args: argparse.Namespace) -> int:
    from tutor.config import load_settings
    from tutor.evals.runner import estimate, run, summary_line

    try:
        settings = load_settings()
        predictor = _eval_predictor(args, settings)
        est = estimate(args.suite, args.split, predictor=predictor, repeats=args.repeats, milestone=args.milestone)
        basis = f" ({est['basis']})" if "basis" in est else ""
        print(f"estimate: {est['calls']} calls, ${est['cost_usd']:.4f}{basis}", file=sys.stderr)
        record = run(args.suite, args.split, predictor=predictor, settings=settings,
                     repeats=args.repeats, milestone=args.milestone)
    except _eval_errors() as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(summary_line(record))
    return 0


def _eval_estimate(args: argparse.Namespace) -> int:
    from tutor.config import load_settings
    from tutor.evals.runner import estimate

    try:
        est = estimate(args.suite, args.split, predictor=_eval_predictor(args, load_settings()),
                       repeats=args.repeats, milestone=args.milestone)
    except _eval_errors() as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    basis = f" ({est['basis']})" if "basis" in est else ""
    print(f"{args.suite}/{args.split}: {est['cases']} cases × {args.repeats} = {est['calls']} calls, "
          f"${est['cost_usd']:.4f}{basis}")
    return 0


def _run(parser: argparse.ArgumentParser, argv: list[str] | None) -> int:
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    return args.handler(args)


def main(argv: list[str] | None = None) -> int:
    return _run(_tutor_parser(), argv)


def eval_main(argv: list[str] | None = None) -> int:
    return _run(_eval_parser(), argv)


if __name__ == "__main__":
    sys.exit(main())
