"""Scripted agent-suite runs for T-063's tests — tester-owned (`/test write T-063`, 2026-11-22; D-094).

A throwaway eval root (`<tmp>/evals`) holding agent cases and findings files, plus the T-059 world
(`_agent_harness.make_world`): a fixture copy, a log dir, pricing, and a client whose model replies are
scripted. The runner plays the cases in file order and each case's repeats in turn, so the script is the
concatenation of every run's replies in that order.
"""

import json
import sys
from pathlib import Path

from _agent_harness import AS_OF, make_world

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:      # the tests import evals.graders.base (tester-owned, under <repo>/evals)
    sys.path.insert(0, str(REPO))

QUESTION_PREFIX = "Scripted question"


def agent_case(n: int, *, split: str = "dev", kind: str = "factual", check: str = "topic_set",
               question: str | None = None, reference_sql: str = "SELECT 1 AS x",
               rows: list | None = None, notes: str = "fixture-v1; test case", tags: list | None = None,
               must: list | None = None, must_not: list | None = None) -> dict:
    return {"case_id": f"agent-{split}-{n:03d}", "suite": "agent", "split": split,
            "dataset_version": f"{split}-v3", "question": question or f"{QUESTION_PREFIX} {n}?",
            "expected": {"kind": kind, "expected_lookback_days": 60, "reference_sql": reference_sql,
                         "reference_params": {"today": AS_OF, "lookback_days": 60},
                         "reference_result": {"columns": ["x"], "rows": rows or [[1]]}, "check": check,
                         "expected_findings": must or [], "forbidden_findings": must_not or []},
            "label_source": "human_approved", "tags": tags or [], "notes": notes}


def write_root(tmp: Path, dev: list[dict], test: list[dict] | None = None,
               findings: dict[str, dict] | None = None, approved: list[str] | None = None) -> Path:
    """<tmp>/evals with the given cases; `findings` maps split → findings.json content."""
    root = tmp / "evals"
    for split, cases in (("dev", dev), ("test", test or [])):
        d = root / "data" / "agent" / split
        d.mkdir(parents=True, exist_ok=True)
        (d / "cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cases))
        (d / "findings.json").write_text(json.dumps((findings or {}).get(split, {}), indent=2) + "\n")
    (root / "test_approvals.json").write_text(json.dumps({"approved": approved or []}))
    return root


def agent_world(tmp: Path, script, **env):
    """The T-059 world plus a predictor for the runner."""
    from tutor.evals.runner import AgentPredictor

    w = make_world(tmp, script, **env)
    return w, AgentPredictor(w.settings, client=w.client)


def run_suite(tmp: Path, root: Path, predictor, settings, *, split: str = "dev", **kw) -> dict:
    """Runs with no graders unless a test passes some: these cases' answer keys are placeholders (T-064 corr.)."""
    from tutor.evals.runner import run

    kw.setdefault("graders", [])
    return run("agent", split, predictor=predictor, settings=settings, root=root,
               results_dir=tmp / "results", **kw)


class FakeJudgeClient:
    """Stands in for the judge's `LLMClient` (T-067; no network). Records every structured call; `verdict`
    builds the reply from the variables the judge was sent (default: every theme matches, every expected
    finding present, every forbidden one absent, prose met)."""

    COST = 0.001

    def __init__(self, verdict=None):
        self.calls: list[dict] = []
        self.verdict = verdict

    def model_for(self, field, model=None):
        from types import SimpleNamespace

        return SimpleNamespace(provider="openai", model="judge-fake")

    def structured(self, *, field, prompt, variables, output, run_id, model=None):
        import re
        from types import SimpleNamespace

        self.calls.append({"field": field, "prompt": prompt, "variables": variables, "run_id": run_id,
                           "text": prompt.substitute(variables)})
        if self.verdict is not None:
            data = self.verdict(variables)
        else:
            data = {"themes": [{"id": t, "reason": "same mistake", "matches": True}
                               for t in re.findall(r"^(T\d+)\.", variables["themes"], re.M)],
                    "findings": [{"id": f, "reason": "as said", "present": f.startswith("E")}
                                 for f in re.findall(r"^([EF]\d+)\.", variables["expected_findings"] + "\n"
                                                     + variables["forbidden_findings"], re.M)],
                    "prose": {"reason": "all in the claims", "met": True}}
        return SimpleNamespace(output=output.model_validate(data),
                               usage=SimpleNamespace(cost_usd=self.COST, input_tokens=1000, output_tokens=100))
