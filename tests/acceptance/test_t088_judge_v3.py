"""T-088: answer judge v3, its prompt and its grader (rubric-v1 + amendments 1-8; D-117 (3), (4), (7); D-119;
`docs/eval-upgrade-plan.md` Phase 3 step 1). Tester-owned; no LLM call (a fake client stands in).

Done when, as tests:
- the prompt is versioned and in the manifest, v1 and v2 unchanged;
- it grades the rubric's four gates and three 0-3 scores, a reason before each verdict, with the rubric's rules
  (widened support, extra true detail, N/A rules, the most-common-level rule, worst_first's applicability);
- rule 9: it names no fixture problem, dev question, case id or calibration item, and copies no 6-word run of
  fixture text and no 8-word run of a calibration answer, point or reason;
- the grader returns per case `{case_id, gates, scores, reasons}`; metric ids are the new names; scores keep their
  level; N/A gives no grade; code decides whether avoids_must_not_say and mistakes_match_sessions apply; a judge that
  gives no verdict on a gate that applies fails it; no answer, no call;
- the code-decided halves stay in code: the judge's prompt never asks it to rank topics, and the v3 grader emits no
  `claims.*` metric;
- "retrieved" sessions come from ok tool results in the trajectory; the session text the judge reads equals the text
  the human graded from, for every calibration item.
"""

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace


REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests" / "acceptance"))

from test_t084_rubric import fixture_slugs, fixture_texts, fixture_titles, ngrams, words  # noqa: E402

from evals.graders import agent_answer_judge_v3 as v3  # noqa: E402
from evals.graders.base import Grade, GradeContext  # noqa: E402

PROMPT = REPO / "prompts" / "judges" / "agent_answer" / "v3.md"
CAL = REPO / "evals" / "data" / "calibration" / "agent_answer" / "v2.jsonl"
DEV_CASES = REPO / "evals" / "data" / "agent" / "dev" / "cases.jsonl"
GATES = ("answers_the_question", "nothing_made_up", "avoids_must_not_say", "mistakes_match_sessions")
SCORES = ("covers_the_points", "explains_why", "worst_first")

COIN = "21e52f21-2cd5-52a0-9ddb-ef12de1b1471"
COIN2 = "a930d55d-9545-f0f3-ee88-9fe46f2c7a8c"
LIS = "2e460a96-1894-9a23-d985-5162fd0b00ea"


def body() -> str:
    return PROMPT.read_text().split("\n---\n", 1)[1] if PROMPT.is_file() else ""     # after the front matter


def instructions() -> str:
    """The prompt's rules, without the input template at the end."""
    return body().split("\nQuestion:\n", 1)[0]


def section(name: str) -> str:
    text = instructions()
    m = re.search(rf"^### \d\. {name}\b.*?$(.*?)(?=^### |\Z)", text, re.M | re.S)
    assert m, f"no section for {name}"
    return m.group(1)


# ------------------------------------------------------------------ the prompt file

def test_v3_is_in_the_manifest_with_v1_and_v2_unchanged():
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((REPO / "prompts/manifest.json").read_text())
    for v in ("v1", "v2", "v3"):
        assert f"judges/agent_answer/{v}.md" in manifest
    assert manifest["judges/agent_answer/v1.md"].startswith("a972e6ff")
    assert manifest["judges/agent_answer/v2.md"].startswith("70ea8810")
    assert not [x for x in check_manifest() if "agent_answer" in x]
    p = load_prompt("judges/agent_answer", "v3")
    assert set(p.variables) == {"question", "today", "answer", "fact_sheet", "retrieved_sessions", "must_say",
                                "must_not_say"}


def test_the_prompt_names_every_gate_and_score_with_its_own_section():
    for n in GATES + SCORES:
        assert len(words(section(n))) >= 30, n


def test_a_reason_comes_before_every_verdict_and_null_means_not_applicable():
    text = instructions()
    assert re.search(r"first give a one-sentence reason", text)
    assert "then the verdict" in text
    assert re.search(r"Use null for a\s+check or score that does not apply", text)


def test_the_output_schema_puts_the_reason_first_in_every_verdict():
    for model in (v3.CheckVerdict, v3.ScoreVerdict):
        assert list(model.model_fields)[0] == "reason"
    assert list(v3.AgentAnswerJudgeV3Output.model_fields) == [
        "nothing_made_up", "mistakes_match_sessions", "avoids_must_not_say", "answers_the_question",
        "covers_the_points", "explains_why", "worst_first"]       # the labelling guide's grading order


def test_support_is_widened_to_any_retrieved_session():
    s = section("nothing_made_up")
    assert "(a) the fact sheet" in s
    assert re.search(r"\(b\) the text of any retrieved session, whether a repeated mistake cites it or not", s)
    assert "(c) what follows directly from the fact sheet and the time window" in s
    for kept_out in ("not among the retrieved sessions", "trend or comparison", "goes beyond what the retrieved text",
                     "contradicts the fact sheet"):
        assert kept_out in s, kept_out
    assert "presents it as earlier\nhistory" in s or "presents it as earlier history" in s.replace("\n", " ")
    assert "count that is on no fact-sheet entry" in s


def test_the_rules_for_every_grade_are_stated():
    text = instructions()
    assert "Extra true detail never lowers anything" in text
    assert "Truth is checked, length is not" in text
    assert "Never lower one grade because another failed" in text
    assert "You never decide which topics are weakest or what order they go in" in text


def test_answers_the_question_is_about_the_kind_of_conclusion_not_truth():
    s = section("answers_the_question").replace("\n", " ")
    assert "kind of conclusion" in s and "not whether it is true" in s
    assert "naming one of several passes" in s
    for fail in ("only counts with no conclusion", "advice instead of an answer", "nothing was found"):
        assert fail in s, fail


def test_mistakes_match_sessions_keeps_the_v2_rule_plus_d107_and_the_why_fields():
    s = section("mistakes_match_sessions").replace("\n", " ")
    for rule in ("one specific mistake", "every", "same wrong algorithm or technique", "same kind of bug",
                 "same cause of the lost time", "different failure types never share", "stretched",
                 "what_was_done", "what_was_needed", "breaks_on"):
        assert rule in s, rule


def test_avoids_must_not_say_treats_a_repeated_mistake_as_a_claim():
    s = section("avoids_must_not_say").replace("\n", " ")
    assert "A repeated mistake is a claim" in s and "folds a one-off" in s and "allowed exception" in s


def test_covers_the_points_buckets_match_the_rubric():
    s = section("covers_the_points").replace("\n", " ")
    assert "at least one point, but no more than half" in s and "more than half, but not all" in s
    assert "With one point the score is 0 or 3; with two it is 0, 1 or 3" in s


def test_explains_why_applicability_and_the_most_common_level_rule():
    s = section("explains_why").replace("\n", " ")
    assert "asks **why** about the person's performance" in s
    assert "open-ended progress question that asks no \"why\"" in s       # amendment 4
    assert "A **gap** is a topic in the fact sheet's `gaps`" in s         # amendment 1
    assert "level **most** of the named gaps reach" in s and "lower of the tied levels" in s
    assert "strength" in s and "0 when it gives no reason at all" in s    # amendment 5
    assert "never code" in s


def test_worst_first_applies_only_to_a_named_ranking_word_or_choice():
    s = section("worst_first").replace("\n", " ")
    assert "Applies only" in s and "either/or choice" in s                 # amendment 8
    for word in ("weakest", "longest", "oldest first", "which first"):
        assert word in s, word
    assert "never makes one at all" in s and "answers_the_question already counts that miss" in s   # amendment 6
    assert "Items given one after another are an order" in s              # amendment 7 point 3
    assert "With one ranked item the score is 0 or 3" in s


# ------------------------------------------------------------------ rule 9

def test_the_prompt_names_no_fixture_problem_or_title():
    doc = body().lower()
    assert not [s for s in fixture_slugs() if re.search(rf"(?<![a-z0-9-]){re.escape(s)}(?![a-z0-9-])", doc)]
    assert not [t for t in fixture_titles() if re.search(rf"\b{re.escape(t.lower())}\b", doc)]


def test_the_prompt_copies_no_six_word_run_of_fixture_text():
    mine = ngrams(body(), 6)
    hits = [t for t in fixture_texts() if ngrams(t, 6) & mine]
    assert not hits, hits


def test_the_prompt_quotes_no_dev_question_case_id_or_calibration_item():
    doc = " ".join(words(body()))
    questions = [json.loads(x)["question"] for x in DEV_CASES.read_text().splitlines() if x.strip()]
    assert not [q for q in questions if " ".join(words(q)) in doc]
    assert not re.search(r"\b(?:agent-)?(?:dev|test)-\d{2,3}\b|\bcand-\d+\b", body())
    rubric = (REPO / "evals/graders/agent_answer_rubric.md").read_text()
    mine = ngrams(body(), 8) - ngrams(rubric, 8)      # wording shared with the rubric is the rubric's, not an item's
    for r in (json.loads(x) for x in CAL.read_text().splitlines() if x.strip()):
        texts = [r["answer"]["answer"], *r["human"]["reasons"].values(), *r["points"]["must_say"],
                 *r["points"]["must_not_say"]]
        hits = [t for t in texts if ngrams(t, 8) & mine]
        assert not hits, (r["item_id"], hits)


# ------------------------------------------------------------------ the grader

class FakeV3Client:
    def __init__(self, reply=None):
        self.calls: list[dict] = []
        self.reply = reply

    def model_for(self, field, model=None):
        return SimpleNamespace(provider="openai", model="judge-fake")

    def structured(self, *, field, prompt, variables, output, run_id, model=None):
        self.calls.append({"field": field, "variables": variables, "text": prompt.substitute(variables),
                           "prompt": prompt})
        data = {n: {"reason": f"{n} reason", "passes": True} for n in GATES}
        data.update({n: {"reason": f"{n} reason", "score": 2} for n in SCORES})
        for k, v in (self.reply or {}).items():
            data[k] = {**data[k], **v}
        return SimpleNamespace(output=output.model_validate(data),
                               usage=SimpleNamespace(cost_usd=0.002, input_tokens=1000, output_tokens=100))


def case(forbidden=True):
    return SimpleNamespace(case_id="agent-dev-099", question="What do I keep missing in DP?",
                           expected={"reference_params": {"today": "2026-12-01", "lookback_days": 60},
                                     "expected_findings": ["m1"], "forbidden_findings": ["n1"] if forbidden else []})


FINDINGS = {"m1": {"text": "a must-say point"}, "n1": {"text": "a must-not-say point"}}


def answer(themes=True):
    return {"answer": "Greedy in DP.", "lookback_days": 60, "topics": [], "problems": [],
            "gaps": [{"label": "dynamic_programming", "failure_types": {},
                      "themes": [{"theme": "greedy", "session_ids": [COIN, COIN2]}] if themes else []}]}


def grade(reply=None, *, forbidden=True, themes=True, retrieved=(COIN, COIN2)):
    j = v3.AgentAnswerJudgeV3()
    client = FakeV3Client(reply)
    gs = j.grade(case(forbidden), {"answer": answer(themes)},
                 GradeContext(client=client, findings=FINDINGS, retrieved_session_ids=list(retrieved)))
    return j, gs, client


def test_the_judge_is_version_v3_through_the_one_client():
    j, _, client = grade()
    assert (j.name, j.version, j.kind, j.field) == ("agent-answer-judge", "v3", "llm_judge", "agent_answer_judge")
    (call,) = client.calls
    assert call["prompt"].version == "v3" and call["field"] == "agent_answer_judge"


def test_per_case_output_has_gates_scores_and_a_reason_each():
    j, _, _ = grade()
    rec = j.last_record
    assert set(rec) == {"case_id", "gates", "scores", "reasons"}
    assert rec["case_id"] == "agent-dev-099"
    assert set(rec["gates"]) == set(GATES) and set(rec["scores"]) == set(SCORES)
    assert set(rec["reasons"]) == set(GATES + SCORES) and all(rec["reasons"].values())


def test_metric_ids_are_the_new_names_gates_one_or_zero_scores_their_level():
    _, gs, _ = grade({"nothing_made_up": {"passes": False}, "explains_why": {"score": 1}})
    by = {g.metric: g for g in gs}
    assert set(by) == set(GATES + SCORES)
    assert by["nothing_made_up"].value == 0.0 and by["answers_the_question"].value == 1.0
    assert by["explains_why"].value == 1.0 and by["covers_the_points"].value == 2.0
    assert by["nothing_made_up"].detail == "nothing_made_up reason"
    assert not [m for m in by if m.startswith(("claims.", "answer_judge."))]


def test_a_score_the_judge_calls_not_applicable_gets_no_grade():
    j, gs, _ = grade({"worst_first": {"score": None}, "explains_why": {"score": None}})
    assert "worst_first" not in {g.metric for g in gs} and "explains_why" not in {g.metric for g in gs}
    assert j.last_record["scores"]["worst_first"] is None


def test_code_decides_when_avoids_must_not_say_and_mistakes_match_sessions_apply():
    j, gs, _ = grade({"avoids_must_not_say": {"passes": False}, "mistakes_match_sessions": {"passes": False}},
                     forbidden=False, themes=False)
    assert j.last_record["gates"]["avoids_must_not_say"] is None
    assert j.last_record["gates"]["mistakes_match_sessions"] is None
    assert {"avoids_must_not_say", "mistakes_match_sessions"}.isdisjoint(g.metric for g in gs)


def test_a_gate_that_applies_but_gets_no_verdict_fails():
    for name in GATES:
        j, gs, _ = grade({name: {"passes": None}})
        assert j.last_record["gates"][name] is False, name
        assert {g.metric: g.value for g in gs}[name] == 0.0


def test_no_answer_no_call_no_grade():
    j = v3.AgentAnswerJudgeV3()
    client = FakeV3Client()
    assert j.grade(case(), {"answer": None}, GradeContext(client=client, findings=FINDINGS)) == []
    assert client.calls == [] and j.last_record is None


def test_record_from_grades_rebuilds_the_per_case_output():
    j, gs, _ = grade({"worst_first": {"score": None}, "nothing_made_up": {"passes": False}})
    stored = [g.model_dump() for g in gs]
    assert v3.record_from_grades("agent-dev-099", stored)["gates"] == j.last_record["gates"]
    assert v3.record_from_grades("agent-dev-099", stored)["scores"] == j.last_record["scores"]
    assert isinstance(gs[0], Grade)


def test_the_judge_sees_must_say_and_must_not_say_as_numbered_text():
    _, _, client = grade()
    v = client.calls[0]["variables"]
    assert v["must_say"] == "M1. a must-say point" and v["must_not_say"] == "N1. a must-not-say point"
    _, _, client = grade(forbidden=False)
    assert client.calls[0]["variables"]["must_not_say"] == "(none)"


def test_a_cited_session_not_retrieved_is_shown_but_marked_as_not_a_source():
    _, _, client = grade(retrieved=(COIN,))
    text = client.calls[0]["variables"]["retrieved_sessions"]
    first, _, rest = text.partition("NOT retrieved")
    assert COIN in first and COIN2 not in first and COIN2 in rest
    assert "not a source for nothing_made_up" in rest


# ------------------------------------------------------------------ retrieved sessions

def _traj(tmp: Path, events: list[dict]) -> Path:
    p = tmp / "t.jsonl"
    p.write_text("".join(json.dumps(e) + "\n" for e in events))
    return p


def test_retrieved_ids_come_from_ok_tool_result_rows_in_first_seen_order(tmp_path):
    p = _traj(tmp_path, [
        {"type": "model_call", "step": 1, "text": f"I will look at {LIS}"},                 # a model's text: no
        {"type": "tool_result", "ok": True, "rows": [[COIN2, "x"], [3, None]], "row_count": 2},
        {"type": "tool_result", "ok": False, "rows": [[LIS]], "row_count": 0},               # an error: no
        {"type": "tool_result", "ok": True, "rows": [["dynamic_programming", 8]], "row_count": 1},   # aggregate: no
        {"type": "tool_result", "ok": True, "rows": [[COIN], [COIN2]], "row_count": 2},
        {"type": "tool_result", "ok": True, "rows": [["not-a-session-id"]], "row_count": 1}])
    assert v3.retrieved_session_ids(p) == [COIN2, COIN]


def test_no_trajectory_retrieves_nothing(tmp_path):
    assert v3.retrieved_session_ids(None) == [] and v3.retrieved_session_ids(tmp_path / "missing.jsonl") == []


def test_the_judge_reads_the_trajectory_when_no_ids_are_given(tmp_path):
    p = _traj(tmp_path, [{"type": "tool_result", "ok": True, "rows": [[LIS]], "row_count": 1}])
    client = FakeV3Client()
    v3.AgentAnswerJudgeV3().grade(case(), {"answer": answer()},
                                  GradeContext(client=client, findings=FINDINGS, trajectory_path=p))
    text = client.calls[0]["variables"]["retrieved_sessions"]
    assert LIS in text.partition("NOT retrieved")[0]


def test_the_session_text_the_judge_reads_is_what_the_human_graded_from():
    """Every calibration item's `retrieved_sessions` (what the human saw) equals the fixture lookup the judge uses."""
    rows = [json.loads(x) for x in CAL.read_text().splitlines() if x.strip()]
    assert len(rows) == 34
    for r in rows:
        assert v3.session_texts(r["retrieved_session_ids"]) == r["retrieved_sessions"], r["item_id"]


def test_the_points_the_judge_reads_are_what_the_human_graded_from():
    from tutor.evals.cases import load_cases, load_findings

    cases = {c.case_id: c for c in load_cases("agent", "dev")}
    findings = load_findings("dev")
    for r in (json.loads(x) for x in CAL.read_text().splitlines() if x.strip()):
        must, must_not = v3.points_text(cases[r["case_id"]], findings)
        assert (must, must_not) == (r["points"]["must_say"], r["points"]["must_not_say"]), r["item_id"]


def test_the_judge_is_never_asked_to_rank_or_check_the_fact_sheet_against_the_database():
    """Rubric §5: code decides what data can (claims.*, ranked right); the judge grades what the answer text passes on."""
    text = " ".join(instructions().split()).lower()
    assert "code has already checked every number on the fact sheet against the database" in text
    assert "which topics are weakest and in what order" in text
    assert "take the fact sheet's as given" in text
