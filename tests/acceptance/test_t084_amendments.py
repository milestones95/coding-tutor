"""T-084 amendments after approval (the human, 2026-12-13). Tester-owned. Static checks, no LLM calls.

Pins the human's definition of a "gap" for `explains_why` (rubric §4.2; D-117 (2)): a gap is a gap on the fact
sheet only (a topic in the fact sheet's `gaps`, with its repeated mistakes). An answer's explanation of another
weak topic is not scored by `explains_why`; it is judged only by `nothing_made_up`, and a true extra remark never
lowers the score. A later edit that widens "gap" back to any weak topic the answer mentions fails here.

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
