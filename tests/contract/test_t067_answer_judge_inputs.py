"""T-067 contract: what the answer judge is sent (architecture §17.7; rule 1; D-101). Tester-owned.

The judge may see the question, the answer and its claims, the cited sessions' explanations and summaries, and the
findings' text. It must never see the reference SQL or result, the case's notes or tags, or a finding's source:
a sentinel planted in each of those must not reach the judge, while the allowed parts do.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

from _agent_suite import FakeJudgeClient  # noqa: E402

from evals.graders.agent_answer_judge import AgentAnswerJudge  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

SENTINEL = "SENTINEL-7f3a"
COIN = "21e52f21-2cd5-52a0-9ddb-ef12de1b1471"
COIN2 = "a930d55d-9545-f0f3-ee88-9fe46f2c7a8c"


def planted_case():
    expected = {"kind": "judgment", "check": "gaps", "expected_lookback_days": 60,
                "reference_sql": f"SELECT '{SENTINEL}' AS sql_marker",
                "reference_params": {"today": "2026-12-01", "lookback_days": 60},
                "reference_result": {"columns": ["label"], "rows": [[f"{SENTINEL}-row"]]},
                "expected_findings": ["c.must.1"], "forbidden_findings": ["c.must-not.1"]}
    case = SimpleNamespace(case_id="agent-dev-099", split="dev", question="What do I keep missing in DP?",
                           expected=expected, tags=[f"{SENTINEL}-tag"], notes=f"{SENTINEL}-note")
    findings = {"c.must.1": {"case_id": "agent-dev-099", "kind": "must", "source": f"theme:{SENTINEL}-source",
                             "text": "Greedy choices instead of comparing options."},
                "c.must-not.1": {"case_id": "agent-dev-099", "kind": "must_not", "source": f"decoy:{SENTINEL}-decoy",
                                 "text": "That a one-off mistake keeps happening."}}
    return case, findings


ANSWER = {"answer": "In DP you keep taking the greedy choice.", "lookback_days": 60, "topics": [], "problems": [],
          "gaps": [{"label": "dynamic_programming",
                    "failure_types": {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0,
                                      "did_not_finish": 0, "over_time": 0},
                    "themes": [{"theme": "greedy instead of comparing choices", "session_ids": [COIN, COIN2]}]}]}


def sent_text():
    case, findings = planted_case()
    client = FakeJudgeClient()
    AgentAnswerJudge().grade(case, {"answer": ANSWER}, GradeContext(client=client, findings=findings))
    (call,) = client.calls
    return call["text"]


def test_no_reference_sql_result_notes_tags_or_finding_source_reaches_the_judge():
    assert SENTINEL not in sent_text()


def test_the_allowed_parts_do_reach_the_judge():
    text = sent_text()
    assert "What do I keep missing in DP?" in text
    assert "In DP you keep taking the greedy choice." in text
    assert "greedy instead of comparing choices" in text
    assert "Greedy choices instead of comparing options." in text and "That a one-off mistake keeps happening." in text
    assert "It always took the largest coin that fit" in text          # coin-change's failure explanation
    assert '"wrong_approach": 2' in text                                # the claims block


def test_the_judge_module_never_reads_the_reference_query():
    src = (REPO / "evals/graders/agent_answer_judge.py").read_text()
    for read in ("reference_sql", "reference_result", ".notes", ".tags", "[\"source\"]", "['source']"):
        assert read not in src, read
