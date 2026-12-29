"""T-088: calibrating judge v3 (`evals/calibrate/calibrate_judge.py agent_answer --version v3`; D-117 (8), D-119;
labelling guide §6-7; T-086's guard). Tester-owned; a fake client stands in for the judge (no LLM call).

Done when, as tests:
- a v3 run reads rubric-v1 records, judges each answer with its dev case, the dev points and the item's retrieved
  session ids, and writes per item `{item_id, case_id, gates, scores, reasons}` beside the human's grades, plus
  `agreement.rubric_agreement`'s per-gate and per-score numbers and this run's pass/fail;
- it refuses (exit 2, before any call) when an item's question, points or retrieved session text differ from what
  the dev case, the dev findings and the fixture give now;
- the holdout guard holds for v3: a `--set` outside the repo with an `--out` inside is refused before any call; a
  holdout run prints aggregates only (no item id, reason or disagreement);
- it loads the dev split only.
"""

import ast
import json
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.calibrate import calibrate_judge  # noqa: E402

CAL = REPO / "evals" / "data" / "calibration" / "agent_answer" / "v2.jsonl"
GATES = ("answers_the_question", "nothing_made_up", "avoids_must_not_say", "mistakes_match_sessions")
SCORES = ("covers_the_points", "explains_why", "worst_first")


class HumanEcho:
    """A fake judge that gives each item the grades in `by_question` (else every gate passed, every score 3)."""

    def __init__(self, reply=None):
        self.calls = []
        self.reply = reply or (lambda v: {})

    def model_for(self, field, model=None):
        return SimpleNamespace(provider="openai", model="gpt-5.5")

    def structured(self, *, field, prompt, variables, output, run_id, model=None):
        self.calls.append(variables)
        data = {n: {"reason": f"judge {n}", "passes": True} for n in GATES}
        data.update({n: {"reason": f"judge {n}", "score": 3} for n in SCORES})
        for k, v in self.reply(variables).items():
            data[k] = {**data[k], **v}
        return SimpleNamespace(output=output.model_validate(data),
                               usage=SimpleNamespace(cost_usd=0.01, input_tokens=1, output_tokens=1))


def rows(n=3):
    return [json.loads(x) for x in CAL.read_text().splitlines() if x.strip()][:n]


@pytest.fixture
def inside():
    d = Path(tempfile.mkdtemp(dir=REPO / "evals", prefix="t088-"))      # inside the repo: not a holdout
    yield d
    shutil.rmtree(d, ignore_errors=True)


def write(path: Path, rs: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in rs))
    return path


def run(set_path: Path, out: Path, client) -> int:
    return calibrate_judge.main(["agent_answer", "--version", "v3", "--set", str(set_path), "--out", str(out)],
                                client=client)


def test_a_v3_run_writes_per_item_gates_scores_reasons_and_the_agreement(inside):
    rs = rows(3)
    client = HumanEcho()
    assert run(write(inside / "s.jsonl", rs), inside / "out", client) == 0
    assert len(client.calls) == 3
    (res_file,) = (inside / "out").glob("agent-answer-judge-v3-*.json")
    res = json.loads(res_file.read_text())
    assert res["version"] == "v3" and res["model"] == "openai:gpt-5.5" and res["n_items"] == 3
    assert set(res["checks"]) == set(GATES) and set(res["scores"]) == set(SCORES)
    assert isinstance(res["passes"], bool) and len(res["set_sha256"]) == 64
    for item, r in zip(res["items"], rs, strict=True):
        assert item["item_id"] == r["item_id"] and item["case_id"] == r["case_id"]
        assert set(item["gates"]) == set(GATES) and set(item["scores"]) == set(SCORES)
        assert item["human"] == r["human"]
        assert all(item["reasons"].values())


def test_the_judge_gets_the_items_retrieved_sessions(inside):
    r = next(x for x in rows(34) if len(x["retrieved_session_ids"]) > 3)
    client = HumanEcho()
    assert run(write(inside / "s.jsonl", [r]), inside / "out", client) == 0
    text = client.calls[0]["retrieved_sessions"].partition("NOT retrieved")[0]
    assert all(sid in text for sid in r["retrieved_session_ids"])


def test_a_judge_that_matches_the_human_passes_and_agreement_is_computed_per_criterion(inside):
    rs = rows(34)
    by_q = {}
    for r in rs:     # echo the human's grades back: gates where code decides N/A come back N/A by code anyway
        by_q.setdefault((r["question"], r["answer"]["answer"]), r["human"])

    def reply(v):
        h = by_q[(v["question"], v["answer"])]
        out = {n: {"passes": h["checks"][n]} for n in GATES}
        out.update({n: {"score": h["scores"][n]} for n in SCORES})
        return out

    assert run(write(inside / "s.jsonl", rs), inside / "out", HumanEcho(reply)) == 0
    res = json.loads(next((inside / "out").glob("*.json")).read_text())
    assert all(p["agreement"] == 1.0 for p in res["checks"].values())
    assert all(p["exact"] == 1.0 for p in res["scores"].values())


def test_inputs_that_drifted_from_the_dev_case_are_refused_before_any_call(inside, capsys):
    r = rows(1)[0]
    r = {**r, "points": {"must_say": ["something else"], "must_not_say": r["points"]["must_not_say"]}}
    client = HumanEcho()
    assert run(write(inside / "s.jsonl", [r]), inside / "out", client) == 2
    assert client.calls == [] and "points differ" in capsys.readouterr().err
    r2 = rows(1)[0]
    r2["retrieved_sessions"][0] = {**r2["retrieved_sessions"][0], "timeline_summary": "changed"}
    assert run(write(inside / "s2.jsonl", [r2]), inside / "out", client) == 2 and client.calls == []


def test_a_holdout_set_with_out_inside_the_repo_is_refused_before_any_call(tmp_path, inside):
    client = HumanEcho()
    assert run(write(tmp_path / "holdout.jsonl", rows(2)), inside / "out", client) == 2
    assert client.calls == [] and not (inside / "out").exists()


def test_a_holdout_run_prints_aggregates_only(tmp_path, capsys):
    rs = rows(4)
    client = HumanEcho(lambda v: {"nothing_made_up": {"passes": False}, "explains_why": {"score": 0}})
    assert run(write(tmp_path / "holdout.jsonl", rs), tmp_path / "out", client) == 0
    out = capsys.readouterr().out
    assert "check nothing_made_up" in out and "score explains_why" in out
    for r in rs:
        assert r["item_id"] not in out
    assert "judge nothing_made_up" not in out                    # no judge reason
    res = json.loads(next((tmp_path / "out").glob("*.json")).read_text())
    assert res["calibration_set"] == "outside the repo"


def test_the_v3_path_loads_only_the_dev_split():
    tree = ast.parse((REPO / "evals/calibrate/calibrate_judge.py").read_text())
    (fn,) = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_agent_answer_rubric"]
    calls = {(n.func.id, tuple(a.value for a in n.args if isinstance(a, ast.Constant)))
             for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id in ("load_cases", "load_findings")}
    assert calls == {("load_cases", ("agent", "dev")), ("load_findings", ("dev",))}
    assert not [n for n in ast.walk(fn) if isinstance(n, ast.Constant) and n.value == "test"]
