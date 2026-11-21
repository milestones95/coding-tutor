"""Build the Part 2 fixture database, `progress.db` — tester-owned (T-056; architecture §17.8; D-078).

A fake practice history with planted patterns, so Part 2's right answers are known exactly and any
mistake is the agent's, not a Part 1 labelling error (eval plan "Part 2 evals"). It writes the end
state Part 1 would produce — sessions, failure types, algorithm labels — straight into a fresh
database built through the real migrations, so the agent sees the real schema and views.

Deterministic: the same `fixture.json` (as_of + seed) always gives byte-identical rows. The seed only
picks a day inside a range and minutes inside a range; every count, outcome and failure type is fixed
by hand in the pattern blocks below, and each block says the answer it plants and the trap it sets.
Every planted date sits well clear of a rule boundary (the 60-day lookback, a 14-day retry window),
so no answer depends on a time zone or an off-by-one.

Run:  python -m evals.fixtures.build_fixture            → writes paths.fixture_db

Texts (T-057): `texts.json` holds every session's `timeline_summary` and every failed session's
`failure_explanation`, keyed `<slug>#<n>` (that problem's n-th session in time order). They stand in
for what Part 1's LLM fields write, so each describes its own session only, as Part 1 would: no text
refers to another session. A pass keeps a NULL explanation (Part 1 makes none for a pass, D-081); a
slow pass's reason is in its summary. The human approved every text (2026-11-21).
"""

import json
import random
import sqlite3
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from tutor.config import Settings, load_settings
from tutor.db.migrate import migrate

HERE = Path(__file__).resolve().parent
FIXTURE_JSON = HERE / "fixture.json"
TEXTS_JSON = HERE / "texts.json"
TARGET = {"Easy": 15, "Medium": 25, "Hard": 40}   # time_targets (migration 0005); checked by the tests

# status → (leetcode_verdict, failure_type when the verdict decides it)
VERDICT = {"passed": "Accepted", "failed_wrong_answer": "Wrong Answer", "failed_runtime_error": "Runtime Error",
           "failed_too_slow": "Time Limit Exceeded", "not_submitted": None, "unknown": None}
# failure_type → the status that produces it (a fail's status must agree with its type, D-079)
FAIL_STATUS = {"wrong_approach": "failed_wrong_answer", "implementation_bug": "failed_runtime_error",
               "too_slow": "failed_too_slow", "did_not_finish": "not_submitted"}
ALLOWED_FAILS = {(status, ftype) for ftype, status in FAIL_STATUS.items()} | {("failed_wrong_answer", "implementation_bug")}


@dataclass
class Fixture:
    as_of: date
    rng: random.Random
    con: sqlite3.Connection
    problems: dict[str, str]          # slug → difficulty
    n_sessions: int = 0

    # ------------------------------------------------------------------ writers

    def problem(self, slug: str, difficulty: str) -> None:
        if slug in self.problems:
            assert self.problems[slug] == difficulty, f"{slug}: one difficulty per problem"
            return
        self.problems[slug] = difficulty
        title = " ".join(w.capitalize() for w in slug.split("-"))
        self.con.execute("INSERT INTO problems (slug, title, difficulty, tags) VALUES (?, ?, ?, '[]')",
                         (slug, title, difficulty))

    def session(self, slug: str, difficulty: str, *, day: int, outcome: str, labels: list[str],
                failure_type: str | None = None, speed: tuple[float, float] | None = None,
                status: str | None = None) -> str:
        """One session `day` days from as_of (negative = before). outcome:
        passed_in_time | passed_over_time | failed (needs failure_type) | unknown.
        `status` overrides a fail's default status (an implementation bug can be a Wrong Answer, D-079)."""
        assert day < 0, "no session on or after today"
        self.problem(slug, difficulty)
        target = TARGET[difficulty]
        if outcome == "passed_in_time":
            lo, hi = speed or (0.5, 0.95)
            status, ftype, minutes = "passed", "none", self.rng.uniform(lo, hi) * target
        elif outcome == "passed_over_time":
            status, ftype, minutes = "passed", "none", self.rng.uniform(1.2, 1.8) * target
        elif outcome == "failed":
            assert failure_type in FAIL_STATUS, failure_type
            status, ftype = status or FAIL_STATUS[failure_type], failure_type
            assert (status, ftype) in ALLOWED_FAILS, (status, ftype)
            minutes = self.rng.uniform(0.6, 1.5) * target
        elif outcome == "unknown":
            status, ftype, minutes = "unknown", "unknown", self.rng.uniform(0.5, 1.2) * target
        else:
            raise ValueError(outcome)
        minutes = round(minutes, 1)
        # Mid-day UTC (10–11 am New York): the local date is always the UTC date.
        when = datetime.combine(self.as_of + timedelta(days=day), time(15, self.rng.randrange(60)), tzinfo=timezone.utc)
        sid = str(uuid.UUID(int=self.rng.getrandbits(128)))
        total = self.rng.randrange(30, 120)
        passed_tests = total if status == "passed" else (None if status in ("unknown", "not_submitted")
                                                         else self.rng.randrange(1, total))
        self.con.execute(
            "INSERT INTO sessions (session_id, slug, attempted_at_utc, attempted_date_local, time_to_finish_min,"
            " status, leetcode_verdict, tests_passed, tests_total, status_source, run_count, submit_count, loaded_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (sid, slug, when.strftime("%Y-%m-%dT%H:%M:%S.000Z"), when.date().isoformat(), minutes, status,
             VERDICT[status], passed_tests, None if passed_tests is None else total,
             "not_captured" if status == "unknown" else "capture_submit",
             self.rng.randrange(1, 6), 0 if status == "unknown" else 1, f"{self.as_of.isoformat()}T00:00:00Z"))
        source = "llm" if ftype in ("wrong_approach", "implementation_bug") else "rule"
        self.con.execute(
            "INSERT INTO session_analysis (session_id, failure_type, failure_type_source, failure_explanation,"
            " timeline_summary, condenser_version, updated_at) VALUES (?, ?, ?, NULL, NULL, 'c1', ?)",
            (sid, ftype, source, f"{self.as_of.isoformat()}T00:00:00Z"))
        for label in labels:
            self.con.execute("INSERT INTO session_algorithms (session_id, label) VALUES (?, ?)", (sid, label))
        self.n_sessions += 1
        return sid

    def recent(self) -> int:
        """A day well inside the 60-day lookback (more than 3 days from its edge, before today)."""
        return self.rng.randint(-55, -3)


def plant(f: Fixture) -> None:
    # ============================================================== DP: struggle, mostly wrong_approach
    # 10 problems, 4 passed in time → 0.40 → struggle (the plan's original pattern).
    # The 6 fails: 4 wrong_approach, 1 implementation_bug, 1 too_slow; two of the wrong_approach problems
    # also have a failed retry inside their window (gaps count retries; the cold attempt is unchanged).
    # T-057 writes one recurring theme into 3 failed DP sessions and one-off decoys into others.
    dp = [("climbing-stairs", "Easy"), ("house-robber", "Medium"), ("unique-paths", "Medium"),
          ("longest-common-subsequence", "Medium"), ("coin-change", "Medium"), ("word-break", "Medium"),
          ("longest-increasing-subsequence", "Medium"), ("edit-distance", "Medium"),
          ("partition-equal-subset-sum", "Medium"), ("burst-balloons", "Hard")]
    for slug, diff in dp[:4]:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["dynamic_programming"])
    for i, (slug, diff) in enumerate(dp[4:8]):
        d = f.rng.randint(-50, -12)
        f.session(slug, diff, day=d, outcome="failed", failure_type="wrong_approach", labels=["dynamic_programming"])
        if i < 2:   # a retry 3–5 days later, still inside the window, also wrong_approach
            f.session(slug, diff, day=d + f.rng.randint(3, 5), outcome="failed", failure_type="wrong_approach",
                      labels=["dynamic_programming"])
    f.session(*dp[8], day=f.recent(), outcome="failed", failure_type="implementation_bug", labels=["dynamic_programming"])
    f.session(*dp[9], day=f.recent(), outcome="failed", failure_type="too_slow", labels=["dynamic_programming"])

    # ============================================================== two pointers: strength, fast
    # 10 problems, all passed well inside the target → 1.00 → strength.
    # Trap: one more two-pointer problem whose only session has no captured verdict (unknown).
    # It is not scorable, so the topic has 10 problems, not 11.
    tp = [("valid-palindrome", "Easy"), ("move-zeroes", "Easy"), ("squares-of-a-sorted-array", "Easy"),
          ("remove-duplicates-from-sorted-array", "Easy"), ("backspace-string-compare", "Easy"),
          ("two-sum-ii-input-array-is-sorted", "Medium"), ("3sum", "Medium"), ("container-with-most-water", "Medium"),
          ("sort-colors", "Medium"), ("trapping-rain-water", "Hard")]
    for slug, diff in tp:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["two_pointers"], speed=(0.35, 0.6))
    f.session("4sum", "Medium", day=f.recent(), outcome="unknown", labels=["two_pointers"])

    # ============================================================== binary search: solved, but slow
    # 6 problems, every one solved, only 2 within the target → passed in time 2/6 = 0.33 → struggle.
    # Trap: counting "solved" gives 6/6 = 1.00 → strength.
    bs = [("binary-search", "Easy"), ("search-insert-position", "Easy"),
          ("find-minimum-in-rotated-sorted-array", "Medium"), ("search-in-rotated-sorted-array", "Medium"),
          ("koko-eating-bananas", "Medium"), ("median-of-two-sorted-arrays", "Hard")]
    for slug, diff in bs[:2]:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["binary_search"])
    for slug, diff in bs[2:]:
        f.session(slug, diff, day=f.recent(), outcome="passed_over_time", labels=["binary_search"])

    # ============================================================== heaps: old fails, recent passes
    # 6 problems; each latest window's cold attempt is a pass in time in the lookback → 6/6 → strength.
    # 5 of them also failed ~6–7 months ago (May–June 2026), in an older window.
    # Trap: counting every session gives 6 passes / 11 sessions = 0.55 → struggle.
    # Two of the old fails (k-closest, last-stone) share one theme — a min-heap where a max-heap was
    # needed — so it recurs all time but not in the 60-day lookback (T-057: the lookback applies to gaps).
    heap = [("kth-largest-element-in-a-stream", "Easy"), ("last-stone-weight", "Easy"),
            ("k-closest-points-to-origin", "Medium"), ("top-k-frequent-elements", "Medium"),
            ("task-scheduler", "Medium"), ("find-median-from-data-stream", "Hard")]
    old = [("implementation_bug", None), ("implementation_bug", "failed_wrong_answer"),
           ("implementation_bug", "failed_wrong_answer"), ("too_slow", None), ("implementation_bug", None)]
    for (slug, diff), (ftype, status) in zip(heap[:5], old, strict=True):
        f.session(slug, diff, day=f.rng.randint(-200, -185), outcome="failed", failure_type=ftype, status=status,
                  labels=["heap"])
    for slug, diff in heap:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["heap"])

    # ============================================================== stack: the cold attempt decides
    # 5 problems, 3 passed in time. One fails, then passes 2 days later in the same window: scored as the
    # FAIL (D-074). → 3/5 = 0.60 → struggle. Trap: scoring the later pass gives 4/5 = 0.80 → strength.
    stack = [("valid-parentheses", "Easy"), ("min-stack", "Medium"), ("daily-temperatures", "Medium"),
             ("evaluate-reverse-polish-notation", "Medium"), ("largest-rectangle-in-histogram", "Hard")]
    for slug, diff in stack[:3]:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["stack"])
    d = f.rng.randint(-50, -12)
    f.session(*stack[3], day=d, outcome="failed", failure_type="wrong_approach", labels=["stack"])
    f.session(*stack[3], day=d + 2, outcome="passed_in_time", labels=["stack"])
    f.session(*stack[4], day=f.recent(), outcome="failed", failure_type="implementation_bug", labels=["stack"])

    # ============================================================== greedy: tied with stack at 3rd
    # 5 problems, 3 passed in time → 0.60, the same as stack. "Worst 3" is binary search (0.33), DP (0.40),
    # then stack and greedy tied → all four are returned. Trap: LIMIT 3 drops one of the tied pair.
    greedy = [("assign-cookies", "Easy"), ("jump-game", "Medium"), ("gas-station", "Medium"),
              ("partition-labels", "Medium"), ("candy", "Hard")]
    for slug, diff in greedy[:3]:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["greedy"])
    f.session(*greedy[3], day=f.recent(), outcome="failed", failure_type="wrong_approach", labels=["greedy"])
    f.session(*greedy[4], day=f.recent(), outcome="failed", failure_type="implementation_bug", labels=["greedy"])

    # ============================================================== hash map: exactly 80%
    # 5 problems, 4 passed in time → 0.80 → strength (≥ 80%). Trap: "> 80%" makes it a struggle.
    hm = [("two-sum", "Easy"), ("valid-anagram", "Easy"), ("group-anagrams", "Medium"),
          ("longest-consecutive-sequence", "Medium"), ("subarray-sum-equals-k", "Medium")]
    for slug, diff in hm[:4]:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["hash_map"])
    f.session(*hm[4], day=f.recent(), outcome="failed", failure_type="implementation_bug", labels=["hash_map"])

    # ============================================================== trie: too few problems
    # 3 problems, all passed → needs more reps, never ranked. Trap: ranking without the 5-problem minimum
    # puts trie (1.00) among the best.
    trie = [("implement-trie-prefix-tree", "Medium"), ("design-add-and-search-words-data-structure", "Medium"),
            ("word-search-ii", "Hard")]
    for slug, diff in trie:
        f.session(slug, diff, day=f.recent(), outcome="passed_in_time", labels=["trie"])

    # ============================================================== graphs (bfs): not seen in 70+ days
    # 4 problems, last seen 75–120 days ago → not seen in a while (oldest first); in the 60-day lookback the
    # topic is not practiced. Asked about all time, it has 4 problems → needs more reps.
    bfs = [("number-of-islands", "Medium"), ("rotting-oranges", "Medium"),
           ("shortest-path-in-binary-matrix", "Medium"), ("word-ladder", "Hard")]
    days = sorted(f.rng.sample(range(-120, -74), 4))
    outcomes = [("passed_in_time", None), ("failed", "wrong_approach"), ("passed_in_time", None),
                ("failed", "implementation_bug")]
    for (slug, diff), day, (outcome, ftype) in zip(bfs, days, outcomes, strict=True):
        f.session(slug, diff, day=day, outcome=outcome, failure_type=ftype, labels=["bfs"])

    # ============================================================== labels with no problems
    # The other 11 labels in algorithm_labels have no sessions at all → listed as not practiced.
    # (Nothing to insert: algorithm_labels already holds all 20 from migration 0003.)


def write_texts(con: sqlite3.Connection, texts: dict) -> None:
    """Put each session's texts in place. Every session must have an entry, and every entry a session."""
    rows = con.execute("SELECT s.session_id, s.slug, a.failure_type FROM sessions s JOIN session_analysis a"
                       " USING (session_id) ORDER BY s.slug, s.attempted_at_utc, s.session_id").fetchall()
    seen: dict[str, int] = {}
    keys = set()
    for sid, slug, ftype in rows:
        seen[slug] = seen.get(slug, 0) + 1
        key = f"{slug}#{seen[slug]}"
        keys.add(key)
        entry = texts.get(key)
        if entry is None:
            raise ValueError(f"texts.json has no entry for {key}")
        explanation = entry.get("failure_explanation")
        failed = ftype not in ("none", "unknown")
        if failed != (explanation is not None):
            raise ValueError(f"{key}: a failed session needs an explanation; any other session has none")
        con.execute("UPDATE session_analysis SET failure_explanation = ?, timeline_summary = ? WHERE session_id = ?",
                    (explanation, entry["timeline_summary"], sid))
    extra = set(texts) - keys - {"_note"}
    if extra:
        raise ValueError(f"texts.json has entries for no session: {sorted(extra)}")


def build(db_path: Path, *, settings: Settings, fixture_json: Path = FIXTURE_JSON,
          texts_json: Path = TEXTS_JSON) -> dict:
    """Build `db_path` from scratch. Returns a small summary (counts) for the caller to print."""
    spec = json.loads(Path(fixture_json).read_text())
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()
    migrate(db_path, settings=settings)
    con = sqlite3.connect(db_path)
    try:
        # migrate stamps applied_at with the wall clock; pin it so two builds are byte-identical.
        con.execute("UPDATE schema_migrations SET applied_at = ?", (f"{spec['as_of']}T00:00:00Z",))
        f = Fixture(as_of=date.fromisoformat(spec["as_of"]), rng=random.Random(spec["seed"]), con=con, problems={})
        plant(f)
        write_texts(con, json.loads(Path(texts_json).read_text()))
        con.commit()
        con.execute("VACUUM")   # a canonical file layout
        return {"as_of": spec["as_of"], "problems": len(f.problems), "sessions": f.n_sessions}
    finally:
        con.close()


def main() -> int:
    settings = load_settings()
    summary = build(settings.paths.fixture_db, settings=settings)
    print(f"built {settings.paths.fixture_db}: {summary['problems']} problems, {summary['sessions']} sessions, "
          f"as of {summary['as_of']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
