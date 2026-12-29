"""T-088 round 2: answer judge prompt v4 and rubric amendment 9 (the human, 2026-12-28; D-119 revision round 2).
Tester-owned; no LLM call.

Done when, as tests:
- prompt v4 is versioned and in the manifest; v1, v2 and v3 are unchanged (rule 6: a prompt edit is a new version);
- the rubric records amendment 9 (status line and §6.11, points A to H) and the sections it changes;
- v4 carries each point: A (explains_why scores the answer text only), B (level 3 needs no "breaks on" input),
  C (a conclusion point is covered only when stated), D (weakest = fewest passed in time, not solve rate),
  G (mistakes_match_sessions does not check the why fields), H (no double counting in nothing_made_up);
  E and F (retrieved = ok tool-result rows; today's date) stay as in v3;
- rule 9: v4 names no fixture problem, dev question, case id or calibration item, and copies no 6-word run of
  fixture text and no 8-word run of a calibration answer, point or reason;
- the v3 grader runs v4 unchanged when its version is set to "v4" (the calibration script's `--version v4`).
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

PROMPT = REPO / "prompts" / "judges" / "agent_answer" / "v4.md"
RUBRIC = REPO / "evals" / "graders" / "agent_answer_rubric.md"
CAL = REPO / "evals" / "data" / "calibration" / "agent_answer" / "v2.jsonl"
DEV_CASES = REPO / "evals" / "data" / "agent" / "dev" / "cases.jsonl"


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


# ------------------------------------------------------------------ versioning

def test_v4_is_in_the_manifest_and_v1_to_v3_are_unchanged():
    from tutor.prompts import check_manifest, load_prompt

    manifest = json.loads((REPO / "prompts/manifest.json").read_text())
    assert manifest["judges/agent_answer/v1.md"].startswith("a972e6ff")
    assert manifest["judges/agent_answer/v2.md"].startswith("70ea8810")
    assert manifest["judges/agent_answer/v3.md"].startswith("e1ba9176")
    assert "judges/agent_answer/v4.md" in manifest
    assert not [x for x in check_manifest() if "agent_answer" in x]
    p = load_prompt("judges/agent_answer", "v4")
    assert p.version == "v4"
    assert set(p.variables) == {"question", "today", "answer", "fact_sheet", "retrieved_sessions", "must_say",
                                "must_not_say"}


# ------------------------------------------------------------------ the rubric records amendment 9

def test_the_rubric_status_block_and_section_6_11_record_amendment_9():
    text = rubric()
    header = text.split("**Traces to:**", 1)[0]
    assert "2026-12-28 (the human,\namendment 9)" in header or "2026-12-28 (the human, amendment 9)" in header
    s = text.split("### 6.11", 1)
    assert len(s) == 2, "no §6.11"
    rec = " ".join(s[1].split())
    assert "*Decided (amendment 9, 2026-12-28, the human),*" in rec
    for point in ("**A. `explains_why` scores the answer text only.**",
                  "**B. `explains_why` level 3 no longer requires the kind of input it breaks on.**",
                  "**C. `covers_the_points` scores only what the answer states.**",
                  "**D. \"Weakest\" for `worst_first` means fewest passed in time**",
                  "**E. Retrieved, confirmed.**", "**F. Today's date, confirmed.**",
                  "**G. `mistakes_match_sessions` checks only", "**H. No double counting.**"):
        assert point in rec, point
    assert "Proposed by the tester, not yet decided by the human" in rec        # level 2's reading is not decided


def test_the_rubric_sections_carry_amendment_9():
    text = " ".join(rubric().split())
    assert "**No double counting** (amendment 9 H, the human, 2026-12-28; §6.11)" in text
    assert "(amendment 9 G, the human, 2026-12-28; §6.11)" in text
    assert "**Only what the answer states** (amendment 9 C, the human, 2026-12-28; §6.11)" in text
    assert "**The answer text only** (amendment 9 A, the human, 2026-12-28; §6.11)" in text
    assert "**Level 3 no longer needs the kind of input it breaks on** (amendment 9 B" in text
    assert "**\"Weakest\" means fewest passed in time** (amendment 9 D, the human, 2026-12-28; §6.11)" in text
    assert "| 3 | Level 2, plus the kind of input it breaks on, tied to the sessions |" not in text   # superseded row


def test_the_rubric_amendment_names_no_calibration_item_or_case():
    rec = rubric().split("### 6.11", 1)[1]
    assert not re.search(r"\b(?:agent-)?(?:dev|test)-\d{2,3}\b|\bcand-\d+\b", rec)


# ------------------------------------------------------------------ v4 carries each point

def test_a_explains_why_scores_the_answer_text_only():
    s = section("explains_why")
    assert "**Score the answer text only.**" in s
    assert "but that the answer text does not state, earns nothing" in s


def test_b_level_3_is_what_was_done_and_what_was_needed_without_the_breaks_on_input():
    s = section("explains_why")
    assert "3: both: the concrete technique or step that was done **and** what was needed instead" in s
    assert "The kind of input it breaks on is **not** required" in s
    assert "plus the kind of input it breaks on, tied to the sessions" not in s
    assert "2: one half of level 3" in s and "never code" in s


def test_c_a_conclusion_point_is_covered_only_when_stated():
    s = section("covers_the_points")
    assert "**Only what the answer text states counts.**" in s
    assert "is covered only when the answer text states that conclusion in words" in s
    assert "do not cover it" in s
    assert "With one point the score is 0 or 3; with two it is 0, 1 or 3" in s     # buckets kept


def test_d_weakest_is_fewest_passed_in_time_not_solve_rate():
    s = section("worst_first")
    assert "**\"Weakest\" means fewest passed in time**" in s and "it is not solve rate" in s
    assert "0: wrong top item" in s
    assert "fewest items you would have to move" in s


def test_g_mistakes_match_sessions_does_not_check_the_why_fields():
    s = section("mistakes_match_sessions")
    assert "don't check the why fields" in s
    assert "says nothing in `what_was_done`" not in s
    for rule in ("one specific mistake", "same wrong algorithm or technique", "same kind of bug",
                 "same cause of the lost time", "different failure types never share", "stretched"):
        assert rule in s, rule


def test_h_nothing_made_up_does_not_double_count():
    s = section("nothing_made_up")
    assert "**No double counting:**" in s
    assert "worst_first's miss" in s and "answers_the_question's miss" in s


def test_e_and_f_stay_retrieved_sessions_and_todays_date():
    s = section("nothing_made_up")
    assert "(b) the text of any retrieved session" in s
    assert "Today (the tutor's date; the time window counts back from it): $today" in body()


# ------------------------------------------------------------------ rule 9

def test_v4_names_no_fixture_problem_or_title():
    doc = body().lower()
    assert not [s for s in fixture_slugs() if re.search(rf"(?<![a-z0-9-]){re.escape(s)}(?![a-z0-9-])", doc)]
    assert not [t for t in fixture_titles() if re.search(rf"\b{re.escape(t.lower())}\b", doc)]


def test_v4_copies_no_six_word_run_of_fixture_text():
    mine = ngrams(body(), 6)
    assert not [t for t in fixture_texts() if ngrams(t, 6) & mine]


def test_v4_quotes_no_dev_question_case_id_or_calibration_item():
    doc = " ".join(words(body()))
    questions = [json.loads(x)["question"] for x in DEV_CASES.read_text().splitlines() if x.strip()]
    assert not [q for q in questions if " ".join(words(q)) in doc]
    assert not re.search(r"\b(?:agent-)?(?:dev|test)-\d{2,3}\b|\bcand-\d+\b", body())
    mine = ngrams(body(), 8) - ngrams(rubric(), 8)
    for r in (json.loads(x) for x in CAL.read_text().splitlines() if x.strip()):
        texts = [r["answer"]["answer"], *r["human"]["reasons"].values(), *r["points"]["must_say"],
                 *r["points"]["must_not_say"]]
        hits = [t for t in texts if ngrams(t, 8) & mine]
        assert not hits, (r["item_id"], hits)


# ------------------------------------------------------------------ the grader runs v4

def test_the_grader_loads_v4_when_its_version_is_v4():
    j = v3.AgentAnswerJudgeV3()
    j.version = "v4"
    client = FakeV3Client()
    j.grade(case(), {"answer": answer()},
            GradeContext(client=client, findings=FINDINGS, retrieved_session_ids=[COIN, COIN2]))
    (call,) = client.calls
    assert call["prompt"].version == "v4" and call["field"] == "agent_answer_judge"
    assert "**Score the answer text only.**" in call["text"]
