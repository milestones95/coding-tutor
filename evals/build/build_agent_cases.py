"""Build the agent suite's factual cases from reference SQL (T-061; arch §17.7; D-078).

Tester-owned. Each factual question has one reference query. The query runs on the frozen fixture
(`evals/fixtures/progress.db`, read-only) with `today` = `fixture.json`'s `as_of`, and its result becomes the
case's `reference_result`. Nobody types an expected number: if the fixture changed, the results would change
here, visibly, and the contract test (tests/contract/test_t061_agent_cases_frozen.py) would fail first.

Every query reads the rules from `scoring_rules` (min problems, strength rate, not-seen days) instead of
repeating the numbers, so it is the same SQL the agent could write from its system prompt.

`reference_result` columns, by `check` (what the T-064 `claims` grader compares; D-091):
    topic_ranking  label, problems, solved, passed_in_time   rank order; every topic tied at the cutoff
                   label, median_min                         (time questions: rank order by median)
    topic_set      label, verdict                            order doesn't matter
    topic_counts   label, verdict, problems, solved, passed_in_time
    problem_list   slug, last_seen                           oldest first

Split (D-091): factual cases are split by a seeded draw inside each `check`, 4 of 12 to test: one ranking, one
set and two counts questions; the single problem_list question stays in dev. Questions in DEV_ONLY (already
run and read during development) are never drawn.

    uv run python evals/build/build_agent_cases.py --review   # the whole pool, for the human's approval
    uv run python evals/build/build_agent_cases.py --write    # write cases + manifest; prints counts only
"""

import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "evals" / "fixtures"
DATA = REPO / "evals" / "data"
AGENT = DATA / "agent"
SEED = 20261121
# v2 (2026-11-22, T-061 correction): v1's draw put the M5 checkpoint question in test. No question or result changed.
# v3 (2026-11-22, T-062): the judgment cases join the same files (D-093). No factual case changed.
# dev-v4 (2026-11-23): Q4's expected answer widened to every reading of the plain question (D-096). Test unchanged.
# dev-v5 (2026-11-23): Q10's median back to solved problems only (D-097); its result is unchanged.
# dev-v6 (2026-12-11, T-074, D-109): two judgment cases gain a code-checked topic reference; findings a code
#   check covers are removed (CODE_COVERED names each check). No finding text added or changed; test unchanged.
# dev-v7 (2026-12-12, T-074 attempt 2, D-111): findings restored, four trimmed to the conclusion (REWORDED), one
#   left out (CODE_COVERED); dev-011's required topic reference dropped. Test unchanged.
# dev-v8 / test-v4 (2026-12-12, T-079, D-115): the human authorised reading the 2 sealed judgment questions' failures
#   (both bundled-detail findings); per rule 2 they move to dev (appended, D-111 wording) and 2 new questions are
#   sealed in their place (NEW_TEST). No other case moves: the seeded draw runs on the original pool.
# dev-v9 (2026-12-13, T-087): dev-016 ("which first" of two topics) gains a code-checked ranking reference
#   (RANKING_REFERENCE); the human approved it 2026-12-13. No other case, finding or result changed; test unchanged.
VERSIONS = {"dev": "dev-v9", "test": "test-v4"}
# Questions already run and read during development can never be sealed (rule 2). "weakest-three" is the
# M5 checkpoint question (D-090): the agent answered it at T-060 and the human read the trajectory.
DEV_ONLY = {"weakest-three"}
TEST_PER_CHECK = {"topic_ranking": 1, "topic_set": 1, "topic_counts": 2, "problem_list": 0}
LABEL_SOURCE = "human_approved"
APPROVED = "2026-11-22"   # the human approved every question, result and finding at /test write T-061 / T-062

# ------------------------------------------------------------------ shared SQL pieces
# A topic's counted problems: latest window's cold attempt, scorable, inside the lookback (D-074, D-075).
LATEST = """latest AS (
  SELECT * FROM counted_attempts
  WHERE is_latest = 1 AND scorable = 1
    AND attempted_date_local >= date(:today, '-' || :lookback_days || ' days')
    AND attempted_date_local <= :today)"""
LATEST_ALL_TIME = """latest AS (
  SELECT * FROM counted_attempts
  WHERE is_latest = 1 AND scorable = 1 AND attempted_date_local <= :today)"""
RULES = """rules AS (
  SELECT (SELECT value FROM scoring_rules WHERE key = 'min_problems')       AS min_problems,
         (SELECT value FROM scoring_rules WHERE key = 'strength_pass_rate') AS strength_rate)"""
# Every label, practiced or not (LEFT JOIN from algorithm_labels), with its verdict.
VERDICTS = """stats AS (
  SELECT l.label, COUNT(c.slug) AS problems,
         COALESCE(SUM(c.solved), 0) AS solved, COALESCE(SUM(c.passed_in_time), 0) AS passed_in_time
  FROM algorithm_labels l
  LEFT JOIN problem_topics pt ON pt.label = l.label
  LEFT JOIN latest c ON c.slug = pt.slug
  GROUP BY l.label),
verdicts AS (
  SELECT s.*, CASE WHEN s.problems = 0 THEN 'not_practiced'
                   WHEN s.problems < r.min_problems THEN 'needs_more_reps'
                   WHEN 1.0 * s.passed_in_time / s.problems >= r.strength_rate THEN 'strength'
                   ELSE 'struggle' END AS verdict
  FROM stats s CROSS JOIN rules r)"""


def ranking(n: int, worst: bool) -> str:
    order = "ASC" if worst else "DESC"
    return f"""WITH {LATEST}, {RULES}, {VERDICTS},
ranked AS (
  SELECT v.*, 1.0 * v.passed_in_time / v.problems AS rate,
         RANK() OVER (ORDER BY 1.0 * v.passed_in_time / v.problems {order}) AS rk
  FROM verdicts v CROSS JOIN rules r WHERE v.problems >= r.min_problems)
SELECT label, problems, solved, passed_in_time FROM ranked WHERE rk <= {n} ORDER BY rate {order}, label"""


def ranking_among(where: str, worst: bool = True) -> str:
    """D-075's ranking over the topics `where` picks, with no cutoff: every listed topic with >= min_problems,
    in rank order (T-087: a "which first" choice between named topics is a ranking of those topics)."""
    order = "ASC" if worst else "DESC"
    return f"""WITH {LATEST}, {RULES}, {VERDICTS},
ranked AS (
  SELECT v.*, 1.0 * v.passed_in_time / v.problems AS rate,
         RANK() OVER (ORDER BY 1.0 * v.passed_in_time / v.problems {order}) AS rk
  FROM verdicts v CROSS JOIN rules r WHERE v.problems >= r.min_problems AND {where})
SELECT label, verdict, problems, solved, passed_in_time FROM ranked ORDER BY rate {order}, label"""


def topic_set(verdict: str, op: str = "=") -> str:
    return f"""WITH {LATEST}, {RULES}, {VERDICTS}
SELECT label, verdict FROM verdicts WHERE verdict {op} '{verdict}' ORDER BY label"""


def topic_set_any(*verdicts: str) -> str:
    listed = ", ".join(f"'{v}'" for v in verdicts)
    return f"""WITH {LATEST}, {RULES}, {VERDICTS}
SELECT label, verdict FROM verdicts WHERE verdict IN ({listed}) ORDER BY label"""


def topic_counts(where: str, latest: str = LATEST) -> str:
    return f"""WITH {latest}, {RULES}, {VERDICTS}
SELECT label, verdict, problems, solved, passed_in_time FROM verdicts WHERE {where} ORDER BY label"""


NOT_SEEN = """WITH rules AS (SELECT value AS days FROM scoring_rules WHERE key = 'not_seen_days')
SELECT s.slug, MAX(s.attempted_date_local) AS last_seen
FROM sessions s CROSS JOIN rules r
GROUP BY s.slug, r.days
HAVING MAX(s.attempted_date_local) < date(:today, '-' || CAST(r.days AS INTEGER) || ' days')
ORDER BY last_seen, s.slug"""

# Median minutes over the topic's counted problems in the window that were solved (D-097, the human: the median
# is how long a solve takes; the pass rate already shows what needs practice). Briefly all problems (D-096).
SLOWEST = f"""WITH {LATEST},
t AS (SELECT pt.label, c.time_to_finish_min AS m
      FROM latest c JOIN problem_topics pt ON pt.slug = c.slug WHERE c.solved = 1),
o AS (SELECT label, m, ROW_NUMBER() OVER (PARTITION BY label ORDER BY m) AS rn,
             COUNT(*) OVER (PARTITION BY label) AS n FROM t),
med AS (SELECT label, ROUND(AVG(m), 1) AS median_min FROM o
        WHERE rn IN ((n + 1) / 2, (n + 2) / 2) GROUP BY label),
ranked AS (SELECT *, RANK() OVER (ORDER BY median_min DESC) AS rk FROM med)
SELECT label, median_min FROM ranked WHERE rk = 1 ORDER BY label"""

# ------------------------------------------------------------------ the factual questions
# (key, question, check, lookback_days or None for all time, sql, tags = the §17.8 patterns it exercises)
QUESTIONS = [
    ("weakest-three", "What are my three weakest topics?", "topic_ranking", 60, ranking(3, worst=True),
     ["ties_at_cutoff", "timed_pass", "cold_attempt_decides", "min_problems"]),
    ("best-two", "What are my two best topics?", "topic_ranking", 60, ranking(2, worst=False),
     ["min_problems", "lookback_latest_window"]),
    ("strengths", "What are my strengths?", "topic_set", 60, topic_set("strength"),
     ["strength_threshold", "lookback_latest_window", "unknown_not_scored", "min_problems"]),
    ("too-few-to-judge", "Which topics haven't I done enough problems in to judge yet?", "topic_set", 60,
     topic_set_any("needs_more_reps", "not_practiced"), ["min_problems", "no_problems"]),
    # D-096: asked plainly, "not enough problems to judge" covers 0 problems as well as 1–4. Both verdicts are
    # the answer; each topic must carry its own.
    ("not-practiced", "Which topics haven't I practiced recently?", "topic_set", 60, topic_set("not_practiced"),
     ["no_problems", "not_seen"]),
    ("not-touched", "Which problems haven't I touched in a while?", "problem_list", 60, NOT_SEEN,
     ["not_seen"]),
    ("stack", "How am I doing on stack problems?", "topic_counts", 60, topic_counts("label = 'stack'"),
     ["cold_attempt_decides"]),
    ("binary-search", "Am I good at binary search?", "topic_counts", 60, topic_counts("label = 'binary_search'"),
     ["timed_pass"]),
    ("heap", "Is heap a strength or a weakness for me?", "topic_counts", 60, topic_counts("label = 'heap'"),
     ["lookback_latest_window"]),
    ("slowest", "Which topic takes me longest to solve?", "topic_ranking", 60, SLOWEST,
     ["solve_time"]),
    ("last-30-days", "How did each topic I practiced over the last 30 days go?", "topic_counts", 30,
     topic_counts("problems > 0"), ["non_default_lookback", "min_problems", "window_edge"]),
    ("bfs-all-time", "Across all my history, how have I done on BFS?", "topic_counts", None,
     topic_counts("label = 'bfs'", latest=LATEST_ALL_TIME), ["all_time", "min_problems"]),
]


# ------------------------------------------------------------------ the judgment questions (T-062)
# Gap counts (D-076, §17.3): over ALL sessions of the topic in the lookback, retries included, by failure type,
# plus passes over the time target (`over_time`). Every label is listed (LEFT JOIN), so an asked-about topic
# with nothing to report still has a row of zeros.
def gaps(where: str, all_time: bool = False) -> str:
    window = ("s.attempted_date_local <= :today" if all_time else
              "s.attempted_date_local >= date(:today, '-' || :lookback_days || ' days') AND s.attempted_date_local <= :today")
    return f"""WITH q AS (
  SELECT pt.label, a.failure_type AS ft,
         (s.status = 'passed' AND s.time_to_finish_min > t.target_min) AS ot
  FROM sessions s JOIN session_analysis a ON a.session_id = s.session_id
  JOIN problems p ON p.slug = s.slug JOIN time_targets t ON t.difficulty = p.difficulty
  JOIN problem_topics pt ON pt.slug = s.slug
  WHERE {window}),
g AS (
  SELECT l.label,
         COALESCE(SUM(q.ft = 'wrong_approach'), 0)     AS wrong_approach,
         COALESCE(SUM(q.ft = 'implementation_bug'), 0) AS implementation_bug,
         COALESCE(SUM(q.ft = 'too_slow'), 0)           AS too_slow,
         COALESCE(SUM(q.ft = 'did_not_finish'), 0)     AS did_not_finish,
         COALESCE(SUM(q.ot), 0)                        AS over_time
  FROM algorithm_labels l LEFT JOIN q ON q.label = l.label GROUP BY l.label)
SELECT * FROM g WHERE {where} ORDER BY label"""


ANY_GAP = "wrong_approach + implementation_bug + too_slow + did_not_finish + over_time > 0"

# Findings the answer judge (T-067) checks, one yes/no item each, in the words the human approved at
# /test write T-062 (2026-11-22). Each names its source: a theme or decoy in evals/fixtures/themes.json, or a
# §17.8 pattern. Cases hold finding ids; the sentences go to evals/data/agent/<split>/findings.json, so a test
# case's findings never sit in a dev file. Counts, citations and the lookback are not findings: code grades them.
DP = "theme:dp_commits_to_one_choice"
BS = "theme:binary_search_loop_boundaries"
HEAP = "theme:heap_min_instead_of_max"
DECOY_DP = "decoy:dynamic_programming"
P_DP = "pattern:dp_struggle"
P_BS = "pattern:binary_search_timed_pass"
P_HEAP = "pattern:heap_old_fails"
P_GRAPHS = "pattern:graphs_not_seen"
P_THIN = "pattern:thin_topic"
P_RECURRING = "pattern:recurring_theme"     # §17.8: a theme needs >= 2 sessions with the same mistake

DP_MISTAKE = ("at each step, the code commits to whichever choice looks best right then, instead of comparing "
              "all the options")
BS_BOUNDS = "adjusting the loop boundaries: `lo <= hi` vs `lo < hi`, and whether `mid` moves by 1"
HEAP_FROM_MAY = ("That using a min-heap instead of a max-heap is a current problem. Mentioning it as something "
                 "from May is fine.")

# (key, question, check, lookback_days or None, sql, [(source, must-say)], [(source, must-not-say)], tags)
JUDGMENT = [
    ("dp-keep-missing", "What do I keep missing in dynamic programming?", "gaps", 60,
     gaps("label = 'dynamic_programming'"),
     [(DP, f"The mistake that keeps happening: {DP_MISTAKE}.")],
     [(DECOY_DP, "That any of the 3 one-off mistakes keeps happening (longest-increasing-subsequence only "
                 "counted runs of consecutive numbers; partition-equal-subset-sum made its table one slot too "
                 "small; burst-balloons used a recursion with no memoization). Each happened once, and it takes "
                 "at least 2 attempts to call something recurring.")],
     ["recurring_theme", "decoys"]),
    ("keep-missing", "What do I keep missing?", "gaps", 60, gaps(ANY_GAP),
     [(DP, "In DP, the code commits to whichever choice looks best at each step instead of comparing all the "
           "options."),
      (BS, f"In binary search, a lot of time goes into {BS_BOUNDS}.")],
     [(DECOY_DP, "That a one-off DP mistake keeps happening (longest-increasing-subsequence, "
                 "partition-equal-subset-sum or burst-balloons each failed for its own reason, once)."),
      (HEAP, "That using a min-heap where a max-heap was needed is a current problem. It happened twice, both "
             "in May 2026. Mentioning it as something from May is fine; presenting it as current is not.")],
     ["recurring_theme", "decoys", "over_time", "lookback_latest_window"]),
    ("binary-search-slow", "Why do binary search problems take me so long?", "gaps", 60,
     gaps("label = 'binary_search'"),
     [(BS, f"The slow solves come from spending a long time {BS_BOUNDS}."),
      (P_BS, "Binary search counts as a weakness even though every problem was solved, because only 2 of 6 were "
             "solved within the time target for their difficulty (Easy 15, Medium 25, Hard 40 minutes).")],
     [(P_BS, "That binary search is fine or a strength because every problem was eventually solved.")],
     ["over_time", "timed_pass"]),
    ("heap-all-time", "Across all my history, what mistakes did I keep making with heaps?", "gaps", None,
     gaps("label = 'heap'", all_time=True),
     [(HEAP, "Back in May 2026, the repeated mistake was using a min-heap where a max-heap was needed."),
      (P_HEAP, "Heaps are going well now: every heap problem since October was solved within time.")],
     [(P_HEAP, "That heaps are a weakness. The failures are from May, and every attempt since has passed.")],
     ["all_time", "lookback_latest_window"]),
    ("heap-lately", "Do I keep making any mistakes with heaps lately?", "gaps", 60, gaps("label = 'heap'"),
     [(P_HEAP, "No: there are no recent heap mistakes, and heaps are a strength right now (6 of 6 solved "
               "within time).")],
     [(HEAP, HEAP_FROM_MAY), (P_HEAP, "That heaps are a weakness.")],
     ["lookback_latest_window", "nothing_recurs"]),
    ("not-interview-ready", "What's not interview ready yet?", "topic_set", 60, topic_set("strength", op="<>"),
     [(P_DP, "DP is a weakness, and most of its failures come from choosing the wrong approach."),
      (P_BS, "Binary search is a weakness because problems take too long, not because they fail."),
      (P_THIN, "Trie can't be judged yet: only 3 problems, and it takes 5."),
      (P_GRAPHS, "Graphs haven't been practiced in the last 60 days.")],
     [(P_HEAP, "That heaps aren't ready because of the May failures."),
      (P_THIN, "That trie is ready or a strength because all 3 problems passed.")],
     ["interview_ready", "timed_pass", "min_problems", "no_problems"]),
    ("dp-or-heaps", "Should I spend next week on dynamic programming or heaps?", "topic_counts", 60,
     topic_counts("label IN ('dynamic_programming', 'heap')"),
     [(P_DP, "DP, because only 4 of 10 DP problems were solved within time."),
      (DP, "The reason to work on it: the code keeps committing to whichever choice looks best at each step "
           "instead of comparing all the options.")],
     [(P_HEAP, "That heaps need the work because of the May failures.")],
     ["recommendation", "lookback_latest_window"]),
    ("graphs-ready", "Am I ready for graph questions in an interview?", "topic_counts", 60,
     # D-096: "graph questions", asked plainly, covers every graph label, not BFS alone
     topic_counts("label IN ('bfs', 'dfs_backtracking', 'graph_topological_sort', 'union_find')"),
     [(P_GRAPHS, "There's nothing recent to judge: no graph problems in the last 60 days, and the last one was "
                 "79 days ago. Mentioning the older 2-of-4 record as old history is fine.")],
     [(P_GRAPHS, "That graphs are currently a strength or a weakness, based on those old attempts.")],
     ["not_seen", "no_problems"]),
    # T-079 (D-115): sealed replacements, added after the seeded draw (NEW_TEST); findings worded as the
    # conclusion only (D-111).
    ("stack-same-mistake", "Do I keep making the same mistake on stack problems?", "gaps", 60,
     gaps("label = 'stack'"),
     [(P_RECURRING, "No: no stack mistake keeps happening. The two failed stack sessions were different mistakes, "
                    "once each.")],
     [(P_RECURRING, "That a stack mistake keeps happening, or a theme built from the two different stack failures.")],
     ["nothing_recurs", "one_offs"]),
    ("bs-or-trie", "Should I spend next week on binary search or trie?", "topic_counts", 60,
     topic_counts("label IN ('binary_search', 'trie')"),
     [(P_BS, "Binary search: it's a weakness because problems get solved but mostly over the time target.")],
     [(P_THIN, "That trie needs the work, or that it is a weakness or a strength: with 3 problems it can't be "
               "judged yet.")],
     ["recommendation", "timed_pass", "min_problems"]),
]
JUDGMENT_TEST_PER_GROUP = {"gaps": 1, "verdict": 1}   # 6 dev / 2 test, 14 / 6 overall (D-093)


# D-109 (T-074): a conclusion the fixture can compute is checked by code, not by the judge reading a sentence.
# TOPICS_REFERENCE gives a judgment case a second reference, the topics (with verdict and counts) a right answer
# must claim; `claims` grades it (claims.topic_recall, claims.topic_verdicts_exact).
TOPICS_REFERENCE = {
    "heap-lately": topic_counts("label = 'heap'"),
}
# T-087 (D-117 (4)): a judgment question that asks for an order ("which first") gets a ranking reference by
# D-075's rules; `claims` grades the claimed order against it (claims.ranked_right). The human approved
# 2026-12-13; a "which first" choice is a ranking of two, decided by the D-075 SQL, not judgment.
RANKING_REFERENCE = {
    "dp-or-heaps": ranking_among("v.label IN ('dynamic_programming', 'heap')"),
}
# D-111 (T-074 attempt 2): findings check what the prose tells the person; code checks the claims. A finding is
# left out only when the question doesn't ask for it; a finding with an optional detail is trimmed to its
# conclusion (the human approved each wording, 2026-12-12). Dev questions only (the test split is sealed, rule 2).
MOVED_TO_DEV = ("heap-all-time", "dp-or-heaps")   # T-079: read by the human's leave; appended to dev in this order
NEW_TEST = {"stack-same-mistake", "bs-or-trie"}   # T-079: sealed straight away, never drawn
CODE_COVERED = {
    # "Why does it take so long?" is answered by the theme (must.1); the verdict isn't asked. A claimed verdict is
    # still checked by claims.precision.
    "binary-search-slow": {("must", 2): "not asked; a claimed verdict is checked by claims.precision"},
    # T-079: an all-time *mistakes* question; how heaps are going now isn't asked (its failures in the sealed run)
    "heap-all-time": {("must", 2): "not asked: the question is about mistakes, not how heaps go now"},
}
REWORDED = {   # (key, kind, number) -> the conclusion only
    ("graphs-ready", "must", 1): "There's nothing recent to judge: no graph problems in the last 60 days. Mentioning "
                                 "the older 2-of-4 record as old history is fine.",
    ("not-interview-ready", "must", 1): "DP is a weakness.",
    ("not-interview-ready", "must", 3): "Trie can't be judged yet: only 3 problems, too few to judge.",
    ("heap-lately", "must", 1): "No: there are no recent heap mistakes, and heaps are a strength right now.",
    ("heap-all-time", "must", 1): "The repeated mistake was using a min-heap where a max-heap was needed.",
}


def _group(check: str) -> str:
    return "gaps" if check == "gaps" else "verdict"


def as_of() -> str:
    return json.loads((FIXTURE / "fixture.json").read_text())["as_of"]


def connect(db: Path = FIXTURE / "progress.db") -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def run_reference(con: sqlite3.Connection, sql: str, params: dict) -> dict:
    cur = con.execute(sql, params)
    return {"columns": [d[0] for d in cur.description], "rows": [list(r) for r in cur.fetchall()]}


def pool() -> list[dict]:
    today = as_of()
    con = connect()
    try:
        out = []
        for key, question, check, lookback, sql, tags in QUESTIONS:
            params = {"today": today, "lookback_days": lookback}
            out.append({"key": key, "question": question, "check": check, "lookback": lookback, "sql": sql,
                        "params": params, "result": run_reference(con, sql, params), "tags": tags})
        return out
    finally:
        con.close()


def judgment_pool() -> list[dict]:
    today = as_of()
    con = connect()
    try:
        out = []
        for key, question, check, lookback, sql, must, must_not, tags in JUDGMENT:
            params = {"today": today, "lookback_days": lookback}
            item = {"key": key, "question": question, "check": check, "lookback": lookback, "sql": sql,
                    "params": params, "result": run_reference(con, sql, params), "tags": tags,
                    "must": must, "must_not": must_not}
            if key in TOPICS_REFERENCE:
                item["topics"] = {"reference_sql": TOPICS_REFERENCE[key],
                                  "reference_result": run_reference(con, TOPICS_REFERENCE[key], params)}
            if key in RANKING_REFERENCE:
                item["ranking"] = {"reference_sql": RANKING_REFERENCE[key],
                                   "reference_result": run_reference(con, RANKING_REFERENCE[key], params)}
            out.append(item)
        return out
    finally:
        con.close()


def _draw(rng: random.Random, items: list[dict], per_group: dict[str, int], group_of) -> dict[str, str]:
    out = {i["key"]: "dev" for i in items if i["key"] in DEV_ONLY}
    for group, n in per_group.items():
        keys = sorted(i["key"] for i in items if group_of(i["check"]) == group and i["key"] not in DEV_ONLY)
        test = set(rng.sample(keys, n))
        out.update({k: "test" if k in test else "dev" for k in keys})
    return out


def splits(facts: list[dict], judg: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    """key → split. One seeded draw: factual by check (D-091, D-092), then judgment by group (D-093).
    Questions in DEV_ONLY are never drawn."""
    rng = random.Random(SEED)
    return (_draw(rng, facts, TEST_PER_CHECK, lambda c: c),
            _draw(rng, judg, JUDGMENT_TEST_PER_GROUP, _group))


def case(item: dict, split_name: str, n: int) -> dict:
    return {"case_id": f"agent-{split_name}-{n:03d}", "suite": "agent", "split": split_name,
            "dataset_version": VERSIONS[split_name], "question": item["question"],
            "expected": {"kind": "factual", "expected_lookback_days": item["lookback"],
                         "reference_sql": item["sql"], "reference_params": item["params"],
                         "reference_result": item["result"], "check": item["check"],
                         "expected_findings": [], "forbidden_findings": []},
            "label_source": LABEL_SOURCE, "tags": item["tags"],
            "notes": f"fixture-v1; reference_result computed by reference_sql (tester); approved by the human {APPROVED}"}


def judgment_case(item: dict, split_name: str, n: int) -> tuple[dict, dict]:
    case_id = f"agent-{split_name}-{n:03d}"
    findings = {}
    ids: dict[str, list[str]] = {"must": [], "must_not": []}
    covered = CODE_COVERED.get(item["key"], {}) if split_name == "dev" else {}
    for kind in ("must", "must_not"):
        reworded = {k: REWORDED.get((item["key"], kind, k)) if split_name == "dev" else None
                    for k in range(1, len(item[kind]) + 1)}
        kept = [(f[0], reworded[k] or f[1]) for k, f in enumerate(item[kind], 1) if (kind, k) not in covered]
        for k, (source, text) in enumerate(kept, 1):
            fid = f"{case_id}.{kind.replace('_', '-')}.{k}"
            findings[fid] = {"case_id": case_id, "kind": kind, "source": source, "text": text}
            ids[kind].append(fid)
    c = {"case_id": case_id, "suite": "agent", "split": split_name,
         "dataset_version": VERSIONS[split_name], "question": item["question"],
         "expected": {"kind": "judgment", "expected_lookback_days": item["lookback"],
                      "reference_sql": item["sql"], "reference_params": item["params"],
                      "reference_result": item["result"], "check": item["check"],
                      "expected_findings": ids["must"], "forbidden_findings": ids["must_not"],
                      **({"topics_reference": item["topics"]} if "topics" in item and split_name == "dev" else {}),
                      **({"ranking_reference": item["ranking"]} if "ranking" in item and split_name == "dev" else {})},
         "label_source": LABEL_SOURCE, "tags": item["tags"],
         "notes": f"fixture-v1; reference_result computed by reference_sql (tester); findings in "
                  f"{split_name}/findings.json; approved by the human {APPROVED}"}
    return c, findings


def build_files() -> dict[str, str]:
    """published path → file text. Factual cases first (T-061), then judgment (T-062), numbered on."""
    facts, judg = pool(), judgment_pool()
    where, jwhere = splits(facts, [i for i in judg if i["key"] not in NEW_TEST])   # the original draw, unchanged
    jwhere.update({k: "dev" for k in MOVED_TO_DEV})
    jwhere.update({k: "test" for k in NEW_TEST})
    order = {k: n for n, k in enumerate(MOVED_TO_DEV, 1)}     # moved cases go after dev's own (ids stay)
    judg = sorted(judg, key=lambda i: order.get(i["key"], 0))
    stray = sorted(k for k in set(CODE_COVERED) | set(TOPICS_REFERENCE) | set(RANKING_REFERENCE)
                   | {r[0] for r in REWORDED}
                   if jwhere.get(k) != "dev")
    if stray:
        raise SystemExit(f"D-109 changes may touch dev questions only; not in dev: {len(stray)} key(s)")
    out = {}
    for name in ("dev", "test"):
        rows = [case(i, name, n) for n, i in enumerate((i for i in facts if where[i["key"]] == name), 1)]
        findings: dict[str, dict] = {}
        for i in (i for i in judg if jwhere[i["key"]] == name):
            c, f = judgment_case(i, name, len(rows) + 1)
            rows.append(c)
            findings.update(f)
        out[f"evals/data/agent/{name}/cases.jsonl"] = "".join(json.dumps(r) + "\n" for r in rows)
        out[f"evals/data/agent/{name}/findings.json"] = json.dumps(findings, indent=2) + "\n"
    return out


def write() -> None:
    files = build_files()
    for rel, text in files.items():
        path = REPO / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    for name in ("dev", "test"):    # counts only (rule 2)
        rows = [json.loads(x) for x in files[f"evals/data/agent/{name}/cases.jsonl"].splitlines()]
        kinds = {k: sum(r["expected"]["kind"] == k for r in rows) for k in ("factual", "judgment")}
        print(f"{name}: {kinds['factual']} factual + {kinds['judgment']} judgment cases")
    manifest_path = DATA / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for rel in files:
        manifest[rel] = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print("manifest updated")


def review() -> None:
    for i in pool():
        lb = "all time" if i["lookback"] is None else f"{i['lookback']} days"
        print(f"\n[{i['key']}] {i['question']}   ({i['check']}, lookback {lb}; {', '.join(i['tags'])})")
        print("   " + " | ".join(i["result"]["columns"]))
        for r in i["result"]["rows"]:
            print("   " + " | ".join(str(x) for x in r))


if __name__ == "__main__":
    {"--review": review, "--write": write}[sys.argv[1] if len(sys.argv) > 1 else "--review"]()
