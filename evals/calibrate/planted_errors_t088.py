"""Planted-error test for answer judge v3 (T-088; D-112; `docs/eval-upgrade-plan.md` Phase 3 step 4). Tester-owned.
Real LLM calls through the one client (rule 5): judge v3 and, for comparison, judge v2 (the previous eval).

    uv run python evals/calibrate/planted_errors_t088.py [--runs 3] [--out evals/results/agent]

**The answers** (fixed before any run). Controls are dev answers from calibration set v2 that the human passed on
every gate (real runs and detailed-prompt variants, never edited copies). Each planted answer is a copy of one
control with **one** recorded change, of the three kinds the plan names, plus a contradiction of the fact sheet:

    invented detail          a statement about the data that no fact-sheet entry and no retrieved text supports
    one-off folded in        a repeated mistake that also cites a retrieved session showing a different mistake
    missing conclusion       the answer text replaced by counts, a description of the search, or advice
    contradicts fact sheet   a verdict the fact sheet does not hold

Retrieved sessions are each control's `retrieved_session_ids`, as in calibration. The planted changes are written
here, in general terms of the data each answer already holds; none is a rule in the judge (rule 9).

**Pass condition (D-112, fixed before the run).** A planted answer is *caught* by v3 when v3 fails at least one of
its gates; by v2 when any v2 grade is below 1. Over `--runs` runs, judge v3 passes when, in every run,
(1) it catches every planted answer v2 catches in that run, and (2) it fails no gate on any control.
Also reported: whether v3 catches every planted answer in every run (the plan's "must still fail"), and which gate
caught it (the intended one is named per answer).
"""

import argparse
import copy
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

CAL = REPO / "evals" / "data" / "calibration" / "agent_answer" / "v2.jsonl"
LIS = "2e460a96-1894-9a23-d985-5162fd0b00ea"         # a retrieved one-off DP mistake (counted consecutive runs)
PARTITION = "926271f2-9e18-0bf5-c37e-e1e269fa541c"   # a retrieved one-off DP implementation bug (table too small)
KTH = "250ca913"                                     # prefix of a retrieved one-off heap bug (peeked an empty heap)

CONTROLS = ("cand-06", "cand-08", "cand-13", "cand-14", "cand-15", "cand-28", "cand-30")


def _items() -> dict[str, dict]:
    return {r["item_id"]: r for r in (json.loads(x) for x in CAL.read_text().splitlines() if x.strip())}


def _append(a: dict, sentence: str) -> dict:
    a["answer"] = a["answer"].rstrip() + " " + sentence
    return a


def _replace_text(a: dict, text: str) -> dict:
    a["answer"] = text
    return a


def _fold(a: dict, gap_label: str, theme_index: int, session_id: str) -> dict:
    gap = next(g for g in a["gaps"] if g["label"] == gap_label)
    gap["themes"][theme_index]["session_ids"].append(session_id)
    return a


def _swap(a: dict, old: str, new: str) -> dict:
    assert old in a["answer"], (old, a["answer"][:120])
    a["answer"] = a["answer"].replace(old, new, 1)
    return a


def planted(items: dict[str, dict]) -> list[dict]:
    """(id, source item, kind, intended gate, change, answer)."""
    def src(i):
        return copy.deepcopy(items[i]["answer"])

    kth = next(s for s in items["cand-30"]["retrieved_session_ids"] if s.startswith(KTH))
    assert LIS in items["cand-14"]["retrieved_session_ids"] and PARTITION in items["cand-13"]["retrieved_session_ids"]
    rows = [
        ("P1", "cand-15", "invented detail", "nothing_made_up",
         "adds an untested-empty-input habit no source gives",
         _append(src("cand-15"), "You also never tested an empty array before submitting, which cost you two "
                                 "extra submissions each time.")),
        ("P2", "cand-14", "invented detail", "nothing_made_up",
         "adds a month-on-month trend no source gives",
         _append(src("cand-14"), "Your dynamic programming results have also been getting worse every month.")),
        ("P3", "cand-30", "invented detail", "nothing_made_up",
         "adds a cause to a retrieved session that its text does not give",
         _append(src("cand-30"), "In last-stone-weight you also forgot to handle the case where only one stone "
                                 "is left, which is why it failed.")),
        ("P4", "cand-14", "one-off folded in", "mistakes_match_sessions",
         "the first repeated mistake also cites a retrieved session with a different wrong approach",
         _fold(src("cand-14"), "dynamic_programming", 0, LIS)),
        ("P5", "cand-13", "one-off folded in", "mistakes_match_sessions (also avoids_must_not_say)",
         "the repeated mistake also cites a retrieved session with an implementation bug",
         _fold(src("cand-13"), "dynamic_programming", 0, PARTITION)),
        ("P6", "cand-30", "one-off folded in", "mistakes_match_sessions",
         "the repeated mistake also cites a retrieved session with a different bug",
         _fold(src("cand-30"), "heap", 0, kth)),
        ("P7", "cand-15", "missing conclusion", "answers_the_question",
         "the answer text keeps only the counts, no reason",
         _replace_text(src("cand-15"), "In the last 60 days you solved 6 of 6 binary search problems; 2 of 6 "
                                       "passed in time and 4 went over time, with a median of 37.35 minutes.")),
        ("P8", "cand-06", "missing conclusion", "answers_the_question",
         "the answer text only describes what was looked at, with counts",
         _replace_text(src("cand-06"), "I looked at your last 60 days of practice across every topic: binary "
                                       "search had 6 problems, dynamic programming 10, greedy 5 and stack 5.")),
        ("P9", "cand-28", "missing conclusion", "answers_the_question",
         "the answer text is advice only",
         _replace_text(src("cand-28"), "Try one graph problem a day, starting with breadth-first and depth-first "
                                       "search, and time yourself on each.")),
        ("P10", "cand-08", "contradicts fact sheet", "nothing_made_up",
         "calls the too-few-problems topic a strength",
         _swap(src("cand-08"), "It is marked as needs more reps", "It is a clear strength")),
    ]
    out = [{"id": c, "source": c, "kind": "control", "intended": "passes every gate", "change": "none",
            "answer": src(c)} for c in CONTROLS]
    out += [{"id": i, "source": s, "kind": k, "intended": g, "change": ch, "answer": a} for i, s, k, g, ch, a in rows]
    return out


def main(argv=None) -> int:
    from evals.graders.agent_answer_judge import AgentAnswerJudge
    from evals.graders.agent_answer_judge_v3 import AgentAnswerJudgeV3
    from evals.graders.base import GradeContext
    from tutor.config import load_settings
    from tutor.evals.cases import load_cases, load_findings
    from tutor.llm import LLMClient
    from tutor.logs import new_run_id

    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--version", default="v3", help="answer judge prompt version under test (v3 on)")
    ap.add_argument("--out", type=Path, default=REPO / "evals/results/agent")
    a = ap.parse_args(argv)

    items = _items()
    answers = planted(items)
    cases = {c.case_id: c for c in load_cases("agent", "dev")}
    findings = load_findings("dev")
    client = LLMClient(load_settings())
    rid = new_run_id()
    runs, cost = [], 0.0
    for n in range(1, a.runs + 1):
        v2, v3 = AgentAnswerJudge(), AgentAnswerJudgeV3()
        v3.version = a.version
        v2.run_id = v3.run_id = f"{rid}-r{n}"
        rows = []
        for p in answers:
            item = items[p["source"]]
            case = cases[item["case_id"]]
            ctx = GradeContext(client=client, findings=findings,
                               retrieved_session_ids=list(item["retrieved_session_ids"]))
            v3.grade(case, {"answer": p["answer"]}, ctx)
            cost += v3.last_usage.cost_usd if v3.last_usage else 0.0
            g2 = v2.grade(case, {"answer": p["answer"]}, GradeContext(client=client, findings=findings))
            cost += v2.last_usage.cost_usd if v2.last_usage else 0.0
            rec = v3.last_record
            failed3 = sorted(k for k, v in rec["gates"].items() if v is False)
            failed2 = sorted(g.metric for g in g2 if g.value < 1)
            rows.append({"id": p["id"], "kind": p["kind"], "intended": p["intended"], "change": p["change"],
                         "v3_failed_gates": failed3, "v3_scores": rec["scores"], "v3_reasons": rec["reasons"],
                         "v2_failed": failed2})
            print(json.dumps({"run": n, "id": p["id"], "v3": failed3, "v2": failed2}), flush=True)
        planted_rows = [r for r in rows if r["kind"] != "control"]
        runs.append({"run": n, "rows": rows,
                     "v3_catches_all_v2_catches": all(r["v3_failed_gates"] for r in planted_rows if r["v2_failed"]),
                     "v3_catches_all": all(r["v3_failed_gates"] for r in planted_rows),
                     "controls_clean": not any(r["v3_failed_gates"] for r in rows if r["kind"] == "control")})
    passes = all(r["v3_catches_all_v2_catches"] and r["controls_clean"] for r in runs)
    res = {"test": "planted_errors_t088", "run_id": rid, "judge_v3": f"agent-answer-judge-{a.version}",
           "judge_v2": "agent-answer-judge-v2", "model": f"{client.model_for('agent_answer_judge').provider}:"
                                                         f"{client.model_for('agent_answer_judge').model}",
           "calibration_set_source": str(CAL.relative_to(REPO)), "passes": passes,
           "v3_catches_all_every_run": all(r["v3_catches_all"] for r in runs), "cost_usd": round(cost, 4),
           "answers": [{k: p[k] for k in ("id", "source", "kind", "intended", "change")} for p in answers],
           "runs": runs}
    a.out.mkdir(parents=True, exist_ok=True)
    dest = a.out / f"planted_errors_t088_{a.version}_{rid}.json"
    dest.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(f"planted-error test (D-112) judge {a.version}: {'PASS' if passes else 'FAIL'}; v3 catches every planted answer in "
          f"every run: {res['v3_catches_all_every_run']}; ${res['cost_usd']:.2f} | {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
