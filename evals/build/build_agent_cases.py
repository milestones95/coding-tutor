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
VERSIONS = {"dev": "dev-v2", "test": "test-v2"}
# Questions already run and read during development can never be sealed (rule 2). "weakest-three" is the
# M5 checkpoint question (D-090): the agent answered it at T-060 and the human read the trajectory.
DEV_ONLY = {"weakest-three"}
TEST_PER_CHECK = {"topic_ranking": 1, "topic_set": 1, "topic_counts": 2, "problem_list": 0}
LABEL_SOURCE = "human_approved"
APPROVED = "2026-11-22"   # the human approved every question and result at /test write T-061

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


def topic_set(verdict: str) -> str:
    return f"""WITH {LATEST}, {RULES}, {VERDICTS}
SELECT label, verdict FROM verdicts WHERE verdict = '{verdict}' ORDER BY label"""


def topic_counts(where: str, latest: str = LATEST) -> str:
    return f"""WITH {latest}, {RULES}, {VERDICTS}
SELECT label, verdict, problems, solved, passed_in_time FROM verdicts WHERE {where} ORDER BY label"""


NOT_SEEN = """WITH rules AS (SELECT value AS days FROM scoring_rules WHERE key = 'not_seen_days')
SELECT s.slug, MAX(s.attempted_date_local) AS last_seen
FROM sessions s CROSS JOIN rules r
GROUP BY s.slug, r.days
HAVING MAX(s.attempted_date_local) < date(:today, '-' || CAST(r.days AS INTEGER) || ' days')
ORDER BY last_seen, s.slug"""

# Median minutes over the topic's counted problems that were solved (a failed attempt's time isn't a solve
# time). The slowest topic is the same under every reasonable definition in this fixture (checked at T-061).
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
     topic_set("needs_more_reps"), ["min_problems"]),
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


def split(items: list[dict]) -> dict[str, str]:
    """key → split: a seeded draw inside each check, never drawing a DEV_ONLY question (D-091)."""
    rng = random.Random(SEED)
    out = {k: "dev" for k in DEV_ONLY}
    for check, n in TEST_PER_CHECK.items():
        keys = sorted(i["key"] for i in items if i["check"] == check and i["key"] not in DEV_ONLY)
        test = set(rng.sample(keys, n))
        out.update({k: "test" if k in test else "dev" for k in keys})
    return out


def case(item: dict, split_name: str, n: int) -> dict:
    return {"case_id": f"agent-{split_name}-{n:03d}", "suite": "agent", "split": split_name,
            "dataset_version": VERSIONS[split_name], "question": item["question"],
            "expected": {"kind": "factual", "expected_lookback_days": item["lookback"],
                         "reference_sql": item["sql"], "reference_params": item["params"],
                         "reference_result": item["result"], "check": item["check"],
                         "expected_findings": [], "forbidden_findings": []},
            "label_source": LABEL_SOURCE, "tags": item["tags"],
            "notes": f"fixture-v1; reference_result computed by reference_sql (tester); approved by the human {APPROVED}"}


def write() -> None:
    items = pool()
    where = split(items)
    for name in ("dev", "test"):
        rows = [case(i, name, n) for n, i in enumerate((i for i in items if where[i["key"]] == name), 1)]
        path = AGENT / name / "cases.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        print(f"{name}: {len(rows)} factual cases → {path.relative_to(REPO)}")
    manifest_path = DATA / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for name in ("dev", "test"):
        rel = f"evals/data/agent/{name}/cases.jsonl"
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
