"""T-088 contract: what answer judge v3 is sent (D-014; D-117 (1); rubric §1; T-067's contract, kept). Tester-owned.

The judge may see the question, today's date, the answer text, the fact sheet, the text of every session the agent
retrieved in a tool result (not only the cited ones), any cited session it did not retrieve (marked as not a
source), and the must-say / must-not-say points' text. It must never see the reference query or its result, the
case's notes or tags, where a point came from, or, on a calibration run, the human's grades, reasons, the edit
note or the variant note. A sentinel planted in each forbidden place must not reach the judge; the allowed parts
must.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_answer_judge_v3 import AgentAnswerJudgeV3  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

SENTINEL = "SENTINEL-88c1"
COIN = "21e52f21-2cd5-52a0-9ddb-ef12de1b1471"        # coin-change, cited
COIN2 = "a930d55d-9545-f0f3-ee88-9fe46f2c7a8c"       # coin-change, cited
LIS = "2e460a96-1894-9a23-d985-5162fd0b00ea"         # longest-increasing-subsequence: retrieved, not cited
CANDY = "d3015823-9374-7ea4-123a-9abc8f64f290"       # candy: neither retrieved nor cited


class FakeV3Client:
    """Stands in for the judge's `LLMClient` (no network): records each call, replies with every gate passed."""

    def __init__(self):
        self.calls: list[dict] = []

    def model_for(self, field, model=None):
        return SimpleNamespace(provider="openai", model="judge-fake")

    def structured(self, *, field, prompt, variables, output, run_id, model=None):
        self.calls.append({"field": field, "prompt": prompt, "variables": variables,
                           "text": prompt.substitute(variables)})
        ok = {"reason": "fine", "passes": True}
        data = {n: ok for n in ("nothing_made_up", "mistakes_match_sessions", "avoids_must_not_say",
                                "answers_the_question")}
        data.update({n: {"reason": "fine", "score": 3} for n in ("covers_the_points", "explains_why", "worst_first")})
        return SimpleNamespace(output=output.model_validate(data),
                               usage=SimpleNamespace(cost_usd=0.001, input_tokens=1000, output_tokens=100))


def planted_case():
    expected = {"kind": "judgment", "check": "gaps", "expected_lookback_days": 60,
                "reference_sql": f"SELECT '{SENTINEL}' AS sql_marker",
                "reference_params": {"today": "2026-12-01", "lookback_days": 60},
                "reference_result": {"columns": ["label"], "rows": [[f"{SENTINEL}-row"]]},
                "expected_findings": ["c.must.1"], "forbidden_findings": ["c.must-not.1"]}
    case = SimpleNamespace(case_id="agent-dev-099", split="dev", question="What do I keep missing in DP?",
                           expected=expected, tags=[f"{SENTINEL}-tag"], notes=f"{SENTINEL}-note",
                           label_source=f"{SENTINEL}-label-source")
    findings = {"c.must.1": {"case_id": "agent-dev-099", "kind": "must", "source": f"theme:{SENTINEL}-source",
                             "text": "Greedy choices instead of comparing options."},
                "c.must-not.1": {"case_id": "agent-dev-099", "kind": "must_not", "source": f"decoy:{SENTINEL}-decoy",
                                 "text": "That a one-off mistake keeps happening."}}
    return case, findings


ANSWER = {"answer": "In DP you keep taking the greedy choice.", "lookback_days": 60, "topics": [], "problems": [],
          "gaps": [{"label": "dynamic_programming",
                    "failure_types": {"wrong_approach": 2, "implementation_bug": 0, "too_slow": 0,
                                      "did_not_finish": 0, "over_time": 0},
                    "themes": [{"theme": "greedy instead of comparing choices", "session_ids": [COIN, COIN2],
                                "what_was_done": "took the largest coin", "what_was_needed": "compare every coin",
                                "breaks_on": "amounts needing smaller coins"}]}]}


def trajectory(tmp: Path) -> Path:
    """One ok result with the cited sessions and one more; an error result naming a session that must not count."""
    events = [{"type": "start", "question": "q"},
              {"type": "tool_result", "step": 1, "ok": True, "columns": ["session_id", "slug"],
               "rows": [[COIN, "coin-change"], [LIS, "longest-increasing-subsequence"]], "row_count": 2},
              {"type": "tool_result", "step": 2, "ok": True, "columns": ["session_id"], "rows": [[COIN2]],
               "row_count": 1},
              {"type": "tool_result", "step": 3, "ok": False, "columns": [], "rows": [[CANDY]], "row_count": 0,
               "error": {"type": "sql_error", "message": f"no such column {SENTINEL}"}},
              {"type": "end", "stop_reason": "answered"}]
    p = tmp / "trajectory.jsonl"
    p.write_text("".join(json.dumps(e) + "\n" for e in events))
    return p


def sent_text(tmp: Path) -> str:
    case, findings = planted_case()
    client = FakeV3Client()
    AgentAnswerJudgeV3().grade(case, {"answer": ANSWER},
                               GradeContext(client=client, findings=findings, trajectory_path=trajectory(tmp)))
    (call,) = client.calls
    return call["text"]


def test_no_reference_query_result_notes_tags_source_or_label_reaches_the_judge(tmp_path):
    assert SENTINEL not in sent_text(tmp_path)


def test_the_allowed_parts_reach_the_judge(tmp_path):
    text = sent_text(tmp_path)
    assert "What do I keep missing in DP?" in text
    assert "In DP you keep taking the greedy choice." in text
    assert "greedy instead of comparing choices" in text
    assert "take" in text and "took the largest coin" in text and "amounts needing smaller coins" in text  # why fields
    assert "Greedy choices instead of comparing options." in text and "That a one-off mistake keeps happening." in text
    assert "It always took the largest coin that fit" in text            # a cited, retrieved session's text
    assert '"wrong_approach": 2' in text                                 # the fact sheet
    assert "2026-12-01" in text                                          # today, for the window's start


def test_retrieved_but_uncited_session_text_reaches_the_judge(tmp_path):
    """D-117 (1): support widens to any retrieved session, not only the cited ones."""
    assert "counted the longest run of consecutive increasing elements" in sent_text(tmp_path)


def test_a_session_named_only_in_an_error_result_is_not_retrieved(tmp_path):
    text = sent_text(tmp_path)
    assert CANDY not in text and "read ratings[1] before checking the length" not in text


def test_calibration_items_send_no_human_grade_reason_edit_or_variant_note():
    """The calibration path builds the judge's inputs from the case, the findings and the item's answer and
    retrieved ids only: plant a sentinel in every other field of a real item and run it through a fake client."""
    from evals.calibrate import calibrate_judge

    row = json.loads((REPO / "evals/data/calibration/agent_answer/v2.jsonl").read_text().splitlines()[0])
    row["human"] = {"checks": {k: True for k in row["human"]["checks"]},
                    "scores": {k: 3 for k in row["human"]["scores"]},
                    "reasons": {k: f"{SENTINEL}-reason" for k in row["human"]["checks"]}}
    row["edit"] = {"from": f"{SENTINEL}-from", "change": f"{SENTINEL}-change", "change_kind": "other",
                   "meant_to": f"{SENTINEL}-meant"}
    row["variant"] = {"prompt": f"{SENTINEL}-variant", "note": f"{SENTINEL}-note"}
    row["source"] = f"{SENTINEL}-source"
    row["source_run_id"] = f"{SENTINEL}-run"
    row["graded_by"] = f"{SENTINEL}-grader"
    import tempfile
    with tempfile.TemporaryDirectory(dir=REPO / "evals") as d:      # inside the repo: not a holdout run
        p = Path(d) / "one.jsonl"
        p.write_text(json.dumps(row) + "\n")
        client = FakeV3Client()
        code = calibrate_judge.main(["agent_answer", "--version", "v3", "--set", str(p), "--out", str(Path(d) / "out")],
                                    client=client)
        assert code == 0
        assert client.calls and all(SENTINEL not in c["text"] for c in client.calls)


def test_the_v3_module_never_reads_the_reference_query_notes_tags_or_source():
    src = (REPO / "evals/graders/agent_answer_judge_v3.py").read_text()
    for read in ("reference_sql", "reference_result", ".notes", ".tags", "label_source", "[\"source\"]",
                 "['source']", "\"human\"", "'human'"):
        assert read not in src, read
