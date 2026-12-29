"""T-088 round 3: answer judge prompt v5 and rubric amendment 10 (proposed by the tester, provisional, pending the
human; D-121; D-119 revision round 3). Tester-owned; no LLM call.

Done when, as tests:
- prompt v5 is versioned and in the manifest; v1 to v4 are unchanged (rule 6: a prompt edit is a new version);
- the rubric records amendment 10 as provisional, pending the human (status line, §6.12 points A to G, and the
  notes in §3, §4.1, §4.2), and D-119's bar change (G) is marked as proposed, not accepted;
- v5 carries each point: A (a topic's standing is not a "why" reason), B (must-say points are the points when a
  case has them), C (a plain fact in other words covers its point), D (time sink on a passed solve is level 3),
  E (dominant failure kind in words is level 1), F (what was needed may be said as why the step fails);
- v5 keeps v4's rules that amendment 10 does not touch (answer text only, lower on a tie, weakest = fewest passed
  in time, no double counting, mistakes_match_sessions skips the why fields);
- rule 9: v5 names no fixture problem, dev question, case id or calibration item, and copies no 6-word run of
  fixture text and no 8-word run of a calibration answer, point or reason;
- the v3 grader runs v5 unchanged when its version is set to "v5" (the calibration script's `--version v5`).
"""

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests" / "acceptance"))

from test_t084_rubric import fixture_slugs, fixture_texts, fixture_titles, ngrams, words  # noqa: E402
from test_t088_judge_v3 import FINDINGS, COIN, COIN2, FakeV3Client, answer, case  # noqa: E402

from evals.graders import agent_answer_judge_v3 as v3  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

PROMPT = REPO / "prompts" / "judges" / "agent_answer" / "v5.md"
RUBRIC = REPO / "evals" / "graders" / "agent_answer_rubric.md"
DECISIONS = REPO / "docs" / "decisions.md"
CAL = REPO / "evals" / "data" / "calibration" / "agent_answer" / "v2.jsonl"
DEV_CASES = REPO / "evals" / "data" / "agent" / "dev" / "cases.jsonl"
ITEM_ID = re.compile(r"\b(?:agent-)?(?:dev|test)-\d{2,3}\b|\bcand-\d+\b")


def body() -> str:
    return PROMPT.read_text().split("\n---\n", 1)[1] if PROMPT.is_file() else ""


def instructions() -> str:
    return body().split("\nQuestion:\n", 1)[0]


def section(name: str) -> str:
    m = re.search(rf"^### \d\. {name}\b.*?$(.*?)(?=^### |\Z)", instructions(), re.M | re.S)
    assert m, f"no section for {name}"
    return " ".join(m.group(1).split())


def rubric() -> str:
    return RUBRIC.read_text()


def flat(text: str) -> str:
    return " ".join(text.split())


# ------------------------------------------------------------------ versioning

def test_v5_is_in_the_manifest_and_v1_to_v4_are_unchanged():
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((REPO / "prompts/manifest.json").read_text())
    assert manifest["judges/agent_answer/v1.md"].startswith("a972e6ff")
    assert manifest["judges/agent_answer/v2.md"].startswith("70ea8810")
    assert manifest["judges/agent_answer/v3.md"].startswith("e1ba9176")
    assert manifest["judges/agent_answer/v4.md"].startswith("9a89a513")
    assert "judges/agent_answer/v5.md" in manifest
    assert not [x for x in check_manifest() if "agent_answer" in x]
    p = load_prompt("judges/agent_answer", "v5")
    assert p.version == "v5"
    assert set(p.variables) == {"question", "today", "answer", "fact_sheet", "retrieved_sessions", "must_say",
                                "must_not_say"}


# ------------------------------------------------------------------ the rubric records amendment 10 as provisional

def test_the_rubric_records_amendment_10_as_provisional():
    text = rubric()
    header = flat(text.split("**Traces to:**", 1)[0])
    assert "**proposed by the tester, provisional, pending the human**, amendment 10" in header
    s = text.split("### 6.12", 1)
    assert len(s) == 2, "no §6.12"
    rec = flat(s[1])
    assert "provisional, pending the human" in rec
    for point in ("**A. A \"why\" answer must give a cause", "**B. Which points count when the case has must-say",
                  "**C. A plain fact in other words covers its point.**", "**D. Time lost on solves that passed.**",
                  "**E. Level 1 vs 0.**", "**F. What was needed, said as why the step fails,**",
                  "**G. Gates with no human fail in the calibration set**"):
        assert point in rec, point
    assert "**not accepted**" in rec                                    # D-119's bar change is only proposed


def test_the_rubric_sections_point_to_amendment_10():
    text = flat(rubric())
    assert "*Provisional (amendment 10, §6.12):* pointing to the topic's own weakness" in text      # §3
    assert "*Provisional (amendment 10, §6.12; proposed by the tester, pending the human):* **when the case has " \
           "must-say points**" in text                                                             # §4.1
    assert "**Time lost on solves that passed:**" in text                                          # §4.2


def test_d_121_is_appended_and_provisional():
    text = DECISIONS.read_text()
    assert text.rindex("## D-121") > text.rindex("## D-120")
    rec = flat(text.split("## D-121", 1)[1])
    assert "provisional, pending the human" in rec and "not accepted" in rec


def test_amendment_10_names_no_calibration_item_or_case():
    assert not ITEM_ID.search(rubric().split("### 6.12", 1)[1])
    assert not ITEM_ID.search(DECISIONS.read_text().split("## D-121", 1)[1].split("\n## D-", 1)[0])   # D-121 only


# ------------------------------------------------------------------ v5 carries each point

def test_a_a_topics_standing_is_not_a_why_reason():
    s = section("answers_the_question")
    assert "Pointing to the topic's own weakness, verdict or counts" in s and "is a restatement, not a reason" in s


def test_b_must_say_points_are_the_points_when_the_case_has_them():
    s = section("covers_the_points")
    assert "**When there are must-say points**, they are the points" in s
    assert "each fact-sheet gap topic (a topic in `gaps`) that no must-say point already names" in s
    assert "repeated mistakes and its other topics are then **not** extra points" in s
    assert "**When there are no must-say points**" in s
    assert "that topic is the question's premise, not a point" in s


def test_c_a_plain_fact_in_other_words_covers_its_point():
    s = section("covers_the_points")
    assert "A plain fact, by contrast, is covered by any words that state the same fact" in s
    assert "is covered only when the answer text states that conclusion in words" in s           # 9 C kept
    assert "that something hasn't been practised" not in s                                     # a fact, not a judgement


def test_d_the_time_sink_on_a_passed_solve_is_level_3():
    s = section("explains_why")
    assert "**Time lost on solves that passed.**" in s
    assert "Naming the specific step or decision the time went into" in s
    assert "is level 3" in s and "a fix for it is welcome but not required" in s


def test_e_a_dominant_failure_kind_in_words_is_level_1():
    s = section("explains_why")
    assert "Saying in words which kind of failure dominates the topic" in s
    assert "0: a label only" in s


def test_f_what_was_needed_may_be_said_as_why_the_step_fails():
    s = section("explains_why")
    assert "What was needed may also be stated as the reason the step fails" in s


def test_v5_keeps_v4s_untouched_rules():
    ew = section("explains_why")
    assert "**Score the answer text only.**" in ew
    assert "on a tie between levels, the lower of the tied levels" in ew
    assert "2: one half of level 3" in ew and "The kind of input it breaks on is **not** required" in ew
    wf = section("worst_first")
    assert "**\"Weakest\" means fewest passed in time**" in wf and "fewest items you would have to move" in wf
    assert "**No double counting:**" in section("nothing_made_up")
    assert "don't check the why fields" in section("mistakes_match_sessions")


# ------------------------------------------------------------------ rule 9

def test_v5_names_no_fixture_problem_or_title():
    doc = body().lower()
    assert not [s for s in fixture_slugs() if re.search(rf"(?<![a-z0-9-]){re.escape(s)}(?![a-z0-9-])", doc)]
    assert not [t for t in fixture_titles() if re.search(rf"\b{re.escape(t.lower())}\b", doc)]


def test_v5_copies_no_six_word_run_of_fixture_text():
    mine = ngrams(body(), 6)
    assert not [t for t in fixture_texts() if ngrams(t, 6) & mine]


def test_v5_quotes_no_dev_question_case_id_or_calibration_item():
    doc = " ".join(words(body()))
    questions = [json.loads(x)["question"] for x in DEV_CASES.read_text().splitlines() if x.strip()]
    assert not [q for q in questions if " ".join(words(q)) in doc]
    assert not ITEM_ID.search(body())
    mine = ngrams(body(), 8) - ngrams(rubric(), 8)
    for r in (json.loads(x) for x in CAL.read_text().splitlines() if x.strip()):
        texts = [r["answer"]["answer"], *r["human"]["reasons"].values(), *r["points"]["must_say"],
                 *r["points"]["must_not_say"]]
        hits = [t for t in texts if ngrams(t, 8) & mine]
        assert not hits, (r["item_id"], hits)


def test_amendment_10_copies_no_eight_word_run_of_a_calibration_item():
    mine = ngrams(rubric().split("### 6.12", 1)[1], 8)
    for r in (json.loads(x) for x in CAL.read_text().splitlines() if x.strip()):
        texts = [r["answer"]["answer"], *r["human"]["reasons"].values(), *r["points"]["must_say"],
                 *r["points"]["must_not_say"]]
        assert not [t for t in texts if ngrams(t, 8) & mine], r["item_id"]


# ------------------------------------------------------------------ the grader runs v5

def test_the_grader_loads_v5_when_its_version_is_v5():
    j = v3.AgentAnswerJudgeV3()
    j.version = "v5"
    client = FakeV3Client()
    j.grade(case(), {"answer": answer()},
            GradeContext(client=client, findings=FINDINGS, retrieved_session_ids=[COIN, COIN2]))
    (call,) = client.calls
    assert call["prompt"].version == "v5" and call["field"] == "agent_answer_judge"
    assert "**Time lost on solves that passed.**" in call["text"]
