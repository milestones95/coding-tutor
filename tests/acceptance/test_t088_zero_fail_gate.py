"""T-088 / D-122 (the human, 2026-12-29): a gate with no human fail in the calibration set can't show catches.

It is judged on agreement alone in calibration, and its catch check moves to the planted-error test (D-112).
The deferral is listed in `catch_deferred`, never silent. A gate that has human fails keeps the >= 80% catch bar.
"""


def gate(agreement, caught, misses, n=20):
    return {"agreement": agreement, "n": n, "misses_caught": (caught, misses)}


def test_a_gate_with_no_human_fail_passes_on_agreement_and_is_listed_as_deferred():
    from evals.calibrate.agreement import catch_deferred, check_passes

    g = {"mms": gate(1.0, 0, 0), "other": gate(0.95, 4, 5)}
    assert check_passes(g["mms"]) is True
    assert catch_deferred(g) == ["mms"]


def test_a_gate_with_no_human_fail_still_needs_85_percent_agreement():
    from evals.calibrate.agreement import check_passes

    assert check_passes(gate(0.80, 0, 0)) is False


def test_a_gate_with_human_fails_keeps_the_catch_bar():
    from evals.calibrate.agreement import check_passes

    assert check_passes(gate(0.95, 3, 4)) is False     # 75% caught
    assert check_passes(gate(0.95, 4, 5)) is True      # 80% caught


def test_an_empty_gate_fails():
    from evals.calibrate.agreement import check_passes

    assert check_passes(gate(1.0, 0, 0, n=0)) is False


def test_the_d102_rule_for_older_judges_is_unchanged():
    from evals.calibrate.agreement import passes

    assert passes({"g": gate(1.0, 0, 0)}) is False


def test_rubric_agreement_reports_the_deferred_gates():
    from evals.calibrate.agreement import rubric_agreement

    rec = {"checks": {"g": True}, "scores": {"s": 1}, "reasons": {}}
    res = rubric_agreement([rec, rec], [rec, rec])
    assert res["catch_deferred"] == ["g"]
