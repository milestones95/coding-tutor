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


# ------------------------------------------------------------------ amendment 4: open-ended progress questions
# The human, 2026-12-13: an open-ended progress question ("how am I doing on topic A?", or overall) is not a weakness
# question; `explains_why` is always N/A on it, gap or no gap. This supersedes amendment 3 (scored when the fact sheet
# held a gap). A later edit that scores `explains_why` on such a question again fails here.


def section_66() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### 6.6 An open-ended progress question")
    end = doc.find("\n### ", start + 1)
    return re.sub(r"\s+", " ", doc[start:] if end == -1 else doc[start:end])


def test_the_status_block_records_amendment_4():
    header = flat(RUBRIC).split("---")[0]
    assert "An open-ended progress question is not a weakness question: `explains_why` is always N/A" in header
    assert "2026-12-13 (the human, amendment 4; supersedes amendment 3)" in header
    assert "counts as a weakness question for `explains_why` when the fact sheet holds a gap" not in header


def test_explains_why_is_always_na_on_an_open_ended_progress_question():
    body = section_42()
    assert "An open-ended progress question is not a weakness question" in body
    assert "amendment 4, the human, 2026-12-13; supersedes amendment 3" in body
    assert "on a topic or overall" in body
    assert "**always N/A**, whether or not the fact sheet holds a gap" in body
    assert "A broad progress question is a weakness question here" not in body
    assert "Explaining that gap is in scope" not in body


def test_edge_case_63_does_not_extend_to_progress_questions():
    doc = RUBRIC.read_text()
    start = doc.index("### 6.3")
    body = re.sub(r"\s+", " ", doc[start:doc.index("\n### ", start + 1)])
    assert "does not extend to an open-ended progress question" in body
    assert "always N/A, gap or no gap (amendment 4, §6.6)" in body


def test_edge_case_66_records_amendment_4_decision_date_reason_and_rejected_option():
    body = section_66()
    assert "Decided (amendment 4, 2026-12-13, the human)" in body
    assert "**is not a weakness question**" in body
    assert "**always N/A**" in body and "**whether or not the fact sheet holds a gap**" in body
    assert '"Not a weakness question."' in body
    assert "how am I doing doesn't necessarily mean weakness" in body  # the human's reason, verbatim
    assert "really it can be saying anything that is true about their performance" in body
    assert "Rejected option: scoring `explains_why` only when the answer chooses to name a gap" in body
    assert 'chose "always N/A" for simplicity' in body


def test_amendment_3_is_kept_and_marked_superseded():
    body = section_66()
    assert "**Superseded:** amendment 3" in body
    assert "superseded 2026-12-13 by the human by amendment 4" in body
    # amendment 3's rule is quoted, so the record shows what changed
    assert "counts as a weakness question for `explains_why` when the fact sheet holds a gap" in body
    assert "It no longer applies" in body
    # and it is not live anywhere else in the rubric
    live = flat(RUBRIC).replace(body, "")
    assert "counts as a weakness question" not in live


def test_the_progress_examples_are_general_not_dataset_cases():
    # Rule 9: the rubric names topics A, B, ... on purpose; an example names a lettered topic or "overall".
    for body in (section_66(), section_42()):
        for quoted in re.findall(r'"(How[^"]*)"', body):
            assert re.search(r"topic [A-Z]\b|overall", quoted), quoted


def test_the_guide_applies_amendment_4():
    guide = flat(GUIDE)
    step = guide[guide.index("7. **`explains_why`.**"): guide.index("8. **`worst_first`.**")]
    assert "open-ended progress question" in step and "is not a weakness question" in step
    assert "N/A, gap or no gap" in step
    assert "amendment 4, 2026-12-13, the human, superseding amendment 3" in step and "§6.6" in step
    assert "counts as a weakness question here" not in step
    table_row = next(line for line in GUIDE.read_text().splitlines() if line.startswith("| `explains_why` |"))
    assert "an open-ended progress question is not one, gap or no gap" in table_row
    assert "amendment 4" in table_row and "§6.6" in table_row
    assert "counts as one" not in table_row


# ------------------------------------------------------------------ amendment 5: "why" questions, weakness or strength
# The human, 2026-12-13: `explains_why` applies when (a) the question asks why about performance, weakness or
# strength, or (b) it asks about weaknesses / mistakes / improvement and the fact sheet holds a gap. N/A otherwise;
# amendment 4 stays current for progress questions with no "why". A strength's reason uses the same 0-3 scale.


def section_67() -> str:
    doc = RUBRIC.read_text()
    start = doc.index('### 6.7 A "why" question about performance')
    end = doc.find("\n### ", start + 1)
    return re.sub(r"\s+", " ", doc[start:] if end == -1 else doc[start:end])


def test_the_status_block_records_amendment_5():
    header = flat(RUBRIC).split("---")[0]
    assert '`explains_why` also applies to a "why" question about performance, a weakness or a strength' in header
    assert 'amendment 4 stays current for progress questions with no "why"' in header
    assert "2026-12-13 (the human, amendment 5)" in header
    assert "§6.7" in header


def test_explains_why_applies_under_a_or_b():
    body = section_42()
    assert "**Applies** (amendment 5, the human, 2026-12-13; see §6.7) when either holds" in body
    assert "**(a)** the question asks **why** about the person's performance, in either direction" in body
    assert '"Why am I struggling with topic A?"' in body and '"Why is topic B a strength?"' in body
    assert "**(b)** the question asks about weaknesses, mistakes or what to improve" in body
    assert "**and** the fact sheet holds at least one gap (unchanged)" in body
    assert "**N/A** otherwise" in body


def test_amendment_4_stays_current_for_questions_with_no_why():
    body = section_42()
    assert 'that asks no "why", `explains_why` is **always N/A**' in body
    assert 'Amendment 5 keeps this for questions with no "why"' in body
    s66 = section_66()
    assert "**Narrowed by amendment 5 (2026-12-13, the human):** amendment 4 stays current" in s66
    assert "**Superseded:** amendment 4" not in flat(RUBRIC)


def test_a_strength_why_uses_the_same_0_to_3_scale():
    body = section_42()
    assert "**A strength why** is scored on the same 0–3 scale" in body
    assert "| 0 | No reason" in body
    assert "| 1 | Generic praise or counts only" in body
    assert "| 2 | A reason without session specifics" in body
    assert "| 3 | A specific reason grounded in the fact sheet or retrieved session text" in body
    assert "solved first try, or the approach used" in body


def test_why_support_matches_nothing_made_up_and_no_reason_scores_0_as_decided():
    body = section_42()
    assert "**Support** is the same as for `nothing_made_up`: the fact sheet or the retrieved session text" in body
    assert "**Nothing on the fact sheet to explain**" in body
    assert "judged on whether it explains what it claims" in body
    assert "*Decided (2026-12-13, confirmed by the human):* **0** when the answer gives no reason at all" in body
    assert 'confirmed by the human: "yes it should"):* 0 when it gives no reason at all' in section_67()
    for path in (RUBRIC, GUIDE):  # the "proposed" marker is gone once the human confirmed the 0
        assert "for the human to confirm" not in flat(path).lower(), path


def test_edge_case_63_points_to_amendment_5():
    doc = RUBRIC.read_text()
    start = doc.index("### 6.3")
    body = re.sub(r"\s+", " ", doc[start:doc.index("\n### ", start + 1)])
    assert "covered by §4.2 (a) and §6.7 (amendment 5)" in body
    assert "applies to it even when the fact sheet holds no gap" in body


def test_edge_case_67_records_decision_words_and_history():
    body = section_67()
    assert "*Decided (amendment 5, 2026-12-13, the human):*" in body
    assert "in either direction (a weakness or a strength)" in body
    assert "amendment 4, §6.6, stays current" in body
    # the human's words, with topic names replaced by letters (rule 9)
    assert "that is open ended and it should explain why" in body
    assert "'why is [topic B] a strength?' explain why should also have a value" in body
    assert "amendment 3 superseded (§6.6), amendment 4 current" in body


def test_amendment_5_names_only_lettered_topics():
    # Rule 9: the human's original quote named real topics; the rubric and guide carry lettered ones only.
    for path in (RUBRIC, GUIDE):
        low = flat(path).lower()
        assert "dynamic programming" not in low and "dynmic programming" not in low, path
        assert "arrays a strength" not in low and "arrays is a strength" not in low, path
    for body in (section_42(), section_67()):
        for quoted in re.findall(r'"(Why[^"]*)"', body):
            assert re.search(r"topic [A-Z]\b", quoted), quoted


def test_the_guide_applies_amendment_5():
    guide = flat(GUIDE)
    step = guide[guide.index("7. **`explains_why`.**"): guide.index("8. **`worst_first`.**")]
    assert 'That holds for questions with no "why" (amendment 5 keeps it)' in step
    assert "is scored even with no gap (amendment 5, 2026-12-13, the human" in step
    assert "a strength why on the same 0–3 scale" in step
    assert "0 if it gives none: decided 2026-12-13, confirmed by the human" in step
    assert "proposed" not in step.lower()
    table_row = next(line for line in GUIDE.read_text().splitlines() if line.startswith("| `explains_why` |"))
    assert 'not a "why" question about performance (weakness or strength' in table_row
    assert "amendment 5" in table_row and "§6.7" in table_row


# ------------------------------------------------------------------ amendment 6: no order or choice given
# The human, 2026-12-13: when the answer never makes the order or choice the question asks for, `worst_first` is N/A,
# not 0, because `answers_the_question` already counts the miss. A ranking that leaves out the top item still scores 0.


def section_43() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### 4.3 worst_first")
    return re.sub(r"\s+", " ", doc[start:doc.index("\n## ", start + 1)])


def section_68() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### 6.8 An answer that never makes the asked-for order or choice")
    end = doc.find("\n### ", start + 1)
    return re.sub(r"\s+", " ", doc[start:] if end == -1 else doc[start:end])


def test_the_status_block_records_amendment_6():
    header = flat(RUBRIC).split("---")[0]
    assert "`worst_first` is N/A, not 0, when the answer text gives no order or choice at all" in header
    assert "a ranking that leaves out the top item still scores 0" in header
    assert "2026-12-13 (the human, amendment 6) (§4.3, §6.8)" in header


def test_worst_first_is_na_when_no_order_or_choice_is_given():
    body = section_43()
    assert "**No order or choice given** (amendment 6, the human, 2026-12-13; see §6.8)" in body
    assert "**never makes it**" in body
    assert "`worst_first` is **N/A, not 0**" in body
    assert "already counted once, by `answers_the_question` failing" in body
    assert "No order or choice at all is N/A, not 0" in body


def test_a_ranking_missing_the_top_item_still_scores_0():
    body = section_43()
    assert "**an answer that gives an order or a choice is scored on the levels below**" in body
    assert "one whose ranking leaves out the true top item still scores 0" in body
    assert "| 0 | Wrong top item, or the top item missing from the order given |" in body
    assert "| 0 | Wrong top item, or the top item missing |" not in body


def test_edge_case_68_records_decision_reason_rejected_options_and_scope():
    body = section_68()
    assert "*Decided (amendment 6, 2026-12-13, the human):* `worst_first` is **N/A**" in body
    assert "It is not 0" in body and "not 3" in body
    assert '"the answer never makes the choice; the miss is counted by answers_the_question"' in body
    assert "Rejected options: 0, which counted the same miss twice, and 3" in body
    assert "**Scope:** only an answer that gives **no order or choice at all**" in body
    assert "still scores 0" in body


def test_amendment_6_examples_use_lettered_topics_only():
    for body in (section_43(), section_68()):
        for quoted in re.findall(r'"((?:Which|What|Rank)[^"]*)"', body):
            assert re.search(r"topics? [A-Z]\b", quoted), quoted
    assert "topics A, B and C" in section_68()


def test_the_guide_applies_amendment_6():
    guide = flat(GUIDE)
    step = guide[guide.index("8. **`worst_first`.**"): guide.index("Grade each one on its own")]
    assert "never makes the order or choice asked for" in step
    assert "mark N/A, not 0" in step and "`answers_the_question` already fails it" in step
    assert "amendment 6, 2026-12-13, the human; rubric §4.3, §6.8" in step
    assert "A ranking that leaves out the true top item is still scored, and scores 0" in step
    table_row = next(line for line in GUIDE.read_text().splitlines() if line.startswith("| `worst_first` |"))
    assert "the answer text gives no order or choice at all" in table_row
    assert "amendment 6" in table_row and "§6.8" in table_row
    assert "a ranking missing the top item is scored 0, not N/A" in table_row
    assert '"No order given."' in table_row


# ------------------------------------------------------------------ amendment 7: orders implied without a word
# The human, 2026-12-13: `worst_first` also applies to a list of weaknesses (weakest first) and to the mistakes within
# one topic (most repeated first); a list given in sequence is an order. Amendment 6, the single-item rule and N/A on
# progress and one-topic "why" questions are unchanged.


def section_69() -> str:
    doc = RUBRIC.read_text()
    start = doc.index("### 6.9 Orders implied without an ordering word")
    end = doc.find("\n### ", start + 1)
    return re.sub(r"\s+", " ", doc[start:] if end == -1 else doc[start:end])


def test_the_status_block_records_amendment_7():
    header = flat(RUBRIC).split("---")[0]
    assert "`worst_first` also applies to a list of weaknesses (weakest first)" in header
    assert "the mistakes within one topic (most repeated first)" in header
    assert "a list given in sequence counts as an order" in header
    assert "2026-12-13 (the human, amendment 7) (§4.3, §6.9)" in header


def test_worst_first_applies_to_weakness_lists_weakest_first():
    body = section_43()
    assert "**Also applies, with no ordering word** (amendment 7, the human, 2026-12-13; see §6.9)" in body
    assert "**A list of weaknesses.**" in body and "**weakest topic first**" in body


def test_worst_first_orders_mistakes_within_one_topic_most_repeated_first():
    body = section_43()
    assert "**Mistakes within one topic.**" in body
    assert "**the mistake seen in the most sessions first**" in body
    assert "counted by the sessions each repeated mistake cites on the fact sheet" in body
    assert "Two mistakes citing the same number of sessions are tied" in body
    assert "For the mistakes within one topic, most repeated first" in body


def test_a_list_given_in_sequence_is_an_order():
    body = section_43()
    assert "**A list given in sequence is an order** (amendment 7)" in body
    assert 'even with no word such as "first" or "worst"' in body
    assert 'Asked "Rank topics A to D", the answer "A, B, C" gives an order and is scored' in body


def test_amendment_7_leaves_progress_why_single_item_and_amendment_6_unchanged():
    body = section_43()
    assert 'A progress question ("How am I doing on topic A?") and a "why" question about one topic ask for no order: N/A' in body
    assert "A single-item question keeps its rule" in body
    assert "`worst_first` is **N/A, not 0**" in body  # amendment 6 still there
    s69 = section_69()
    assert "**Unchanged:** amendment 6" in s69
    assert "keep §4.3's existing reading" in s69


def test_edge_case_69_records_decision_and_the_humans_words():
    body = section_69()
    assert "*Decided (amendment 7, 2026-12-13, the human):*" in body
    assert '"it should give them in order for these questions"' in body
    assert "The human chose this over leaving these questions N/A" in body
    assert '"yes this is ordered"' in body


def test_amendment_7_examples_use_lettered_topics_only():
    for body in (section_43(), section_69()):
        for quoted in re.findall(r'"((?:What|Which|Rank)[^"]*)"', body):
            assert re.search(r"topics? [A-Z]\b", quoted), quoted


def test_the_guide_applies_amendment_7():
    guide = flat(GUIDE)
    step = guide[guide.index("8. **`worst_first`.**"): guide.index("Grade each one on its own")]
    assert "amendment 7, 2026-12-13, the human; rubric §4.3, §6.9" in step
    assert "a list of weaknesses, weakest topic first" in step
    assert "the mistakes within one topic, most repeated first" in step
    assert "A list given in sequence is an order" in step
    assert "Progress questions and \"why\" questions about one topic stay N/A" in step
    table_row = next(line for line in GUIDE.read_text().splitlines() if line.startswith("| `worst_first` |"))
    assert "a list of weaknesses or the mistakes within one topic does ask for one: §6.9, amendment 7" in table_row
