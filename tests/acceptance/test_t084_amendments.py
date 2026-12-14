"""T-084 amendments after approval (the human, 2026-12-13). Tester-owned. Static checks, no LLM calls.

Pins the human's definition of a "gap" for `explains_why` (rubric §4.2; D-117 (2)): a gap is a gap on the fact
sheet only (a topic in the fact sheet's `gaps`, with its repeated mistakes). An answer's explanation of another
weak topic is not scored by `explains_why`; it is judged only by `nothing_made_up`, and a true extra remark never
lowers the score. A later edit that widens "gap" back to any weak topic the answer mentions fails here.

Pins the human's second amendment (2026-12-13): `answers_the_question` asks only whether the answer gives the
kind of conclusion the question asks for, not whether it is true. A wrong but on-subject answer passes it and
fails `nothing_made_up`. Edge case #8 ("a made-up weakness fails both checks") is marked superseded (rubric §6.5).
A later edit that brings truth back into `answers_the_question` fails here.

Reads only the two spec files; nothing under `evals/data/calibration/` or `evals/data/*/test/`.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUBRIC = REPO / "evals" / "graders" / "agent_answer_rubric.md"
GUIDE = REPO / "evals" / "graders" / "agent_answer_labeling_guide.md"


def flat(path: Path) -> str:
    """The file's text with runs of whitespace folded to one space, so line wrapping doesn't matter."""
    return re.sub(r"\s+", " ", path.read_text())


def section_42() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### 4.2 explains_why")
    end = doc.index("\n### ", start + 1)
    return re.sub(r"\s+", " ", doc[start:end])


def test_the_status_block_records_the_gap_amendment():
    header = flat(RUBRIC).split("---")[0]
    assert "§4.2 'gap' = fact-sheet gap, 2026-12-13 (the human)" in header


def test_explains_why_defines_a_gap_as_a_fact_sheet_gap_only():
    body = section_42()
    assert "What counts as a gap:" in body
    assert "a gap on the fact sheet only" in body
    assert "fact sheet's `gaps`" in body
    assert "repeated mistakes" in body


def test_an_explained_weak_topic_that_is_not_a_fact_sheet_gap_is_not_scored_by_explains_why():
    body = section_42()
    assert "not a fact-sheet gap" in body
    assert re.search(r"not scored here, neither as a named gap nor as a missing one", body)
    assert "judged only by `nothing_made_up`" in body


def test_a_true_extra_remark_never_lowers_explains_why():
    assert "A true extra remark never lowers this score" in section_42()


def test_the_guide_step_7_uses_the_same_definition():
    guide = flat(GUIDE)
    step = guide[guide.index("7. **`explains_why`.**"): guide.index("8. **`worst_first`.**")]
    assert "gap on the fact sheet" in step
    assert "`gaps`" in step
    assert "only under `nothing_made_up`" in step


# ------------------------------------------------------------------ answers_the_question: kind, not truth


def section_answers() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### answers_the_question")
    end = doc.index("\n### ", start + 1)
    return re.sub(r"\s+", " ", doc[start:end])


def section_65() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### 6.5 ")
    nxt = doc.find("\n## ", start + 1)
    return re.sub(r"\s+", " ", doc[start:] if nxt == -1 else doc[start:nxt])


def test_the_status_block_records_the_answers_the_question_amendment():
    header = flat(RUBRIC).split("---")[0]
    assert ("`answers_the_question` = conclusion of the kind asked, not its truth; supersedes #8, "
            "2026-12-13 (the human)") in header


def test_answers_the_question_asks_only_for_the_kind_of_conclusion():
    body = section_answers()
    assert "**kind of conclusion**" in body
    assert "whether that conclusion is true is not this check's job" in body
    assert "A wrong but on-subject conclusion **passes** this check" in body


def test_an_unsupported_weakness_passes_answers_the_question_and_fails_nothing_made_up():
    body = section_answers()
    assert re.search(r"weakness the fact sheet and the retrieved text don't support still passes here: "
                     r"it fails `nothing_made_up`", body)
    assert "not counted twice" in body


def test_answers_the_question_no_longer_fails_on_weaknesses_the_fact_sheet_does_not_hold():
    body = section_answers()
    fails = body[body.index("**Fails** when"): body.index("The judge does not check here")]
    assert "doesn't hold" not in fails and "Real" not in fails
    assert not re.search(r"\breal weakness", body, re.I)


def test_answers_the_question_still_fails_without_the_conclusion_asked_for():
    body = section_answers()
    fails = body[body.index("**Fails** when"): body.index("The judge does not check here")]
    assert "gives no conclusion" in fails
    assert "only counts with no conclusion" in fails
    assert "advice instead of an answer" in fails
    assert "off the subject" in fails
    assert "says nothing was found" in fails and "when the question can be answered" in fails


def test_edge_case_8_is_marked_superseded_with_date_and_reason():
    body = section_65()
    assert "**Superseded:** edge case #8" in body
    assert "superseded 2026-12-13 by the human" in body
    assert "fails both checks" in body  # the old rule is quoted, so the record shows what changed
    assert "It no longer applies" in body
    assert "each check measures one thing, so one mistake is not counted twice" in body
    assert "relevance was misjudged" in body and "truth was" in body


def test_edge_case_65_still_fails_the_answer_overall():
    body = section_65()
    assert "**passes** `answers_the_question`" in body and "**fails** `nothing_made_up`" in body
    assert "fails overall, because `nothing_made_up` is a pass/fail check" in body


def test_rule_1_does_not_imply_a_wrong_conclusion_fails_answers_the_question():
    rules = flat(RUBRIC)
    assert "fails `answers_the_question` only when no conclusion of the kind asked for is left" in rules
    assert "costs `covers_the_points` or fails `answers_the_question`" not in rules


def test_the_guide_step_5_uses_the_same_rule():
    guide = flat(GUIDE)
    step = guide[guide.index("5. **`answers_the_question`.**"): guide.index("6. **`covers_the_points`.**")]
    assert "kind of conclusion asked for, not whether it is true" in step
    assert "passes here and fails `nothing_made_up`" in step


# ------------------------------------------------------------------ amendment 3: broad progress questions
# The human, 2026-12-13: a broad progress question ("how am I doing on topic A?", or overall) counts as a weakness
# question for `explains_why` when the fact sheet holds a gap. A later edit that makes it N/A again fails here.


def section_66() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### 6.6 A broad progress question")
    end = doc.find("\n### ", start + 1)
    return re.sub(r"\s+", " ", doc[start:] if end == -1 else doc[start:end])


def test_the_status_block_records_the_broad_progress_amendment():
    header = flat(RUBRIC).split("---")[0]
    assert "A broad progress question counts as a weakness question for `explains_why`" in header
    assert "when the fact sheet holds a gap, 2026-12-13 (the human)" in header


def test_explains_why_applies_to_a_broad_progress_question_with_a_gap():
    body = section_42()
    assert "A broad progress question is a weakness question here" in body
    assert "amendment 3, the human, 2026-12-13" in body
    assert "on a topic or overall" in body
    assert "when the fact sheet holds a gap" in body
    assert "Explaining that gap is in scope" in body
    assert "With no gap on the fact sheet it stays N/A" in body


def test_edge_case_63_points_to_the_amendment():
    doc = RUBRIC.read_text()
    start = doc.index("### 6.3")
    body = re.sub(r"\s+", " ", doc[start:doc.index("\n### ", start + 1)])
    assert "broad progress question" in body and "§6.6" in body


def test_edge_case_66_records_decision_date_and_reason():
    body = section_66()
    assert "Decided (amendment 3, 2026-12-13, the human)" in body
    assert "**counts as a weakness question** for `explains_why`" in body
    assert "**when the fact sheet holds a gap**" in body
    assert "Explaining that gap is in scope" in body
    assert "an overall-progress question invites the weaknesses" in body
    assert "the gap is on the fact sheet the answer is built from" in body
    assert '"No gap."' in body


def test_the_broad_progress_examples_are_general_not_dataset_cases():
    # Rule 9: the rubric names topics A, B, ... on purpose; no real topic stands in the amendment's examples.
    for body in (section_66(), section_42()):
        for quoted in re.findall(r'"(How[^"]*)"', body):
            assert re.search(r"topic [A-Z]\b", quoted), quoted


def test_the_guide_applies_the_broad_progress_rule():
    guide = flat(GUIDE)
    step = guide[guide.index("7. **`explains_why`.**"): guide.index("8. **`worst_first`.**")]
    assert "broad progress question" in step and "when the fact sheet holds a gap" in step
    assert "amendment 3, 2026-12-13, the human" in step and "§6.6" in step
    table_row = next(line for line in GUIDE.read_text().splitlines() if line.startswith("| `explains_why` |"))
    assert "a broad progress question counts as one" in table_row and "§6.6" in table_row
