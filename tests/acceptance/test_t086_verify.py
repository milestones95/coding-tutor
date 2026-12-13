"""T-086 fresh-verifier checks (`/test run`, 2026-12-13): cases the original T-086 tests do not pin.

Every input is synthetic and built here; paths for the holdout guard live in `tmp_path`, outside the repo.
Nothing under evals/data/calibration/ or evals/data/*/test/ is read. No LLM calls (a fake client, or a client
constructor that fails if it is ever built).
"""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests"))

S, C = "depth", "grounded"          # synthetic names: agreement.py must take any name from the records


def rec(score=3, check=True, reason=None):
    r = {"checks": {C: check}, "scores": {S: score}}
    if reason is not None:
        r["reasons"] = {S: reason, C: reason}
    return r


def scores(human, judge):
    from evals.calibrate.agreement import score_agreement

    return score_agreement([rec(score=h) for h in human], [rec(score=j) for j in judge])[S]


def checks(human, judge):
    from evals.calibrate.agreement import check_agreement

    return check_agreement([rec(check=h) for h in human], [rec(check=j) for j in judge])[C]


# ------------------------------------------------------------------ thresholds from computed ratios (>= not >)

def test_thresholds_exactly_70_exact_90_within_80_caught_computed_from_records_pass():
    from evals.calibrate.agreement import score_passes

    # 30 items, human five 0s and twenty-five 3s. Judge: 0,0,0,0,2 on the 0s; 17×3, 6×2, 2×0 on the 3s.
    # exact 4 + 17 = 21/30; within 1: 4 + 17 + 6 = 27/30; caught 4/5.
    human = [0] * 5 + [3] * 25
    judge = [0, 0, 0, 0, 2] + [3] * 17 + [2] * 6 + [0] * 2
    p = scores(human, judge)
    assert p["n"] == 30
    assert p["exact"] == 21 / 30 and p["exact"] == 0.70
    assert p["within_1"] == 27 / 30 and p["within_1"] == 0.90
    assert p["caught"] == (4, 5)
    assert p["constant"] == 25 / 30           # most common is 3: 0.83 > 0.70, so this one fails on the baseline
    assert score_passes(p) is False
    # the same bars met with a constant judge below 0.70: the bars are >=, inclusive
    assert score_passes({**p, "constant": 0.5}) is True


def test_thresholds_computed_70_90_80_with_a_low_baseline_pass_end_to_end():
    from evals.calibrate.agreement import score_passes

    # human 0,0,0,0,0,2,2,2,3,3 → most common 0 (5/10 = 0.5). exact: 4 + 2 + 1 = 7/10; within 1: all but
    # (0, 2) = 9/10; caught 4/5.
    human = [0, 0, 0, 0, 0, 2, 2, 2, 3, 3]
    judge = [0, 0, 0, 0, 2, 2, 2, 1, 3, 2]
    p = scores(human, judge)
    assert p["exact"] == 0.70 and p["within_1"] == 0.90 and p["caught"] == (4, 5) and p["constant"] == 0.5
    assert score_passes(p) is True


def test_thresholds_just_under_each_bar_fail():
    from evals.calibrate.agreement import score_passes

    base = {"n": 30, "exact": 21 / 30, "within_1": 27 / 30, "caught": (4, 5), "constant": 0.5}
    assert score_passes(base) is True
    assert score_passes({**base, "exact": 20 / 30}) is False
    assert score_passes({**base, "within_1": 26 / 30}) is False
    assert score_passes({**base, "caught": (3, 4)}) is False
    assert score_passes({**base, "caught": (7, 9)}) is False      # 0.777...


def test_thresholds_checks_at_exactly_85_agreement_and_80_caught_pass():
    from evals.calibrate.agreement import passes

    human = [False] * 5 + [True] * 15
    judge = [False] * 4 + [True] + [True] * 13 + [False] * 2     # agree 17/20, caught 4/5
    p = checks(human, judge)
    assert p["agreement"] == 17 / 20 == 0.85 and p["misses_caught"] == (4, 5)
    assert passes({C: p}) is True
    judge2 = [False] * 4 + [True] + [True] * 12 + [False] * 3    # 16/20
    assert passes({C: checks(human, judge2)}) is False


# ------------------------------------------------------------------ strictly above the constant judge

def test_constant_baseline_exact_equal_to_the_baseline_computed_from_records_fails():
    from evals.calibrate.agreement import score_passes

    # human most common 1 (8 of 10 → 0.8); the judge gets 8/10 exact and every bar but the baseline
    human = [1] * 8 + [3, 3]
    judge = [1] * 8 + [2, 2]
    p = scores(human, judge)
    assert p["exact"] == p["constant"] == 0.8 and p["within_1"] == 1.0 and p["caught"] == (8, 8)
    assert score_passes(p) is False


def test_constant_tie_in_most_common_takes_the_lowest_and_the_share_is_the_tie_share():
    p = scores([3, 3, 1, 1, 2, 0], [3, 3, 1, 1, 2, 0])
    assert p["most_common"] == 1 and p["constant"] == 2 / 6


# ------------------------------------------------------------------ one-sided N/A, both ways, both kinds

def test_na_judge_only_on_a_human_zero_is_in_n_not_exact_not_within_and_a_miss():
    p = scores([0, 3], [None, 3])
    assert p["n"] == 2 and p["exact"] == 0.5 and p["within_1"] == 0.5 and p["caught"] == (0, 1)
    assert p["na_judge_only"] == 1 and p["na_human_only"] == 0
    assert p["na_mismatches"][0]["human"] == 0 and p["na_mismatches"][0]["judge"] is None
    assert p["disagreements"] == []


def test_na_human_only_on_a_judge_zero_is_in_n_and_not_a_human_low_to_catch():
    p = scores([None, 1], [0, 1])
    assert p["n"] == 2 and p["exact"] == 0.5 and p["within_1"] == 0.5
    assert p["caught"] == (1, 1) and p["na_human_only"] == 1
    assert p["most_common"] == 1 and p["constant"] == 0.5    # the constant judge never matches the human N/A


def test_na_check_one_sided_both_ways():
    p = checks([False, None, True], [None, False, True])
    assert p["n"] == 3 and p["agreement"] == 1 / 3 and p["misses_caught"] == (0, 1)
    assert p["na_judge_only"] == 1 and p["na_human_only"] == 1 and len(p["na_mismatches"]) == 2
    assert p["disagreements"] == []


# ------------------------------------------------------------------ all-N/A, missing fields

def test_all_na_checks_and_scores_give_n_0_fail_and_still_report():
    from evals.calibrate.agreement import report_lines, rubric_agreement

    h = [rec(score=None, check=None)] * 3
    res = rubric_agreement(h, h)
    assert res["checks"][C]["n"] == 0 and res["checks"][C]["agreement"] is None
    assert res["scores"][S]["n"] == 0 and res["scores"][S]["exact"] is None
    assert res["passes"] is False
    lines = report_lines(res)
    assert any("check grounded" in x for x in lines) and any("score depth: n=0" in x for x in lines)


def test_all_na_checks_with_good_scores_still_fail_the_run():
    from evals.calibrate.agreement import rubric_agreement

    human = [{"checks": {C: None}, "scores": {S: v}} for v in [0, 1, 2, 3, 3]]
    res = rubric_agreement(human, human)
    assert res["scores"][S]["exact"] == 1.0 and res["passes"] is False


def test_missing_fields_a_record_without_scores_on_one_side_is_an_error():
    from evals.calibrate.agreement import rubric_agreement

    with pytest.raises(ValueError):
        rubric_agreement([{"checks": {C: True}}], [rec()])
    with pytest.raises(ValueError):
        rubric_agreement([rec()], [{"checks": {C: True}, "scores": {}}])


def test_missing_fields_no_reasons_reads_as_no_reason_and_reasons_are_the_judges():
    from evals.calibrate.agreement import report_lines, rubric_agreement

    res = rubric_agreement([rec(score=0)], [{"checks": {C: True}, "scores": {S: 2}}])
    d = res["scores"][S]["disagreements"][0]
    assert d == {"item": "0", "criterion": S, "human": 0, "judge": 2, "judge_reason": None}
    assert any("no reason given" in x for x in report_lines(res))
    res = rubric_agreement([rec(score=0, reason="HUMAN")], [rec(score=2, reason="JUDGE")], ids=["case-x"])
    d = res["scores"][S]["disagreements"][0]
    assert d["judge_reason"] == "JUDGE" and d["item"] == "case-x"


def test_missing_fields_records_without_checks_or_scores_fail_the_run():
    from evals.calibrate.agreement import rubric_agreement

    assert rubric_agreement([{}], [{}])["passes"] is False
    assert rubric_agreement([{"scores": {S: 3}}], [{"scores": {S: 3}}])["passes"] is False


# ------------------------------------------------------------------ the v1 functions are byte-for-byte unchanged

V1 = ("agreement", "by_item", "per_item", "passes")
BEFORE_T086 = "888e0f1"       # last commit touching agreement.py before T-086's /test write


def _defs(src: str) -> dict[str, str]:
    tree = ast.parse(src)
    return {n.name: ast.unparse(n) for n in tree.body if isinstance(n, ast.FunctionDef)}


def test_unchanged_v1_function_sources_match_the_commit_before_t086():
    try:
        old = subprocess.run(["git", "show", f"{BEFORE_T086}:evals/calibrate/agreement.py"], cwd=REPO,
                             capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("git history not available")
    now = (REPO / "evals" / "calibrate" / "agreement.py").read_text()
    a, b = _defs(old), _defs(now)
    for f in V1:
        assert a[f] == b[f], f"{f} changed since {BEFORE_T086}"


# ------------------------------------------------------------------ the holdout guard in the script

def _holdout(tmp_path) -> Path:
    held = tmp_path / "holdout.jsonl"
    held.write_text('{"item_id": "h1", "case_id": "x", "answer": "a", "human": {}}\n')
    return held


def _main_checkout() -> Path:
    from evals.calibrate.calibrate_judge import repo_roots

    return repo_roots()[-1]


def test_script_holdout_with_explicit_out_inside_the_repo_exits_2_before_any_call(tmp_path, capsys):
    from _agent_suite import FakeJudgeClient

    from evals.calibrate import calibrate_judge

    held = _holdout(tmp_path)
    for out in (REPO / "evals" / "results" / "calibration" / "t086-verify-never",
                _main_checkout() / "t086-verify-never"):
        client = FakeJudgeClient()
        assert calibrate_judge.main(["agent_answer", "--set", str(held), "--out", str(out)], client=client) == 2
        assert client.calls == [] and not out.exists()
        assert "--out" in capsys.readouterr().err


def test_script_holdout_with_relative_logs_setting_exits_2_before_a_client_is_built(tmp_path, capsys, monkeypatch):
    from evals.calibrate import calibrate_judge

    held = _holdout(tmp_path)
    monkeypatch.setenv("TUTOR__PATHS__LOGS", "logs")       # relative: the config puts it under the repo

    def no_client(*a, **k):
        raise AssertionError("an LLM client was built")

    monkeypatch.setattr("tutor.llm.LLMClient", no_client)
    out = tmp_path / "out"
    assert calibrate_judge.main(["agent_answer", "--set", str(held), "--out", str(out)]) == 2
    assert "TUTOR__PATHS__LOGS" in capsys.readouterr().err and not out.exists()


def test_script_holdout_with_logs_and_out_outside_goes_ahead_to_the_client(tmp_path, monkeypatch):
    """The guard is not a blanket refusal: with both outside, the script reaches the client (which we stop)."""
    from evals.calibrate import calibrate_judge

    held = _holdout(tmp_path)
    monkeypatch.setenv("TUTOR__PATHS__LOGS", str(tmp_path / "logs"))

    class Built(Exception):
        pass

    def stop(*a, **k):
        raise Built

    monkeypatch.setattr("tutor.llm.LLMClient", stop)
    with pytest.raises(Built):
        calibrate_judge.main(["agent_answer", "--set", str(held), "--out", str(tmp_path / "out")])


def test_guard_judges_the_path_the_script_will_write_a_literal_tilde_out_is_relative_to_cwd(tmp_path, monkeypatch):
    """`--out=~/cal` reaches argparse unexpanded in zsh (no shell tilde expansion after `=`). The script then
    writes to `<cwd>/~/cal`, because `a.out / name` never expands `~`. Run from the repo, that is inside the repo,
    so the guard must refuse it. Simulated with a synthetic repo in tmp_path as the cwd."""
    from evals.calibrate.calibrate_judge import holdout_refusal

    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    out = Path("~/cal")
    written_to = (out / "result.json").parent.resolve()      # where `dest = a.out / ...` actually lands
    assert written_to.is_relative_to(repo.resolve())
    assert holdout_refusal(tmp_path / "elsewhere" / "h.jsonl", out, roots=[repo.resolve()]) is not None
