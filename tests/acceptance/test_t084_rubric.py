"""T-084 acceptance: the answer judge's rubric spec and labelling guide (D-117 (3), (4), (7); rule 9).
Tester-owned (`/test write T-084`, 2026-12-13). Static checks on two Markdown files, no LLM calls.

    evals/graders/agent_answer_rubric.md          the rubric (not under prompts/: every .md there must be a
                                                  versioned prompt in prompts/manifest.json)
    evals/graders/agent_answer_labeling_guide.md  the human's labelling guide for calibration v2

Done when (T-084): the spec defines each pass/fail check and each 0–3 anchor with the plan's names and an
example in general terms (rule 9: no dataset case); it states that extra true detail never lowers a score and
says which half of `covers_the_points` and `worst_first` is code. The human's approval of the wording is
logged in the tracker, not tested here.

Rule 9 is checked against the fixture (`evals/fixtures/`: problem slugs and titles, the approved session texts
and planted themes) and the dev questions. Nothing under `evals/data/calibration/` or `evals/data/*/test/` is read.
"""

import json
import re
import sqlite3
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
RUBRIC = REPO / "evals" / "graders" / "agent_answer_rubric.md"
GUIDE = REPO / "evals" / "graders" / "agent_answer_labeling_guide.md"
FIXTURES = REPO / "evals" / "fixtures"
DEV_CASES = REPO / "evals" / "data" / "agent" / "dev" / "cases.jsonl"

CHECKS = ("answers_the_question", "nothing_made_up", "avoids_must_not_say", "mistakes_match_sessions")
SCORES = ("covers_the_points", "explains_why", "worst_first")
PLAN_NAMES = ("answer text", "fact sheet", "repeated mistake", "must-say", "must-not-say")


def text(path: Path) -> str:
    return path.read_text()


def section(doc: str, name: str) -> str:
    """The body under the heading that names `name`, up to the next heading of the same or higher level."""
    m = re.search(rf"^(#+)[^\n]*\b{re.escape(name)}\b[^\n]*$", doc, re.M)
    assert m, f"no heading names {name}"
    level = len(m.group(1))
    rest = doc[m.end():]
    end = re.search(rf"^#{{1,{level}}} ", rest, re.M)
    return rest[: end.start()] if end else rest


def fixture_slugs() -> set[str]:
    con = sqlite3.connect(f"file:{FIXTURES / 'progress.db'}?mode=ro", uri=True)
    try:
        slugs = {r[0] for r in con.execute("SELECT slug FROM problems")}
        slugs |= {r[0] for r in con.execute("SELECT DISTINCT slug FROM sessions")}
    finally:
        con.close()
    texts = json.loads(text(FIXTURES / "texts.json"))
    slugs |= {k.split("#")[0] for k in texts if not k.startswith("_")}
    return slugs


def label_phrases() -> set[str]:
    from tutor.models import AlgorithmLabel

    return {a.value.replace("_", " ") for a in AlgorithmLabel}


def fixture_titles() -> set[str]:
    """Problem titles as the fixture writes them, except those that are also an algorithm label's name
    (a topic may be named; a problem may not)."""
    titles = {" ".join(w.capitalize() for w in s.split("-")) for s in fixture_slugs()}
    return {t for t in titles if t.lower() not in label_phrases()}


def fixture_texts() -> list[str]:
    texts = json.loads(text(FIXTURES / "texts.json"))
    out = [v[k] for key, v in texts.items() if not key.startswith("_")
           for k in ("failure_explanation", "timeline_summary") if v.get(k)]
    themes = json.loads(text(FIXTURES / "themes.json"))
    out += [t["theme"] for t in themes["themes"].values()]
    return out


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def ngrams(s: str, n: int) -> set[tuple[str, ...]]:
    w = words(s)
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


# ------------------------------------------------------------------ Done when: checks and scores defined, plan names

def test_the_rubric_and_guide_exist_outside_prompts():
    assert RUBRIC.is_file() and GUIDE.is_file()


@pytest.mark.parametrize("name", CHECKS + SCORES)
def test_the_rubric_has_a_section_for_every_check_and_score(name):
    body = section(text(RUBRIC), name)
    assert len(words(body)) >= 40, f"{name}: the section is too thin to define it"


@pytest.mark.parametrize("name", CHECKS)
def test_every_check_says_what_passes_and_what_fails(name):
    body = section(text(RUBRIC), name)
    assert re.search(r"\*\*Passes\*\*", body) and re.search(r"\*\*Fails\*\*", body), name


@pytest.mark.parametrize("name", CHECKS + SCORES)
def test_every_check_and_score_has_an_example(name):
    assert re.search(r"example", section(text(RUBRIC), name), re.I), name


@pytest.mark.parametrize("name", SCORES)
def test_every_score_has_anchored_levels_0_to_3(name):
    body = section(text(RUBRIC), name)
    for level in range(4):
        rows = re.findall(rf"^\|\s*{level}\s*\|([^|\n]+)\|([^|\n]+)\|", body, re.M)
        assert rows, f"{name}: no anchor row for level {level}"
        meaning, example = rows[0]
        assert len(words(meaning)) >= 2 and len(words(example)) >= 2, f"{name} level {level}: empty anchor"


@pytest.mark.parametrize("name", PLAN_NAMES)
def test_the_rubric_uses_the_plans_names(name):
    assert name in text(RUBRIC).lower(), name


def test_the_rubric_does_not_use_the_old_names_as_its_own():
    """Old names may appear only as 'was …' history; 'prose', 'claims block' and 'theme' are not used as terms."""
    doc = text(RUBRIC)
    for old_id in ("answer_judge.themes", "answer_judge.prose", "answer_judge.findings", "`agent_prose`"):
        doc = doc.replace(old_id, "")
    for old in (r"\bclaims\s+block\b", r"\bthemes?\b", r"\bprose\b", r"\b(?:expected|forbidden)\s+findings?\b"):
        assert not re.search(old, doc, re.I), old


@pytest.mark.parametrize("name", ("explains_why", "worst_first", "covers_the_points"))
def test_every_score_says_when_it_is_not_applicable(name):
    assert "N/A" in section(text(RUBRIC), name), name


def test_worst_first_applies_only_to_ranking_questions():
    body = section(text(RUBRIC), "worst_first")
    assert re.search(r"only\*?\*? when the question asks for a ranking", body)


# ------------------------------------------------------------------ Done when: the explicit rules

def test_extra_true_detail_never_lowers_a_score():
    assert re.search(r"extra true detail never lowers any score", text(RUBRIC), re.I)


def test_explains_why_credits_only_statements_that_pass_nothing_made_up():
    doc = text(RUBRIC)
    assert re.search(r"`explains_why` credits only supported statements", doc)
    assert "nothing_made_up" in section(doc, "explains_why")


def test_explains_why_takes_the_most_common_level_and_the_lower_on_a_tie():
    """The human's 2026-12-13 decision (edge case 6): the level most named gaps reach, not the lowest."""
    body = section(text(RUBRIC), "explains_why")
    assert re.search(r"the level \*\*most\*\* of those gaps reach", body)
    assert re.search(r"tie between levels, give the lower of the tied levels", body)
    assert re.search(r"record the level most of them reach \(on a tie, the lower one\)", text(GUIDE))


def test_the_rubric_and_guide_are_no_longer_drafts():
    for path in (RUBRIC, GUIDE):
        head = "\n".join(text(path).splitlines()[:5]).lower()
        assert "draft" not in head and "waiting" not in head, path.name


def test_a_failed_check_fails_the_answer_but_scores_are_still_recorded():
    assert re.search(r"failed check fails the answer; the scores are still recorded", text(RUBRIC), re.I)


def test_nothing_made_up_names_both_sources_and_the_non_statements():
    body = section(text(RUBRIC), "nothing_made_up")
    assert "the fact sheet" in body and re.search(r"session text the agent retrieved", body)
    assert re.search(r"advice", body, re.I) and "definitions" in body and "window" in body


def test_answers_the_question_passes_on_one_weakness_of_several():
    # Was "one real weakness": "real" carried edge case #8, superseded 2026-12-13 (the human; rubric §6.5).
    assert re.search(r"naming one weakness out of\s+several passes", section(text(RUBRIC), "answers_the_question"),
                     re.I)


def test_mistakes_match_sessions_carries_d107_grouping():
    body = section(text(RUBRIC), "mistakes_match_sessions")
    for phrase in ("same wrong algorithm or technique", "same kind of bug", "same cause",
                   "different failure types never share"):
        assert phrase in body, phrase


def test_avoids_must_not_say_counts_what_a_repeated_mistake_implies():
    body = section(text(RUBRIC), "avoids_must_not_say")
    assert "repeated mistake" in body and "implied" in body and "one-off" in body


# ------------------------------------------------------------------ Done when: which half is code

def test_the_rubric_says_which_half_of_covers_and_worst_first_is_code():
    doc = text(RUBRIC)
    split = section(doc, "Code checks and the judge")
    for metric in ("claims.recall", "claims.topic_recall", "ranked right", "T-087", "covers_the_points", "worst_first"):
        assert metric in split, metric
    assert re.search(r"\|\s*Code", split) and re.search(r"\|\s*Judge", split)


# ------------------------------------------------------------------ the edge cases are written down

@pytest.mark.parametrize("pattern", (r"factual question with no repeated mistakes", r"empty fact sheet",
                                     r"asks \"what\" but not \"why\""))
def test_the_edge_cases_are_covered(pattern):
    assert re.search(pattern, text(RUBRIC), re.I), pattern


# ------------------------------------------------------------------ rule 9: no dataset case or fixture session

@pytest.mark.parametrize("path", (RUBRIC, GUIDE), ids=("rubric", "guide"))
def test_no_fixture_problem_slug_appears(path):
    doc = text(path).lower()
    hits = sorted(s for s in fixture_slugs() if re.search(rf"(?<![a-z0-9-]){re.escape(s)}(?![a-z0-9-])", doc))
    assert not hits, f"fixture problem slugs in {path.name}: {hits}"


@pytest.mark.parametrize("path", (RUBRIC, GUIDE), ids=("rubric", "guide"))
def test_no_fixture_problem_title_appears(path):
    doc = text(path).lower()
    hits = sorted(t for t in fixture_titles() if re.search(rf"\b{re.escape(t.lower())}\b", doc))
    assert not hits, f"fixture problem titles in {path.name}: {hits}"


@pytest.mark.parametrize("path", (RUBRIC, GUIDE), ids=("rubric", "guide"))
def test_no_example_mirrors_a_fixture_session_text_or_planted_mistake(path):
    """No run of 6 words from any approved session text or planted repeated mistake."""
    doc = ngrams(text(path), 6)
    hits = [t for t in fixture_texts() if ngrams(t, 6) & doc]
    assert not hits, f"{path.name} mirrors fixture text: {hits}"


@pytest.mark.parametrize("path", (RUBRIC, GUIDE), ids=("rubric", "guide"))
def test_no_dev_question_is_quoted(path):
    doc = " ".join(words(text(path)))
    questions = [json.loads(x)["question"] for x in DEV_CASES.read_text().splitlines() if x.strip()]
    hits = [q for q in questions if " ".join(words(q)) in doc]
    assert not hits, f"{path.name} quotes dev questions: {hits}"


@pytest.mark.parametrize("path", (RUBRIC, GUIDE), ids=("rubric", "guide"))
def test_no_case_or_calibration_item_id_is_named(path):
    doc = text(path)
    assert not re.search(r"\b(?:agent-)?(?:dev|test)-\d{2,3}\b", doc), "names a dataset case"
    assert not re.search(r"\bcal2?-aa-\d+", doc.replace("cal2-aa-01", "")), "names a calibration item"


# ------------------------------------------------------------------ the labelling guide

def test_the_guide_names_every_check_and_score():
    doc = text(GUIDE)
    for name in CHECKS + SCORES:
        assert name in doc, name


def test_the_guide_gives_the_v2_record_format_built_on_v1_fields():
    doc = text(GUIDE)
    assert "evals/data/calibration/agent_answer/v2.jsonl" in doc
    for field in ("item_id", "case_id", "kind", "source_run_id", "answer", "edit", "human", "graded_by",
                  "graded_at", "rubric_version", "retrieved_session_ids", "reasons"):
        assert f'"{field}"' in doc, field


def test_the_guide_record_example_is_valid_json_with_every_grade():
    m = re.search(r"```json\n(.*?)\n```", text(GUIDE), re.S)
    assert m, "no JSON example"
    rec = json.loads(m.group(1))
    assert set(rec["human"]["checks"]) == set(CHECKS) and set(rec["human"]["scores"]) == set(SCORES)
    assert all(v in (True, False, None) for v in rec["human"]["checks"].values())
    assert all(v in (0, 1, 2, 3, None) for v in rec["human"]["scores"].values())


def test_the_guide_covers_order_na_reasons_edits_and_holdout():
    doc = text(GUIDE)
    assert re.search(r"order to grade", doc, re.I)
    assert "N/A" in doc and "null" in doc
    assert re.search(r"one-line reason", doc, re.I)
    assert "true_detail_added" in doc and "unsupported_detail_added" in doc and "D-102" in doc
    assert re.search(r"outside the repo", doc) and re.search(r"holdout", doc, re.I)


def test_the_guide_says_agents_never_grade():
    assert re.search(r"agents never fill in a grade", text(GUIDE), re.I)
