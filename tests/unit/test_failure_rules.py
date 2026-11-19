"""Unit tests for fields/failure.py rules and the runner's FailureRulesPredictor (builder-owned, T-025)."""

import json
from pathlib import Path

import pytest

SYN = Path(__file__).resolve().parents[2] / "evals" / "data" / "sessions" / "synthetic"


def _predictor(tmp_path):
    from tutor.config import load_settings
    from tutor.evals.runner import FailureRulesPredictor

    return FailureRulesPredictor(load_settings(env={"TUTOR__PATHS__LOGS": str(tmp_path)}, dotenv_path=tmp_path / "x"))


def _session(sid):
    from tutor.models import Session

    return Session.model_validate(json.loads((SYN / f"{sid}.json").read_text()))


def test_rules_cover_every_status_but_the_three_the_model_decides():
    # T-047 (D-079): the verdict decides four statuses; WA, RE and OLE go to the model.
    from tutor.fields.failure import NO_CALL, RULES
    from tutor.models import FailureType, Status

    assert set(Status) - set(RULES) == {Status.FAILED_WRONG_ANSWER, Status.FAILED_RUNTIME_ERROR,
                                        Status.FAILED_OUTPUT_LIMIT}
    assert NO_CALL == {FailureType.NONE, FailureType.UNKNOWN} and NO_CALL <= set(RULES.values())


def test_predictor_output_shape_for_a_tle(tmp_path):
    assert _predictor(tmp_path)(_session("syn-005")) == {"failure_type": "too_slow", "source": "rule", "explanation": None}


def test_predictor_raises_for_a_wrong_answer(tmp_path):
    with pytest.raises(LookupError, match="failed_wrong_answer"):
        _predictor(tmp_path)(_session("syn-009"))
