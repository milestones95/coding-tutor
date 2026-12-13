"""T-068 contract: the answer judge is calibrated on dev only (rule 2; T-068 "Not included: test-split outputs").
Tester-owned.

No calibration item comes from a test case, no test finding's text appears in the set, and the calibration
script loads the dev cases and the dev answer key only.
"""

import ast
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CAL = REPO / "evals" / "data" / "calibration" / "agent_answer" / "v1.jsonl"
SCRIPT = REPO / "evals" / "calibrate" / "calibrate_judge.py"


def test_no_calibration_item_is_a_test_case_or_carries_a_test_finding():
    text = CAL.read_text()
    test_ids = [json.loads(x)["case_id"] for x in (REPO / "evals/data/agent/test/cases.jsonl").read_text().splitlines()
                if x.strip()]
    test_findings = json.loads((REPO / "evals/data/agent/test/findings.json").read_text())
    for cid in test_ids:
        assert cid not in text
    for fid, f in test_findings.items():
        assert fid not in text and f["text"] not in text


def test_the_calibration_script_loads_only_the_dev_split_for_the_answer_judge():
    tree = ast.parse(SCRIPT.read_text())
    (fn,) = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_agent_answer"]
    calls = {(n.func.id, tuple(a.value for a in n.args if isinstance(a, ast.Constant)))
             for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id in ("load_cases", "load_findings")}
    assert calls == {("load_cases", ("agent", "dev")), ("load_findings", ("dev",))}
    assert not [n for n in ast.walk(fn) if isinstance(n, ast.Constant) and n.value == "test"]
