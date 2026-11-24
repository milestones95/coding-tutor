"""T-065: the `theme_citations` and `grounding` graders, graded (architecture §9.1, §17.7; D-076, D-099). Tester-owned.

`theme_citations` gets made-up themes that cite real fixture sessions, on real dev cases (their window comes from
the case). `grounding` gets made-up answers and a hand-written trajectory whose tool results are known. Every
expected score is worked out by hand. Done-when 3's named cases: a cited session outside the lookback, one passed
in time, an invented number, and an accepted derived percentage.

Fixture sessions used (as of 2026-12-01; the 60-day window starts 2026-10-02, the 30-day one 2026-11-01):
    DP, failed wrong_approach: 4ed3d99e (10-12), 2e460a96 (10-19), 21e52f21 (11-08), a930d55d (11-12),
        e07cb579 (11-14), 9672be1a (11-18, a retry of word-break)
    DP, failed, the two decoys: 926271f2 (11-19, implementation_bug), d3f28783 (11-25, too_slow)
    DP, passed in time: 5d32fe61 (house-robber, 10-18, 14.3 of 25 min)
    binary search, passed over time: 7762d294 (10-10, 39.1 of 25), 5113473f (11-27), ee356d69 (11-28)
    binary search, passed in time: e482481e (10-10, 11.3 of 15)
    heap, failed in May: 7a3d466e (05-15), a73437fd (05-18), 250ca913 (05-20)
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from evals.graders.agent_grounding import AgentGrounding  # noqa: E402
from evals.graders.agent_theme_citations import AgentThemeCitations  # noqa: E402
from evals.graders.base import GradeContext  # noqa: E402

DEV = {json.loads(x)["case_id"]: json.loads(x) for x in (REPO / "evals/data/agent/dev/cases.jsonl").read_text().splitlines()}
LAST_30, DP_GAPS, ALL_GAPS, SLOW_BS, HEAP_LATELY = (
    "agent-dev-008", "agent-dev-009", "agent-dev-010", "agent-dev-011", "agent-dev-012")
ZERO = {"wrong_approach": 0, "implementation_bug": 0, "too_slow": 0, "did_not_finish": 0, "over_time": 0}

S = {  # full session ids
    "edit": "4ed3d99e-bbb3-a32a-cf00-377c7a674d0a", "lis": "2e460a96-1894-9a23-d985-5162fd0b00ea",
    "coin1": "21e52f21-2cd5-52a0-9ddb-ef12de1b1471", "coin2": "a930d55d-9545-f0f3-ee88-9fe46f2c7a8c",
    "wb1": "e07cb579-3e7f-b97b-fcc1-c0c8b0cdf20a", "wb_retry": "9672be1a-7fed-0bb9-a92f-a271dbc52933",
    "partition": "926271f2-9e18-0bf5-c37e-e1e269fa541c", "balloons": "d3f28783-38bf-8cc2-79b5-8a73838e4a11",
    "robber": "5d32fe61-985f-b4e7-2a09-5ee82bb29976",
    "koko": "7762d294-affa-0728-6e8c-cad2e386b6af", "rotated": "5113473f-8dff-02e5-e1c8-4096ad785afc",
    "findmin": "ee356d69-6267-25e9-47e6-75e7a06ba99a", "insert": "e482481e-c324-8ef2-3d3f-bd5e83a56ae2",
    "topk": "7a3d466e-8c54-b97d-3df8-30d27fa0f810", "kclosest": "a73437fd-ff1e-736a-c15f-d02a4aafcf99",
    "kth": "250ca913-74ff-6a0b-cf54-5cd0a48a8547",
}


def case(cid, lookback="keep"):
    c = DEV[cid]
    e = json.loads(json.dumps(c["expected"]))
    if lookback != "keep":
        e["reference_params"]["lookback_days"] = lookback
    return SimpleNamespace(case_id=cid, expected=e, question=c["question"])


def out(prose="prose", lookback=60, topics=(), problems=(), gaps=()):
    a = {"answer": prose, "lookback_days": lookback, "topics": list(topics), "problems": list(problems),
         "gaps": list(gaps)}
    return {"answer": a, "stop_reason": "answered", "steps": 2}


def gap(label, *themes, **counts):
    return {"label": label, "failure_types": {**ZERO, **counts},
            "themes": [{"theme": f"theme {i}", "session_ids": [S.get(k, k) for k in ids]}
                       for i, ids in enumerate(themes)]}


def cite(cid, *gaps_, lookback="keep"):
    return AgentThemeCitations().grade(case(cid, lookback), out(gaps=gaps_), GradeContext())


def value(grades, metric):
    (g,) = [g for g in grades if g.metric == metric]
    return g.value


# ================================================================== theme_citations

def test_a_theme_citing_qualifying_sessions_is_valid():
    assert value(cite(DP_GAPS, gap("dynamic_programming", ["coin1", "coin2", "wb1"])), "theme_citations.valid") == 1.0


def test_dw3_a_cited_session_outside_the_lookback_fails_the_theme():
    # edit-distance (10-12) is inside 60 days but not inside 30: the question's window decides (D-099)
    theme = gap("dynamic_programming", ["edit", "coin1"])
    assert value(cite(DP_GAPS, theme), "theme_citations.valid") == 1.0
    g = cite(LAST_30, theme)
    assert value(g, "theme_citations.valid") == 0.0 and "outside the window" in g[0].detail and S["edit"] in g[0].detail


def test_the_question_window_is_the_truth_even_when_the_answer_claims_another():
    answer = out(lookback=60, gaps=[gap("dynamic_programming", ["edit", "coin1"])])
    (g,) = AgentThemeCitations().grade(case(LAST_30), answer, GradeContext())
    assert g.value == 0.0


def test_the_old_heap_failures_are_outside_a_60_day_window():
    assert value(cite(HEAP_LATELY, gap("heap", ["topk", "kclosest", "kth"])), "theme_citations.valid") == 0.0


def test_all_time_takes_any_session_up_to_today():
    assert value(cite(HEAP_LATELY, gap("heap", ["topk", "kclosest", "kth"]), lookback=None),
                 "theme_citations.valid") == 1.0


def test_dw3_a_cited_session_that_passed_in_time_fails_the_theme():
    g = cite(DP_GAPS, gap("dynamic_programming", ["coin1", "coin2", "robber"]))
    assert value(g, "theme_citations.valid") == 0.0 and "passed in time" in g[0].detail


def test_a_pass_over_the_time_target_qualifies():
    assert value(cite(SLOW_BS, gap("binary_search", ["koko", "rotated", "findmin"])), "theme_citations.valid") == 1.0
    assert value(cite(SLOW_BS, gap("binary_search", ["koko", "rotated", "insert"])), "theme_citations.valid") == 0.0


def test_a_session_from_another_topic_fails_the_theme():
    g = cite(DP_GAPS, gap("dynamic_programming", ["coin1", "koko"]))
    assert value(g, "theme_citations.valid") == 0.0 and "not in the topic" in g[0].detail


def test_an_invented_session_id_fails_the_theme():
    g = cite(DP_GAPS, gap("dynamic_programming", ["coin1", "coin2", "00000000-0000-0000-0000-000000000000"]))
    assert value(g, "theme_citations.valid") == 0.0 and "no such session" in g[0].detail


def test_the_same_session_cited_twice_counts_once():
    assert value(cite(DP_GAPS, gap("dynamic_programming", ["coin1", "coin1"])), "theme_citations.valid") == 0.0


def test_a_retry_that_failed_qualifies():
    assert value(cite(DP_GAPS, gap("dynamic_programming", ["wb1", "wb_retry"])), "theme_citations.valid") == 1.0


def test_the_metric_is_valid_themes_over_all_themes_across_gaps():
    g = cite(ALL_GAPS, gap("dynamic_programming", ["coin1", "coin2"], ["coin1", "robber"]),
             gap("binary_search", ["koko", "rotated"]))
    assert value(g, "theme_citations.valid") == pytest.approx(2 / 3)
    assert S["robber"] in g[0].detail and S["coin2"] not in g[0].detail


def test_a_theme_built_from_two_real_decoy_failures_passes_citations():
    """Known limit (T-063 finding): both decoys really failed in DP, so citations hold; only the judge's
    item (a), whether the theme matches the sessions, can catch a theme the sessions don't share."""
    assert value(cite(ALL_GAPS, gap("dynamic_programming", ["partition", "balloons"])), "theme_citations.valid") == 1.0


def test_no_answer_or_no_themes_gets_no_citation_grade():
    no_answer = {"answer": None, "stop_reason": "step_cap", "steps": 10}
    assert AgentThemeCitations().grade(case(DP_GAPS), no_answer, GradeContext()) == []
    assert cite(DP_GAPS) == []
    assert cite(DP_GAPS, {"label": "dynamic_programming", "failure_types": ZERO, "themes": []}) == []


# ================================================================== grounding

def trajectory(tmp_path, *results, name="t.jsonl"):
    """A trajectory with one tool result per item: (columns, rows), or None for a failed query."""
    events = [{"type": "start", "question": "q"}]
    for i, r in enumerate(results, 1):
        events.append({"type": "model_call", "step": i, "tool_calls": [{"name": "run_sql", "arguments": {"query": "…"}}]})
        if r is None:
            events.append({"type": "tool_result", "step": i, "ok": False, "columns": [], "rows": [], "row_count": 0,
                           "truncated": False, "error": {"type": "sql_error", "message": "no such column"}})
        else:
            cols, rows = r
            events.append({"type": "tool_result", "step": i, "ok": True, "columns": cols, "rows": rows,
                           "row_count": len(rows), "truncated": False, "error": None})
    events.append({"type": "end", "stop_reason": "answered"})
    p = tmp_path / name
    p.write_text("".join(json.dumps(e) + "\n" for e in events))
    return p


def ground(cid, answer, path=None):
    return AgentGrounding().grade(case(cid), answer, GradeContext(trajectory_path=path))


TOPIC_COLS = ["label", "problems", "solved", "passed_in_time", "median_min"]
DP_ROW = ["dynamic_programming", 10, 4, 4, 14.3]
BS_ROW = ["binary_search", 6, 6, 2, 37.35]
DP7_ROW = ["dynamic_programming", 7, 3, 3, 14.3]


def topic(label, p, s, i, median=None):
    t = {"label": label, "problems": p, "solved": s, "passed_in_time": i, "verdict": "struggle"}
    if median is not None:
        t["median_min"] = median
    return t


def test_numbers_that_appear_in_a_tool_result_are_grounded(tmp_path):
    t = trajectory(tmp_path, (TOPIC_COLS, [DP_ROW]))
    a = out("DP: 10 problems, 4 solved, 4 in time, median 14.3 min.", topics=[topic("dynamic_programming", 10, 4, 4, 14.3)])
    assert value(ground(DP_GAPS, a, t), "grounding.grounded") == 1.0


def test_dw3_an_invented_number_is_caught(tmp_path):
    # distinct numbers: 9 (invented) and 60 (lookback_days, the question's default window) → 1 of 2
    t = trajectory(tmp_path, (TOPIC_COLS, [DP_ROW]))
    g = ground(DP_GAPS, out("You solved 9 DP problems."), t)
    assert value(g, "grounding.grounded") == 0.5 and g[0].detail == "ungrounded: ['9']"


def test_dw3_a_percentage_derived_from_claimed_counts_is_grounded(tmp_path):
    # 3 / 7 = 42.86%, 2 / 6 = 33.33%, 6 / 6 = 100%: none of 43, 42.9, 33, 33.3, 100 is in a result or given
    t = trajectory(tmp_path, (TOPIC_COLS, [DP7_ROW, BS_ROW]))
    dp, bs = topic("dynamic_programming", 7, 3, 3), topic("binary_search", 6, 6, 2)
    ok = out("DP: 43% passed in time (42.9%). Binary search: 100% solved, 33% of solves in time (33.3%).",
             topics=[dp, bs])
    assert value(ground(DP_GAPS, ok, t), "grounding.grounded") == 1.0
    wrong = ground(DP_GAPS, out("DP: 44% passed in time.", topics=[dp]), t)
    assert "44%" in wrong[0].detail


def test_a_rate_the_claims_dont_support_is_not_derived(tmp_path):
    # 43% would be 3/7, but this answer claims no topics: nothing to derive it from
    t = trajectory(tmp_path, (TOPIC_COLS, [DP7_ROW]))
    g = ground(DP_GAPS, out("DP: 43% passed in time."), t)
    assert "43%" in g[0].detail


def test_a_fraction_in_a_result_grounds_its_percentage(tmp_path):
    t = trajectory(tmp_path, (["label", "rate"], [["dynamic_programming", 0.43]]))
    assert value(ground(DP_GAPS, out("DP passes 43% in time."), t), "grounding.grounded") == 1.0


def test_an_answer_may_round_a_result_but_not_add_precision(tmp_path):
    t = trajectory(tmp_path, (TOPIC_COLS, [BS_ROW]))
    assert value(ground(DP_GAPS, out("Median 37.4 min, about 37 minutes."), t), "grounding.grounded") == 1.0
    t2 = trajectory(tmp_path, (TOPIC_COLS, [["binary_search", 6, 6, 2, 37.4]]), name="t2.jsonl")
    g = ground(DP_GAPS, out("Median 37.35 min."), t2)
    assert "37.35" in g[0].detail


def test_a_result_row_count_is_grounded(tmp_path):
    rows = [[f"label_{i}", 1] for i in range(8)]
    t = trajectory(tmp_path, (["label", "problems"], rows), (["session_id"], []))
    assert value(ground(LAST_30, out("You practiced 8 topics; 0 sessions failed.", lookback=30), t),
                 "grounding.grounded") == 1.0


def test_a_failed_query_grounds_nothing(tmp_path):
    t = trajectory(tmp_path, None)
    g = ground(DP_GAPS, out("0 sessions failed."), t)
    assert "'0'" in g[0].detail


def test_numbers_the_agent_was_given_are_grounded_without_a_query(tmp_path):
    t = trajectory(tmp_path)
    prose = ("As of 2026-12-01, over the 60-day lookback since 2026-10-02: under the 80% bar, at least 5 problems, "
             "a 25-minute Medium target, a 14-day retry window.")
    assert value(ground(DP_GAPS, out(prose), t), "grounding.grounded") == 1.0
    g = ground(DP_GAPS, out("No sessions since 2026-09-02."), t)       # 90 days back: not this question's window
    assert "2026-09-02" in g[0].detail


def test_the_question_s_own_numbers_are_grounded(tmp_path):
    assert value(ground(LAST_30, out("Over the last 30 days, nothing stands out.", lookback=30), trajectory(tmp_path)),
                 "grounding.grounded") == 1.0


def test_digits_inside_identifiers_are_not_numbers(tmp_path):
    t = trajectory(tmp_path)
    prose = f"Session {S['wb_retry']} on 4sum and k-closest-points: 9 problems, using a 60-day window."
    g = ground(DP_GAPS, out(prose), t)
    assert g[0].detail == "ungrounded: ['9']" and value(g, "grounding.grounded") == 0.5


def test_claimed_numbers_are_checked_too(tmp_path):
    t = trajectory(tmp_path, (TOPIC_COLS, [["stack", 5, 3, 3, 17.2]]),
                   (["slug", "last_seen"], [["word-ladder", "2026-09-13T21:04:00+00:00"]]))
    a = out("Stack and word ladder.", topics=[topic("stack", 5, 3, 3, 19.7)],
            problems=[{"slug": "word-ladder", "last_seen": "2026-09-13"}],
            gaps=[gap("dynamic_programming", wrong_approach=6)])
    g = ground(DP_GAPS, a, t)
    # distinct numbers: 60, 5, 3, 19.7, 2026-09-13, 6, 0 → 19.7 and 6 ungrounded (0 is in no result either)
    assert g[0].detail == "ungrounded: ['19.7', '6', '0']" and value(g, "grounding.grounded") == pytest.approx(4 / 7)


def test_each_distinct_number_counts_once(tmp_path):
    t = trajectory(tmp_path, (["n"], [[3]]))
    g = ground(DP_GAPS, out("3 problems, 3 solved, 3 in time; 9 and 9 again."), t)
    assert value(g, "grounding.grounded") == pytest.approx(2 / 3)      # 3, 60 grounded; 9 not


def test_no_answer_or_no_numbers_gets_no_grounding_grade(tmp_path):
    no_answer = {"answer": None, "stop_reason": "error", "steps": 1}
    assert AgentGrounding().grade(case(DP_GAPS), no_answer, GradeContext()) == []
    assert ground(DP_GAPS, out("Nothing stands out.", lookback=None), trajectory(tmp_path)) == []


# ================================================================== wiring and end to end

def test_the_agent_suite_grades_with_theme_citations_and_grounding():
    from tutor.evals.runner import graders_for

    names = {g.name for g in graders_for("agent")}
    assert {"claims", "lookback", "theme_citations", "grounding"} <= names


def test_a_scripted_gaps_run_is_graded_for_citations_and_grounding(tmp_path):
    """End to end on a copy of a real dev gaps case: the runner hands each grader the run's own trajectory."""
    sys.path.insert(0, str(REPO / "tests"))
    from _agent_harness import final, sql
    from _agent_suite import FakeJudgeClient, agent_world, write_root
    from tutor.evals.runner import run

    counts = dict(wrong_approach=6, implementation_bug=1, too_slow=1)
    dp = gap("dynamic_programming", ["coin1", "coin2", "wb1"], **counts)
    findings = json.loads((REPO / "evals/data/agent/dev/findings.json").read_text())
    root = write_root(tmp_path, [DEV[DP_GAPS]], findings={"dev": {k: v for k, v in findings.items()
                                                                  if v["case_id"] == DP_GAPS}})   # T-067's judge reads them
    w, p = agent_world(tmp_path, [
        sql("SELECT 6 AS wrong_approach, 1 AS implementation_bug, 1 AS too_slow, 0 AS did_not_finish, 0 AS over_time"),
        final(answer="Over 60 days: 6 wrong-approach sessions, 1 bug, 1 too slow.", topics=[], gaps=[dp])])
    rec = run("agent", "dev", predictor=p, settings=w.settings, root=root, results_dir=tmp_path / "results",
              judge_client=FakeJudgeClient())   # T-067 registers the answer judge: no network in tests
    (row,) = rec["cases"]
    got = {g["metric"]: g["value"] for g in row["grades"]}
    assert row["error"] is None and rec["aggregates"]["errors"] == 0
    assert got["theme_citations.valid"] == 1.0 and got["grounding.grounded"] == 1.0
    assert got["claims.counts_exact"] == 1.0 and got["lookback.exact"] == 1.0
