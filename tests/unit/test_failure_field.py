"""Unit tests for the failure field's prompt variables (builder-owned, T-026)."""

from datetime import UTC, datetime

T0 = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)


def _session(verdict, error=None):
    from tutor.models import Problem, Session, Snapshot, SubmitEvent

    ev = [SubmitEvent(ts=T0, verdict=verdict, tests_passed=3, tests_total=9, error_detail=error,
                      source="capture_submit")] if verdict else []
    return Session(session_id="u", problem=Problem(slug="p", title="P", difficulty="Easy", tags=[], description=None),
                   snapshots=[Snapshot(ts=T0, code="x", language="python3")], events=ev, submit_capture_reliable=True)


def _vars(s, tmp_path, version=None):
    """The prompt's variables. version=None calls variables() without a prompt, as v1 did."""
    from tutor.config import load_settings
    from tutor.fields.deterministic import status
    from tutor.fields.failure import failure_rule, variables
    from tutor.prompts import load_prompt

    settings = load_settings(env={"TUTOR__PATHS__LOGS": str(tmp_path)}, dotenv_path=tmp_path / "x")
    st = status(s, settings=settings, run_id="u")
    prompt = load_prompt("failure", version) if version else None
    return variables(s, st, failure_rule(st.status), prompt)


def test_outcome_names_verdict_counts_and_truncated_error(tmp_path):
    v = _vars(_session("Runtime Error", "E" * 900), tmp_path)
    assert v["outcome"].startswith("Final submit verdict: Runtime Error, 3/9 tests passed. Error: ")
    assert v["outcome"].count("E") <= 501 + 10
    assert v["decided"] == "Decide the type from the timeline."


def test_too_slow_is_given_to_the_model_as_decided(tmp_path):
    assert "too_slow" in _vars(_session("Time Limit Exceeded"), tmp_path)["decided"]


def test_not_submitted_outcome(tmp_path):
    assert _vars(_session(None), tmp_path)["outcome"].startswith("Not submitted")


# ---------------------------------------------------------------- T-047: two output forms, `$answer`


def test_v2_asks_for_the_type_only_when_the_model_decides_it(tmp_path):
    from tutor.fields.failure import ANSWER_EXPLANATION, ANSWER_TYPE

    wa = _vars(_session("Wrong Answer"), tmp_path, "v2")
    assert wa["answer"] == ANSWER_TYPE and wa["decided"] == "Decide the type from the timeline."
    for verdict, ft in (("Time Limit Exceeded", "too_slow"), (None, "did_not_finish")):
        v = _vars(_session(verdict), tmp_path, "v2")
        assert v["answer"] == ANSWER_EXPLANATION
        assert ft in v["decided"] and "Do not choose a type" in v["decided"]


def test_v1_keeps_its_own_wording_and_gets_no_answer_variable(tmp_path):
    v = _vars(_session("Time Limit Exceeded"), tmp_path, "v1")
    assert "answer" not in v and "Answer too_slow" in v["decided"]
    from tutor.prompts import load_prompt

    load_prompt("failure", "v1").substitute(v)   # v1 still fills with exactly its declared variables


class _Recorder:
    """A stand-in client: records which output form each call asked for."""

    def __init__(self, answer):
        self.answer, self.outputs = answer, []

    def structured(self, *, output, **kw):
        from tutor.llm import LLMResult, Usage

        self.outputs.append(output)
        return LLMResult(output=output.model_validate(self.answer), call_id="c", attempts=1,
                         usage=Usage(input_tokens=1, output_tokens=1, cost_usd=0.0), latency_ms=1)


def test_each_status_gets_the_right_output_form(tmp_path):
    from tutor.config import load_settings
    from tutor.fields.failure import FailureExplanationOutput, FailureLLMOutput, failure

    settings = load_settings(env={"TUTOR__PATHS__LOGS": str(tmp_path)}, dotenv_path=tmp_path / "x")
    ans = {"failure_type": "wrong_approach", "explanation": "x"}
    for verdict, form in (("Wrong Answer", FailureLLMOutput), ("Runtime Error", FailureLLMOutput),
                          ("Time Limit Exceeded", FailureExplanationOutput), (None, FailureExplanationOutput)):
        c = _Recorder(ans)
        failure(_session(verdict), client=c, settings=settings, run_id="u")
        assert c.outputs == [form], verdict
    c = _Recorder(ans)
    failure(_session("Accepted"), client=c, settings=settings, run_id="u")
    assert c.outputs == []
