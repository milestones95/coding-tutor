"""Acceptance tests for T-047: failure types v2 in the pipeline (D-079, D-081). Tester-owned
(`/test write T-047`, 2026-11-18). Written before the code; they fail until `/build` makes them pass.

Interfaces (unchanged signatures, new behaviour):

    tutor.models.FailureType      values: wrong_approach, implementation_bug, too_slow, did_not_finish, unknown, none
    tutor.fields.failure.failure_rule(status) -> FailureType | None
        passed → none · failed_too_slow → too_slow · not_submitted → did_not_finish · unknown → unknown
        failed_wrong_answer / failed_runtime_error / failed_output_limit → None (the model decides)
    tutor.fields.failure.FailureLLMOutput.failure_type   only wrong_approach | implementation_bug
    tutor.fields.failure.failure(session, *, client, settings, run_id, model=None) -> FailureResult
        passed        → (none, rule, None), no call
        unknown       → (unknown, rule, None), no call (D-081: no verdict, nothing known to explain)
        too_slow      → (too_slow, rule, <model's explanation>), one call
        not_submitted → (did_not_finish, rule, <model's explanation>), one call (D-081)
        WA / RE / OLE → (<model's type>, llm, <model's explanation>), one call; any other type is invalid
                        and retried (the client's bounded retry)
    migration 0004_*.sql (D-081: 0004, not 0005; Part 2's scoring migration moves to 0005)
    prompt failure/v2, pinned in tutor.toml; failure/v1 byte-for-byte unchanged

Done-when 4 (architecture §3.2 / §4 / §17.5) and "every copy of the list agrees" are the contract test
tests/contract/test_t047_failure_type_lists.py.
"""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from _llm_fake import FakeAdapter

REPO = Path(__file__).resolve().parents[2]
SYN = REPO / "evals" / "data" / "sessions" / "synthetic"
MIGRATIONS = REPO / "src" / "tutor" / "db" / "migrations"
T0 = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)
V2 = {"wrong_approach", "implementation_bug", "too_slow", "did_not_finish", "unknown", "none"}
LLM_TYPES = {"wrong_approach", "implementation_bug"}
V1_SHA256 = "ea73176659a94b2e2d95c2230a7dad1868a967a00deac8dc9358435a4e98a478"   # prompts/failure/v1.md at T-026


@pytest.fixture
def settings(tmp_path):
    from tutor.config import load_settings

    return load_settings(env={"TUTOR__PATHS__CAPTURE_DB": str(tmp_path / "capture.db"),
                              "TUTOR__PATHS__EVAL_CAPTURE_DB": str(tmp_path / "frozen.db"),
                              "TUTOR__PATHS__LOGS": str(tmp_path / "logs")}, dotenv_path=tmp_path / "none.env")


def _client(settings, script):
    from tutor.llm import LLMClient

    fake = FakeAdapter(script)
    return LLMClient(settings, adapters={"openai": fake}, sleep=lambda s: None), fake


def _session(*, verdict=None, reliable=True, passed=None, total=None, error=None):
    from tutor.models import Problem, RunEvent, Session, Snapshot, SubmitEvent

    events = [RunEvent(ts=T0 + timedelta(minutes=3), status="Wrong Answer (sample tests)", tests_passed=1,
                       tests_total=3, error_detail="Output: [1]\nExpected: [2]")]
    if verdict:
        events.append(SubmitEvent(ts=T0 + timedelta(minutes=8), verdict=verdict, tests_passed=passed,
                                  tests_total=total, error_detail=error, source="capture_submit"))
    return Session(session_id="t047-1",
                   problem=Problem(slug="probe", title="Probe Problem", difficulty="Medium", tags=["array"],
                                   description=None),
                   snapshots=[Snapshot(ts=T0, code="class Solution:\n    pass\n", language="python3"),
                              Snapshot(ts=T0 + timedelta(minutes=6), code="class Solution:\n    x = 1\n",
                                       language="python3")],
                   events=events, submit_capture_reliable=reliable)


def _ans(t, why="It fails because of one thing."):
    return {"failure_type": t, "explanation": why}


def _sent(fake, i=0):
    return "".join(m.content for m in fake.calls[i]["messages"])


# ---------------------------------------------------------------- Done-when 1: enum + migration


def test_dw1_the_enum_is_the_v2_list():
    from tutor.models import FailureType

    assert {f.value for f in FailureType} == V2


def _the_migration() -> Path:
    found = sorted(MIGRATIONS.glob("0004_*.sql"))
    assert len(found) == 1, "exactly one migration numbered 0004 (D-081)"
    return found[0]


def test_dw1_0004_exists_and_its_header_says_what_happens_to_stored_rows():
    text = _the_migration().read_text()
    header = " ".join(line for line in text.splitlines() if line.startswith("--")).lower()
    assert "existing rows" in header or "stored rows" in header
    for word in ("edge_case_missed", "implementation_bug", "did_not_finish", "unknown"):
        assert word in header, f"the header must say what happens to {word}"


def migrate(*a, **kw):
    from tutor.db.migrate import migrate as m

    return m(*a, **kw)


# (session_id, status, stored failure_type, stored source, explanation) → expected after 0004
ROWS = [
    ("s-edge", "failed_wrong_answer", "edge_case_missed", "llm", "e1", ("implementation_bug", "llm", "e1")),
    ("s-ns-wa", "not_submitted", "wrong_approach", "llm", "e2", ("did_not_finish", "rule", "e2")),
    ("s-ns-dnf", "not_submitted", "did_not_finish", "llm", "e3", ("did_not_finish", "rule", "e3")),
    ("s-unk", "unknown", "implementation_bug", "llm", "e4", ("unknown", "rule", "e4")),
    ("s-pass", "passed", "none", "rule", None, ("none", "rule", None)),
    ("s-slow", "failed_too_slow", "too_slow", "rule", "e5", ("too_slow", "rule", "e5")),
    ("s-re", "failed_runtime_error", "wrong_approach", "llm", "e6", ("wrong_approach", "llm", "e6")),
    ("s-bug", "failed_output_limit", "implementation_bug", "llm", "e7", ("implementation_bug", "llm", "e7")),
    ("s-none-yet", "failed_wrong_answer", None, None, None, (None, None, None)),   # NULL = not analyzed yet
]


@pytest.fixture
def v3_with_rows(tmp_path, settings):
    """A database at version 3 (0001 – 0003) holding analysis rows, as one built before T-047 would be."""
    upto3 = tmp_path / "upto-0003"
    upto3.mkdir()
    for p in sorted(MIGRATIONS.glob("000[123]_*.sql")):
        (upto3 / p.name).write_text(p.read_text())
    path = tmp_path / "analysis.db"
    assert migrate(path, settings=settings, migrations_dir=upto3) == [1, 2, 3]
    con = sqlite3.connect(path)
    con.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES ('p', 'P', 'Easy', '[]')")
    for sid, st, ft, src, ex, _ in ROWS:
        con.execute(
            "INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min,"
            " status, status_source, run_count, submit_count, loaded_at) VALUES (?, 'p', '2026-11-01T10:00:00.000Z',"
            " '2026-11-01', 5.0, ?, 'capture_submit', 1, 1, 't')", (sid, st))
        con.execute("INSERT INTO session_analysis (session_id, failure_type, failure_type_source, failure_explanation,"
                    " timeline_summary, condenser_version, updated_at) VALUES (?, ?, ?, ?, ?, 'c1', 'u1')",
                    (sid, ft, src, ex, f"summary {sid}"))
        con.execute("INSERT INTO session_algorithms VALUES (?, 'hash_map')", (sid,))
    con.commit()
    con.close()
    return path


def test_dw1_0004_remaps_stored_rows_by_status(v3_with_rows, settings):
    # T-053 correction: 0005 now follows, so a v3 DB applies 4 first (then 5); the test is about 4.
    assert migrate(v3_with_rows, settings=settings)[:1] == [4]
    con = sqlite3.connect(v3_with_rows)
    got = {r[0]: r[1:] for r in con.execute(
        "SELECT session_id, failure_type, failure_type_source, failure_explanation FROM session_analysis")}
    assert got == {sid: want for sid, *_, want in ROWS}


def test_dw1_0004_keeps_every_other_column_and_the_algorithm_rows(v3_with_rows, settings):
    migrate(v3_with_rows, settings=settings)
    con = sqlite3.connect(v3_with_rows)
    rows = con.execute("SELECT session_id, timeline_summary, condenser_version, updated_at FROM session_analysis").fetchall()
    assert sorted(rows) == sorted((sid, f"summary {sid}", "c1", "u1") for sid, *_ in ROWS)
    assert con.execute("SELECT count(*) FROM session_algorithms").fetchone()[0] == len(ROWS)
    idx = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert "analysis_failure" in idx, "the failure_type index is recreated"


@pytest.fixture
def fresh(tmp_path, settings):
    path = tmp_path / "fresh.db"
    assert migrate(path, settings=settings)[:4] == [1, 2, 3, 4]
    con = sqlite3.connect(path)   # plain connect: the CHECK must hold however the DB is opened
    con.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES ('p', 'P', 'Easy', '[]')")
    con.execute("INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min,"
                " status, status_source, run_count, submit_count, loaded_at) VALUES ('s', 'p', 'x', 'x', 1, 'unknown',"
                " 'not_captured', 0, 0, 't')")
    return con


@pytest.mark.parametrize("ft", sorted(V2))
def test_dw1_every_v2_type_is_accepted(fresh, ft):
    fresh.execute("INSERT INTO session_analysis (session_id, failure_type, failure_type_source, condenser_version,"
                  " updated_at) VALUES ('s', ?, 'rule', 'c1', 't')", (ft,))


@pytest.mark.parametrize("ft", ["edge_case_missed", "flaky", "None"])
def test_dw1_an_off_list_type_is_refused(fresh, ft):
    with pytest.raises(sqlite3.IntegrityError):
        fresh.execute("INSERT INTO session_analysis (session_id, failure_type, failure_type_source, condenser_version,"
                      " updated_at) VALUES ('s', ?, 'llm', 'c1', 't')", (ft,))


def test_dw1_the_source_check_still_holds(fresh):
    with pytest.raises(sqlite3.IntegrityError):
        fresh.execute("INSERT INTO session_analysis (session_id, failure_type, failure_type_source, condenser_version,"
                      " updated_at) VALUES ('s', 'none', 'guess', 'c1', 't')")


# ---------------------------------------------------------------- Done-when 2: rules first, the model only picks one of two


@pytest.mark.parametrize("status,expected", [
    ("passed", "none"), ("failed_too_slow", "too_slow"), ("not_submitted", "did_not_finish"), ("unknown", "unknown"),
    ("failed_wrong_answer", None), ("failed_runtime_error", None), ("failed_output_limit", None),
])
def test_dw2_the_rule_table(status, expected):
    from tutor.fields.failure import failure_rule
    from tutor.models import Status

    got = failure_rule(Status(status))
    assert (got.value if got is not None else None) == expected


def test_dw2_the_model_output_allows_only_the_two_types():
    from tutor.fields.failure import FailureLLMOutput

    schema = json.dumps(FailureLLMOutput.model_json_schema())
    allowed = {t for t in V2 | {"edge_case_missed"} if f'"{t}"' in schema}
    assert allowed == LLM_TYPES


def test_dw2_unknown_is_decided_with_no_call_and_no_explanation(settings):
    from tutor.fields.failure import failure

    client, fake = _client(settings, [])
    r = failure(_session(reliable=False), client=client, settings=settings, run_id="r")
    assert (r.output.failure_type.value, r.output.source, r.output.explanation) == ("unknown", "rule", None)
    assert r.usage is None and not fake.calls


def test_dw2_passed_is_still_decided_with_no_call(settings):
    from tutor.fields.failure import failure

    client, fake = _client(settings, [])
    r = failure(_session(verdict="Accepted", passed=5, total=5), client=client, settings=settings, run_id="r")
    assert (r.output.failure_type.value, r.output.source, r.output.explanation) == ("none", "rule", None)
    assert not fake.calls


@pytest.mark.parametrize("verdict,want", [("Time Limit Exceeded", "too_slow"), (None, "did_not_finish")])
def test_dw2_too_slow_and_not_submitted_keep_the_rule_type_and_take_only_the_explanation(settings, verdict, want):
    from tutor.fields.failure import failure

    client, fake = _client(settings, [_ans("wrong_approach", "Stopped while the loop was half written.")])
    r = failure(_session(verdict=verdict, reliable=True, passed=3, total=9), client=client, settings=settings,
                run_id="r")
    assert (r.output.failure_type.value, r.output.source) == (want, "rule")
    assert r.output.explanation == "Stopped while the loop was half written."
    assert len(fake.calls) == 1 and r.usage is not None


def test_dw2_the_not_submitted_prompt_says_so_and_that_the_type_is_decided(settings):
    from tutor.fields.failure import failure

    client, fake = _client(settings, [_ans("implementation_bug")])
    failure(_session(reliable=True), client=client, settings=settings, run_id="r")
    text = _sent(fake).lower()
    assert "not submitted" in text and "did_not_finish" in text


@pytest.mark.parametrize("verdict", ["Wrong Answer", "Runtime Error", "Output Limit Exceeded"])
@pytest.mark.parametrize("pick", sorted(LLM_TYPES))
def test_dw2_wrong_answer_runtime_error_and_output_limit_are_the_models_choice(settings, verdict, pick):
    from tutor.fields.failure import failure

    client, fake = _client(settings, [_ans(pick, "Why.")])
    r = failure(_session(verdict=verdict, passed=1, total=9), client=client, settings=settings, run_id="r")
    assert (r.output.failure_type.value, r.output.source, r.output.explanation) == (pick, "llm", "Why.")
    assert len(fake.calls) == 1


@pytest.mark.parametrize("bad", ["edge_case_missed", "too_slow", "did_not_finish", "unknown", "none"])
def test_dw2_any_other_answer_from_the_model_is_invalid_and_retried(settings, bad):
    from tutor.fields.failure import failure

    client, fake = _client(settings, [_ans(bad), _ans("wrong_approach")])
    r = failure(_session(verdict="Wrong Answer", passed=1, total=9), client=client, settings=settings, run_id="r")
    assert r.output.failure_type.value == "wrong_approach" and len(fake.calls) == 2


def test_dw2_the_rules_predictor_decides_a_not_submitted_session(settings):
    """syn-016 (dev, not submitted): `failure_rules` used to raise for it; the rule table now decides it."""
    from tutor.evals.runner import predictor_named
    from tutor.models import Session

    session = Session.model_validate_json((SYN / "syn-016.json").read_text())
    pred = predictor_named("failure_rules", settings=settings)
    out = pred.predict(session) if hasattr(pred, "predict") else pred(session)
    assert out == {"failure_type": "did_not_finish", "source": "rule", "explanation": None}


# ---------------------------------------------------------------- Done-when 3: prompt failure/v2


def test_dw3_v2_is_pinned_and_in_the_manifest(settings):
    from tutor.prompts import load_prompt

    assert settings.prompts.get("failure") == "v2"
    p = load_prompt("failure", "v2")
    assert json.loads((REPO / "prompts" / "manifest.json").read_text()).get("failure/v2.md") == p.sha256
    assert "timeline" in p.variables


def test_dw3_v2_offers_exactly_the_two_types_and_never_the_merged_one():
    text = (REPO / "prompts" / "failure" / "v2.md").read_text()
    offered = set(__import__("re").findall(r"(?m)^- ([a-z_]+):", text))
    assert offered == LLM_TYPES
    assert "edge_case_missed" not in text


def test_dw3_v2_names_no_dataset_problem():
    """Rule 9: general rules only. No problem slug or title from any spec or real label."""
    text = (REPO / "prompts" / "failure" / "v2.md").read_text().lower()
    specs = [json.loads(r) for r in (SYN / "specs.jsonl").read_text().splitlines() if r.strip()]
    names = {s["problem"]["slug"] for s in specs} | {s["problem"]["title"].lower() for s in specs}
    real = REPO / "evals" / "data" / "sessions" / "real" / "labels.jsonl"
    names |= {json.loads(r)["slug"] for r in real.read_text().splitlines() if r.strip()}
    assert not [n for n in names if n in text]


def test_dw3_v1_is_unchanged():
    import hashlib

    assert hashlib.sha256((REPO / "prompts" / "failure" / "v1.md").read_bytes()).hexdigest() == V1_SHA256
