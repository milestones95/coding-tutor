"""T-086: judge-vs-human agreement for rubric records, pass/fail checks plus 0–3 scores (D-117 (8); Tester-owned).

    evals.calibrate.agreement.check_agreement(human, judge, ids) -> {check: {agreement, n, misses_caught, ...}}
    evals.calibrate.agreement.score_agreement(human, judge, ids) -> {score: {exact, within_1, caught, constant, ...}}
    evals.calibrate.agreement.score_passes(p) / rubric_passes(checks, scores) / rubric_agreement(...)
    evals.calibrate.calibrate_judge.holdout_refusal(set, out, logs): the labelling guide's §7 rule, in code.

Every input here is synthetic and built in this file. The check and score names come from the labelling guide's
v2 record example (§6), so a rename there flows through. Nothing under evals/data/calibration/ is read.
"""

import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

GUIDE = REPO / "evals" / "graders" / "agent_answer_labeling_guide.md"
RUBRIC = REPO / "evals" / "graders" / "agent_answer_rubric.md"


def guide_example() -> dict:
    """The v2 record example in the labelling guide §6."""
    text = GUIDE.read_text()
    sec = text[text.index("## 6."):]
    return json.loads(re.search(r"```json\n(.*?)\n```", sec, re.S).group(1))


EXAMPLE = guide_example()
CHECKS = list(EXAMPLE["human"]["checks"])
SCORES = list(EXAMPLE["human"]["scores"])


def rec(checks=None, scores=None, reasons=None) -> dict:
    """A record with every guide name; unnamed grades default to a pass / a 3."""
    c = {k: True for k in CHECKS} | (checks or {})
    s = {k: 3 for k in SCORES} | (scores or {})
    return {"checks": c, "scores": s, "reasons": reasons or {}}


def score_recs(name, values) -> list[dict]:
    return [rec(scores={name: v}) for v in values]


# ------------------------------------------------------------------ names come from the guide, not from code

def test_names_the_guide_example_has_4_checks_and_3_scores_matching_the_rubric_table():
    table = RUBRIC.read_text()
    rows = re.findall(r"^\| (check|score) \| `(\w+)` \|", table, re.M)
    assert len(CHECKS) == 4 and len(SCORES) == 3
    assert [n for k, n in rows if k == "check"] == CHECKS
    assert [n for k, n in rows if k == "score"] == SCORES


def test_names_agreement_code_does_not_hard_code_any_check_or_score_name():
    src = (REPO / "evals" / "calibrate" / "agreement.py").read_text()
    for n in CHECKS + SCORES:
        assert n not in src, n


# ------------------------------------------------------------------ exact, within 1, caught, constant judge

def test_scores_exact_and_within_1_are_worked_by_hand():
    from evals.calibrate.agreement import score_agreement

    s = SCORES[0]
    human = score_recs(s, [0, 1, 2, 3, 3])
    judge = score_recs(s, [0, 2, 0, 3, 2])          # diffs 0, 1, 2, 0, 1
    p = score_agreement(human, judge)[s]
    assert p["n"] == 5
    assert p["exact"] == pytest.approx(2 / 5)
    assert p["within_1"] == pytest.approx(4 / 5)


def test_scores_caught_is_the_share_of_human_low_scores_the_judge_also_scored_low():
    from evals.calibrate.agreement import score_agreement

    s = SCORES[1]
    human = score_recs(s, [0, 1, 1, 1, 2, 3])        # 4 human scores <= 1
    judge = score_recs(s, [1, 0, 2, 3, 0, 1])        # of those 4, the judge gave <= 1 to the first two
    assert score_agreement(human, judge)[s]["caught"] == (2, 4)   # judge lows on human 2/3 don't count


def test_scores_the_constant_judge_baseline_uses_the_human_most_common_score():
    from evals.calibrate.agreement import score_agreement

    s = SCORES[2]
    human = score_recs(s, [2, 2, 2, 1, 3])
    judge = score_recs(s, [2, 2, 2, 1, 3])
    p = score_agreement(human, judge)[s]
    assert p["most_common"] == 2 and p["constant"] == pytest.approx(3 / 5)
    assert p["human_counts"] == {0: 0, 1: 1, 2: 3, 3: 1}


def test_scores_a_tie_for_most_common_gives_the_same_baseline_share():
    from evals.calibrate.agreement import score_agreement

    s = SCORES[0]
    p = score_agreement(score_recs(s, [1, 1, 3, 3]), score_recs(s, [1, 1, 3, 3]))[s]
    assert p["constant"] == pytest.approx(0.5) and p["most_common"] in (1, 3)


# ------------------------------------------------------------------ N/A: both sides excluded, one side a disagreement
# The human's decision (2026-12-13): a one-sided N/A counts as a disagreement either way round, so a judge can't
# dodge hard answers by calling them N/A. Two-sided N/A stays out of n.

def test_na_both_sides_is_left_out_one_side_is_in_n_and_never_agrees():
    from evals.calibrate.agreement import score_agreement

    s = SCORES[0]
    human = score_recs(s, [None, 2, None, 3, 1])
    judge = score_recs(s, [None, None, 2, 3, 1])
    p = score_agreement(human, judge, ids=["a", "b", "c", "d", "e"])[s]
    assert p["n"] == 4                                   # "a" (both N/A) is out; "b" and "c" are in
    assert p["exact"] == pytest.approx(2 / 4) and p["within_1"] == pytest.approx(2 / 4)
    assert p["na_human_only"] == 1 and p["na_judge_only"] == 1
    assert {(d["item"], d["human"], d["judge"]) for d in p["na_mismatches"]} == {("b", 2, None), ("c", None, 2)}
    assert p["disagreements"] == []                      # both-graded items that differ: none here


def test_na_a_human_low_score_the_judge_called_na_is_a_miss():
    from evals.calibrate.agreement import score_agreement

    s = SCORES[1]
    p = score_agreement(score_recs(s, [1, 0, None]), score_recs(s, [None, 0, 1]))[s]
    assert p["caught"] == (1, 2)                         # item 1 caught; item 0 missed; item 2 isn't a human low


def test_na_the_constant_judge_never_matches_a_human_na():
    from evals.calibrate.agreement import score_agreement

    s = SCORES[2]
    p = score_agreement(score_recs(s, [2, 2, None, None]), score_recs(s, [2, 2, 1, 3]))[s]
    assert p["n"] == 4 and p["most_common"] == 2 and p["constant"] == pytest.approx(2 / 4)


def test_na_for_checks_follows_the_same_rule():
    from evals.calibrate.agreement import check_agreement

    c = CHECKS[2]
    human = [rec(checks={c: v}) for v in (None, False, True, None)]
    judge = [rec(checks={c: v}) for v in (None, None, True, False)]
    p = check_agreement(human, judge)[c]
    assert p["n"] == 3 and p["agreement"] == pytest.approx(1 / 3)
    assert p["misses_caught"] == (0, 1)                  # the human's fail the judge called N/A is a miss
    assert p["na_judge_only"] == 1 and p["na_human_only"] == 1
    assert p["disagreements"] == []


def test_na_a_judge_that_calls_every_hard_answer_na_fails():
    from evals.calibrate.agreement import score_agreement, score_passes

    s = SCORES[0]
    human = [3] * 7 + [0, 1, 1]
    judge = [3] * 7 + [None, None, None]
    p = score_agreement(score_recs(s, human), score_recs(s, judge))[s]
    assert p["n"] == 10 and p["exact"] == pytest.approx(0.7) and p["caught"] == (0, 3)
    assert score_passes(p) is False


def test_na_a_score_n_a_on_both_sides_everywhere_has_n_0_and_fails():
    from evals.calibrate.agreement import score_agreement, score_passes

    s = SCORES[2]
    p = score_agreement(score_recs(s, [None, None]), score_recs(s, [None, None]))[s]
    assert p["n"] == 0 and p["exact"] is None and p["constant"] is None
    assert score_passes(p) is False


def test_na_a_score_only_the_judge_graded_is_all_disagreement_and_fails():
    from evals.calibrate.agreement import score_agreement, score_passes

    s = SCORES[2]
    p = score_agreement(score_recs(s, [None, None]), score_recs(s, [None, 1]))[s]
    assert p["n"] == 1 and p["exact"] == 0.0 and p["constant"] == 0.0 and p["most_common"] is None
    assert score_passes(p) is False


# ------------------------------------------------------------------ each disagreement, with the judge's reason

def test_disagreements_list_item_criterion_both_scores_and_the_judge_reason():
    from evals.calibrate.agreement import check_agreement, score_agreement

    s, c = SCORES[1], CHECKS[1]
    human = [rec(scores={s: 1}), rec(scores={s: 2}, checks={c: False})]
    judge = [rec(scores={s: 1}, reasons={s: "agree"}),
             rec(scores={s: 3}, checks={c: True}, reasons={s: "every gap has a technique", c: "all supported"})]
    ds = score_agreement(human, judge, ids=["it-1", "it-2"])[s]["disagreements"]
    assert ds == [{"item": "it-2", "criterion": s, "human": 2, "judge": 3, "judge_reason": "every gap has a technique"}]
    dc = check_agreement(human, judge, ids=["it-1", "it-2"])[c]["disagreements"]
    assert dc == [{"item": "it-2", "criterion": c, "human": False, "judge": True, "judge_reason": "all supported"}]


def test_report_lines_print_every_grade_and_every_disagreement():
    from evals.calibrate.agreement import report_lines, rubric_agreement

    s = SCORES[0]
    human = [rec(scores={s: 0}), rec(scores={s: 2})]
    judge = [rec(scores={s: 1}, reasons={s: "names one point of four"}), rec(scores={s: 2})]
    text = "\n".join(report_lines(rubric_agreement(human, judge, ids=["x1", "x2"])))
    for n in CHECKS + SCORES:
        assert n in text
    assert "x1" in text and "names one point of four" in text and "x2" not in text


# ------------------------------------------------------------------ bad input is an error, not a number

@pytest.mark.parametrize("bad", [4, -1, True, "2", 1.5])
def test_input_a_score_outside_0_to_3_is_an_error(bad):
    from evals.calibrate.agreement import score_agreement

    with pytest.raises(ValueError):
        score_agreement([rec(scores={SCORES[0]: bad})], [rec()])


@pytest.mark.parametrize("bad", [1, 0, "true"])
def test_input_a_check_that_is_not_true_false_or_null_is_an_error(bad):
    from evals.calibrate.agreement import check_agreement

    with pytest.raises(ValueError):
        check_agreement([rec()], [rec(checks={CHECKS[0]: bad})])


def test_input_mismatched_names_or_lengths_are_errors():
    from evals.calibrate.agreement import rubric_agreement, score_agreement

    j = rec()
    del j["scores"][SCORES[0]]
    with pytest.raises(ValueError):
        score_agreement([rec()], [j])
    with pytest.raises(ValueError):
        rubric_agreement([rec(), rec()], [rec()])
    with pytest.raises(ValueError):
        rubric_agreement([rec()], [rec()], ids=["a", "b"])


# ------------------------------------------------------------------ the pass bar (D-117 (8))

def sp(exact, within, caught, constant, n=20):
    return {"n": n, "exact": exact, "within_1": within, "caught": caught, "constant": constant}


@pytest.mark.parametrize("p,ok", [
    (sp(0.70, 0.90, (4, 5), 0.65), True),            # every bar exactly met, above the constant judge
    (sp(0.69, 0.95, (5, 5), 0.40), False),           # exact under 70%
    (sp(0.80, 0.89, (5, 5), 0.40), False),           # within 1 under 90%
    (sp(0.80, 0.95, (3, 5), 0.40), False),           # caught 60%
    (sp(0.75, 1.00, (5, 5), 0.75), False),           # only ties the constant judge: must be strictly above
    (sp(0.75, 1.00, (5, 5), 0.80), False),           # below the constant judge
    (sp(1.00, 1.00, (0, 0), 0.50), False),           # no human score <= 1: can't show it catches
    (sp(None, None, (0, 0), None, n=0), False),      # nothing graded
])
def test_bar_a_score_needs_70_exact_90_within_1_80_caught_and_beats_the_constant_judge(p, ok):
    from evals.calibrate.agreement import score_passes

    assert score_passes(p) is ok


def test_bar_a_lazy_judge_that_always_gives_the_common_score_fails():
    from evals.calibrate.agreement import score_agreement, score_passes

    s = SCORES[0]
    human = [3] * 8 + [2, 1]
    p = score_agreement(score_recs(s, human), score_recs(s, [3] * 10))[s]
    assert p["exact"] == p["constant"] == 0.8 and p["within_1"] == 0.9
    assert score_passes(p) is False


def full_run(score_errors=0, check_misses_caught=True):
    """20 synthetic items: every check has 5 human fails, every score has a spread of 0–3. The judge agrees
    except where told."""
    human, judge = [], []
    levels = [0, 1, 1, 2, 2, 2, 3, 3, 3, 3] * 2
    for i in range(20):
        hc = {k: i % 4 != 0 for k in CHECKS}
        hs = {k: levels[i] for k in SCORES}
        human.append(rec(checks=hc, scores=hs))
        jc = dict(hc) if check_misses_caught else {k: True for k in CHECKS}
        js = {k: ((v + 1 if v < 3 else v - 1) if i < score_errors else v) for k, v in hs.items()}
        judge.append(rec(checks=jc, scores=js))
    return human, judge


def test_bar_a_run_that_agrees_everywhere_passes():
    from evals.calibrate.agreement import rubric_agreement

    res = rubric_agreement(*full_run())
    assert set(res["checks"]) == set(CHECKS) and set(res["scores"]) == set(SCORES)
    assert res["passes"] is True


def test_bar_checks_keep_d102_a_judge_that_never_fails_anything_fails_the_run():
    from evals.calibrate.agreement import passes, rubric_agreement

    res = rubric_agreement(*full_run(check_misses_caught=False))
    assert all(p["agreement"] == 0.75 and p["misses_caught"] == (0, 5) for p in res["checks"].values())
    assert passes(res["checks"]) is False and res["passes"] is False


def test_bar_one_score_off_by_one_on_7_of_20_items_fails_the_run():
    from evals.calibrate.agreement import rubric_agreement

    res = rubric_agreement(*full_run(score_errors=7))     # exact 13/20 = 0.65 < 0.70
    assert all(p["exact"] == pytest.approx(0.65) and p["within_1"] == 1.0 for p in res["scores"].values())
    assert res["passes"] is False


def test_bar_empty_checks_or_scores_fail():
    from evals.calibrate.agreement import rubric_agreement, rubric_passes

    res = rubric_agreement(*full_run())
    assert rubric_passes({}, res["scores"]) is False
    assert rubric_passes(res["checks"], {}) is False


# ------------------------------------------------------------------ the pass/fail path is unchanged

def test_unchanged_the_v1_pass_fail_functions_give_the_same_numbers():
    from evals.calibrate.agreement import agreement, by_item, passes, per_item

    human = [{"a": True, "b": False, "c": None}, {"a": False, "b": False, "c": True}, {"a": True, "b": True, "c": True}]
    judge = [{"a": True, "b": True, "c": None}, {"a": False, "b": False, "c": False}, {"a": True, "b": True, "c": True}]
    assert agreement(human, judge) == {"agreement": 6 / 8, "n": 8, "always_yes": 5 / 8, "misses_caught": (2, 3)}
    assert by_item(human, judge) == {"a": (3, 3), "b": (2, 3), "c": (1, 2)}
    per = per_item(human, judge)
    assert per["b"] == {"agreement": 2 / 3, "n": 3, "misses_caught": (1, 2)}
    assert passes(per) is False and passes({"a": per["a"]}) is True


# ------------------------------------------------------------------ holdout output stays out of the repo (guide §7)

def test_holdout_a_set_outside_the_repo_with_out_inside_is_refused(tmp_path):
    from evals.calibrate.calibrate_judge import holdout_refusal

    held = tmp_path / "holdout.jsonl"
    assert "--out" in holdout_refusal(held, REPO / "evals" / "results" / "calibration")
    assert holdout_refusal(held, REPO / "anywhere" / "x") is not None
    assert holdout_refusal(held, tmp_path / "out") is None


def test_holdout_a_set_inside_the_repo_is_not_guarded(tmp_path):
    from evals.calibrate.calibrate_judge import holdout_refusal

    assert holdout_refusal(None, REPO / "evals" / "results" / "calibration") is None
    assert holdout_refusal(REPO / "evals" / "some_set.jsonl", REPO / "evals" / "results") is None


def test_holdout_request_bodies_inside_the_repo_are_refused(tmp_path):
    from evals.calibrate.calibrate_judge import holdout_refusal

    held, out = tmp_path / "h.jsonl", tmp_path / "out"
    assert "TUTOR__PATHS__LOGS" in holdout_refusal(held, out, logs=REPO / "logs")
    assert holdout_refusal(held, out, logs=tmp_path / "logs") is None


def test_holdout_a_worktree_counts_its_main_checkout_as_the_repo(tmp_path):
    from evals.calibrate.calibrate_judge import holdout_refusal, repo_roots

    main = tmp_path / "main"
    (main / ".git" / "worktrees" / "wt").mkdir(parents=True)
    wt = main / ".claude" / "worktrees" / "wt"
    wt.mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'wt'}\n")
    roots = repo_roots(wt)
    assert roots == [wt.resolve(), main.resolve()]
    outside = tmp_path / "home"
    assert holdout_refusal(outside / "h.jsonl", main / "evals" / "results", roots=roots) is not None
    assert holdout_refusal(main / "h.jsonl", outside, roots=roots) is None     # inside the main checkout: not a holdout


def test_holdout_the_script_refuses_before_any_call_or_write(tmp_path, capsys):
    from _agent_suite import FakeJudgeClient

    from evals.calibrate import calibrate_judge

    held = tmp_path / "holdout.jsonl"
    held.write_text("{}\n")
    res_dir = REPO / "evals" / "results" / "calibration"
    before = sorted(res_dir.glob("*")) if res_dir.exists() else []
    client = FakeJudgeClient()
    assert calibrate_judge.main(["agent_answer", "--set", str(held)], client=client) == 2
    assert client.calls == []
    assert (sorted(res_dir.glob("*")) if res_dir.exists() else []) == before
    assert "--out" in capsys.readouterr().err


def test_holdout_the_script_refuses_logs_inside_the_repo_before_building_a_client(tmp_path, capsys, monkeypatch):
    from evals.calibrate import calibrate_judge

    held = tmp_path / "holdout.jsonl"
    held.write_text("{}\n")
    monkeypatch.setenv("TUTOR__PATHS__LOGS", str(REPO / "logs"))

    def no_client(*a, **k):
        raise AssertionError("an LLM client was built")

    monkeypatch.setattr("tutor.llm.LLMClient", no_client)
    assert calibrate_judge.main(["agent_answer", "--set", str(held), "--out", str(tmp_path / "out")]) == 2
    assert "TUTOR__PATHS__LOGS" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
