"""The eval runner: dataset → predictor → graders → versioned result record (architecture §8.2, §8.3; D-051).

One shape for every suite: load the cases (the sealed-split lock lives in `load_cases`), load each
case's `Session`, hand the predictor that `Session` and nothing else (labels stay here, §4.3 #1),
grade the output against the case, then aggregate overall, real-only and synthetic-only. Every
record names what produced it (rule 7), and a test-split run keeps aggregates only (rule 2).

A predictor is any callable `Session -> dict` with `.name` and `.version`: the keyword baseline
now, the LLM fields from M3.
"""

import hashlib
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol

from tutor.condense import CONDENSER_VERSION
from tutor.config import REPO_ROOT, Settings
from tutor.evals.cases import (DEFAULT_ROOT, AgentCase, Case, CaseError, load_case_session, load_cases,
                               load_findings)
from tutor.llm import LLMClient, ModelRef
from tutor.llm.client import Usage
from tutor.llm.pricing import DEFAULT_PRICING, price_for
from tutor.logs import new_run_id


class Predictor(Protocol):
    name: str
    version: str

    def __call__(self, session: Any) -> dict: ...


def _evals_importable() -> None:
    """Graders and the baseline are tester-owned files under <repo>/evals/ (D-051)."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))


def graders_for(suite: str) -> list:
    _evals_importable()
    if suite == "algorithm":
        from evals.graders.algorithm_overlap import AlgorithmOverlap

        return [AlgorithmOverlap()]
    if suite == "failure":   # type first (accuracy reads it), then the calibrated explanation judge (D-067)
        from evals.graders.failure_explanation_judge import FailureExplanationJudge
        from evals.graders.failure_type_exact import FailureTypeExact

        return [FailureTypeExact(), FailureExplanationJudge()]
    if suite == "timeline":   # the calibrated judge; it counts sentences by code itself (D-062, D-064)
        from evals.graders.timeline_judge import TimelineJudge

        return [TimelineJudge()]
    if suite == "agent":      # claims first: the record's `metric` names it (D-098); the judge follows
        from evals.graders.agent_answer_judge import AgentAnswerJudge
        from evals.graders.agent_claims import AgentClaims
        from evals.graders.agent_grounding import AgentGrounding
        from evals.graders.agent_lookback import AgentLookback
        from evals.graders.agent_theme_citations import AgentThemeCitations
        from evals.graders.agent_trajectory import AgentTrajectory
        from evals.graders.agent_why_fields import AgentWhyFields

        return [AgentClaims(), AgentLookback(), AgentThemeCitations(), AgentGrounding(), AgentTrajectory(),
                AgentWhyFields(), AgentAnswerJudge()]
    raise NotImplementedError(f"no graders for suite {suite!r} yet (failure: M3, timeline: M4)")


class AlgorithmPredictor:
    """The algorithm field as a runner predictor (D-054): the same function the pipeline calls.

    The runner sets `run_id` before the first case so every logged call carries the record's id,
    and reads `last_usage` after each call for the per-case cost and tokens.
    """

    name = "algorithm"

    def __init__(self, settings: Settings, *, client: LLMClient | None = None, model: ModelRef | None = None):
        from tutor.fields.algorithm import PROMPT, prompt_for

        self._settings, self._model = settings, model
        self._client = client or LLMClient(settings)
        prompt = prompt_for(settings)
        self.version = prompt.version
        self.prompt_versions = {PROMPT: prompt.version}
        self.prompt_sha256 = {PROMPT: prompt.sha256}
        self.ref = self._client.model_for(PROMPT, model)
        self.provider = self.ref.provider
        self.run_id = new_run_id()
        self.last_usage: Usage | None = None

    @property
    def est_cost_per_call(self) -> float:
        # ~2,000 tokens in (prompt + a typical final solution), ~500 out (including reasoning tokens)
        return price_for(DEFAULT_PRICING, str(self.ref)).cost(2000, 500)

    def __call__(self, session: Any) -> dict:
        from tutor.fields.algorithm import algorithm

        self.last_usage = None
        result = algorithm(session, client=self._client, settings=self._settings, run_id=self.run_id,
                           model=self._model)
        self.last_usage = result.usage
        return {"labels": [a.value for a in result.output.algorithms]}


class FailurePredictor:
    """The failure field as a runner predictor (D-056). `last_usage` is None for a session that
    made no call (passed), so its row costs nothing."""

    name = "failure"

    def __init__(self, settings: Settings, *, client: LLMClient | None = None, model: ModelRef | None = None):
        from tutor.fields.failure import PROMPT, prompt_for

        self._settings, self._model = settings, model
        self._client = client or LLMClient(settings)
        prompt = prompt_for(settings)
        self.version = prompt.version
        self.prompt_versions = {PROMPT: prompt.version}
        self.prompt_sha256 = {PROMPT: prompt.sha256}
        self.ref = self._client.model_for(PROMPT, model)
        self.provider = self.ref.provider
        self.run_id = new_run_id()
        self.last_usage: Usage | None = None

    @property
    def est_cost_per_call(self) -> float:
        # ~3,000 tokens in (prompt + a condensed timeline), ~100 out; passed sessions make no call
        return price_for(DEFAULT_PRICING, str(self.ref)).cost(3000, 100)

    def __call__(self, session: Any) -> dict:
        from tutor.fields.failure import failure

        self.last_usage = None
        r = failure(session, client=self._client, settings=self._settings, run_id=self.run_id, model=self._model)
        self.last_usage = r.usage
        o = r.output
        return {"failure_type": o.failure_type.value, "source": o.source, "explanation": o.explanation}


class TimelinePredictor:
    """The timeline field as a runner predictor (D-060): the same function the pipeline calls."""

    name = "timeline"

    def __init__(self, settings: Settings, *, client: LLMClient | None = None, model: ModelRef | None = None):
        from tutor.fields.timeline import PROMPT, prompt_for

        self._settings, self._model = settings, model
        self._client = client or LLMClient(settings)
        prompt = prompt_for(settings)
        self.version = prompt.version
        self.prompt_versions = {PROMPT: prompt.version}
        self.prompt_sha256 = {PROMPT: prompt.sha256}
        self.ref = self._client.model_for(PROMPT, model)
        self.provider = self.ref.provider
        self.run_id = new_run_id()
        self.last_usage: Usage | None = None

    @property
    def est_cost_per_call(self) -> float:
        # ~3,000 tokens in (prompt + a condensed timeline), ~250 out (3–5 sentences)
        return price_for(DEFAULT_PRICING, str(self.ref)).cost(3000, 250)

    def __call__(self, session: Any) -> dict:
        from tutor.fields.timeline import timeline

        self.last_usage = None
        r = timeline(session, client=self._client, settings=self._settings, run_id=self.run_id, model=self._model)
        self.last_usage = r.usage
        return {"summary": r.output.summary}


class FailureRulesPredictor:
    """Failure type from the rules alone (`rules-v1`, D-055): it measures the rule-decided half of
    the failure suite before the LLM exists. A status no rule decides raises, so the runner scores
    that case as an error."""

    name, version = "failure_rules", "rules-v1"

    def __init__(self, settings: Settings):
        self._settings = settings
        self.run_id = new_run_id()

    def __call__(self, session: Any) -> dict:
        from tutor.fields.deterministic import status
        from tutor.fields.failure import failure_rule

        st = status(session, settings=self._settings, run_id=self.run_id).status
        ft = failure_rule(st)
        if ft is None:
            raise LookupError(f"no rule decides status {st.value!r}; the LLM field does (T-026)")
        return {"failure_type": ft.value, "source": "rule", "explanation": None}


FIXTURES = REPO_ROOT / "evals" / "fixtures"


def fixture_meta() -> dict:
    """`fixture.json`: the fixture's `as_of` (the agent's "today", §17.6) and its version."""
    return json.loads((FIXTURES / "fixture.json").read_text())


class AgentPredictor:
    """The Progress Agent as a runner predictor (D-094). It holds what every run shares: the settings with
    today pinned to the fixture's date, the model, and the rendered system prompt's versions. Each call is one
    `run_agent` run, the same loop `tutor ask` uses (§8.2: never a copy), on the fixture database."""

    name = "agent"

    def __init__(self, settings: Settings, *, client: LLMClient | None = None, model: ModelRef | None = None):
        from tutor.agent.loop import PURPOSE
        from tutor.agent.system_prompt import build_system_prompt
        from tutor.db.readonly import open_readonly

        meta = fixture_meta()
        self.today = date.fromisoformat(meta["as_of"])
        self.fixture_version = meta["fixture_version"]
        # today is the fixture's whatever config says: its answers hold on that date only (D-090, D-094)
        self.settings = settings.model_copy(update={"agent": settings.agent.model_copy(update={"today": self.today})})
        self.db_path = Path(self.settings.paths.fixture_db)
        self._client, self._model = client or LLMClient(settings), model
        self.ref = self._client.model_for(PURPOSE, model)
        self.price = self._client.price_for(PURPOSE, model)     # LLMConfigError now, not on case 1
        self.provider = self.ref.provider
        conn = open_readonly(self.db_path, settings=self.settings)
        try:
            system = build_system_prompt(conn, settings=self.settings)
        finally:
            conn.close()
        self.version = system.prompt.version
        from tutor.agent.prose import PROMPT as PROSE_PROMPT
        from tutor.prompts import load_prompt

        writer = load_prompt(PROSE_PROMPT, self.settings.prompts[PROSE_PROMPT])   # the prose writer (§17.9, D-108)
        self.prompt_versions = {system.prompt.name: system.prompt.version, writer.name: writer.version}
        self.prompt_sha256 = {system.prompt.name: system.prompt.sha256, writer.name: writer.sha256}
        self.schema_sha256 = system.schema_sha256
        self.system_tokens = len(system.text) // 4      # a rough count, for the upper-bound estimate only
        self.max_steps = self.settings.agent.max_steps
        self.fixture_sha256 = hashlib.sha256(self.db_path.read_bytes()).hexdigest()
        self.run_id = new_run_id()

    def upper_bound_per_case(self) -> float:
        """A run that uses every step. Each step resends the conversation, so step s reads the system prompt
        plus ~1,500 tokens per earlier step; ~500 tokens out per step (D-095). Deliberately high."""
        steps = range(1, self.max_steps + 1)
        tokens_in = sum(self.system_tokens + 1500 * (s - 1) for s in steps)
        return self.price.cost(tokens_in, 500 * self.max_steps)

    def __call__(self, question: str, *, question_id: str, logs: Path | None = None):
        """One agent run. `logs` redirects the trajectory (a test-split run's temporary directory)."""
        from tutor.agent.loop import run_agent

        settings = self.settings
        if logs is not None:
            settings = settings.model_copy(update={"paths": settings.paths.model_copy(update={"logs": logs})})
        return run_agent(question, db_path=self.db_path, run_id=self.run_id, question_id=question_id,
                         client=self._client, settings=settings, model=self._model)


def predictor_named(name: str, *, settings: Settings | None = None, client: LLMClient | None = None,
                    model: ModelRef | None = None) -> "Predictor | AgentPredictor":
    _evals_importable()
    if name == "keyword_baseline":
        from evals.graders.keyword_baseline import KeywordBaseline

        return KeywordBaseline()
    if name == "algorithm":
        if settings is None:
            raise ValueError("the algorithm predictor needs settings")
        return AlgorithmPredictor(settings, client=client, model=model)
    if name == "failure":
        if settings is None:
            raise ValueError("the failure predictor needs settings")
        return FailurePredictor(settings, client=client, model=model)
    if name == "failure_rules":
        if settings is None:
            raise ValueError("the failure_rules predictor needs settings")
        return FailureRulesPredictor(settings)
    if name == "timeline":
        if settings is None:
            raise ValueError("the timeline predictor needs settings")
        return TimelinePredictor(settings, client=client, model=model)
    if name == "agent":
        if settings is None:
            raise ValueError("the agent predictor needs settings")
        return AgentPredictor(settings, client=client, model=model)
    raise ValueError(f"unknown predictor {name!r}; available: keyword_baseline, algorithm, failure, failure_rules, "
                     "timeline, agent")


def _git() -> tuple[str, bool]:
    def out(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True).stdout.strip()

    return out("rev-parse", "HEAD") or "unknown", bool(out("status", "--porcelain"))


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _check_pairing(suite: str, predictor: object) -> None:
    """The agent predictor answers questions; the others read sessions. A mismatch is a usage error."""
    if (suite == "agent") != isinstance(predictor, AgentPredictor):
        raise ValueError("--suite agent runs with --predictor agent, and --predictor agent only with --suite agent")


def estimate(suite: str, split: str, *, predictor: "Predictor | AgentPredictor", repeats: int = 1, root: Path | None = None,
             milestone: str | None = None, results_dir: Path | None = None) -> dict:
    """Projected calls and cost; makes no predictor calls. Non-LLM predictors cost nothing."""
    _check_pairing(suite, predictor)
    root = root or DEFAULT_ROOT
    cases = load_cases(suite, split, root=root, milestone=milestone)
    calls = len(cases) * repeats
    if isinstance(predictor, AgentPredictor):
        per_case, basis = _agent_cost_per_case(predictor, results_dir or root / "results")
        return {"cases": len(cases), "calls": calls, "cost_usd": round(calls * per_case, 6), "basis": basis}
    per_call = float(getattr(predictor, "est_cost_per_call", 0.0))
    return {"cases": len(cases), "calls": calls, "cost_usd": round(calls * per_call, 6)}


def _agent_cost_per_case(predictor: AgentPredictor, results_dir: Path) -> tuple[float, str]:
    """The mean cost per run of the last dev agent run with this provider, model and prompt (D-094 5), else
    the predictor's upper bound. Reads `index.jsonl` only, so it never calls the model."""
    index = results_dir / "index.jsonl"
    last = None
    if index.is_file():
        for line in index.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            runs = (r.get("aggregates") or {}).get("efficiency", {}).get("runs")
            if (r.get("suite"), r.get("split")) == ("agent", "dev") and runs \
                    and r.get("provider") == predictor.provider and r.get("model") == predictor.ref.model \
                    and r.get("prompt_versions") == predictor.prompt_versions:
                last = r
    if last is not None:
        return last["cost_usd_total"] / last["aggregates"]["efficiency"]["runs"], f"history:{last['run_id']}"
    return predictor.upper_bound_per_case(), "upper_bound"


CALIBRATED_AT = 0.85   # rule 8: a judge's numbers count only at this agreement with the human's grades


def _judge_info(judge: Any, client: LLMClient, root: Path) -> dict:
    """record["judge"] (§8.3): who judged, on which model, and whether that exact version is calibrated."""
    ref = client.model_for(judge.field)
    return {"name": judge.name, "version": judge.version, "provider": ref.provider, "model": ref.model,
            "calibrated": _is_calibrated(judge.name, judge.version, root / "calibration.json")}


def _is_calibrated(name: str, version: str, path: Path) -> bool:
    """True only when the latest entry in `path` for this judge's exact version has agreement >= 0.85
    and the human's decision `accept` (D-061, D-063, T-037). Agreement alone isn't enough: a judge that
    says "met" to everything can score high and still be rejected for catching none of the misses.
    The latest entry decides because a re-measurement supersedes the one before it. A missing or
    unreadable file means uncalibrated: the safe reading, since an uncalibrated number can't decide."""
    try:
        entries = json.loads(path.read_text()).get("entries", [])
    except (FileNotFoundError, json.JSONDecodeError, AttributeError):
        return False
    mine = [e for e in entries if isinstance(e, dict) and e.get("judge") == name and e.get("version") == version]
    if not mine:
        return False
    last = mine[-1]
    agreement = last.get("agreement")
    return (isinstance(agreement, (int, float)) and agreement >= CALIBRATED_AT
            and str(last.get("decision", "")).strip().lower() == "accept")


def _by_metric(rows: list[dict]) -> dict[str, dict]:
    """Mean and count per metric over rows that ran: a judge emits several checklist metrics, and
    `accuracy` reads only the first grade (D-061)."""
    values: dict[str, list[float]] = {}
    for r in rows:
        if r["error"]:
            continue
        for g in r["grades"]:
            values.setdefault(g["metric"], []).append(g["value"])
    return {m: {"mean": sum(v) / len(v), "n": len(v)} for m, v in values.items()}


def run(suite: str, split: str, *, predictor: "Predictor | AgentPredictor", settings: Settings, repeats: int = 1,
        milestone: str | None = None, root: Path | None = None, results_dir: Path | None = None,
        graders: list | None = None, judge_client: LLMClient | None = None) -> dict:
    _check_pairing(suite, predictor)
    root = root or DEFAULT_ROOT
    if isinstance(predictor, AgentPredictor):      # a question, not a session: its own loop below (D-094)
        return _run_agent_suite(split, predictor=predictor, repeats=repeats, milestone=milestone, root=root,
                                results_dir=results_dir, graders=graders, judge_client=judge_client,
                                settings=settings)
    cases = [c for c in load_cases(suite, split, root=root, milestone=milestone) if isinstance(c, Case)]
    _evals_importable()
    from evals.graders.base import GradeContext

    graders = graders if graders is not None else graders_for(suite)
    judges = [g for g in graders if getattr(g, "kind", None) == "llm_judge"]
    run_id, started = new_run_id(), _now()
    if hasattr(predictor, "run_id"):
        predictor.run_id = run_id      # the field's logged calls carry the record's run id
    if judges:
        judge_client = judge_client or LLMClient(settings)
        for j in judges:
            j.run_id = run_id          # judge calls are logged under the same run id
    rows: list[dict] = []
    for case in cases:
        session, load_error = None, None
        try:
            session = load_case_session(case, settings=settings, root=root)
        except CaseError as e:
            load_error = f"CaseError: {e}"
        for rep in range(1, repeats + 1):
            t0 = time.monotonic()
            output: dict = {}
            error = load_error
            if error is None:
                try:
                    output = predictor(session)
                except Exception as e:  # a failing predictor is a scored error, not a crashed run
                    error = f"{type(e).__name__}: {e}"
            usage = getattr(predictor, "last_usage", None) if error is None else None
            grades: list[dict] = []
            judge_cost = 0.0
            if error is None:
                # per case: judges that read the timeline need this case's Session (D-062)
                ctx = GradeContext(client=judge_client if judges else None, session=session)
                for gr in graders:
                    is_judge = gr in judges
                    try:
                        grades += [g.model_dump() for g in gr.grade(case, output, ctx)]
                    except Exception as e:   # a failing judge is a scored error, not a crashed run
                        error = f"judge: {type(e).__name__}: {e}" if is_judge else f"grader: {type(e).__name__}: {e}"
                        grades = []
                    finally:
                        ju = getattr(gr, "last_usage", None) if is_judge else None
                        judge_cost += ju.cost_usd if ju else 0.0
                    if error:
                        break
            rows.append({"case_id": case.case_id, "repeat": rep, "source": case.source,
                         "decider": "rule" if "rule_decided" in case.tags else "llm", "output": output,
                         "grades": grades, "error": error, "cost_usd": usage.cost_usd if usage else 0.0,
                         "judge_cost_usd": judge_cost,
                         "latency_ms": int((time.monotonic() - t0) * 1000),
                         "input_tokens": usage.input_tokens if usage else 0,
                         "output_tokens": usage.output_tokens if usage else 0})

    def accuracy(subset: list[dict]) -> float | None:
        if not subset:
            return None
        return sum((r["grades"][0]["value"] if r["grades"] else 0.0) for r in subset) / len(subset)

    by_case: dict[str, list[str]] = {}
    for r in rows:
        by_case.setdefault(r["case_id"], []).append(json.dumps(r["output"], sort_keys=True))
    consistency = (sum(len(set(v)) == 1 for v in by_case.values()) / len(by_case)) if by_case else None
    sha, dirty = _git()
    aggregates_extra: dict = {}
    if suite == "failure":   # §8.1: rule- and LLM-decided accuracy apart; the decider comes from the case (D-055)
        aggregates_extra["by_decider"] = {
            d: {"accuracy": accuracy([r for r in rows if r["decider"] == d]),
                "n": len({r["case_id"] for r in rows if r["decider"] == d})} for d in ("rule", "llm")}
    record = {
        "run_id": run_id, "suite": suite, "split": split,
        "dataset_version": cases[0].dataset_version if cases else f"{split}-v1",
        "started_at": started, "finished_at": _now(), "git_sha": sha, "git_dirty": dirty,
        "provider": getattr(predictor, "provider", "local"),
        "model": predictor.ref.model if hasattr(predictor, "ref") else f"{predictor.name}@{predictor.version}",
        "prompt_versions": dict(getattr(predictor, "prompt_versions", {})),
        "prompt_sha256": dict(getattr(predictor, "prompt_sha256", {})),
        "condenser_version": CONDENSER_VERSION,
        "judge": _judge_info(judges[0], judge_client, root) if judges and judge_client else None,
        "repeats": repeats,
        "metric": graders[0].name,
        "cases": [] if split == "test" else rows,      # rule 2: test runs keep aggregates only
        "aggregates": {
            "accuracy": accuracy(rows),
            "by_source": {src: {"accuracy": accuracy([r for r in rows if r["source"] == src]),
                                "n": len({r["case_id"] for r in rows if r["source"] == src})}
                          for src in ("real", "synthetic")},
            "consistency": consistency,
            "errors": sum(1 for r in rows if r["error"]),
            "by_metric": _by_metric(rows),
            **aggregates_extra,
        },
        "cost_usd_total": round(sum(r["cost_usd"] + r["judge_cost_usd"] for r in rows), 6),
    }
    _save(record, results_dir or root / "results")
    return record


def _save(record: dict, out: Path) -> None:
    """`<out>/<suite>/<run_id>.json` and one summary line (no per-case rows) in `<out>/index.jsonl` (§8.3)."""
    (out / record["suite"]).mkdir(parents=True, exist_ok=True)
    (out / record["suite"] / f"{record['run_id']}.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    with (out / "index.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({k: v for k, v in record.items() if k != "cases"}, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------ the agent suite (T-063, D-094)

def _claims(answer: dict | None) -> str:
    """What consistency compares: the claims block without the prose, which differs every run."""
    return json.dumps({k: v for k, v in (answer or {}).items() if k != "answer"} if answer else None, sort_keys=True)


def _end_event(path: Path) -> dict:
    lines = path.read_text().splitlines()
    end = json.loads(lines[-1]) if lines else {}
    return end if end.get("type") == "end" else {}


def _efficiency(rows: list[dict]) -> dict:
    """The eval plan's efficiency row, per run of the agent (D-094 4). Rows that raised have no run."""
    ran = [r for r in rows if r["stop_reason"] is not None]
    if not ran:
        return {"runs": 0, "steps": None, "input_tokens": None, "output_tokens": None, "cost_usd": None,
                "latency_ms": None, "stop_reasons": {"answered": 0, "step_cap": 0, "error": 0}}

    def col(k: str) -> list:
        return [r[k] for r in ran]

    return {"runs": len(ran),
            "steps": {"median": statistics.median(col("steps")), "max": max(col("steps"))},
            "input_tokens": {"total": sum(col("input_tokens")), "mean": statistics.mean(col("input_tokens"))},
            "output_tokens": {"total": sum(col("output_tokens")), "mean": statistics.mean(col("output_tokens"))},
            "cost_usd": {"total": round(sum(col("cost_usd")), 6), "per_case": sum(col("cost_usd")) / len(ran)},
            "latency_ms": {"median": statistics.median(col("latency_ms")), "max": max(col("latency_ms"))},
            "stop_reasons": {s: sum(r["stop_reason"] == s for r in ran) for s in ("answered", "step_cap", "error")}}


def _run_agent_suite(split: str, *, predictor: AgentPredictor, settings: Settings, repeats: int, milestone: str | None,
                     root: Path, results_dir: Path | None, graders: list | None,
                     judge_client: LLMClient | None) -> dict:
    """Every case × repeat is one `run_agent` run; its trajectory is graded, then (test split) thrown away."""
    cases: list[AgentCase] = load_cases("agent", split, root=root, milestone=milestone)   # the lock first
    # the answer judge checks expected/forbidden findings; read once, behind the same lock as the cases (D-094)
    findings = load_findings(split, root=root, milestone=milestone)
    _evals_importable()
    graders = graders if graders is not None else graders_for("agent")
    judges = [g for g in graders if getattr(g, "kind", None) == "llm_judge"]
    run_id, started = new_run_id(), _now()
    predictor.run_id = run_id                  # trajectories and logged calls carry the record's id
    if judges:
        judge_client = judge_client or LLMClient(settings)
        for j in judges:
            j.run_id = run_id
    sealed = split == "test"
    scratch = Path(tempfile.mkdtemp(prefix="tutor-agent-test-")) if sealed else None   # D-094 6
    rows: list[dict] = []
    try:
        for case in cases:
            for rep in range(1, repeats + 1):
                rows.append(_agent_row(case, rep, predictor, graders, judges, judge_client, scratch, findings))
    finally:
        if scratch is not None:
            shutil.rmtree(scratch, ignore_errors=True)

    by_case: dict[str, set[str]] = {}
    for r in rows:
        by_case.setdefault(r["case_id"], set()).add(_claims(r["output"].get("answer")))
    sha, dirty = _git()
    kinds = ("factual", "judgment")
    record = {
        "run_id": run_id, "suite": "agent", "split": split,
        "dataset_version": cases[0].dataset_version if cases else f"{split}-v1",
        "started_at": started, "finished_at": _now(), "git_sha": sha, "git_dirty": dirty,
        "provider": predictor.provider, "model": predictor.ref.model,
        "prompt_versions": dict(predictor.prompt_versions), "prompt_sha256": dict(predictor.prompt_sha256),
        "condenser_version": None,             # the agent reads stored fields, never condensed events itself
        "fixture_version": predictor.fixture_version, "fixture_sha256": predictor.fixture_sha256,
        "today": predictor.today.isoformat(), "schema_sha256": predictor.schema_sha256,
        "max_steps": predictor.max_steps,
        "judge": _judge_info(judges[0], judge_client, root) if judges and judge_client else None,
        "repeats": repeats,
        "metric": graders[0].name if graders else None,
        "cases": [] if sealed else rows,       # rule 2: test runs keep aggregates only
        "aggregates": {
            # no blended number: an agent case gets several grades, so its metrics are reported one by one
            # (`by_metric`), never as the mean of whichever grade came first (D-098)
            "accuracy": None,
            "by_kind": {k: {"n": len({r["case_id"] for r in rows if r["kind"] == k}),
                            "by_metric": _by_metric([r for r in rows if r["kind"] == k])} for k in kinds},
            "consistency": (sum(len(v) == 1 for v in by_case.values()) / len(by_case)) if by_case else None,
            "errors": sum(1 for r in rows if r["error"]),
            "by_metric": _by_metric(rows),
            "efficiency": _efficiency(rows),
        },
        "cost_usd_total": round(sum(r["cost_usd"] + r["judge_cost_usd"] for r in rows), 6),
    }
    _save(record, results_dir or root / "results")
    return record


def _agent_row(case: AgentCase, rep: int, predictor: AgentPredictor, graders: list, judges: list,
               judge_client: LLMClient | None, scratch: Path | None, findings: dict | None = None) -> dict:
    """One run of one case: the agent gets the question only (rule 1); graders get case, output, trajectory."""
    from evals.graders.base import GradeContext

    row: dict = {"case_id": case.case_id, "repeat": rep, "kind": case.expected.get("kind"),
                 "check": case.expected.get("check"), "output": {}, "trajectory_path": None, "grades": [],
                 "error": None, "stop_reason": None, "steps": 0, "cost_usd": 0.0, "judge_cost_usd": 0.0,
                 "latency_ms": 0, "input_tokens": 0, "output_tokens": 0}
    try:
        result = predictor(case.question, question_id=f"{case.case_id}.r{rep}", logs=scratch)
    except Exception as e:     # a bug or setup failure mid-run is a scored error, not a crashed run
        row["error"] = f"{type(e).__name__}: {e}"
        return row
    answer = json.loads(result.answer.model_dump_json()) if result.answer else None
    end = _end_event(result.trajectory_path)
    row.update(output={"answer": answer, "stop_reason": result.stop_reason, "steps": result.steps},
               trajectory_path=str(result.trajectory_path), stop_reason=result.stop_reason, steps=result.steps,
               cost_usd=result.usage.cost_usd, input_tokens=result.usage.input_tokens,
               output_tokens=result.usage.output_tokens, latency_ms=int(end.get("latency_ms", 0)))
    ctx = GradeContext(trajectory_path=result.trajectory_path, client=judge_client if judges else None,
                       findings=findings)
    for gr in graders:
        is_judge = gr in judges
        try:
            row["grades"] += [g.model_dump() for g in gr.grade(case, row["output"], ctx)]
        except Exception as e:
            row["error"] = f"judge: {type(e).__name__}: {e}" if is_judge else f"grader: {type(e).__name__}: {e}"
            row["grades"] = []
            break
        finally:
            ju = getattr(gr, "last_usage", None) if is_judge else None
            row["judge_cost_usd"] += ju.cost_usd if ju else 0.0
    return row


def _judge_label(judge: dict | None) -> str:
    if not judge:
        return "—"
    return f"{judge['name']}-{judge['version']}" + ("" if judge.get("calibrated") else " (uncalibrated)")


def summary_line(record: dict) -> str:
    def fmt(v: float | None) -> str:
        return "—" if v is None else f"{v:.2f}"

    a = record["aggregates"]
    if record["suite"] == "agent":
        return _agent_summary(record, fmt)
    parts = [f"{src} {fmt(a['by_source'][src]['accuracy'])} (n={a['by_source'][src]['n']})" for src in ("real", "synthetic")]
    if "by_decider" in a:
        parts += [f"{d} {fmt(a['by_decider'][d]['accuracy'])} (n={a['by_decider'][d]['n']})" for d in ("rule", "llm")]
    if record["prompt_versions"]:   # an LLM predictor: name the prompt and the model (rule 7)
        prompts = ", ".join(f"{n}-{v}" for n, v in record["prompt_versions"].items())
        made_by = f"prompt {prompts}, model {record['provider']}:{record['model']}"
    else:
        made_by = f"predictor {record['model']}"
    return (f"{record['suite']} {record['metric']} {fmt(a['accuracy'])} @ {made_by}, "
            f"dataset {record['dataset_version']}, condenser {record['condenser_version']}, "
            f"judge {_judge_label(record['judge'])} | {', '.join(parts)} | errors {a['errors']} | "
            f"consistency {fmt(a['consistency'])} | ${record['cost_usd_total']:.4f} | run {record['run_id']}")


def _agent_summary(record: dict, fmt: Any) -> str:
    a, e = record["aggregates"], record["aggregates"]["efficiency"]
    prompts = ", ".join(f"{n}-{v}" for n, v in record["prompt_versions"].items())
    sr = e["stop_reasons"]
    runs = (f"answered {sr['answered']}/{e['runs']}, step_cap {sr['step_cap']}, error {sr['error']} | "
            f"steps median {e['steps']['median']} max {e['steps']['max']} | "
            f"latency median {e['latency_ms']['median']} ms max {e['latency_ms']['max']} ms") if e["runs"] else "no runs"
    metrics = ", ".join(f"{m} {fmt(v['mean'])} (n={v['n']})" for m, v in a["by_metric"].items()) or "no graders"
    return (f"agent @ prompt {prompts}, "
            f"model {record['provider']}:{record['model']}, dataset {record['dataset_version']}, "
            f"fixture {record['fixture_version']}, judge {_judge_label(record['judge'])} | {metrics} | {runs} | "
            f"errors {a['errors']} | consistency {fmt(a['consistency'])} | ${record['cost_usd_total']:.4f} | "
            f"run {record['run_id']}")
