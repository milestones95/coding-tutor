"""T-088 round 4 (D-123): judge prompt v6 = v5 with one rule changed.

The planted-error test on v5 failed only because a clean control was failed once on nothing_made_up for counting
the retrieved sessions ("only once in the history provided"), which is true from their text. v6 keeps the human's
decision that counts of the person's practice belong on the fact sheet, and says a tally of the retrieved
sessions themselves follows directly from their text. Rule 9: no calibration item id or answer text in the prompt.
"""

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
V5 = (REPO / "prompts/judges/agent_answer/v5.md").read_text()
V6 = (REPO / "prompts/judges/agent_answer/v6.md").read_text()
CAL = REPO / "evals/data/calibration/agent_answer/v2.jsonl"


def test_v6_is_v5_with_only_the_version_and_the_counting_rule_changed():
    old = "A count that is on no fact-sheet entry is not supported by session text."
    assert old in V5 and old not in V6
    start = V6.index("A count of the person's practice")
    end = V6.index("fails only when the tally is wrong.") + len("fails only when the tally is wrong.")
    rebuilt = V6[:start] + old + V6[end:]
    assert rebuilt.replace("version: v6", "version: v5", 1) == V5


def test_v6_keeps_practice_counts_off_the_fact_sheet_unsupported():
    assert "on no fact-sheet entry" in V6 and "is not supported by session text" in V6
    assert "Counting the retrieved sessions themselves is supported" in V6


def test_v6_names_no_calibration_item_and_copies_no_answer_text():
    assert not re.search(r"cand-\d+", V6)
    words = re.findall(r"[a-z']+", V6.lower())
    grams = {" ".join(words[i:i + 8]) for i in range(len(words) - 7)}
    for line in CAL.read_text().splitlines():
        a = re.findall(r"[a-z']+", json.loads(line)["answer"]["answer"].lower())
        for i in range(len(a) - 7):
            assert " ".join(a[i:i + 8]) not in grams, json.loads(line)["item_id"]


def test_the_grader_loads_v6():
    from evals.graders.agent_answer_judge_v3 import AgentAnswerJudgeV3
    from tutor.prompts import load_prompt

    j = AgentAnswerJudgeV3()
    j.version = "v6"
    assert load_prompt("judges/agent_answer", j.version) is not None
