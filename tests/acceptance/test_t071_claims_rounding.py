"""T-071: the claims grader rounds claimed minutes the way the references are rounded.

The reference queries round medians with SQLite's ROUND (half away from zero). claims v1 rounded the claimed
value with Python's round() (half to even), so a correct median on an exact half failed: dynamic programming's
four solved problems give a median of 14.25, the reference says 14.3, and v1 compared 14.2 with 14.3. Found at
`/test run T-070` (dev-009, 010).
"""
from __future__ import annotations

from test_t064_claims_lookback import SLOWEST, WEAKEST, WEAKEST_OK, answer, grades, topic

from evals.graders.agent_claims import AgentClaims, _same_minutes


def _weakest_with_dp_median(median):
    topics = [dict(t) for t in WEAKEST_OK]
    topics[1] = topic("dynamic_programming", 10, 4, 4, "struggle", median=median)
    return answer(topics=topics)


def test_dw1_the_grader_is_claims_v2():
    # T-074 bumped it to v3 (topics_reference), T-087 to v4 (ranked right); the v2 rounding rule is unchanged
    assert AgentClaims.name == "claims" and AgentClaims.version in ("v2", "v3", "v4")


def test_dw2_an_exact_half_rounds_up_like_sqlite():
    assert _same_minutes(14.25, 14.3)                 # half away from zero, as SQLite's ROUND
    assert not _same_minutes(14.25, 14.2)             # not Python's half to even


def test_dw2_a_correct_median_on_an_exact_half_is_true_in_the_fixture():
    """DP's solved problems in the 60-day window have a median of 14.25 (the mean of the middle two)."""
    assert grades(WEAKEST, _weakest_with_dp_median(14.25))["claims.precision"] == 1.0
    assert grades(WEAKEST, _weakest_with_dp_median(14.3))["claims.precision"] == 1.0
    assert grades(WEAKEST, _weakest_with_dp_median(14.2))["claims.precision"] < 1.0


def test_dw2_values_that_already_matched_or_failed_are_unchanged():
    assert _same_minutes(37.35, 37.4) and _same_minutes(37.4, 37.4)
    assert not _same_minutes(37.3, 37.4)
    assert grades(SLOWEST, answer(topics=[topic("binary_search", 6, 6, 2, median=37.35)]))["claims.counts_exact"] == 1.0


def test_dw2_a_missing_or_non_numeric_value_never_matches():
    assert not _same_minutes(None, 14.3)
    assert not _same_minutes(14.3, None)
    assert not _same_minutes("14.3", 14.3)
    assert not _same_minutes(True, 1.0)
