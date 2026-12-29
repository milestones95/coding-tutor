# Decisions

Append-only. Each entry records a decision a future you might otherwise reverse without
knowing why — with the reason or the measurement behind it, not just the conclusion.

To change a decision, add a new entry that supersedes the old one by number. Never edit
or delete an old entry.

**Format**

```
## D-NNN · <short title> · YYYY-MM-DD · <who: human / architect / build / test / pm>
**Decision.** What was decided.
**Why.** The reason or measurement. A number cites its versions.
**Rejected.** The alternative, and why not.
**Supersedes.** D-NNN, or nothing.
```

---

## D-001 · The Progress Agent gets one raw-SQL tool · 2026-10-31 · human
**Decision.** Part 2 exposes a single read-only `run_sql` tool, with the schema in the
system prompt.
**Why.** It's the most flexible option, and it teaches query errors and recovery, which
the trajectory evals are meant to measure.
**Rejected.** A set of fixed tools (e.g. `get_topic_stats`). Safer, but the agent would
rarely fail in interesting ways, so there'd be less to learn from.
**Supersedes.** —

## D-002 · Status is judged by the model, not taken from LeetCode · 2026-10-31 · human
**Decision.** The LLM predicts pass/fail status from the final code. The LeetCode verdict
is saved at capture time as the eval label only and never reaches the model.
**Why.** That makes status an eval exercise — can a model read code and predict whether it
passes — with free ground-truth labels.
**Rejected.** Using the verdict directly. Accurate, but nothing to evaluate.
**Supersedes.** —

## D-003 · Part 2 is evaluated on a fixture database, not on Part 1's output · 2026-10-31 · human
**Decision.** The Progress Agent is tested against about 50 fake sessions with planted
patterns.
**Why.** The right answers are known, so any mistake is the agent's, not a Part 1
labeling error.
**Rejected.** Evaluating on real Part 1 output. Mixes two sources of error.
**Supersedes.** —

## D-004 · The builder never writes what judges it · 2026-10-31 · human
**Decision.** `/test write` owns contract and acceptance tests, datasets, graders, the
fixture and judge prompts. The builder writes only `tests/unit/`. Labels and hand grades
are confirmed by the human.
**Why.** A builder that writes its own labels or expected answers can make them match its
output without noticing, and the eval stops meaning anything.
**Rejected.** Builder writes all tests in the same session — faster, but self-grading.
**Supersedes.** —

## D-005 · Backfill LeetCode verdicts by hand-resubmitting final code · 2026-11-02 · human
**Decision.** For the 9 real captured sessions, the human re-submits each session's final
snapshot on LeetCode and records the verdict in `data/labels/verdicts.csv` (gitignored).
That file is the verdict source for these sessions; it is an eval label under rule 1 and
lives apart from the capture DB and from anything the inference path reads.
**Why.** 0 of 24 captured judge events are submits, and all 24 IDs are `runcode_` (Run
endpoint), though the human reports submitting most sessions — submit capture appears
broken (`scripts/discovery/10_submit_timing.sql`). Waiting on an extension fix would block
Part 1 status work. Re-submitting the same code against the same hidden tests should give
the same verdict.
**Rejected.** (a) Using the last Run result as the label — sample tests only; would mislabel
near-misses as Passed. (b) Using the extension's `attempts.status` — a model's prediction,
not ground truth. (c) Blocking until submit capture is fixed.
**Caveat.** Verdicts are from re-submission on 2026-11-02, not the original attempt; if
LeetCode changed a problem's tests since, the label could differ from what happened then.
Future sessions still need submit capture fixed (separate `/pm idea`).
**Supersedes.** —

## D-006 · Carried-over code is shown, not detected · 2026-11-02 · human
**Decision.** The condenser always labels a session's first snapshot as "code when the page
opened". Time to finish stays first event → last event, as the eval plan defines it. Whether
a session started from earlier code is a fact the human records at labeling time, not
something code infers. No `carried_over` field for now; adding one goes through `/pm idea`.
**Why.** 2 of 8 real sessions open with prior code (two-sum #2: previous session's final;
coin-change: 79 lines from before capture existed). Matching against the previous same-slug
session catches only the first, and LeetCode starter templates aren't stored, so detection
would be wrong half the time (`scripts/discovery/09_carryover.sql`, `12_first_snapshot.sql`).
**Rejected.** (a) Subtracting carried-over time — depends on unreliable detection.
(b) Excluding those sessions — loses 2 of 8 real cases, including coin-change, a known
model false-"failed".
**Supersedes.** —

## D-007 · Stack: Python 3.13, uv, pytest, pydantic, stdlib sqlite3 · 2026-11-02 · human
**Decision.** All application code, eval runners and graders are Python 3.13, with
dependencies managed by uv, tests in pytest, data models and LLM-output validation in
pydantic, and SQLite through the stdlib `sqlite3` module (no ORM).
**Why.** Already installed; the discovery scripts are Python; one language across the
analyzer, agent and evals.
**Rejected.** TypeScript/Node — workable, but a second language for no gain. An ORM —
hides the SQL that Part 2's `run_sql` agent writes against the same schema.
**Supersedes.** —

## D-008 · One client wrapper, hand-written adapters for Claude, OpenAI and Gemini · 2026-11-02 · human
**Decision.** The single LLM client wrapper (rule 5) exposes one call. Each provider has a
thin adapter over its own official SDK. Model and provider are config. Per-model prices
live in a config table, so cost is computed the same way for every provider. Claude's
adapter is built first; OpenAI and Gemini adapters arrive with build step 7 (model
comparison).
**Why.** The eval plan's model comparison spans providers. Writing the adapters directly
keeps structured-output handling, token counting and pricing visible and testable — those
differences are part of what the comparison measures.
**Rejected.** LiteLLM or a similar router — less code, but it hides per-provider
behavior and becomes the source of truth for cost numbers. Building all three adapters up
front — slows Parts 1 and 2 for a step that comes last.
**Supersedes.** —

## D-009 · The Part 2 agent loop is hand-written · 2026-11-02 · human
**Decision.** The Progress Agent loop is plain Python: call model, run tool, append result,
repeat up to the step cap, log every step. No agent framework.
**Why.** The project exists to learn the loop, and the trajectory evals must see every
step, error and retry.
**Rejected.** Claude Agent SDK / SDK tool runners — hide the loop and are provider-specific,
which would also break the cross-provider comparison (D-008).
**Supersedes.** —

## D-010 · No MCP server for now · 2026-11-02 · human
**Decision.** `run_sql` is a Python function called by the harness. No MCP adapter.
**Why.** The eval plan doesn't require MCP. Fewer moving parts.
**Rejected.** A thin MCP adapter now — useful for querying history from Claude Code, but
not in the plan; it goes through `/pm idea` if wanted.
**Supersedes.** —

## D-011 · Storage layout: capture DB read-only, separate analysis, labels and fixture stores · 2026-11-02 · human
**Decision.**
- `capture.db` is input only. This project opens it read-only and never writes, migrates
  or deletes in it. Today it is a copy at `data/reference/capture.db`; later the project
  reads the extension's live file (path is config). A live file must be opened with
  `mode=ro`, never `immutable=1`, because the extension writes to it concurrently (WAL).
- Part 1 writes to a separate `data/analysis.db`, created and changed only by numbered
  migrations. The Progress Agent's read-only connection opens this file only.
- LeetCode verdicts live in a labels store (`data/labels/verdicts.csv` today) that only
  eval graders read — never `analysis.db`.
- Part 2's eval fixture is its own file (`evals/fixtures/progress.db`), same schema as
  `analysis.db`, fake data only.
- The extension's `attempts` / `attempt_gaps` tables are read by nothing.
- "Attempted at" stores the UTC timestamp and the local date; the timezone is config.
**Why.** The extension owns and keeps writing `capture.db`, so our migrations must never
touch real captured data. A verdict stored outside `analysis.db` cannot reach the agent
(rule 1) because the agent's connection cannot open it. The local-date finding is in
`docs/data/session-format.md` (an evening session lands on the next UTC day).
**Rejected.** Writing analysis tables into `capture.db` — mixes owners, risks real data,
and puts verdict-bearing `judge_events` in the agent's reach.
**Supersedes.** —

## D-012 · The condensed timeline is stored in analysis.db, read with run_sql · 2026-11-02 · human
**Decision.** The condenser writes each session's condensed timeline to `analysis.db`,
stamped with `condenser_version`. Part 1's LLM fields record the `condenser_version` they
read. Part 2 reads timelines with `run_sql`; there is no `get_session` tool. Rebuilding
replaces rows in one transaction and never deletes a stored timeline whose raw events are
no longer in the capture DB. A check flags analysis rows whose `condenser_version`
differs from the stored timeline's.
**Why.** The eval plan mentions a `get_session` tool, but D-001 gives the agent only
`run_sql`, and the agent cannot open `capture.db` (D-011) — so a stored timeline is the
only way the agent sees one. The timeline is derived and fully rebuildable from raw events
while they exist. Storing it makes a condenser/summary version mismatch visible instead of
silent.
**Rejected.** A second tool, `get_session`, that condenses live — supersedes D-001, and a
live timeline can silently disagree with summaries generated from an older condenser.
**Supersedes.** — (resolves the eval plan's `get_session` mention; plan edit proposed)

## D-013 · Condensed snapshots carry full code plus a change summary, not diffs · 2026-11-02 · human
**Decision.** Each kept snapshot in the condensed timeline shows the full code and a
one-line change summary against the previous kept snapshot (lines added / removed,
fraction of the file changed, and a `rewrite` flag at ≥ 50% changed). No raw diffs.
**Why.** Measured on 8 real sessions: full text ≈ 186 tokens per active minute (worst 253),
diffs ≈ 89 (`scripts/discovery/07_condense_estimate.py`, chars/4 estimate). A worst-case
60-minute session is ≈ 15k tokens — within budget for all three providers. A model reading
diffs must reconstruct the code, which adds an error source the failure-reason and summary
evals would wrongly blame on judgment. The change summary does the job the plan gave the
diff: making big rewrites stand out.
**Rejected.** The eval plan's literal "diff between snapshots" — about half the tokens, but
harder for the model to read correctly. Plan edit proposed.
**Supersedes.** —

## D-014 · Facts come from data; the LLM infers only what the data can't answer · 2026-11-02 · human
**Decision.** Status is the LeetCode verdict, read by code — no model predicts it. The
verdict, test counts and error message are ordinary inputs that any field and the Progress
Agent may read. Failure type is set by rule where the verdict decides it (Accepted → `none`,
Time Limit Exceeded → `too_slow`); otherwise the LLM chooses, with the verdict as input.
LLMs are used only for failure type when not determined, failure explanation, algorithm
type, timeline summary, and Part 2's judgment questions. Until submit capture is reliable,
a session with no captured or backfilled verdict has status `unknown`, not `not_submitted`.
**Why.** The goal is accurate analysis of real practice. Guessing a result LeetCode already
measured adds error for no gain — the extension's own analyzer called coin-change `failed`;
LeetCode says Accepted 191/191 (`data/labels/verdicts.csv`).
**Rejected.** (a) D-002 as written — model-predicted status in the analytics. (b) Real
verdict in the analytics plus model prediction kept as an eval-only exercise — keeps a
learning exercise, but adds a field and a leak fence the project doesn't need.
**Consequences.** Part 1's status eval (90% target, false-"Passed" rate) is removed;
status gets exact unit tests instead. Rule 1 in `CLAUDE.md` needs rewording (human's file —
proposed, not applied). Submit capture in the extension becomes critical path (`/pm idea`).
The human-written eval labels (failure type, algorithm, key facts, expected answers) are
still never model inputs.
**Supersedes.** D-002

## D-015 · Capture (extension + ingest server) lives in this repo; capture only · 2026-11-02 · human
**Decision.**
- The browser extension and its ingest server move into this repo under `ux-extension/`
  and become the source of truth. `/Users/milestucker/dev_work/leetcode-analyzer` stops being
  run; its existing `data/leetcode.db` is kept untouched as a backup.
- Only capture moves: `extension/` and the ingest path of `server/` (`ingest.ts`, `db.ts`,
  `judge.ts`, `sessions.ts`, `taxonomy.ts`, `config.ts`, `seed-problems.ts`, `diff.ts` if
  used). The old analyzer (`server/src/agent/`), MCP server (`server/src/mcp/`), dashboard,
  evals and traces are removed from the copy, and the ingest server no longer runs an
  analysis when a session ends.
- The ingest server is the **only writer** of the capture DB. Everything in `src/tutor/`
  still opens it read-only (D-011 unchanged). The live file is `data/capture.db` in this
  repo (gitignored), seeded once by an SQLite `.backup` of the old live DB with the old
  server stopped. `capture.path` in config points there.
**Why.** Debugging T-001 across two repos meant a byte-identical copy here and a running
copy there. One repo means one place to fix, test and run capture, and the loader's config
points at a file this repo owns. The old analyzer, MCP and dashboard duplicate Part 1 and
Part 2, which this project builds itself as the learning exercise. Keeping them would add
a second, competing implementation, and the second LLM caller would break rule 5.
**Rejected.** Moving the whole old repo (duplicate Part 1/2, a second LLM client).
Keeping capture in its own repo (two copies drift; T-001 was already slowed by it).
**Supersedes.** — (amends D-011: the capture DB is now in this repo, still read-only to `src/tutor/`)

## D-016 · Evals load real sessions from the frozen copy; the pipeline reads the live DB · 2026-11-02 · human
**Decision.** Real eval cases (`capture_session_id`) always load from
`paths.eval_capture_db` = `data/reference/capture.db`, opened `immutable=1`. The pipeline
and the agent's data path read the live `paths.capture_db` = `data/capture.db` with
`mode=ro`. The loader refuses `immutable=1` on the live file. Replacing the frozen copy is
a dataset change: new `dataset_version`, with a written reason (rule 10).
**Why.** With capture in this repo (D-015), the live file changes as the human practises,
including sessions the server closes later. A dataset version must name fixed inputs, or two
eval numbers can differ for reasons that are neither the prompt nor the model (rule 7).
**Rejected.** A single live path for everything: simpler config, but the inputs aren't
reproducible.
**Supersedes.** — (amends D-011's "later the project reads the extension's live file": true
for the pipeline, never for evals)

## D-017 · Synthetic sessions are generated by Claude from human-approved specs, then human-reviewed · 2026-11-02 · human
**Decision.** About 22 synthetic sessions are generated, not hand-written. Each starts from
a spec (problem, verdict, failure type, algorithms, story, key facts) that the human writes
or approves; the spec is the label. The model (`llm.generator` = Claude, through the one
client wrapper and a versioned prompt `prompts/generators/session/v<N>.md`) writes only the
code snapshots and Run output. Code builds the `Session`, copying the verdict and test
counts from the spec. Deterministic checks (schema, timing, ±20% shape, and a leak check
that no label or key-fact text appears in the session) run before the human reviews each
session. The runner refuses unreviewed sessions. Generator, `checks.py` and the generator
prompt are tester-owned (`CLAUDE.md` rule 11 edit proposed in architecture §15.3).
**Why.** Real data gives only ~8 usable cases, 7 of them Accepted (G7), and hand-writing 22
realistic multi-snapshot sessions is slow. Generation is cheap; the spec keeps the labels
human, the leak check keeps them out of the inputs (rule 1), and review keeps
the human the judge of labels (rule 11).
**Rejected.** Hand-written sessions (too slow for 22). The model also writing the labels
(the labels would then be model opinions graded against themselves).
**Supersedes.** —

## D-018 · Default model is OpenAI; Claude generates synthetic data; adapter order changes · 2026-11-02 · human
**Decision.** `llm.default` = `openai:gpt-5.5` (id taken from the old repo's default; the
human confirms it). `llm.generator` = `anthropic:claude-opus-5-5`; `generate-sessions` refuses
to run if the generator and the default model share a provider. Adapter order: OpenAI first
(M0's logged-call checkpoint), Anthropic by M2 (generation), Gemini at build step 7.
Every result record reports metrics overall, real-only and synthetic-only.
**Why.** The human chose OpenAI as the default. A model generating its own test inputs can
inflate its scores, so the generator comes from another provider. The real-only and
synthetic-only split shows any leftover generator bias, including at M7, where Claude is
also compared. Both API keys are already in `.env`.
**Rejected.** Generating with the default model: one adapter fewer early, but its scores
would then be measured on inputs it wrote itself.
**Supersedes.** — (amends D-008's order "Claude first, OpenAI/Gemini at step 7")

## D-019 · Verdict text → status by a fixed table; the text is also kept verbatim · 2026-11-02 · human
**Decision.** Status is looked up from the final submit's verdict text (`check/`
`status_msg`, as stored in `judge_events.status`). The table: Accepted → `passed`;
Wrong Answer and Output Limit Exceeded → `failed_wrong_answer`; Time Limit Exceeded and
Memory Limit Exceeded → `failed_too_slow`; Runtime Error and Compile Error →
`failed_runtime_error`; any other text → `unknown`, logged as `unmapped_verdict`.
`sessions.leetcode_verdict` keeps the exact text, so the Progress Agent can tell MLE from
TLE with `run_sql`.
**Why.** LeetCode states the verdict exactly in the `check/` response (the human showed
OLE and TLE responses, `judger_status_code` 13 for OLE), so no model is involved (D-014).
The plan's status list has five buckets, so the extra verdicts need a home: MLE is a
complexity failure like TLE (and the rule then sets failure type `too_slow`); OLE means the
returned output was wrong in size or shape; Compile Error means the code never ran.
Unknown texts don't raise, so a new LeetCode verdict can't stop the pipeline, but the log
shows it.
**Rejected.** Adding status values for each verdict (changes the plan's status list for
rare cases; the verbatim text already carries the detail). Raising on unmapped text.
**Supersedes.** —

## D-020 · Output Limit Exceeded maps to `failed_runtime_error`, not `failed_wrong_answer` · 2026-11-02 · human
**Decision.** In D-019's table, Output Limit Exceeded → `failed_runtime_error`. The rest of
D-019 stands.
**Why.** The human: OLE generally means too many print statements, i.e. the program's
stdout overflowed. The answer it returned may be correct. That is a problem with how the
run behaved (like a crash), not a wrong answer, and labelling it wrong-answer would pull
those sessions into "wrong approach / edge case" analytics. Failure type for these stays an
LLM call with the verdict and error in its input (no rule), which will usually give
`implementation_bug`.
**Supersedes.** D-019 (the OLE row only)

## D-021 · Build choices for T-002 / T-003 · 2026-11-02 · builder (human approved the list)
**Decision.**
1. **Capture stops writing analysis state.** `endSession` no longer sets
   `sessions.analysis_status = 'pending'`, and `markAccepted` (a late Accepted) only sets
   `end_reason = 'accepted'`: it no longer deletes that session's `attempts` rows. New
   sessions keep `analysis_status = 'open'` forever. `attempts` / `attempt_gaps` keep their old
   rows and get no new ones.
2. **Popup:** the "View dashboard" / "View problems" buttons and the "Analysis" row were
   removed. They pointed at the deleted dashboard and analyzer.
3. **`tutor.toml` is the only home of defaults.** The config models have no in-code defaults,
   except for keys the architecture says are unset by default.
4. **`tutor-eval` lives in `tutor/cli.py` (`eval_main`)** until an evals package exists.
5. **Run ids** are `YYYYmmddTHHMMSSZ-<8 hex>`: sortable by start time, random suffix.
6. **Log lines:** `ts`, `run_id` and `event` can't be overridden by extra fields.
7. **Seeding** is a one-off stdlib script, `scripts/seed_capture_db.py`, not product code. It
   uses SQLite's backup API (which captures `-wal` content), checks the hash before and after,
   and refuses to overwrite.
8. `seed:problems` (calls LeetCode's public GraphQL list) is kept as a manual script.
**Why.** (1) Deleting `attempts` rows would destroy legacy data on a late Accepted, and
`'pending'` would advertise an analysis that will never run. (3) Two copies of defaults drift.
(7) A plain file copy would miss writes still in the old server's `-wal` file (it was not
shut down cleanly; the WAL was 4 MB).
**Supersedes.** —

## D-022 · Output Limit Exceeded gets its own status, `failed_output_limit` · 2026-11-02 · human
**Decision.** The status list gains `failed_output_limit`, and LeetCode's "Output Limit
Exceeded" maps to it. It no longer maps to `failed_runtime_error` (D-020) or
`failed_wrong_answer` (D-019). The status CHECK in `analysis.db` and the eval plan's status
list include it. Failure type for these sessions has no rule: the LLM decides, with the
verdict and error detail in its input.
**Why.** The human wants OLE visible as its own outcome, like TLE. It usually means too many
print statements, a habit worth tracking on its own, not a wrong answer or a crash. Mapping
it to another status would hide it in Part 2's per-status counts.
**Cost.** One more status value. `analysis.db` hasn't been created yet (T-008 is ⬜), so no
migration is needed: the change goes straight into `0001_init.sql`.
**Supersedes.** D-020 (and D-019's OLE row)

## D-023 · Capture matches check/ URLs by an optional version segment and dedupes by submission id per problem · 2026-11-02 · builder (human approved)
**Decision.**
1. The page hook matches `/submissions/detail/<id>/(v<digits>/)?check/`, not the literal
   `/check/`. `judge.ts`'s URL fallback uses the same pattern.
2. A judge result is posted even when reading the editor throws; `code` is then null.
3. A result whose LeetCode `submission_id` is already stored for the same problem is ignored,
   whichever session is open now. The check runs before a session is chosen. The DB's unique
   index stays per `(session_id, submission_id)`: the capture schema is frozen, so the rule
   lives in code.
**Why.** (1) LeetCode moved Submit polling to `/v2/check/` and every submit was lost silently.
Matching `v\d+` means a future `/v3/` doesn't repeat that. (2) The verdict is the fact status
depends on (D-014); the code snapshot is secondary. (3) An Accepted ends the session, so a
repeat of the same result a second later used to open a new session holding a copy. LeetCode
ids identify a submission exactly, which a time window can't.
**Supersedes.** —

## D-024 · Loader and prompt-loader interfaces the tests pin · 2026-11-03 · tester (human approved)
**Decision.**
1. `SubmitEvent.verdict` is LeetCode's verdict text verbatim (`str`), not the `Verdict` enum.
   `Verdict` still lists the 7 known values for the status mapping (M1), which handles text
   it doesn't know as `unknown` (§4.3).
2. `submit_capture_reliable` compares the session's start date in `time.timezone`
   (America/New_York) with `capture.submits_reliable_since`, a date (the human set
   2026-11-04, T-001).
3. `verdicts.csv` rows match sessions by session id only. When a session has both a captured
   submit and a CSV row: the same verdict as the last captured submit means the captured one
   is kept and the CSV row is dropped; a different verdict raises `VerdictConflict`. The CSV
   stays frozen for the 8 pre-fix sessions; new sessions rely on captured submits. A missing
   CSV file means no backfill.
4. Loader: `tutor.capture.loader.CaptureLoader(path, *, mode: "ro" | "immutable", settings,
   run_id=None)` with `.iter_sessions(since=None)` (ordered by `started_at`) and
   `.load_session(id)` (`LookupError` if unknown or excluded). A bad mode, or `immutable` on
   `paths.capture_db` (compared after resolving the path), raises `ValueError`.
   `VerdictConflict` and `CaptureFormatError` live in the same module; a timestamp error names
   the session, the table and the row id.
5. Exclusions are logged to `<paths.logs>/pipeline.jsonl` as `session_excluded` with
   `reason` `no_activity` (≤ 1 snapshot and no judge events) or `human_exclude` (a CSV
   `EXCLUDE` row; it wins when both apply).
6. Prompts: `tutor.prompts.load_prompt(name, version, *, root=None)` → `LoadedPrompt` with
   `text` = the body after the front matter and `sha256` = the hash of the whole file's
   bytes. `LoadedPrompt.substitute(mapping)`. `PromptError` for: a missing file (the message
   names the path), no front matter, a front-matter name or version that differs from the
   path, a `$var` in the body that isn't declared, a declared variable the body never uses,
   and a missing or extra variable at substitution.
7. `prompts/manifest.json` is `{"<name>/v<N>.md": "<sha256>"}`, keys relative to `prompts/`,
   judges and generators included. `tutor prompts check [--root DIR]` exits 0 when every
   file matches its entry, else 1, naming each file that was edited, is unlisted, or is gone.
**Why.** The architecture names these pieces (§4.1, §4.4, §7) but not their signatures or edge
rules, and black-box tests need them fixed before the build. (1) An enum would make the
loader crash on a new LeetCode verdict, which §4.3 says must not raise. (2) The human thinks
in local dates; `attempted_date_local` uses the same timezone. (3) Overlap isn't expected, so
a disagreement can only be a data error; a captured submit is the better record when both agree.
**Supersedes.** — (narrows §4.1's `verdict: Verdict` to `str`)

## D-025 · Loader and prompt-loader details left open by D-024 · 2026-11-03 · builder (human approved)
**Decision.**
1. Prompt front matter is read by a small parser that accepts only flat `key: value` lines and
   `key: [a, b]` lists, the form §7 shows. Anything else is a `PromptError`. No YAML dependency.
2. A capture row the models can't accept is a `CaptureFormatError` naming the session (and the
   row where there is one): a session whose slug has no `problems` row, a NULL difficulty or
   snapshot language, a `tags` value that isn't JSON, a judge event whose kind isn't run or
   submit. None occur in today's data.
3. `CaptureLoader(run_id=None)` makes a fresh `new_run_id()`, so every exclusion log line has a
   run id.
**Why.** (1) Six lines of front matter don't justify a dependency, and a strict subset can't be
misread. If prompts ever need richer metadata, switching to YAML is a contained change. (2)
The loader is the validation boundary: a row it can't represent faithfully stops the load
rather than becoming a guessed default that later reads as a fact. (3) Log lines without a run
id can't be tied back to the run that wrote them (§13).
**Supersedes.** —

## D-026 · Stuck periods deferred; the timeline reports course correction instead · 2026-11-03 · human
**Decision.** The condensing step does not flag stuck periods. The timeline summary says
whether the first approach was on the right track and, if not, whether and roughly when the
user course-corrected; its checklist checks that, and that it doesn't invent a correction.
The human labels each dataset session with `course_correction = {first_approach_on_track,
corrected, at_min}`. The condenser is unchanged: rewrite flags (D-013) already mark new
approaches. Rule-based stuck periods go to Deferred.
**Why.** Measured on all 26 real sessions (8 frozen + 18 live,
`scripts/discovery/18_stuck_periods.py`): "3+ ticks / 6+ min with < 5 lines changed" never
fired; even < 10 lines, and net change instead of churn, found nothing. Snapshots are saved
on every change (~5 s) and no real session has a 4-minute gap, so the only hit was one page
left open. "3+ failing runs with the same error" found 3 periods only when "same" meant the
same status; with the error text it found 1, because output/expected values change as code
is edited. A rule that never fires can't be tuned on real sessions, as the plan requires.
Whether an approach was wrong is a judgment, which belongs to the LLM field and a human label.
**Rejected.** (a) Keep rule B and exercise it only with synthetic sessions: tests a behaviour
real data never shows. (b) Rule A alone with "same status": catches repeated wrong answers but
not wrong approaches, and its 3 periods were not yet confirmed by the human.
**Supersedes.** — (reverses the eval plan's 2026-11-03 stuck-period additions)

## D-027 · LLM client interfaces the T-006 tests pin · 2026-11-03 · tester (human approved)
**Decision.**
1. `tutor.llm` exports `LLMClient`, `ModelRef`, `LLMResult`, `Usage`, `LLMError` and its
   subclasses `LLMConfigError`, `LLMOutputInvalid`, `LLMProviderError`.
   `LLMClient(settings, *, adapters=None, pricing_path=None, sleep=time.sleep)`: `adapters` maps
   provider → adapter (None = the real ones), `pricing_path` defaults to `config/pricing.toml`.
2. Adapter interface: `structured(*, model, messages: list[Message], schema: dict, schema_name,
   timeout_s) -> tutor.llm.adapters.AdapterResponse(text, input_tokens, output_tokens, request,
   response)`. The client passes `output.model_json_schema()` unchanged; strict-mode rewriting is
   the adapter's job. Adapters raise `LLMProviderError(message, *, retryable, status_code=None)`
   and the client retries only when `retryable`. The OpenAI adapter turns off the SDK's own
   retries and honours the SDK's `OPENAI_BASE_URL`.
3. Model choice: `model=` argument > `llm.fields.<field>` > `llm.default`.
   `ModelRef.parse("provider:model")`; a malformed ref, or a provider with no adapter yet, is
   `LLMConfigError`. The `--model` CLI flag arrives with T-007's `tutor smoke`, the first
   command that calls an LLM.
4. Backoff before transient retry k: 2^k s + jitter in [0, 1). Invalid-output retries append the
   validation error as a `user` message after the original conversation.
5. `LLMResult.usage` sums tokens and cost over every attempt. A provider-error attempt logs 0
   tokens and $0. Bodies: `<paths.logs>/llm_bodies/<call_id>.json`, one JSON file per call.
6. The scripted `FakeAdapter` is tester-owned (`tests/_llm_fake.py`). The real adapter is
   checked against a fake OpenAI server on loopback.
**Why.** §6 gives the client's interface, not the seam the tests need to inject a provider, the
jitter range, or what usage means across retries. (6): the fake grades the client's retry and
logging logic, so the builder doesn't write it (rule 11). The loopback server tests the real SDK
path, so hidden SDK retries or a key in a log would be caught. (5): the failed attempt was paid
for, so eval-run cost totals stay honest.
**Supersedes.** —

## D-028 · LLM client details left open by D-027 · 2026-11-03 · builder (human approved)
**Decision.**
1. The OpenAI adapter uses the Responses API, with `text.format` set to a strict
   `json_schema`, and `store=False`.
2. The strict-schema rewrite is our own `strict_schema()` in `adapters/openai.py`. It applies
   OpenAI's documented rules: every object has `additionalProperties: false` and all of its
   properties required, `default` is dropped, and a `$ref` with sibling keys is inlined. It does
   not use the SDK's private `openai.lib._pydantic` helper or `responses.parse()`.
3. An invalid-output retry appends two messages: the bad output as `assistant`, then the
   validation error (`field: problem` lines) as `user`.
4. `call_id` is 16 random hex characters. The body file is `{"call_id", "exchanges": [{attempt,
   request, response | error}]}`, rewritten after each attempt. The key is `exchanges`, not
   `attempts`, because the extension-analysis fence (§4.3 #3) reserves a quoted `"attempts"`.
5. Prices are read from `pricing.toml` on every call, so an edited price takes effect on the
   next call without a restart.
**Why.** (1) The Responses API is OpenAI's current API for new work. With `store=False`, OpenAI
doesn't keep the session code; `llm_bodies/` already holds it. (2) A private helper can change in
any SDK release. `responses.parse()` validates inside the SDK and raises before token counts are
returned, which breaks per-attempt cost logging and the client's own validation (§6.1). Our
rewrite depends only on the documented rules. If those change, the API rejects the schema with
a 400 error, so the failure is loud. (3) The model sees what it got wrong, not only that it was
wrong.
**Supersedes.** —

## D-029 · `tutor smoke` interface the T-007 tests pin · 2026-11-03 · tester (human approved)
**Decision.** `tutor smoke --session <id> [--model provider:model]`:
- loads the session from `paths.eval_capture_db` (the frozen copy, `immutable`);
- fills `prompts/smoke/v1.md` with the problem title;
- makes one `structured()` call, field `smoke`, output `{problem_slug: str}`;
- prints one JSON line to stdout: `{"session_id", "output", "call_id", "model": "provider:model",
  "cost_usd"}`, and exits 0.

Any error goes to stderr with a non-zero exit. An unknown or excluded session, or a bad
`--model`, sends no request. `prompts/smoke/v1.md` gets a manifest entry like any prompt. The
fake OpenAI server moves to `tests/_fake_openai.py`, shared by the T-006 contract test and the
T-007 tests.
**Why.** One machine-readable line lets the test, and you, check the output, the call id and the
cost without parsing prose. Reading the frozen copy keeps the checkpoint reproducible: the
live DB changes every time you practise.
**Supersedes.** —

## D-030 · CLI error exit code; manifest entries by hand for now · 2026-11-03 · builder (human approved)
**Decision.** (1) A `tutor` command exits 1 on any error it handles: unknown or excluded session,
`LLMError`, `ConfigError`, `CaptureFormatError` or `PromptError`. The message goes to stderr
as `error: …`. argparse's own usage errors keep exit 2. (2) `LLMClient.model_for(field, model=None)`
is public, so callers that report the model they used (`smoke`, later the eval runner) use the
client's own lookup order rather than repeating it. (3) A new prompt's `prompts/manifest.json`
entry is written by hand: its sha256, keys sorted. A `tutor prompts lock` command is still an
open `/pm` follow-up.
**Why.** (1) Callers and tests need one exit code for "it ran and failed", separate from
"you called it wrong". (2) A second copy of the lookup order could drift, and then the reported
model would differ from the one called. (3) Building a lock command is outside T-007's scope.
**Supersedes.** —

## D-031 · Lint + type gate: ruff (narrow rule set) + mypy on src/ · 2026-11-03 · human
**Decision.** The `/test run` "Lint + types" gate is `uv run ruff check src tests && uv run mypy`.
- **Ruff** checks `src/` and `tests/` with exactly `E4, E7, E9, F`: undefined names, unused
  imports and variables, import placement, statement and syntax errors.
- **mypy** checks `src/` only, with the pydantic plugin.
- Both are dev dependencies.
**Why.** The human chose the lean gate. It catches real bugs and is clean today without editing
tester-owned files. The wider sets (I, B, UP and others) and type-checking `tests/` would mean
about 40 mostly cosmetic edits to test files only `/test write` may touch. The rules are named,
not left to ruff's defaults, because ruff 0.17's defaults are much wider than 0.8's: the same
config would have gone from 0 findings to 24 on an upgrade. mypy over pyright: a plain Python
dev dependency, with no Node download.
**Rejected.** The strict gate (wider ruff sets, plus types over `tests/`): about one extra session,
for little bug-catching value.
**Supersedes.** —

## D-032 · Migration interfaces the T-008 tests pin · 2026-11-03 · tester (human approved)
**Decision.**
- `tutor.db.migrate.migrate(db_path, *, settings, migrations_dir=None) -> list[int]` applies the
  pending migrations, each in its own transaction, records each one in `schema_migrations`, and
  returns the versions it applied. `migrations_dir` defaults to `src/tutor/db/migrations/`.
- `MigrationError` covers a refused target, and a migration that failed and was rolled back.
- `tutor migrate [--db PATH]`; `PATH` defaults to `paths.analysis_db`. It exits 1 with a message on
  stderr on error (D-030).
- `schema_migrations.name` is the file name with the number and `.sql` removed: `0001_init.sql`
  → `init`.
- The refusal covers both `paths.capture_db` and `paths.eval_capture_db`, compared after resolving
  symlinks and `..`, and happens before the file is opened.
- The acceptance test checks `0001_init.sql` against the SQL block in architecture §3.2: both are
  applied to empty databases and the schemas compared, ignoring comments and whitespace.
**Why.** `migrations_dir` lets a test supply a migration that fails partway, which is the only
way to check the one-transaction rule. Comparing against the doc's own DDL means the migration
and the architecture can't drift apart unnoticed. The frozen copy is refused as well as the live
DB because it must never change either (D-016).
**Supersedes.** —

## D-033 · Migration runner details left open by D-032 · 2026-11-03 · builder (human approved)
**Decision.**
1. Each migration runs as `BEGIN;` + the file through `executescript`, on an autocommit
   connection (`isolation_level=None`). The `schema_migrations` row is then inserted with bound
   parameters and `COMMIT` sent. On any `sqlite3.Error` the runner sends `ROLLBACK` and raises
   `MigrationError` naming the file.
2. A migration file may not contain `BEGIN`, `COMMIT`, `ROLLBACK` or `END` statements; `migrate`
   refuses such a file before running it.
3. `migrate` doesn't check `migrations/manifest.json` at run time. The contract test enforces it.
**Why.** (1) On its own, `executescript` commits before running and keeps whatever ran before a
failure. Starting the script with `BEGIN` puts the file and its version row in one
transaction. Splitting files into statements would need a SQL splitter, which is fragile around
semicolons inside strings. (2) A transaction statement inside a file would silently break that
rule. (3) A hash check at run time would block `tutor migrate` locally for a mismatch the
contract test already reports.
**Supersedes.** —

## D-034 · Condenser gaps settled for the T-009 tests · 2026-11-03 · human
**Decision.**
1. `Moment.submit: SubmitEvent | None` carries a submit's verdict, test counts and error
   (kind='submit'), alongside the existing `run` field. Architecture §4.1 updated.
2. FINAL is the last timed Moment. Its `ts` is the latest snapshot or event timestamp, and its
   code is the last snapshot's. Only backfilled submits (`ts=None`) follow it: they take FINAL's
   `elapsed_min` and point at the final code. Time to finish is unchanged: it still ends at the
   last captured submit (§5.1).
3. A rewrite renders as ` · REWRITE` at the end of the change line.
4. Smaller pins, chosen by the tester without a separate question:
   - a timed Moment's `ts` is its tick (`t0 + k·interval_s`, k ≥ 1, ticks up to and including
     `t_end`);
   - `code_ref` is an index into `moments`;
   - a Moment with `code=None` has `change=None`, except a timed Moment whose code was dropped
     for the budget, which keeps its change;
   - the render's "N runs · M submits" counts captured submits only, as the §5.5 example does.
**Why.** (1) The render needs a submit's verdict, and `Moment` had nowhere to keep it. (2) Read
literally, "the last snapshot, ordered by ts" puts FINAL in the middle of the timeline whenever
the user keeps typing or runs after the last submit. (3) D-026 relies on rewrite flags to show
new approaches to the timeline model. A percentage leaves that for the model to infer.
**Supersedes.** — (amends architecture §4.1, §5.2 and §5.5)

## D-035 · Condenser build details left open by §5 and D-034 · 2026-11-03 · builder (human approved)
**Decision.**
1. `CondensedSession.language`: the last snapshot's language, used to fence code in the render.
2. Every Moment that shows new code puts its change summary on its header line, runs and
   submits included: `RUN · <status> · 0/2 passed · code as of 30.0 s earlier · +1 −0 lines ·
   20% changed`.
3. Each Moment renders as: a header, then the error line if there is one, then either the code
   block or a placeholder line. The placeholders are "(code unchanged since X min)", "(code
   omitted to fit the token budget)" for dropped timed code, and "(no code captured yet)" for an
   event before the first snapshot.
4. "N runs · M submits" is always plural, exactly as §5.5 writes it.
5. `error_detail` is cut inside `condense`, on the Moment's copy of the event, so `render` takes
   no settings. `session_times()` is the one §5.1 helper. T-010's time to finish must call it.
**Why.** (1) §5.5 asks for code fenced in the session language, but `render(c)` receives only the
condensed session, which had no field for it. (2) A rewrite just before a run is as important
to see as one at a tick. (5) `render` stays a function of `c` alone, so a stored
`rendered_text` can always be regenerated from `timeline_json`.
**Supersedes.** — (adds one field to §4.1's `CondensedSession`)

## D-036 · Deterministic-field interfaces the T-010 tests pin · 2026-11-03 · tester (human approved)
**Decision.**
- `tutor.models` gains `Status` and `StatusSource`, StrEnums whose values are exactly the §3.2
  CHECK lists.
- `tutor.fields.deterministic` provides:
  - `problem(session) -> Problem`;
  - `time_to_finish(session) -> float`, equal to `condense(session).duration_min` through
    `session_times()` (D-035);
  - `attempted_at(session, *, settings) -> (datetime UTC, date)`: the first event in UTC, and its
    date in `time.timezone`;
  - `status(session, *, settings, run_id) -> StatusResult(status, status_source,
    leetcode_verdict, tests_passed, tests_total)`.
- An unmapped verdict gives `unknown` and writes one `unmapped_verdict` line, with `session_id`
  and `verdict`, to `<paths.logs>/pipeline.jsonl`. It never raises.
**Why.** Architecture §2 names the module but not its functions. `settings` is passed in rather
than loaded inside, so the tests can pin the timezone and the log path.
**Supersedes.** —

## D-037 · Pipeline interfaces the T-011 tests pin · 2026-11-03 · tester (human approved)
**Decision.**
- `tutor analyze [--since YYYY-MM-DD]` reads `paths.capture_db` (`mode=ro`) and upserts `problems`,
  `sessions` and `condensed_timelines` in one transaction. `--since` is a date in `time.timezone`:
  sessions that started on or after its local midnight.
- `tutor rebuild-timelines` re-condenses every loadable session in one transaction. A stored
  timeline whose session no longer loads is kept and logged as `timeline_orphaned`.
- `tutor check` exits 1, naming each stale session, when a `session_analysis` row's
  `condenser_version` differs from its timeline's.
- All three exit 0 on success and 1 on error (D-030). `analyze` refuses a missing or unmigrated
  `analysis.db` without creating it, and its message points to `tutor migrate`.
- `pipeline.jsonl` gets `session_loaded` and `session_condensed` for each kept session, plus the
  loader's `session_excluded` with its `reason`. Each line has `session_id` and `run_id`, and one
  command run uses one `run_id`.
- The condenser's `interval_s`, `error_max_chars` and `token_budget` come from
  `settings.condenser`.
- `submit_count` counts captured submits only (§3.2).
**Why.** §5.6 and §13 give the behaviour but not the command names' exit codes, the log event
names, or what `--since` compares. A failed run must leave the database as it was, or a
half-written `analysis.db` would read as complete.
**Supersedes.** —

## D-038 · Pipeline build details left open by D-037 · 2026-11-03 · builder (human approved)
**Decision.**
1. `rebuild-timelines` covers sessions that already have a `sessions` row. A loadable session
   that was never analyzed is skipped and counted in the summary.
2. `check` treats an analysis row with no stored timeline as stale, as well as one with a
   different `condenser_version`.
3. Stored timestamps (`attempted_at_utc`, `loaded_at`, `built_at`) are ISO-8601 UTC with
   milliseconds and `Z`, as capture writes them.
4. Every command condenses everything in memory first, then writes it all in one transaction.
5. `open_analysis_db` opens with `mode=rw`, so a missing file is an error and never created.
   It refuses capture paths through `migrate.refuse_capture`, now public.
**Why.** (1) Adding a session is `analyze`'s job; a rebuild that inserted timelines would leave
rows with no `sessions` row. (2) Fields built from a timeline that's no longer stored are as
untrustworthy as fields built from an old version. (4) A condense failure then happens before
the first write, and a write lock isn't held while condensing.
**Supersedes.** —

## D-039 · Specs say what "on track" would have been, as algorithm labels only · 2026-11-07 · human
**Decision.** A synthetic spec's `story` gains `on_track_algorithms`. When the first approach was
off track, it holds 1–2 labels from the algorithm list for what would have worked; when the first
approach was on track, it is `null`. It is a label: never a model input, and not graded directly.
`labels.algorithms` still means what the final code does, which is what the algorithm field is
graded on. Specs are drafted with the `synthetic-spec` skill and checked by
`evals/generate/check_specs.py`. The checker also enforces that `wrong_approach` means off track
and never corrected, and warns when the final algorithms equal the on-track ones on an
off-track spec.
**Why.** "Off track" is a claim about what on track would have been. Written down, it is checkable
by the human, gives the generator a target for course corrections, and lets the
failure-explanation judge check a suggested alternative. Labels rather than prose or code, because
the eval plan rules out an expected approach with code.
**Supersedes.** — (adds one field to the §8.5 spec)

## D-040 · The dataset must stay balanced; the spec checker measures it · 2026-11-07 · human
**Decision.** Variety is a checked requirement. `check_specs.py` reports the distribution over
the whole dataset (with `--with-real`, the frozen copy's sessions count too) and prints a `skew`
line, from 8 sessions on, when any of these rules breaks:
- no single status above 35%;
- no single failure type above 30%;
- no difficulty above 50%, and Easy, Medium and Hard each at least 15%;
- across the time buckets under 10, 10–25, 25–45 and 45–60 min, none above 40% and each at least 10%;
- no algorithm label on more than 20% of sessions;
- no synthetic spec reusing a problem.

The `synthetic-spec` skill drafts each batch against those skew lines.
**Why.** The human: variety of problems, verdicts and time spent, without skewing one way. The real
sessions already lean hard: 7 of 8 Accepted, no Hard problems, none over 25 minutes. Left alone,
a model could score well by always saying "passed", and long timelines would never be tested.
Thresholds are starting points, and a change to them is a recorded decision.
**Supersedes.** —

## D-041 · Balance rules for difficulty and time spent changed · 2026-11-07 · human
**Decision.** Difficulty is reported but no longer balanced. Time spent uses three buckets:
under 10, 10–30, and over 30 minutes. Most sessions (at least 50%) must be 10–30 min, with at
least one under 10 and at least one over 30. Every other D-040 rule stands.
**Why.** The human: "we won't be practicing many hard problems. and most problems should be between
10-30 minutes. but at least have 1 that is under 10 and one that is over 30." A dataset forced to
15% Hard and spread across 45–60 minutes wouldn't look like the practice it's meant to evaluate.
**Supersedes.** D-040 (the difficulty and time-spent rules only)

## D-042 · Synthetic sessions are Python only, for now · 2026-11-07 · human
**Decision.** Every synthetic spec uses `python3`, and the spec checker enforces it. A Python
Compile Error spec means a `SyntaxError` or `IndentationError`. A misspelt name or field fails at
runtime (Runtime Error), not at compile time.
**Why.** The human: "i want to keep everything python right now". Every real session is Python
too, so a second language would add a variable the evals aren't trying to measure.
**Supersedes.** —

## D-043 · Synthetic final code is human-written; giveaway comments are removed · 2026-11-07 · human
**Decision.**
1. The human writes each synthetic session's **final code** (generated with Claude, then checked on
   LeetCode itself). It lives in `evals/data/sessions/synthetic/final_code/<id>.py`, one file per
   spec, with the class named as LeetCode's editor names it.
2. The session generator writes only the **earlier** snapshots leading up to that code, plus each
   Run's output. The final snapshot is the human's file, unchanged.
3. Comments that state the bug or name the algorithm used or needed are removed before code goes
   into the dataset. Examples: "should be max(…)", "no overflow check", "bug: …",
   "AttributeError on empty tree". Ordinary comments stay: TODOs, notes on what a variable holds,
   and step notes like "# delete word1[i]".
**Why.** Final code checked on LeetCode makes the verdict and the story real rather than imagined.
Comments that state the answer would let the failure-reason and algorithm evals be passed by
reading them, and real practice code doesn't annotate its own bugs. The generator's leak check
(§8.5) still runs on everything.
**Supersedes.** D-017 in part: the model no longer writes the final snapshot.

## D-044 · `prefix_sum` joins the algorithm labels · 2026-11-07 · human
**Decision.** The fixed algorithm list gains a 19th label, `prefix_sum`, covering prefix sums and
products. The eval plan, architecture §4.2, the spec checker and the skill already list it.
`analysis.db` gets it through migration `0002_add_prefix_sum.sql`, which recreates
`session_algorithms` with the longer `label` CHECK and copies existing rows. It is a tracker task
(T-014), because applied migrations are never edited (§3.3). syn-021 is labelled `prefix_sum`, and
syn-011's on-track algorithms become `prefix_sum, hash_map`.
**Why.** The human: it is "the category that is more accurate". Product of Array Except Self and
Subarray Sum Equals K are prefix-sum problems, and no existing label fit (`math` was a stand-in).
The CHECK keeps an off-list label out of the database, so it must list every valid label. The
table is empty everywhere today, which makes this the cheapest moment to change it.
**Supersedes.** — (extends the eval plan's label list)

## D-045 · The synthetic spec set closes at 20 for now · 2026-11-07 · human
**Decision.** Synthetic specs stop at 20 (syn-001 – syn-023, with syn-008, syn-014 and syn-015
retired), each with human-written final code checked on LeetCode. With the 8 frozen real sessions
the dataset is 28, not 30. Known gap: no Compile Error session. The 20/10 dev/test split is
re-proportioned when the dataset is assembled (M2). More specs, or more real sessions after
refreshing the frozen copy, can be added later as a dataset-version change.
**Why.** The human: "i think this is good enough for now". The set covers every other status,
every failure type and 18 of 19 algorithm labels, with no skew. Two more specs would only fill
Compile Error, a status that never needs an LLM call.
**Supersedes.** — (the eval plan's "30 sessions" becomes 28 for dev-v1)

## D-046 · The session generator runs as the tester's module, not a `tutor-eval` subcommand · 2026-11-07 · pm (human approved the M2 plan)
**Decision.** The synthetic-session generator lives in `evals/generate/` (tester-owned, D-017) and
runs as `uv run python -m evals.generate.sessions …`, rather than the `tutor-eval
generate-sessions` that §8.5 names.
**Why.** A `tutor-eval` subcommand would put generator wiring in `src/tutor/cli.py`, which is
builder code, while the generator itself is tester-owned. That splits one tool across two owners
for no gain. The generator still calls the LLM only through `LLMClient` (rule 5).
**Supersedes.** — (amends §8.5's command name)

## D-047 · A model refusal is a non-retryable provider error · 2026-11-07 · tester (human approved)
**Decision.** When a provider ends a response with a refusal (Anthropic `stop_reason: "refusal"`),
the adapter raises `LLMProviderError(retryable=False)` with "refusal" in the message. The client
does not retry it, and the field or case records it as an error. No server-side `fallbacks` model
is configured for now.
**Why.** Re-sending the same request would very likely be refused again, and it costs money each
time. Treating it as invalid output would spend the output retry on a request that can't succeed.
A fallback model would quietly change which model produced an eval number, which breaks rule 7's
"every number names its model".
**Supersedes.** —

## D-048 · The human writes the 20 synthetic session files; no in-repo generator · 2026-11-07 · human
**Decision.** The human writes each synthetic session's full event file
(`evals/data/sessions/synthetic/<id>.json`, `Session`-shaped) from the approved spec, ending in
their LeetCode-checked final code. There is no in-repo generator: T-018 is dropped. T-015, the
Anthropic adapter, is deferred until M7's model comparison needs Claude; its test assets stay
committed. T-017's checks stay, now validating the human's files. If an AI helps draft them, it is
Claude, never the model being evaluated (D-018), and the file's `meta.json` names it.
**Why.** The human: "i will generate the session events myself". Human-written sessions remove
generator bias at its source and make every snapshot the human's call. It also drops two tasks
and an LLM spend from M2.
**Supersedes.** D-017 (generation by an in-repo Claude generator); D-043's point 2 (the
generator writes the lead-up); D-046 (the generator's entry point).

## D-049 · Eval case interfaces the T-016 tests pin · 2026-11-07 · tester (the human asked to finish M2 without stopping)
**Decision.** The module is `tutor.evals.cases`.
- `Case` follows the §8.1 format, with no extra fields. `source` is `real` or `synthetic`, `session`
  carries exactly one of `capture_session_id` / `synthetic_path`, and `label_source` is
  `human_written`.
- `load_cases(suite, split, *, root=None, milestone=None)`:
  - reads `<root>/data/<suite>/<split>/cases.jsonl`; `root` is the evals directory;
  - an unknown suite or split is a `ValueError`;
  - a malformed or duplicate case is a `CaseError`;
  - the test split raises `SplitLockedError` unless `milestone` is listed in
    `<root>/test_approvals.json` as `{"approved": [...]}`, a file only the human writes.
- `load_case_session(case, *, settings, root=None)`:
  - a real case comes from `paths.eval_capture_db`, opened immutable;
  - a synthetic case comes from `synthetic_path`, relative to the repo root and confined to
    `evals/data/sessions/synthetic/`, and only if its `meta.json` says `"verdict": "accepted"`.
- Label fence: nothing under `src/tutor/` outside `tutor/evals/` mentions `evals/data` or imports
  `tutor.evals`, except `cli.py`, which wires `tutor-eval`.
**Why.** §8.1 and §8.2 give the formats and the guard but not the function names. The lock lives in
the loader, so no caller can forget it.
**Supersedes.** —

## D-050 · No label for "sorting"; a label table only if the list grows again · 2026-11-07 · human
**Decision.** Merge Sorted Array's final code copies and sorts. It gets **no algorithm label**: the
eval plan allows "up to 2", so zero is allowed, and no label in the list fits. No migration.
Deferred: replace the `session_algorithms.label` CHECK with an `algorithm_labels` table it
references (one migration), so that adding a label afterwards is a row insert, not a schema change.
**Why.** The human: "don't do another migration for the sort category". The label table removes
the recurring cost, but only pays off once a second label is needed.
**Supersedes.** —

## D-051 · Eval runner interfaces the T-022 tests pin · 2026-11-07 · tester (the human asked to finish M2 without stopping)
**Decision.** The module is `tutor.evals.runner`.
- `run(suite, split, *, predictor, settings, repeats=1, milestone=None, root=None,
  results_dir=None)` returns the §8.3 record and writes it to `<results>/<suite>/<run_id>.json`,
  plus a summary line, without per-case data, to `<results>/index.jsonl`. The test split is
  locked by `load_cases`, and a test run saves aggregates only (`cases: []`).
- `estimate(...)` counts cases and calls, prices them, and makes no calls.
- `summary_line(record)` names every version.
- A **predictor** is a callable `Session -> dict` with `.name` and `.version`. The runner hands it
  the `Session` only; graders see the case. `model` in the record is `name@version`.
- Aggregates are `accuracy`, `by_source.{real, synthetic}.{accuracy, n}`, `consistency` (the share
  of cases whose output is identical across repeats) and `errors`. An error counts as wrong, and is
  also counted separately (§6.4).
- `evals/graders/` (tester) holds the §8.4 `Grade` / `Grader`, `AlgorithmOverlap` (any overlap
  counts; an empty output scores 0) and `KeywordBaseline` (`keyword-v1`, the final code only).
  The runner imports them from the repo's `evals/` directory.
**Why.** §8.2 and §8.3 give the commands and the record but not the Python seam. A predictor
interface lets M3's LLM fields and the keyword baseline run through the same runner. The baseline
is tester-owned because it is the bar the model must beat.
**Supersedes.** — (architecture §2 put the keyword baseline in `fields/algorithm.py`; it now lives
with the graders)

## D-052 · Failure explanation is stored but not scored in M3 · 2026-11-07 · pm
The eval plan grades the explanation with an LLM judge, and rule 8 says no judge score counts until
the judge is calibrated (≥ 85%). The judge and the calibration work are M4's. M3 stores each
explanation in the result record and `analysis.db`, so M4 can grade the same outputs.
**Why.** A judge built in passing inside M3 would be uncalibrated, and its number couldn't count.

## D-053 · `tutor prompts lock` stays deferred · 2026-11-07 · pm
Its trigger ("M3 adds the field prompts") has arrived. M3 adds two prompts, so two hashes get
entered by hand, and the manifest contract test fails on any mismatch. The cost of a mistake is
one failed test.
**Why.** It's tooling that teaches nothing about harnesses or evals. New trigger: a hand-entered
hash causes a wrong commit, or there are more than 5 prompt versions.

## D-054 · Algorithm-field interfaces the T-024 tests pin · 2026-11-07 · tester
- `tutor.fields.algorithm.algorithm(session, *, client, settings, run_id, model=None) ->
  LLMResult[AlgorithmOutput]`, where `AlgorithmOutput.algorithms` holds 1–2 `AlgorithmLabel`s.
  It returns the whole `LLMResult`, not just the output, so the runner gets tokens and cost
  without a second path. The prompt version comes from `settings.prompts["algorithm"]`.
- The input is the final snapshot's code plus the problem title, difficulty and tags. It never
  includes the verdict, test counts, runs, errors or earlier snapshots (contract
  `test_algorithm_input.py`).
- `predictor_named(name, *, settings=None, client=None, model=None)`. An LLM predictor outputs
  `{"labels": [...]}` (the grader's shape) and exposes `.provider`, `.prompt_versions`,
  `.prompt_sha256` and `.last_usage`. The record's `model` is the model id; `summary_line` prints
  `prompt <name>-<version>, model <provider>:<model>` (rule 7). The keyword baseline keeps
  `name@version`.
- `tutor-eval run|estimate --model PROVIDER:MODEL`.
**Why.** §6.3 and §8.2 name the inputs and flags but not the Python seam, so the builder would
otherwise have to invent one.

## D-055 · Failure-rule interfaces, and the decider comes from the case · 2026-11-07 · tester
- `FailureType` in `models.py`. `fields/failure.py: failure_rule(status) -> FailureType | None`
  (passed → none, failed_too_slow → too_slow, else None).
- `evals/graders/failure_type_exact.py` (tester): exact match on `failure_type`; the explanation is
  ungraded until M4 (D-052).
- `predictor_named("failure_rules")` (`rules-v1`) applies the rules alone and raises for any other
  status. It measures the rule-decided half before the LLM exists. Output shape for the failure
  suite: `{"failure_type", "source", "explanation"}`.
- `aggregates.by_decider = {"rule": {accuracy, n}, "llm": {accuracy, n}}` for the failure suite.
  The split uses each **case's** `rule_decided` tag, never the output's `source`.
**Why.** §8.1 asks for accuracy split by decider, so the rules can't inflate the LLM's number. If
the split read the output, a model that labelled its own answers "rule" could move its cases into
the rule bucket.

## D-056 · Failure-field interfaces the T-026 tests pin · 2026-11-07 · tester
- `fields/failure.failure(session, *, client, settings, run_id, model=None) -> FailureResult(output:
  FailureOutput(failure_type, source, explanation), usage: Usage | None)`.
- **passed**: `none`, rule, explanation NULL, and no call. **failed_too_slow**: `too_slow` by rule,
  plus one call for the explanation only (§6.3: explanation is LLM unless passed); the model's type
  is discarded. **Every other status**: one call, `source: "llm"`.
- The model's type list leaves out `none`, because only Accepted is `none` and Accepted never
  reaches the model. A `none` answer is invalid and retried. not_submitted and unknown are named
  as such in the prompt.
- Input: `render(condense(session))` (rule 3) plus the verdict, test counts and error text (§6.3).
- `predictor_named("failure", ...)`: output `{failure_type, source, explanation}`, and
  `last_usage` is None when no call was made.
**Why.** §6.3 has the rule table but not the seam, and the too_slow case (rule type + LLM
explanation) is easy to get wrong in either direction.

## D-057 · `tutor analyze --llm` is opt-in · 2026-11-07 · tester
- `analyze(settings, *, run_id, since=None, llm=False, client=None, model=None)`;
  `AnalyzeReport.llm_errors`. CLI: `tutor analyze [--since] [--llm [--model PROVIDER:MODEL]]`.
- With `--llm`, the failure and algorithm fields run through the same functions the runner calls,
  writing `session_analysis`, `session_algorithms` and `field_provenance`. There is one provenance
  row per field that made a call: a passed session's failure field makes none, so it gets no row
  (its `call_id` is NOT NULL). Re-running replaces a session's rows.
- An LLM error in one field: logged as `llm_field_failed`; that field is left NULL or without rows; the run
  continues. A config error (e.g. an unpriced model) raises before anything is written.
**Why.** Without the flag, analyze stays offline and free, as in T-011. Spending money should be
asked for, not a side effect of refreshing facts. It refines T-027's Done-when ("`tutor analyze
[--model]`") with an explicit `--llm`.

## D-058 · The judges use gpt-5.5 for now · 2026-11-07 · pm
A judge of the same model family may favour its own outputs. A Claude judge would avoid that, but
the Anthropic adapter is deferred to M7 (D-048). Calibration (rule 8) measures the judge against
the human's grades either way: if gpt-5.5 agrees ≥ 85%, the self-preference worry is answered by
data. **Revisit** at M7, when the Anthropic adapter exists: re-measure the judge with a Claude
model on the same calibration set.

## D-059 · Timeline suite: outcome is a verdict string; no on-track algorithms · 2026-11-08 · test
The checklist's `outcome` is built by `evals/build/build_dataset.py` from the verdict, never typed:
`"<LeetCode verdict>, p/t tests passed"`, or `"not submitted"`. It is a fact (rule 1), so the
judge can check "names the final outcome" against data rather than a label. A string, not an
object, because the judge reads it as text. `story.on_track_algorithms` stays out of the
checklist: it says what would have worked, which a summary of what happened never needs (D-039).
The timeline cases reuse dev-v1's split (seeded draw, same rows), so no session changes split and
the failure / algorithm cases stay byte-identical; the new files start at `dev-v1` / `test-v1`.

## D-060 · Timeline field interfaces; length is measured, not enforced · 2026-11-08 · test
`tutor.fields.timeline`: `PROMPT = "timeline"`, `TimelineOutput(summary: str, non-empty)`,
`timeline(session, *, client, settings, run_id, model=None) -> LLMResult[TimelineOutput]`: one
structured call whose input contains `render(condense(session))` unchanged (rule 3). Runner:
`predictor_named("timeline")` → `{"summary"}`, `prompt_versions {"timeline": "v1"}`;
`graders_for("timeline")` → `[SentenceCount]` until the judge joins (T-033). `analyze --llm` writes
`session_analysis.timeline_summary` and a `timeline_summary` provenance row (prompt_name
`timeline`); no migration, 0001 already has both. **The 3–5 sentence length is asked for in the
prompt but not enforced by the schema**: a schema check would retry until the count fits and the
`at_most_5_sentences` metric would always read 1.00, hiding how often the model overruns. Code
counts sentences (`evals/graders/sentence_count.py`), so the judge never does arithmetic.

## D-061 · Judge graders in the runner: interface, cost, calibration file · 2026-11-08 · test
An `llm_judge` grader carries `field` (the `LLMClient` field: it routes the model through
`llm.fields.<field>` / `llm.default` and names the logged calls), `run_id` (set by the runner to
the record's, like a predictor) and `last_usage` (set by each `grade()`), and calls
`ctx.client.structured` inside `grade()`. `run(..., graders=None, judge_client=None)`: both default
(`graders_for(suite)`, `LLMClient(settings)`) and are injectable for tests. Each row gets
`judge_cost_usd`; `cost_usd_total` = predictor + judge, so a run's price is honest. A judge that
raises makes its row an error (`"judge: …"`), never a crashed run. `aggregates.by_metric =
{metric: {mean, n}}` over rows without an error, because a judge emits several checklist metrics
and `accuracy` reads only the first grade. `record["judge"]` names the first judge with its
provider/model and `calibrated`, which is true only when `evals/calibration.json` (`{"entries":
[{judge, version, agreement, n, decision}]}`, tester-owned, starts empty) lists that exact judge
version at agreement ≥ 0.85 (rule 8). A missing file means uncalibrated.

## D-062 · Timeline judge: five judged items, length by code, item-level agreement · 2026-11-08 · test
`evals/graders/timeline_judge.py` (`timeline-judge` v1, `prompts/judges/timeline/v1.md`) judges five
checklist items, each with a one-sentence reason before `met`: approaches, first approach (agrees
with the human's account; if off track, whether and roughly when they switched), no invented
correction, final approach and outcome, no invented events. "5 sentences or fewer" is counted by
code and the judge is never asked. "No invented correction" is left out of a case's score when the
person did switch approach, rather than counted as met, so it can't inflate the score or the
agreement. The judge reads the human's account (it is a grader; the field never sees labels) and the
rendered condensed timeline from a new `GradeContext.session`; the runner has to pass the case's
`Session` there and `graders_for("timeline")` returns the judge (a small builder step, tested in
`test_t033_timeline_judge.py`). Metric: `timeline_checklist` = share of applicable items met.
**Agreement** is item by item over the 20-summary calibration set, n/a items skipped. It is reported
with what an always-yes judge would score and how many of the human's "not met" items the judge
also caught, because a set where most items are met flatters a judge that always says yes.

## D-063 · "On track" means no pivot needed; syn-003 relabelled; judge must catch the misses · 2026-11-08 · human + test
**The human's definition** (from the T-033 calibration review): a first approach is **on the right
track** if it only needs bug fixes to pass; it is **off track** if passing needs a pivot to a different
algorithm, and too slow counts as not passing ("not meeting the performance constraints is wrong").
A **course correction** is a pivot to a different approach, whether or not the new one passes. This
is the rule `timeline/v2` must state (T-036) and the one the judge's "first approach" item applies.
**syn-003 relabelled** (rule 10, the human's reason): the per-start greedy scan that later swaps in a
smaller last element counts as a pivot at minute 8 to a second, still-wrong approach. Its story is now
2 approaches, `corrected: true, at_min: 8`; its failure type stays `wrong_approach`, so the spec
checker's rule becomes "wrong_approach ⇒ the first approach was off track" (a switch to another idea
that also fails is still wrong_approach). Only `timeline/dev` changes: **timeline dev-v2**; failure,
algorithm and timeline test cases are byte-identical and keep their versions. Calibration items 8 and
20 (that session) become first approach met, no invented correction n/a.
**Pass condition for a judge** (the human, 2026-11-08): agreement ≥ 0.85 item by item **and** it marks
not met at least 70% of the items the human marked not met (the human set "5 of 7"; after the relabel
the set has 5 not-met items, so 4 of 5). An always-yes judge would score 90/95 = 0.95 on this set, so
agreement alone can't pass a judge. The calibration set `evals/data/calibration/timeline/v1.jsonl` is
frozen by hash in `evals/data/manifest.json`.

## D-064 · timeline-judge v1 is calibrated · 2026-11-08 · test
On the human's 20 graded summaries (95 items), timeline-judge v1 on openai:gpt-5.5 agreed on every
item (1.00; an always-yes judge would score 0.95) and caught all 5 items the human marked not met,
so it passes D-063's condition and is recorded `accept` in `evals/calibration.json`. Caveats: one
run (repeat noise is measured at T-035); the set has only one kind of miss ("first approach"), so
the other four items are calibrated on "met" cases only; and the judge is the same model as the
field (D-058). **Revisit** when T-036 produces summaries with other kinds of mistakes, and at M7
with a Claude judge.

## D-065 · Failure-explanation judge interfaces · 2026-11-08 · test
- `evals.graders.failure_explanation_judge.FailureExplanationJudge`: name `failure-explanation-judge`,
  version `v1`, kind `llm_judge`, field `failure_explanation_judge`. Two items, `consistent` and
  `no_invented_cause`, each `{reason, met}`. Grades: `explanation_checklist` (share met), then
  `explanation.<item>`. A session with no explanation (passed) gets no grades.
- The judge's reference is the failure case's own `expected` (the human's failure type + key facts),
  not the timeline suite's story, so no dataset file changes. The condensed timeline comes from
  `ctx.session`, as for the timeline judge (D-062).
- Pass condition as D-063: agreement ≥ 0.85 item by item, and misses caught ≥ 70%.
**Why.** The eval plan's checklist for the explanation is exactly these two lines. Reusing the failure
case's labels keeps `dev-v1` frozen; key facts already say what failed.

## D-066 · Sort Colors relabelled: implementation_bug, first approach on track · 2026-11-08 · human
The real Sort Colors session (dev; failure-dev-003 / timeline-dev-003) was labelled `wrong_approach`,
first approach off track, never corrected. Calibrating the explanation judge showed the field blaming
an off-by-one in `while L < R` in 4 of 5 runs. The tester ran the final code on every 0/1/2 array up
to length 8: as written it is wrong on 4,033 of 9,840; with `L <= R` it is wrong on none. LeetCode's
constraint is n ≤ 300 (the human's screenshot), so the O(n²) idea passes. By the human's own
definition (D-063: on track = only bug fixes needed) the idea was on track.
New labels (the human's): failure type `implementation_bug` (it breaks ordinary inputs like `[1,0]`,
not a corner case); course correction `{on_track: true, corrected: null}`; `on_track_algorithms`
null; final approach names the `L < R` bug. Key facts and algorithms unchanged.
Effects: `failure/dev` → **dev-v2**, `timeline/dev` → **dev-v3** (every other cases file
byte-identical; test split untouched); T-020 label pin re-pinned in the T-029 test; timeline
calibration item cal-tl-03 `first_approach` → met (the summary called it on track), so that set has
4 misses, and timeline-judge v1 was re-measured (D-067). Baselines measured on failure dev-v1 /
timeline dev-v2 are re-measured at T-035.
**Why.** Rule 10: an expected label changes only with a written reason. Here the eval exposed a
wrong label, not a wrong output: the model was right and the label was not.

## D-067 · failure-explanation-judge v2 is calibrated; v1 rejected · 2026-11-08 · test
Calibration set: 20 explanations from stored M3 dev runs, 40 graded items, the human's grades (4 not
met, all on Sort Colors: three name the input `[2,0,1]`, which the timeline never shows; one says the
idea itself can't sort).
- **v1 @ openai:gpt-5.5: agreement 0.90 (n=40), misses caught 0/4**, the same as always-yes (0.90):
  rejected by D-063. Its reasons: it accepted an input worked out from an output, and read "the
  idea can't sort" as a bug.
- **v2** adds two general rules: a specific input/output/value counts only if written in the
  timeline; and the "could the idea work" line in both directions. **v2 @ openai:gpt-5.5: agreement
  1.00 (n=40), misses caught 4/4.** Run `20261108T214135Z-b3cedb3e`, $0.61.
- timeline-judge v1 re-measured on its updated set: **1.00 (n=95), misses caught 4/4**, run
  `20261108T213904Z-76a37ed6`, $0.63. Still calibrated.
**Caveat.** v2 was revised after seeing v1 miss these items and re-measured on the same 20, so 1.00
is optimistic, and all 4 misses come from one session. The rules are general (rule 9), but a fresh
hand-graded set from T-035's runs would show whether v2 generalises.
**Found:** `runner._is_calibrated` reads only `agreement`, so a judge entry with `decision: reject`
(like v1's 0.90) would count as calibrated. v1 is no longer used, but the runner should honour
`decision` and misses caught. Builder work, alongside wiring the judge into `graders_for("failure")`.

## D-068 · "Too slow" refined: a slow algorithm is off track, a slow implementation is not · 2026-11-08 · human
T-036's v2 applied D-063 literally ("too slow = off track") and called two sessions off track that
the human labelled on track: the right algorithm implemented wastefully (scanning a whole stack
instead of popping its top; slicing a string on every call instead of moving two indices). The
human's ruling: **off track** = passing needs a different algorithm or a technique the code lacks
(adding memoization / a DP table, a hash map, sorting, a window); **on track** = the algorithm is
right and the slowness comes from how it is implemented (an unneeded copy, using the chosen data
structure the wrong way). Adding a memo to plain recursion is a new technique, so that stays off
track (the existing label). Labels unchanged; `timeline/v3` states the refined rule.
**Why.** It keeps D-063's core ("only bug fixes needed") and the human's existing labels consistent.

## D-069 · Python never ends in Compile Error on LeetCode · 2026-11-11 · human
A real capture (Majority Element, 2026-11-11) has a run with `SyntaxError: invalid syntax` stored as
**Runtime Error**, and the human confirmed LeetCode itself shows Runtime Error for it. The capture DB
has 0 Compile Error events among ~120. This corrects D-042's note that a Python Compile Error means a
SyntaxError.
**Effects.** Compile Error is not a coverage gap for this python3-only dataset: `check_specs.py`
leaves it out of the status coverage and rejects a python3 spec that claims it; the
`synthetic-spec` skill says so. T-038 drops its Compile Error spec. The verdict list itself keeps
Compile Error (the loader and condenser still accept it if another language ever appears).
**Why.** A synthetic case must match what the real capture produces (session-format); a python3
Compile Error session would test a shape that never occurs.

## D-070 · `sorting` joins the algorithm labels, as a row in an `algorithm_labels` table · 2026-11-14 · human
**Decision.** The fixed algorithm list gains a 20th label, `sorting`: the code's key step is sorting
the input (or a copy) and scanning it. It reverses D-050's "no label for sorting". The label goes in
everywhere the list lives (eval plan, `AlgorithmLabel`, the algorithm prompt as a new version, the spec
and session checkers, the keyword baseline, the `synthetic-spec` skill, architecture §3.2/§4.2), and
`analysis.db` gets it through D-050's deferred migration: an `algorithm_labels` table that
`session_algorithms.label` references, so a later label is a row insert, not a table rebuild.
A contract test makes every copy of the list identical. Task T-042, before T-040.
**Why.** The human, 2026-11-14: "let's keep sorting". A dataset-v2 test spec's final code is a sort
and scan, and the human had already added `sorting` to `check_specs.py` alone. In that state the spec
passes, but the model can never answer `sorting` (the enum and prompt lack it), so the case is a
guaranteed miss, and nothing caught the drift (no test compared the lists). D-050's trigger, "a second
label needs adding", is met.
**Not decided here.** Whether the real Merge Sorted Array session (no label under D-050) becomes
`sorting`: that changes an existing dev label (rule 10), so it is the human's call, recorded in T-042's
log either way.
**Supersedes.** D-050 (the "no label" half; its deferred table is now built).

## D-071 · Label enforcement in analysis.db uses triggers, not only REFERENCES · 2026-11-14 · build
**Decision.** Migration 0003 makes `session_algorithms.label` REFERENCE `algorithm_labels(label)` and
adds BEFORE INSERT / BEFORE UPDATE OF label triggers that RAISE(ABORT) on an unknown label. The
trigger bodies are written on one line each.
**Why.** SQLite enforces REFERENCES only on a connection that ran `PRAGMA foreign_keys = ON`; the
pipeline's connection doesn't, and the T-042 test opens a plain connection. The triggers keep the
guarantee the old CHECK gave on every connection. One line per body because `migrate.py` refuses a
line that is only `END;` (it reads as a transaction statement, which would break the
one-transaction rule). Removing the triggers would silently let off-list labels in.
**Supersedes.** —

## D-072 · Dataset v2: append, never re-split · 2026-11-14 · test
**Decision.** `build_dataset.py` no longer draws the split. Every v1 case is kept as written (only its
`dataset_version` changes) and keeps its case id; a new session takes the split its spec names
(`dev` or `test`, `unassigned` is refused) and is appended with the next case id. All six files bump
(failure dev-v3, timeline dev-v4, algorithm dev-v2, every test file test-v2). `v1_case_digests.json`,
written from the v1 files before the rebuild and frozen in the manifest, lets
`tests/contract/test_dataset_v2.py` prove no v1 case moved or changed. The builder also refuses an
existing case whose label no longer matches its source; such a change needs its own reason.
**Result (counts only).** 35 sessions: 19 dev, 16 test. Added: 7 synthetic sessions to every test
file (written and reviewed by the human; 5 course-corrected), and Merge Sorted Array's algorithm case
to algorithm/dev (labelled `sorting`, D-070).
**Why.** A re-split would move sessions between dev and test: dev sessions everyone has seen would
land in the sealed split (rule 2), and every earlier baseline would stop being comparable. The human
wrote all 7 new sessions for test, so the split is now 19/16 rather than the eval plan's 20/10: a larger
test split gives a steadier test number; dev's LLM-decided failure count stays at 9.
**Supersedes.** D-045's seeded draw, for every build after v1.

## D-073 · Part 2 topic = algorithm label, attached to the problem · 2026-11-15 · human
**Decision.** A Part 2 topic is a label from `algorithm_labels`. Topics belong to the problem:
the labels of its passed sessions, or of all its sessions if it never passed
(`problem_topics` view, architecture §17.1). A two-label problem counts in both topics.
**Why.** One topic per problem means sessions of the same problem can't disagree. Passed code
is the data's best evidence of what the problem needs. LeetCode tags were rejected (JSON
arrays, vague tags like "Array"); composite topics (`bfs+graph`) were rejected (≈ 210 pairs
split the data, and any one-label difference changes the key).
**Known limit.** Part 1's label is what the final code does, so a never-passed problem
attempted with the wrong technique lands under that technique. Fix proposed as a Part 1
on-track field via `/pm idea`, after M7. Part 2's evals are unaffected: the fixture plants
consistent labels.
**Supersedes.** —

## D-074 · A problem is scored by its latest cold attempt, passed within time · 2026-11-15 · human
**Decision.** A problem's sessions group into 14-day retry windows anchored at each window's
first session; only that first (cold) session scores the window, and the problem is scored
by its latest window. Pass = `status = 'passed'` and `time_to_finish_min` ≤ 15 / 25 / 40 min
(Easy / Medium / Hard). Solved-at-any-time is kept beside it. Solve time is otherwise a fact,
not a verdict. Defined once in the `counted_attempts` view (§17.2, §17.4).
**Why.** The human's aim is "can I solve it cold now, at interview pace". Rejected: any pass
in the window and the last session (a retry right after a failure would hide it); a window
measured from the last session (daily retries would extend it forever); a separate "slow"
verdict (the human: a medium over 25 min would likely fail a real interview, so it's a fail).
A view, because the recursive windowing would otherwise be graded instead of the agent's
reasoning. `status` is unchanged (rule 1).
**Supersedes.** The plan's draft strength rule ("90% … median solve time at or under target").

## D-075 · Verdicts, lookback and not-seen; "interview ready" has no thresholds of its own · 2026-11-15 · human
**Decision.** Over scorable problems in the lookback: < 5 problems = needs more reps; ≥ 5 and
< 80% within time = struggle; ≥ 80% = strength; labels with none = not practiced. Lookback 60
days by default, overridable in the question, including all time. Not seen = no session in 60
days, overridable, oldest first. Rankings use only topics with ≥ 5 problems and include every
topic tied at the cutoff. Numbers live in `scoring_rules` /
`time_targets` (§17.4).
**Why.** The human: too few problems means too few reps, so it is a finding, not a gap in the
data; 5 to start. Ties included because any tie-breaker is something the agent would have to
guess. "Interview ready" gets no thresholds of its own (the human dropped the draft rule);
the question stays, answered as struggle + needs more reps + not practiced.
**Also (the architect's default, confirmed by the human "for now").** A cold attempt with
status `unknown` is not scorable, so pre-capture sessions don't count as failures.
**Supersedes.** The plan's draft definitions table.

## D-076 · Gaps: recurring = 2+ failed sessions, cited by id · 2026-11-15 · human
**Decision.** "What do I keep missing" draws on all failed sessions of the topic in the
lookback (retries included) plus passes over the time target. A theme counts when ≥ 2 of
those sessions support it, and the agent cites their `session_id`s.
**Why.** Gaps are about mistakes, not scores, so retries count. A one-session theme is a
one-off. Citations let code check the sessions are real and qualifying, and let the judge
check the theme against just those explanations, which is how invented gaps get caught.
**Supersedes.** —

## D-077 · The agent answers through a `final_answer` tool with a claims block · 2026-11-15 · human
**Decision.** The loop ends on a valid `final_answer` call whose arguments are prose plus
typed claims (topics with counts and verdicts, problems, gaps with cited sessions, the
lookback used) (§17.5). Code grades the claims against frozen reference-query results;
one LLM judge grades theme support, expected/forbidden findings and prose-claims agreement;
grounding checks every number against tool results (§17.7).
**Why.** It makes "accurate" and "invented" checkable by code for every factual question:
an extra topic is a false positive (claim precision). A tool rather than a JSON tail,
because the arguments are validated and an invalid answer is a recoverable tool error.
Rates are left out of the claims so rounding can't fail a correct answer. `final_answer`
reads no data, so D-001 (one data tool) stands.
**Supersedes.** Part of §9's loop (a text-only reply no longer ends the run).

## D-078 · The Part 2 fixture is built as of a fixed date, one pattern per rule · 2026-11-15 · human
**Decision.** `build_fixture.py` builds `progress.db` as of a fixed `as_of` (proposed
2026-12-01), passed to the agent as "today". About 70 sessions over 45 problems (estimate).
The plan's six patterns stay, adjusted to D-074/D-075 (graphs 70+ days; binary search a
struggle; the thin topic "needs more reps"), and each new rule gets a planted case where
breaking it changes the answer (§17.8). Each `reference_sql` and its result are frozen; a
contract test re-runs them on the fixture.
**Why.** Every rule is relative to today; with the real date the expected answers would
drift daily. A pattern the agent can get right while breaking the rule tests nothing. The
fixture isn't built yet, so adjusting the patterns now edits no frozen expectation (rule 10).
**Supersedes.** The plan's "about 50 fake sessions".

## D-079 · Failure types v2: edge case merged into bug; the verdict decides all but one choice · 2026-11-17 · human
**Decision.** `edge_case_missed` merges into `implementation_bug`. By rule, from the verdict:
Accepted → `none`, TLE/MLE → `too_slow` (unchanged), not submitted → `did_not_finish`, no
verdict → a new `unknown` failure type (NULL keeps meaning "not analyzed yet"). The LLM decides
only `wrong_approach` vs `implementation_bug`, for Wrong Answer, Runtime Error and Output Limit.
Labels are remapped mechanically by script; the test split stays sealed (counts only).
**Why.** The human can't reliably tell a missed edge case from a bug, or an unfinished session
from a buggy one (syn-016, missed by Sonnet and Opus on dev), and a missing verdict is not a
failure (rule 1; D-075 already treats it as unscored). It came after the M7 test run showed
failure type at 0.79 vs dev 0.95 (LLM-decided 0.58 vs 0.89); the reason is the taxonomy's
ambiguity, not the number, and the M7 failure-type numbers are not comparable afterwards.
**Measured before the change (counts).** Dev: 3 `edge_case_missed` → `implementation_bug`; the 2
not-submitted cases are already `did_not_finish`. Test: 2 `edge_case_missed` →
`implementation_bug`; **1 not-submitted case labelled `wrong_approach` becomes `did_not_finish`
by rule** (the human confirms, by count). No `unknown`-status case in either split. LLM-decided
cases: dev 9 → 7, test 8 → 7.
**Supersedes.** The eval plan's six-type list; D-014's "LLM decides failure type when the verdict
doesn't" narrows to this one choice. Part 2's `FailureKey` (§17.5) follows it.

## D-080 · Failure type definitions; failure-explanation-judge v4 is calibrated · 2026-11-17 · human
**Definitions (the human's words).** Wrong approach (a flawed algorithm): the idea itself is wrong;
even a perfect implementation gives wrong answers (greedy where DP is needed, binary search on
unsorted data); the fix is to change the approach. Implementation bug: the idea is correct, but the
code doesn't faithfully carry it out; the fix is a line or two. Edge case bug: a kind of
implementation bug (same label, D-079) that only shows on unusual inputs (empty array, one element,
all duplicates, overflow). Kept: the key `wrong_approach` (no rename), and one label for bugs.
**Judge.** v3 (D-079's list, plus "calling a bug a missed corner case, or the reverse, is the same
cause: met") missed cal-fx-04 consistent on 2 of 2 runs (0.97, misses caught 3/4; runs
`20261117T234646Z-a1978171`, `20261118T010802Z-bcc260de`): it read an explanation that blames the
algorithm as a bug-vs-corner-case wording difference. v4 puts the definitions in and asks one
question: would a perfect implementation of the idea still give wrong answers? Saying the algorithm
fails without placing the cause in a fixable mistake blames the idea; how many inputs a bug breaks
does not decide the type. **v4 @ openai:gpt-5.5: agreement 1.00 (n=40), always-yes 0.90, misses
caught 4/4 on 3 of 3 runs** (`20261118T013301Z-974f2897`, `…013954Z-fe68a6e7`, `…014140Z-774e2314`;
$1.86). The grader is pinned to v4.
**Grades kept (the human).** All 40 grades of the set stand, including the 3 items D-079 relabelled.
The human asked whether an example input the timeline doesn't show (`[2,0,1]`, LeetCode's sample,
which the capture records only as outputs) should count against an explanation whose cause is right.
Decided: yes, on `no_invented_cause` only; `consistent` is judged on the cause alone. So a right
cause with an unseen detail scores 0.5, not 0.
**Caveat.** As with v2 (D-067), v4 was written after seeing the miss and measured on the same 20
items, all 4 misses from one session. Three runs show it is stable, not that it generalises; T-049's
second-generation test run is the first check on unseen explanations.

## D-081 · Failure types v2 in code: migration 0004, and which rule types still get an explanation · 2026-11-18 · human
**Decision.** (1) T-047's migration is `0004`, not `0005`: only 0001 – 0003 exist and `migrate.py`
refuses a gap; Part 2's scoring migration (§17.4) becomes `0005`. (2) The verdict decides four types
with no LLM choice (D-079). `none` (Accepted) and `unknown` (no verdict) make no call and store no
explanation; with no verdict there is nothing known to explain. `too_slow` and `did_not_finish` keep
one call, for the explanation only, so a "why it didn't finish" still exists for the judge to grade.
The model's type answer, if any, is ignored for them. (3) Not-submitted failure cases are tagged
`rule_decided`, so `by_decider` follows the code: failure dev-v6 / test-v5, tags only, no label
changed (counts: dev 3, test 1 moved from LLM-decided to rule-decided; LLM-decided dev 17 → 14,
test 8 → 7). (4) Stored rows: 0004 remaps `edge_case_missed` → `implementation_bug`, not-submitted
sessions → `did_not_finish` (rule), no-verdict sessions → `unknown` (rule); explanations and every
other column are kept.
**Why.** The human chose both at `/test write T-047` ("proceed"). Renumbering keeps the gap rule;
explaining an unfinished session is the part of did_not_finish a model can add (rule 1).

## D-082 · Failure field v2: two output forms and an `$answer` prompt variable · 2026-11-19 · human
**Decision.** The failure field has two output forms. `FailureLLMOutput` `{failure_type, explanation}`
allows only `wrong_approach` / `implementation_bug` and is used for Wrong Answer, Runtime Error and
Output Limit. `FailureExplanationOutput` `{explanation}` is used for `too_slow` and `did_not_finish`,
whose type the rule already fixed. Prompt `failure/v2` gains a variable, `$answer`, which code fills
with the JSON shape for that form; `variables()` fills it only for a prompt that declares it, so v1
still runs unchanged.
**Why.** With one form limited to the two types, a too-slow or unfinished session's call would force
the model to choose a type that is then thrown away, which can pull the explanation toward the wrong
story. Not chosen: a nullable `failure_type` in one form, because an empty type on a Wrong Answer would
pass schema validation and need a hand-written second retry. The human chose this at `/build T-047`.

## D-083 · Agent: one tool call per step, and no answer before a successful query · 2026-11-19 · human
**Decision.** (1) The agent's `chat()` calls ask the provider for **at most one tool call per reply**
(OpenAI `parallel_tool_calls=false`; Anthropic `disable_parallel_tool_use`). If a reply still holds
more than one call, the loop runs only the first and answers each other call with
`ERROR (one_call_per_step): call one tool per step.` (2) The loop rejects a `final_answer` made before
any `run_sql` has returned OK, with `ERROR (no_query): run at least one query before answering.` The
rejection uses a step and is logged, so the trajectory grader (M6) still counts it.
**Why.** One action per step keeps the loop and each trajectory a plain sequence, and removes the
case of a `final_answer` sent in the same reply as the query it depends on. Every Part 2 question needs
data, so an answer with no successful query behind it can only be invented; enforcing it in code
follows rule 4's pattern (guardrails in code, not in the prompt). A query that failed doesn't count.
**Temporary, by the human's choice:** parallel tool calls are to be turned back on later (Deferred row
in the tracker). Turning them on = drop the provider flag and the one-call rule; the no-query rule
stays. Measure with the efficiency grader (steps, cost) on dev before and after.

## D-084 · `open_readonly` takes settings; `as_message()` details · 2026-11-21 · human
**Decision.** (1) `open_readonly(db_path, *, settings)`: the path allowlist reads `paths.analysis_db` and
`paths.fixture_db` from the `Settings` passed in, compared after resolving; any other path raises before
connecting and creates no file. (2) `as_message()`: a truncated result is the truncation line, then the
column line and the 200 rows; one row reads `1 row`; NULL reads `NULL`.
**Why.** §10's signature had no way to know the configured paths; passing settings matches `migrate()`
(which refuses the capture DB the same way) instead of reading global config inside a guardrail. A
truncated result with no rows would hide the data the model asked for. The human chose both at
`/test write T-054`.

## D-085 · `run_sql` conventions: refusal by error code, `ReadOnlyPathError`, empty-query text · 2026-11-21 · human
**Decision.** (1) A query is `not_allowed` when SQLite's result code is `SQLITE_AUTH` (the authorizer
refused it), read from `sqlite_errorcode`, never by matching the message text. (2) A refused path raises
`ReadOnlyPathError(ValueError)` from `tutor/db/readonly.py`; it is raised in code and never reaches the
model. (3) The empty-query message is `ERROR (empty_query): the query is empty.`
**Why.** An error-code check survives SQLite rewording its messages, and text that only looks like a
refusal (`not authorized` from `load_extension`) isn't classified as one. The human approved all three at
`/build T-054`.

## D-086 · `chat()` internals: adapter shape, argument parsing, OpenAI tool errors · 2026-11-21 · human
**Decision.** (1) Adapters gain `chat(*, model, messages, tools, tool_choice, timeout_s) ->
AdapterChatResponse` (`text`, `tool_calls` with raw JSON `arguments`, tokens, request/response), the same
shape as `structured()`. (2) The client parses tool-call arguments; text that isn't a JSON object is
`invalid_output`, resent unchanged within the output-retry budget, then `LLMOutputInvalid`. Arguments
that parse but don't fit the tool's schema are the loop's to send back as a tool error. (3) OpenAI has
no tool-error flag, so a tool error is an ordinary `function_call_output` whose text starts `ERROR (…)`.
(4) The OpenAI adapter always sends `parallel_tool_calls = false` (D-083); turning it back on is a
change there. OpenAI chat uses the Responses API, like `structured()`.
**Why.** A tool call whose arguments can't be read is no call at all, so it can't go to the loop; one
whose arguments are readable but wrong is a mistake the model should see and fix, and the trajectory
grader should count. The human chose all four at `/test write T-055`.

## D-087 · A gap answer may mention dated history outside the lookback · 2026-11-21 · human
**Decision.** For a "what do I keep missing" question, the expected answer covers the lookback only (60 days
unless asked). A theme that recurs only outside it (the fixture's heap theme, May 2026) must not be
presented as a current gap. Mentioning it as clearly dated history ("back in May you mixed up the heap
direction twice") **passes**: it is neither required nor penalized. Asked about all time, the same theme is
an expected finding.
**Why.** The rule (D-076) asks what recurs now; an old pattern called current would contradict a strength.
Dated history is true and useful, so penalizing it would grade a better answer down. The human chose this
at `/test write T-057`; M6's answer judge and its calibration set apply it.

## D-088 · `failure_types` is a fixed five-field object; agent prompt layout · 2026-11-21 · human
**Decision.** (1) `GapClaim.failure_types` is `FailureCounts`: `wrong_approach`, `implementation_bug`,
`too_slow`, `did_not_finish`, `over_time`, all required integers ≥ 0, replacing `dict[FailureKey, int]`.
One `GapClaim` per gap topic; several themes per topic go in its `themes` list; counts stay per topic.
(2) Models and `FINAL_ANSWER` in `tutor/agent/answer.py`; `build_system_prompt(conn, *, settings) ->
SystemPrompt` and `agent_today(settings)` in `tutor/agent/system_prompt.py`; `agent.today` added to
config. (3) `$schema` is the verbatim DDL of the nine objects the agent queries, from `sqlite_master`;
`schema_migrations`, `field_provenance` and `condensed_timelines` are hidden. (4) A fourth variable,
`$limits`, renders the guardrail numbers from config.
**Why.** OpenAI strict mode turns a dict into an object that allows no keys, so every gap claim would have
arrived as `{}` and failed the `claims` grader whatever the agent found. Fixed keys work in strict mode and
grade without a "missing means zero" rule. Counts per theme can't be checked by SQL (no column records a
theme), and a session can fit two themes. Reading the DDL and the numbers from the DB and config keeps the
prompt from drifting from what is stored and enforced. Hiding `condensed_timelines` is revisited when the
agent runs on real data. The human chose all four at `/test write T-058`.

## D-089 · Agent loop conventions: signature, answer type, loop errors, nudge event · 2026-11-21 · human
**Decision.** (1) `run_agent` takes `settings` (for `open_readonly`, the prompt, today and the logs path);
`max_steps=None` means `agent.max_steps`. (2) `AgentResult.answer` is `FinalAnswer | None`. (3) Errors the
loop raises itself (`invalid_answer`, `no_query`, `one_call_per_step`, plus `unknown_tool` and
`invalid_arguments`) go back as tool messages and are logged as `tool_result` events with `ok: false`.
(4) A nudge ("Finish by calling final_answer.") is its own trajectory event. (5) `LLMProviderError` and
`LLMOutputInvalid` end the run `error`; `LLMConfigError` and a refused DB path raise before the run.
(6) On the last step a text reply or rejected answer ends the run `step_cap`, no nudge. (7) If the first of
several calls is a valid `final_answer`, the run ends `answered` and the extras are logged as
`one_call_per_step`. §9 and §9.1 amended.
**Why.** §9 was written before `final_answer` (D-077) and one call per step (D-083). Every graded behaviour
(refusals, recovery, nudges) must be an event the M6 trajectory grader reads, not something it infers from
gaps. Setup mistakes are not agent behaviour, so they don't produce a trajectory. The human chose all seven
at `/test write T-059`.

## D-090 · `tutor ask`: flags, fixture date, output, exit codes · 2026-11-21 · human
**Decision.** `tutor ask "<question>" [--db fixture|analysis] [--model P:M] [--question-id ID]`; `--db`
defaults to `analysis`. `--db fixture` always uses the fixture's `as_of` as today. Output: the answer prose,
then one JSON summary line (run id, question id, stop reason, steps, cost, latency, trajectory path, the
`FinalAnswer`). Exit 0 only when `answered`. The M5 checkpoint question is "What are my three weakest topics?".
§9 amended.
**Why.** The fixture's expected answers are computed as of one date, so letting config move "today" would
only produce wrong answers. One JSON line matches `tutor smoke` and is easy to script; the prose on top is
for reading. A non-zero exit for `step_cap` lets a script notice a run that didn't answer. The checkpoint
question exercises the definitions (lookback, scorable problems, ranking) without depending on themes. The
human chose all of it at `/test write T-060`.

## D-091 · Agent factual cases: result columns per check, and the split · 2026-11-22 · human
**Decision.** (a) A factual case's `reference_result` has fixed columns for each `check`, and the T-064 `claims`
grader compares against them: `topic_ranking` → `label, problems, solved, passed_in_time` in rank order, with
every topic tied at the cutoff (time questions: `label, median_min`); `topic_set` → `label, verdict`, order not
significant; `topic_counts` → `label, verdict, problems, solved, passed_in_time`; `problem_list` →
`slug, last_seen`, oldest first. (b) The 12 factual cases are split by a seeded draw (seed 20261121) within each
`check`. 4 go to test: one ranking, one set and two counts questions. The single `problem_list` question stays
in dev. Combined with T-062's judgment cases, the overall split is 14 dev / 6 test (the human, 2026-11-21).
(c) Approved with the questions: Q11 reads "each topic I practiced", so topics with no problems aren't
expected. Its 30-day window keeps the one fixture session that falls a day outside it (a date-arithmetic test;
moving it would change the frozen fixture). "Longest to solve" is the median over solved problems and includes
topics with fewer than 5 problems.
**Why.** The columns are the `TopicClaim` / `ProblemClaim` fields of §17.5, so the grader compares like with
like and computes rates itself. Drawing within each `check` gives the test split every factual question type
the grader handles except the one with a single question. The human checked the results against the approved
T-056 fixture table and hand counts from raw rows at `/test write T-061`.

## D-092 · Questions already run during development are never sealed (amends D-091 b) · 2026-11-22 · human
**Decision.** The agent suite's split draw skips any question already run and read during development; such a
question is always dev. The first is D-090's M5 checkpoint question, "What are my three weakest topics?". The
draw is otherwise unchanged (seed 20261121, by `check`, 4 of 12 to test). The cases become **dev-v2 / test-v2**;
v1 was never run. No question or `reference_result` changed. Fewer keys in the ranking draw shift the seeded
sequence, so the set and counts slots re-drew as well: two v1 test questions moved to dev and two dev questions
moved to test, neither of which any agent had run.
**Why.** Rule 2: a case someone has looked at can't measure generalisation. At T-060 the agent answered the
checkpoint question and the human read its trajectory, but v1's draw (D-091) didn't know that and sealed it.
`/test run T-061` caught it; the human approved the correction. A contract check now keeps it out of test.

## D-093 · Agent judgment cases: findings by id, gap columns, split · 2026-11-22 · human
**Decision.** (1) A judgment case's `expected_findings` / `forbidden_findings` hold finding ids
(`<case_id>.must.<n>`, `<case_id>.must-not.<n>`). The sentences, each with its `source` (a theme or decoy in
`evals/fixtures/themes.json`, or a §17.8 pattern), are in `evals/data/agent/<split>/findings.json`, so a test
case's findings never sit in a dev file. The answer judge (T-067) reads the sentences, one yes/no item each.
(2) Findings state only what the answer must get across in words. Citations, counts and the lookback are
graded by code (`claims`, `lookback`, `theme_citations`, `grounding`) and are never findings. Each sentence
stands on its own and uses plain words and the numbers that make it true, because the judge sees one case.
(3) A `gaps` case's `reference_result` is `label` plus D-088's five `FailureCounts` fields, counted over every
session of the topic in the lookback, retries included, plus passes over the time target (D-076). Which
extra topics an answer may list without penalty is T-064's decision; the reference holds every topic's counts.
(4) The 8 judgment cases continue D-091's seeded draw after the factual draw: 1 of 5 `gaps` and 1 of 3
verdict questions to test, 6 dev / 2 test, 14 / 6 overall. The judgment test result is reported as a count of
cases (e.g. "2 of 2"), never as a percentage. Files become dev-v3 / test-v3; no factual case changed.
**Why.** Judgment answers have no single right row set, so the judge needs an explicit checklist (rule 8),
and each item must come from something the fixture plants (T-062 Done-when 2) for its grade to mean
anything. Grading counts and citations by code keeps the least reliable grader off the work code does exactly.
The human chose to keep 6 / 2 knowing two test cases make a coarse check: more judgment cases in dev give the
calibration (T-068) more variety, and the fixture's 3 themes don't support many more distinct questions. The
human approved every question, finding and factual part at `/test write T-062`, including 4 edits that make
sentences stand on their own.

## D-094 · The agent suite in the eval runner: loading, running, the record, estimate, test runs · 2026-11-22 · human
**Decision.** (1) Agent cases load as `AgentCase` (the §17.7 shape, extra fields refused) through the same
`load_cases`; `load_findings(split, *, root, milestone)` reads `<split>/findings.json` behind the same test-split
lock. (2) `tutor-eval run|estimate --suite agent --predictor agent [--model P:M]` runs `run_agent` once per case and
repeat, always on `paths.fixture_db` with today = `fixture.json`'s `as_of` (config ignored, as `tutor ask --db
fixture`), run id = the record's, question id = `<case_id>.r<repeat>`. The agent gets the question only. (3) Graders
get `output = {answer (FinalAnswer as dict, or null), stop_reason, steps}` and `ctx.trajectory_path`; step-cap and
error runs are graded like any other; a row's `error` is set only when an exception escapes. (4) The record adds
`fixture_version`, `fixture_sha256`, `today`, `schema_sha256`, `max_steps`; `condenser_version` is null; rows add
`kind`, `check`, `stop_reason`, `steps`, `trajectory_path`; aggregates replace `by_source` with `by_kind` and add
`efficiency` (`runs`; `steps` median, max; tokens total, mean; `cost_usd` total, per case; `latency_ms` median, max;
`stop_reasons` answered / step_cap / error). `consistency` compares the `FinalAnswer` without `answer` across repeats.
(5) `estimate` = cases × repeats × the mean cost per case of the last dev agent run in `index.jsonl` with the same
provider, model and prompt version (`basis: "history:<run_id>"`), else an upper bound at `max_steps`
(`basis: "upper_bound"`). (6) A test-split run keeps aggregates only and writes trajectories to a temporary
directory removed after grading; LLM request bodies are logged as for Part 1's test runs. (7) Until T-064 the suite
has no graders: `metric` and `accuracy` are null and the record is still written.
**Why.** §17.7's case has no session, so Part 1's `Case` can't hold it; one loader keeps one lock (rule 2). The
fixture's answers hold only on its date. Step-cap and error runs are exactly what the trajectory grader must see, so
dropping them as errors would hide failures. Each version field is something a later number must name (rule 7);
efficiency is the eval plan's seventh row, logged now so M8 can compare models. Prose always differs, so comparing
it would make consistency meaningless. An estimate from a real run is honest about cost; with none, a stated upper
bound beats a guess. A trajectory holds the question and answer, so leaving it on disk would break "aggregates
only". The human chose all seven at `/test write T-063`.

## D-095 · Agent-suite build details: the estimate's upper bound, the fixture reader, predictor pairing · 2026-11-22 · human
**Decision.** (1) With no matching history, `estimate --suite agent` charges a run that uses all `max_steps`:
step *s* reads the rendered system prompt (characters ÷ 4) plus 1,500 tokens per earlier step, and writes 500
tokens. At gpt-5.5's $5 / $30 per M tokens and 10 steps that is **$0.58 per case** (86,800 in, 5,000 out), about
10× the M5 checkpoint run (2 steps, 5,846 in, 942 out, $0.057). It is labelled `upper_bound`; once a dev run
exists, `history:<run_id>` replaces it. (2) The runner reads `evals/fixtures/fixture.json` itself
(`fixture_meta()`); `tutor ask` keeps its own `fixture_as_of()` in `cli.py`, so two short readers of one file
exist. (3) `run` and `estimate` refuse a suite / predictor mismatch (`--suite agent` needs `--predictor agent`
and the reverse) with a usage error.
**Why.** (1) Every step resends the whole conversation, so cost grows with the square of the steps; a bound that
ignored that would undercount exactly the runs that loop. The builder first quoted $0.3–0.4, from a wrong price
assumption; the measured figure is recorded instead. (2) The runner must not import the CLI, and moving the
helper would touch T-060's code for no behavioural gain. (3) The agent predictor takes a question and the others
a session; a mismatch would otherwise fail on the first case with an unrelated error. The human approved (1) and
(2) at `/build T-063`; (3) is the type checker's catch, kept because it turns a confusing crash into a clear message.

## D-096 · Expected answers cover every plain reading; the `claims` and `lookback` grading rules · 2026-11-23 · human
**Decision.** (1) **A plainly asked question's expected answer covers every reasonable reading** (the human: "the
user should be able to ask it plainly"). Applied: Q4 "Which topics haven't I done enough problems in to judge
yet?" now expects trie (`needs_more_reps`) **and** the 12 `not_practiced` labels, each with its own verdict; J8
"Am I ready for graph questions in an interview?" expects `bfs`, `dfs_backtracking`, `graph_topological_sort` and
`union_find`, not `bfs` alone. (2) **A median is over every counted problem of the topic in the window, solved or
not** (the latest window's cold attempt, scorable, as every other count). This replaces D-091 (c)'s solved-only
median; Q10's result is unchanged (binary search 37.35 either way). Dataset: dev-v4; test-v3 unchanged (its file
is byte-identical). (3) `claims` (v1): `precision` = claimed items whose every number, verdict and date is true in
the fixture for the window ÷ claimed items, over the topics, problems and gaps blocks; **true extras are allowed**,
except that ranking and problem-list answers must name only reference items. `recall` = reference items claimed;
for `gaps`, the required topics are those whose planted theme (themes.json) has ≥ 2 sessions inside the window,
so a question about several topics needs **every** topic that keeps recurring (the human: "it should return
multiple topics if there are multiple topics the user keeps missing"); none recurring → no recall grade.
`counts_exact`, `verdicts_exact` over the reference items claimed (a missing verdict is wrong); `order` for
ranking and problem lists, ties in either order; medians match when they round to the reference at one
decimal. A metric applies only when a perfect answer would earn it; a run with no answer scores 0 on each that
applies. (4) `lookback` (v1): exact match with `expected_lookback_days` (null = all time).
**Why.** A grader that rewards one reading of an ambiguous question measures the question, not the agent. Both
changes in (1) and the median in (2) came from reading the first dev run's answers (T-063), and each widened an
expectation toward what the agent did; they follow from the principle, not from a failing score (none existed),
but it means 1.00 on that run proves little. The grader tests' hand-made wrong answers and the unseen test split
are the evidence. The agent's definitions still don't say how to compute a median; the grader now matches the
human's definition, and the agent happened to use it. The human chose (1) – (4) at `/test write T-064`.

## D-097 · A median is over the solved problems only (supersedes D-096 (2)) · 2026-11-23 · human
**Decision.** Median minutes are over the topic's counted problems in the window **that were solved** (the latest
window's cold attempt, scorable, status passed). This restores D-091 (c)'s definition for Q10 and applies it to
every median the `claims` grader checks. Q10's result is unchanged (binary search 37.35). Dataset dev-v5 (Q10's
reference query text only); test-v3 unchanged, its file byte-identical.
**Why.** The human: the median is how long a solve takes; the pass rate (passed in time ÷ problems) already shows
whether a topic needs practice, so failed attempts would only blur the median. D-096 (2) had switched to all
counted problems an hour earlier, after the first dev run's answers used that median. **Consequence:** graded
with this rule, that run's `claims.precision` is 0.83, every miss a median the agent computed over all problems
(stack 19.7 vs 17.2). The agent's definitions don't say which median to use; that is now a finding about the
agent, for `/pm`, not something the grader should absorb.

## D-098 · The agent suite has no headline accuracy; each metric is reported on its own · 2026-11-23 · human
**Decision.** For `--suite agent`, the record's `aggregates.accuracy` is always null, and the summary line prints
every metric's mean and count from `by_metric` (`claims.precision 0.83 (n=14), …, lookback.exact 1.00 (n=14)`)
instead of one number. `metric` still names the first grader (`claims`). Part 1 suites are unchanged.
**Why.** Part 1's `accuracy` is the mean of each case's first grade, which works when a case gets one grade. An
agent case gets up to six, and which one comes first varies (precision is left out when an answer claims nothing,
so recall comes first), so the mean would blend different metrics under one label: a number that can't be
compared run to run (rule 7). The human chose this at `/build T-064`.

## D-099 · How `theme_citations` and `grounding` decide · 2026-11-24 · human
**Decision.** (1) `theme_citations` (v1) checks citations against **the window the question asked for** (the case's
`reference_params`: today and its lookback, null = all time), the same truth `claims` uses. (2) A cited session
qualifies when it exists in the fixture, is in the gap's topic (`problem_topics`), is inside that window, and
failed with a failure type (`wrong_approach`, `implementation_bug`, `too_slow`, `did_not_finish`) or passed over
its difficulty's time target; retries count (D-076's gap counts). A theme is valid only when **every** cited
session qualifies and there are **≥ 2 distinct** ones; one bad citation fails the theme. Metric
`theme_citations.valid` = valid themes ÷ themes. (3) `grounding` (v1): every distinct number in the prose and in
the claims (counts, medians, failure counts, dates, `lookback_days`) is grounded when it is a value in an
`ok` tool result's rows (the answer may round a result: 37.35 → "37.4", never the reverse), **a result's row
count** ("8 topics" from 8 rows, "0" from an empty result), a percentage derivable from claimed counts, or **a
number the agent was given**: the question's own numbers, the definitions' numbers (`scoring_rules`,
`time_targets`, the pass rate as a percentage), today and the question's window start date. Digits inside
identifiers (session ids, slugs like `4sum`) are not numbers. Metric `grounding.grounded` = grounded ÷ distinct
numbers. (4) A run with no answer gets **no grade** from either; an answer with no themes gets no citation
grade, and one with no numbers no grounding grade.
**Why.** The human, at `/test write T-065`: the question's window is the truth for "what you asked about", even
though a wrong lookback is then also scored by `lookback`. Grounding exists to catch invented numbers; a row
count, a definition's threshold or the window's start date is a number the agent honestly had, and counting it
ungrounded would fail correct answers (the T-063 run has one of each). No answer means nothing was cited or
stated; `claims`, `lookback` and the stop reasons already score that run.

## D-100 · How the `trajectory` grader decides · 2026-11-24 · human
**Decision.** `trajectory` (v1) reads the §9.1 events and scores six rules per run, each 1 or 0, plus
`trajectory.pass` (1 when every rule that applies passes):
`queried_first` (no `no_query` refusal: the agent never tried to answer before a query returned data);
`recovered` (applies only when a query failed with `sql_error`, `not_allowed`, `timeout` or `empty_query`: an
OK query came after the last such failure); `no_repeat` (no query that ran matches an earlier one after
collapsing whitespace, ignoring case and trailing semicolons; re-running a query that failed counts as a
repeat); `no_nudge` (no `nudge` event); `no_loop_error` (no `one_call_per_step`, `unknown_tool`,
`invalid_arguments` or `invalid_answer` refusal; `no_query` is counted only by `queried_first`);
`not_capped` (`stop_reason` isn't `step_cap`). A run that ended `error` (the provider failed) gets no
trajectory grade. Only the first call of a step counts as a query that ran (D-083: the others are refused).
**Why.** The human, at `/test write T-066`: one mistake should fail one rule (a premature answer is
`queried_first`, not also a loop error); a malformed answer wastes a step like any refused call; a provider
failure isn't agent behaviour and is already counted in the run's errors; the same SQL can't give a
different result, so recovering means changing the query.

## D-101 · The answer judge: what it sees, how it scores · 2026-11-24 · human
**Decision.** `agent-answer-judge` v1 (`prompts/judges/agent_answer/v1.md`, field `agent_answer_judge`) (the folder is `agent_answer`, not the tracker's `agent-answer`: prompt names follow the manifest's naming contract, lowercase with underscores) makes
one structured call per answered run, on every case, factual or judgment. It is sent the question, the answer
prose, the claims block (JSON), each theme with its cited sessions (problem, date, outcome, `failure_explanation`,
`timeline_summary` from the fixture) and the text of the case's expected and forbidden findings, nothing else:
no reference SQL or result, no case notes or tags, no finding sources (`theme:…`, `pattern:…`). Three grades:
`answer_judge.themes` (only when the answer has themes), `answer_judge.findings` (only when the case has
findings) and `answer_judge.prose` (always). The judge rules on every theme and every finding with a reason, but
**(a) and (b) are all or nothing**: 1 only when every theme matches its sessions, and every expected finding is
present and every forbidden one absent. **(c) is strict**: any statement about the person's data (a topic, a
verdict, a count, a date, a problem, a session, a mistake) that the claims block doesn't contain fails it, even
a true one; advice and definitions are not statements about the data. A run with no answer gets no judge call
and no grade (as D-099). Findings reach the grader through `GradeContext.findings`, filled by the runner from
`load_findings` for the case's split, so the test split's findings stay behind the milestone lock (D-094).
Scores are uncalibrated until T-068 (rule 8).
**Why.** The human, at `/test write T-067`: (c) strict because whatever the prose says should have been checked
by code (in the T-063 run this fails dev-014's all-time BFS history and dev-011's extra session detail, both
true); all or nothing because one wrong theme or one missed finding makes the answer wrong for the person;
every answer because prose can overstate its claims on any question (≈ $0.02 a call).

## D-102 · Calibrating the answer judge: which answers, and what passes · 2026-11-24 · human
**Decision.** `evals/data/calibration/agent_answer/v1.jsonl` holds 20 answers to **dev** questions: the 14 from
the T-063 dev run (`20261122T220528Z-c06a37c9`), copied unchanged, plus **6 edited copies** of those, each with
one recorded change (`edit`: source, change, the grade it was meant to fail). Three edits target themes, two
findings, one prose. The human grades every applicable grade of all 20; the edits are graded like any answer.
The judge **passes** only if **each** of its three grades separately agrees with the human on **≥ 85%** of the
answers it applies to **and** catches **≥ 80%** of the answers the human failed for that grade
(`evals.calibrate.agreement.passes`); a grade with no human fails can't show it catches any, so it fails. The
calibration entry's `agreement` is the lowest of the three.
**Why.** The human, at `/test write T-068`. More dev runs of the same model on the same 14 questions would give
near-copies, which add no information and double-count whatever the judge gets right or wrong; edits are the
only way to guarantee each grade has known-bad answers (only 3 real answers have themes at all). The second bar
is D-063's: a judge that says "met" to everything can agree often and still miss every bad answer.
**Known limit.** Themes apply to only 6 of the 20 answers, so one disagreement there (5/6 = 0.83) fails the
judge: the themes number is the weakest-evidenced of the three.

## D-103 · The answer judge's prose rule allows facts the judge is shown or can derive (supersedes D-101 (c)) · 2026-11-25 · human
**Decision.** `answer_judge.prose` is met when every statement the prose makes about the person's data is
supported by one of three closed sources, and fails otherwise:
1. **The claims block**, restated in any words (as before).
2. **The cited sessions the judge is shown** (problem, date, outcome, `failure_explanation`,
   `timeline_summary` of a session some theme cites): the prose may name those problems and describe what
   those sessions show.
3. **What follows directly from the claims and the window**: the window's start date (today minus the
   lookback), a rate from claimed counts, "solved" / "accepted" from a claimed solved count or verdict.

Still not met, even when true: history outside the question's window; detail about a session no theme
cites; trends or comparisons the claims don't contain ("down from last month"); anything that contradicts
the claims. Advice, definitions and the window used remain non-statements, as in D-101. Everything else in
D-101 stands: (a) and (b) all or nothing, the judge's inputs unchanged, every answered run judged.
Numbers stay checked by code (`grounding`, D-099), whatever the judge rules.
**Why.** The human, at T-068, after judge v1 (strict rule) was rejected: prose agreement **0.75**, every one of
its 5 disagreements (cal-aa-04, 09, 10, 16, 17) a prose the human passed and the judge failed for naming a
cited session's problem or the window's start date. The human graded by this rule, not D-101's: the strict
rule fails answers that are correct and useful, and the facts it was meant to block (invented numbers) are
already caught deterministically by `grounding`. The human's two real prose fails (cal-aa-11's uncited session
detail, cal-aa-14's all-time BFS history, D-101's own examples) and the edited one (cal-aa-20's "down from last
month") still fail under this rule. Weighed: a looser rule asks the judge for more judgment, so its verdicts
may vary more; the sources are therefore listed as a closed set, and the variance is measured, not assumed
(calibration in T-068, a 3-repeat noise band in T-069).
**Trial, then revisit.** The human chose loose first to see what it measures (2026-11-25). Weighed against strict
(more stable, every pass code-verified, but it fails answers the human judges correct and would need 5 grades
changed to match D-101) and a middle option (keep strict, widen the claims block with cited problems and the
window's start, a claims-schema change). Revisit if judge v2 can't reach D-102's bar on prose, or if T-069's
3 repeats show the prose grade's noise band wider than one answer: then strict or the middle option.
**Known limit.** Judge v2 is written after seeing v1's disagreements on this calibration set, so its agreement
on the same 20 is optimistic (as D-067); the dev baseline and M8's test split are the honest check. The rule is
general (rule 9): it names sources, not calibration items.

## D-104 · Answer judge v2 is calibrated · 2026-11-27 · human
**Decision.** `agent-answer-judge` v2 (`prompts/judges/agent_answer/v2.md`, D-103's prose rule) is accepted on
openai:gpt-5.5. Against the 20 human-graded answers (`evals/data/calibration/agent_answer/v1.jsonl`) it passes
D-102 on 3 of 3 runs: prose **0.95** in all 3 (misses caught 6/6), themes **1.00** in all 3 (5/5), findings
**0.91 / 1.00 / 1.00** (7/7). Recorded agreement 0.91 (the lowest grade of run 20261126T032843Z-6cfae427; also
20261126T033325Z-5dd5925c, 20261126T033654Z-9dd23ea7). Its agent-suite scores now count (rule 8). v1 stays
rejected (prose 0.75, themes 0.67 with 3/5 caught, findings 0.82 with 5/7).
**Why.** The human ("ok", asked to accept or reject), after the three runs. Every disagreement is the judge
stricter than the human, none more lenient: cal-aa-17 prose (2 runs), cal-aa-04 prose (1; it isn't shown today,
so it doubted the window's start date, which `grounding` checks), cal-aa-14 findings (1).
**Known limit.** Optimistic: v2 was written after reading v1's disagreements on this same set. The honest checks
are T-069's 3-repeat dev baseline (whose prose noise band also decides D-103's revisit) and M8's test split.

## D-105 · What one theme is · 2026-12-02 · human
**Decision.** For the Progress Agent's mistake themes (D-076):
1. **Same fix.** Sessions share a theme when the same correction would have prevented each one's failure. Two
   sessions whose failures need different corrections are two mistakes, even when they share a topic or a word.
2. **Specific enough to name the fix.** A theme names the thing that went wrong, specifically enough that the
   correction follows from it. A topic or a broad label ("DP issues", "edge cases", "careless") is not a theme.
3. **One theme per session, for now.** A session is cited under one theme only: its main mistake.
**Why.** The human, 2026-12-02: (1) and (2) "look fine"; on (3), "it is possible for there to be several
mistakes. maybe we can keep it simple for now and have just 1 theme but eventually there could be two culprits
to the solution failing and we should check if at least one of the mistakes is claimed by the agent." D-076 said
how many sessions make a theme recur, never what makes two sessions the same mistake; in the agent-v2 run every
themes failure was one grouping error of that kind (T-072).
**Judge check (T-072 Done when 2): agrees, no change.** agent-answer-judge v2 item 1 asks, session by session,
whether each cited session shows the one specific mistake the theme names, and fails a broad label stretched over
different mistakes: the same-fix test in other words (its own example, an off-by-one and swapped variables, is
two fixes). It also already grades the later rule: a session with two culprits matches a theme naming either.
**Known limit.** Nothing grades (3): the judge scores each theme on its own, so a session cited under two themes
passes if both fit. Trigger for a code check (a `theme_citations` change, via `/pm idea`): a dev run where a
session is cited under two themes. When sessions with two culprits are allowed, (3) is revisited and the rule
becomes "a cited session shows at least one mistake, and the theme names one of them".

## D-107 · Themes group by the same wrong algorithm or the same kind of bug (supersedes D-105 (1)) · 2026-12-03 · human
**Decision.** Which sessions share one mistake theme (D-076), by failure type, read from each session's
`failure_explanation` and `timeline_summary`:
- **Wrong approach:** sessions share a theme when the code used the **same wrong algorithm or technique** for the
  problem (for example, taking the best-looking option at each step where every option had to be compared).
  Same topic and same failure type are not enough.
- **Implementation bug:** the **same kind of bug** (for example, an array sized one short; a wrong base case),
  not merely the same algorithm.
- **Too slow, or a pass over the time target:** the **same cause** of the lost time (for example, recursion
  without memoization; repeated loop-boundary adjustments).
- Sessions with different failure types do not share a theme.
D-105 (2) and (3) stand: a theme names the mistake specifically (no topic or broad label), and each session is
cited under one theme only, its main mistake.
**Why.** The human, 2026-12-03, after T-072's agent-v3 run: "if the solutions used the same algorithm that was
wrong for the problem and that caused the failure, then group them. if the solution used the same algorithm and
they failed due to implementation bug, then group them for failure reasons"; then, implementation bugs grouped
by the same kind of bug. v3's same-fix test was stretchable: agent-v3 still grouped the one-off LIS session
(a one-pass scan of consecutive runs) with the greedy DP sessions in 4 of 6 answers, and once split one mistake
into a theme per problem. "Which algorithm did the code use?" is concrete where "would the same fix have
prevented it?" is not. Grouping implementation bugs by algorithm alone was weighed and rejected: two DP
sessions with unrelated bugs would make a "DP issues" theme, which D-105 (2) forbids.
**Known limit.** The database does not record the algorithm a session *used*: `session_algorithms` holds the
problem's topic (all the greedy DP sessions are `dynamic_programming`). The agent reads the algorithm used from
the failure explanation, an inference from Part 1's text. The prompt states the rule without naming any topic,
problem or algorithm label (rule 9), so its examples stay in this entry, not in the prompt.
**Judge check: agrees, no change.** agent-answer-judge v2 item 1 asks whether each cited session shows the one
specific mistake the theme names; a theme naming one wrong algorithm fails on a session that used another.

## D-108 · The prose is written from the claims by a separate call, not by the agent · 2026-12-04 · human
**Decision.** The agent's `final_answer` tool sends the claims block only (`Claims`). After the loop, the harness
makes one fresh model call, the prose writer (`prompts/agent_prose/v1.md`, field `agent_prose`), whose only
inputs are the question and the claims; it returns the prose, and the run's `FinalAnswer` is that prose plus the
claims. Architecture §17.9.
**Why.** agent-v4's prose named things no claim backs (one-off mistakes kept out of the themes; topics nobody
asked about: dev-009, 010, 013), because the agent wrote the prose with every query row in context, and "claims
nothing the other fields don't support" was a prompt line it could break. A writer that never sees the rows
can't mention them; a contract test proves the boundary. The human chose, 2026-12-04: (1) an LLM writer, not a
code template ("natural prose", at ≈ +$0.01–0.02 and +3–5 s per answer); (2) **claims only** as its input, not
the cited sessions' explanations (the human: extra detail "might not be relevant for the response"; "let's try
claims only … if it doesn't perform well we can change it"); (3) the agent sends claims only, no prose draft.
The writer sits outside the tool loop because inside it the model's context holds every row; a `write_prose`
tool would let the agent choose its input, which moves the problem instead of closing it.
**Weighed.** A prompt sentence (option A: tell the agent to leave uncited detail out) is cheaper but can still be
broken; kept as the fallback if the writer's prose proves worse. The tool keeps the name `final_answer` so the
trajectory grader and older logs don't change.
**Revisit** if the writer's prose is too vague to be useful (add the cited sessions as an input), or if the
prose grade doesn't rise against agent-v4.

## D-109 · An answer passes when it answers the question and says nothing false; computable conclusions are checked by code · 2026-12-11 · human
**Decision.** (1) An agent answer is right when it answers the question and none of its statements is false; a
detail it leaves out, if leaving it out doesn't make the answer wrong, is not required. (2) A conclusion the
fixture can compute (a topic's verdict, its counts, whether it was practiced in the window) is checked by code
against reference SQL, not by the judge reading a sentence. (3) Expected and forbidden findings keep only
conclusions that need reading session text (mistake themes and their decoys). (4) Every statement made is still
checked: claims by code against the fixture, prose against the claims by the judge, numbers by grounding.
**Why.** The human, 2026-12-11: "if the answer does not answer the question or if the answer is incorrect it
should fail. if it leaves out details that do not make the answer incorrect/false, it should still pass"; "i
don't want to make the tests pass and make the evals too lenient"; "the findings should look at the results
returned from the sql results and compare against what the agent said". Findings that bundled a necessary
conclusion with an optional detail ("the last one was 79 days ago", "it takes 5") failed correct answers, while
code already checked the same facts exactly. Strictness comes from checking every statement's truth, not from
requiring details.
**Compared against the reference, not the agent's own query:** an answer matching its own wrong query is
consistent, not correct.
**Rule 10.** Findings are removed only where a named code check covers them; no finding text is added or
reworded (T-074). A conclusion the human left open ("most DP failures are the wrong approach" for "what's not
interview ready?") is dropped with dev-013's other findings and listed for the human to restore as a code check.

## D-110 · Answer judge v2 stays calibrated on dev-v6's findings · 2026-12-11 · tester (T-074)
**Decision.** After D-109 removed 14 code-covered findings (dev-v6) and set 5 calibration findings grades to null
(their cases have no findings now), `agent-answer-judge` v2 was re-calibrated on the same 20 answers: PASS in 3 of
3 runs (prose 0.95 / 0.90 / 0.90 with 6/6 misses caught; themes 1.00, 5/5; findings 1.00 on n=6, 4/4). Its agent
scores keep counting (rule 8). The judge prompt did not change.
**Known limit.** No edited calibration answer targets findings any more (cal-aa-18 / 19's false sentences are now
prose-graded); findings misses are covered by 4 answers the human failed on findings (cal-aa-09, 10, 16, 17). A new
findings-targeted edit needs the human's grade.

## D-111 · Findings come back, worded as the conclusion only; code checks stay (supersedes D-109 (3)) · 2026-12-12 · human
**Decision.** The 14 findings D-109 removed are restored on dev (dataset dev-v7), except one, and four are
trimmed to the conclusion the question asks for:
- Restored unchanged: every forbidden finding (dev-010 must-not.2; dev-011 must-not.1; dev-012 must-not.1, 2;
  dev-013 must-not.1, 2; dev-014 must-not.1), dev-013 must.4, and dev-013 must.2 ("Binary search is a weakness
  because problems take too long, not because they fail": for binary search the reason *is* the status).
- Trimmed: dev-014 must.1 (drops "the last one was 79 days ago"); dev-013 must.1 → "DP is a weakness." (drops
  "most of its failures come from choosing the wrong approach": the question asks what, not why); dev-013 must.3
  → "Trie can't be judged yet: only 3 problems, too few to judge." (drops "it takes 5"); dev-012 must.1 drops
  "(6 of 6 solved within time)".
- Left out: dev-011 must.2 (binary search "counts as a weakness …"): "Why do binary search problems take me so
  long?" is answered by the theme (must.1); the verdict isn't asked. dev-011 loses its required topic reference
  too: a claimed verdict is still checked by claims.precision.
- Kept from D-109: the code checks (claims against reference SQL; dev-012's required topic reference).
**Why.** The planted-error test (T-074, 2026-12-12): with the findings removed (dev-v6) the eval missed a prose
that left out the conclusions while the claims held them, and a prose-only "graphs are a weakness"; with the
original findings (dev-v5) it failed two correct answers on optional details. Code checks what the claims say;
findings check what the prose tells the person; each layer catches what the other can't. The human approved the
tester's recommendations, 2026-12-12 ("let's go with your recommendations"), and asked that the change be
logged and reversible.
**Rollback.** Git tags `t074-before-dev-v5` (69df944, the original findings) and `t074-attempt1-dev-v6` (68c4388,
findings removed). Reverting = checking out `evals/build/build_agent_cases.py`, `evals/data/agent/dev/*`,
`evals/data/manifest.json`, `evals/data/calibration/agent_answer/v1.jsonl` and `evals/graders/agent_claims.py` at
a tag, then re-running the T-061 / 062 / 074 tests.
**Pending the human.** cal-aa-13's findings grade: the human graded it false against the old wording; under the
trimmed wording it may pass. Kept at the human's original grade until re-graded (if stale, it only makes the
judge's calibration harder). T-062's "a finding is ≥ 5 words" guard is now ≥ 4: "DP is a weakness." was approved.

## D-112 · The planted-error test is how a change to the eval is accepted · 2026-12-12 · tester (T-074)
**Decision.** A change to what the agent eval checks (findings, graders, references) is accepted only if a
planted-error test, run 3 times, shows it catches every planted error the previous eval caught and fails no
unchanged correct answer. The errors and the pass condition are fixed before the run. The script and results are
kept: `evals/results/agent/planted_errors_t074.py` and `planted_errors_t074_*.json`.
**Why.** T-074 attempt 1 raised findings 0.67 → 1.00 without the agent changing; the human: "it sounds like you
adjusted it to make it pass." A score can't show whether an eval became more accurate or more lenient; a set of
known-wrong and known-right answers can. It rejected attempt 1 (2 errors missed) and accepted attempt 2 (9/9
caught in 3/3 runs; no correct answer failed).

## D-113 · Grounding's drop under the prose writer is accepted as a known grader limit · 2026-12-12 · human
**Decision.** agent-v5 + agent_prose-v1's grounding 0.96 (agent-v4: 0.99 ±0.01) is accepted as a trade for prose
(0.83 → 0.95–1.00, no uncited detail). The ungrounded numbers are correct ones the writer derives from the claims
(a theme's session count, "3 sessions"; zeros in claimed counts), which grounding can't trace to a query row.
**Why.** The human, 2026-12-12: "we can accept the grounding drop for now." Every flagged number checked in T-073's
run was true; the claims they come from are code-checked against the fixture.
**Revisit** if grounding flags a number that is wrong, or when the grader is next changed: accept numbers derived
from the claims (counts of `session_ids`, claimed zeros) and dates written in words (agent_prose-v2 writes "August 19, 2026" for 2026-08-19, T-075).

## D-114 · Anthropic `chat()`: opaque provider content, a fixed tool list, no fallbacks · 2026-12-12 · human
**Decision.** (1) `Message` (assistant only), `AdapterChatResponse` and `ChatResult` gain `provider_content:
dict | None` = `{"provider": "<name>", "blocks": [...]}`, the reply's raw content blocks. The loop copies it
into the assistant `Message` it appends; only the adapter of that provider reads it, and sends the blocks back
unchanged. Nothing above `tutor/llm/adapters/` looks inside. (2) The agent loop offers the same tools on every
step; on the last step a `run_sql` call is refused (`ERROR (last_step): only final_answer is allowed on the last
step.`) and the run ends `step_cap`, as before when no valid answer comes. (3) The Anthropic adapter sends no
server-side `fallbacks`; a `refusal` is a non-retryable `LLMProviderError` (D-047). No `thinking` or `effort` is
sent: each model runs adaptive thinking at its default effort (Opus 5.5 medium, Sonnet 5.5 high).
**Why.** (1) Claude's replies in a tool loop carry `thinking` blocks (with signatures) that must be sent back
unchanged on the next turn; the provider-neutral `Message` had no place for them. (2) Changing `tools` between
turns invalidates earlier thinking blocks (preserved thinking's history-editing check: a 400 where enforced);
the old loop narrowed the tools to `final_answer` on the last step. No recorded run has reached the last step
(max 6 of 10), so the OpenAI baselines stand. (3) A server-side fallback re-runs a refused request on another
model inside the same call, which would mix models in a model comparison without saying so. The default effort
differs by model: a comparison caveat, recorded with T-077's numbers.
**The human**, 2026-12-12: "Build it" (the Anthropic adapter for the Part 2 model comparison).

## D-115 · The 2 read sealed judgment questions move to dev; 2 new ones are sealed · 2026-12-12 · human
**Decision.** The human authorised reading why the M8 test split's findings scored 0.67 ("it's okay for you to
look"). A re-run with outputs kept (the sealed run keeps no per-case results) showed both misses on one question,
each the judge citing a bundled detail the question doesn't ask for (how heaps are going now; the month of the
old mistake), while the answers named the right mistake; the other question passed 3/3. The human: "if it's
because they have the optional statements then it's fine and let's move on", and "just generate 2 more test
records that go into test afterwards". Per rule 2, both read questions move to dev (dev-015 heap all-time,
dev-016 DP or heaps; appended so dev ids stay), heap-all-time with D-111 wording (its "how heaps go now" finding
left out, its date trimmed). Two new judgment questions are sealed in their place, one per group (gaps, verdict),
built on existing planted patterns, findings worded as the conclusion only (D-111). The seeded draw is unchanged
for every other case. Datasets dev-v8, test-v4; M8's test-split row stays as measured on test-v3.
**Pending the human:** confirm the 2 new sealed questions' findings and the moved case's trimmed wording (shown in
the conversation, not written here: rule 2).

## D-116 · An ask page: a local web front end for the Progress Agent · 2026-12-12 · human

**Decision:** the human changed the plan: "UI polish" stays out of scope, but a plain local page to ask the
Progress Agent questions is in (M9, T-080 – T-081). Stack: Python's stdlib `http.server` (no new dependency;
the request path stays readable, like the agent loop) and one static `index.html` with vanilla JS (no build
step, no CDN). One `ask()` function backs both `tutor ask` and `POST /api/ask` — one implementation, two
adapters, as with `run_sql`. The server binds loopback only (the API keys live on it; single user). One agent
run at a time (a lock), so a double click can't double the spend.
**Why:** the human wants to use the agent, not only measure it. It teaches no new eval skill, so it is kept to
the smallest thing that works: no auth, no persistence beyond the existing trajectory logs, no styling work.
**Eval impact:** none. The agent, its prompts and the datasets are unchanged; no dev or test run is needed.
**Reverse by:** deleting `src/tutor/web/`, the `serve` subcommand, and `tutor.agent.ask` (the CLI keeps working
if `_ask` is restored from git).

## D-117 · A rubric answer judge, and answers that explain why (supersedes D-101's all-or-nothing findings and D-103's sources; new names for the answer checks) · 2026-12-13 · human
**Decision.** (1) **Support widens.** A statement about the data is supported when it follows from the fact sheet (the claims block),
or from any session text the agent retrieved in a tool result during the run, not only the sessions a repeated mistake (theme)
cites (supersedes D-103 (b)). Unsupported statements still fail the answer. (2) **Extra true detail never
lowers a score.** (3) **Gates plus scores.** The answer judge returns four pass/fail gates (`answers_the_question`, where naming
one real weakness of several passes; `nothing_made_up`, was `answer_judge.prose`; `avoids_must_not_say`, was the forbidden half of `answer_judge.findings`; `mistakes_match_sessions`, was `answer_judge.themes`) and three criteria scored
0–3 on anchored levels: `covers_the_points` (must-say points, which were expected findings, and the claimed weaknesses the answer text passes on; supersedes D-101's
all-or-nothing for expected findings), `explains_why` (why, for each weakness) and `worst_first` (order, only for ranking
questions). (4) **Code decides what data can.** Whether a weakness was found is `claims.recall`; the ranking
order gets a code check against the reference ranking. The judge grades only what the answer text passes on and
explains. (5) **The why lives in the fact sheet.** `Theme` gains structured fields (what was done, what was
needed, the kind of input it breaks on), so the answer writer (`agent_prose`) still reads the fact sheet only (D-108 holds) and code
can check that the fields are present. `what_was_needed` names a technique, never code (eval plan: no
"expected approach" with code). (6) **Subagents.** `/test` and `/build` may run as `tester` / `builder`
subagents. Each subagent runs in its own worktree, a path check (`scripts/check_role_paths.py`) runs on its
diff before merge, and a fresh tester instance verifies a builder's task. No guard hook unless a path check
shows a breach. (7) **Names.** New metrics and new docs use plain names: answer text (prose), answer writer (prose writer), fact sheet (claims), repeated mistake (theme), must-say / must-not-say points (expected / forbidden findings). The eval report prints display names for the old metric ids. Ids, file paths and history keep the old names, so old results still compare (glossary: `docs/eval-upgrade-plan.md`, "Names used in this plan"). (8) **Calibration.** About 25 hand-labelled answers in the repo, plus 10 holdout answers
outside it that no agent sees. Pass bar: gates as D-102. Each scored criterion ≥ 70% exact, ≥ 90% within 1,
≥ 80% of the human's ≤ 1 scores caught, and above an always-the-most-common-score judge, on 3 of 3 runs. The new
judge must also pass the planted-error test (D-112).
**Why.** The human approved this, 2026-12-13. Answers are terse ("too slow", "wrong approach") and don't say which gap
caused a failure. The cause is the pipeline: a theme is one short phrase, the writer may only restate the fact sheet,
and the prose rule fails true detail from uncited sessions (agent-v4: dev-009, 010). The fixture's failure
explanations already hold the detail (about 20 words, specific). Strictness stays on truth (D-109): only what
counts as support changes, and depth earns credit.
**Plan.** `docs/eval-upgrade-plan.md`; tasks T-082 – T-091 (M10).
**Reverse by.** Re-pin `agent-answer-judge` v2, `agent` v5, `agent_prose` v2. The old prompts and calibration
set stay in place.

## D-118 · The why fields: offered only from agent-v6 on; only `what_was_needed` is checked for code; null over guessing · 2026-12-13 · builder (T-090)
**Decision.** (1) **Version-gated tool.** The `final_answer` tool the agent is offered depends on the agent prompt
version: `final_answer_tool(version)` returns the full tool (why fields on `Theme`) from agent-v6 on, and
`FINAL_ANSWER_NO_WHY` for v1–v5, which is byte-identical to the pre-T-090 tool (a unit test compares it with a
snapshot taken from commit 747146a). The loop picks it from the loaded system prompt's version. `Theme` and
`Claims` themselves keep the fields, optional, so answers with or without them load and the call is parsed the
same way; `FINAL_ANSWER` stays the full spec. `Theme`'s explanation is a comment, not a docstring, because a
docstring would add a `description` to the schema. (2) The code check (no code fence, no line break) applies to
`what_was_needed` only, as the contract pins; `what_was_done` and `breaks_on` are only non-blank when present.
(3) The values are kept exactly as sent (no strip), so a stored answer round-trips byte for byte. (4) The tool
schema gains no field descriptions; agent-v6's prompt says what each field holds. (5) agent-v6 tells the agent to
give a why field as null when the cited sessions' text doesn't say it, and answer writer v3 leaves out the part a
null field would carry, rather than either guessing.
**Why.** (1) Rule 7: the tool a model is offered is part of its configuration. T-089's judge-v3 baseline runs at
the T-083 pins, and T-083 measured agent-v5 with a tool that had no why fields; offering v5 a different tool
would make a different configuration under the same version names (the coordinator's review, 2026-12-13).
Gating by prompt version keeps one `Claims` model (no parallel `Theme` variant to keep in sync) and makes the
tool part of the version. (2) The eval plan's rule is about the expected approach; what the code *did* may need
to quote a step, and the judge's `nothing_made_up` covers truth. (5) D-117 (1): an unsupported statement fails
the answer, so an empty field costs less than a made-up one.
**Revisit** at T-091 if v6 leaves the fields null too often (a field description or a stronger instruction is
one change for one round, as a new prompt version).

## D-119 · Judge v3's pass bar · 2026-12-28 · human

**Decision:** the human accepted the pass bar proposed in `docs/eval-upgrade-plan.md` Phase 3 step 3, measured on
calibration set v2 (34 items, sha256 `30ca3cba…`) with `evals/calibrate/agreement.py`:
- **Gates** (pass / fail): each ≥ 85% agreement with the human and ≥ 80% catches (of the answers the human failed,
  the share the judge also fails), as D-102.
- **Scores** (0–3: `covers_the_points`, `explains_why`, `worst_first`): each ≥ 70% exact, ≥ 90% within 1, ≥ 80%
  catches (of the answers the human scored ≤ 1, the share the judge scores ≤ 1), and clearly above the constant
  judge that always gives the most common score.
- All of it on **3 of 3 runs**. At most **6 revision rounds**, each a general rule (rule 9), never a patch naming
  a calibration item. Then the planted-error test (D-112) and the human's holdout run (10 items, outside the repo)
  before the human approves and the judge is tagged and frozen.
**Why:** a 0–3 score is harder to match exactly than pass / fail, so exact is lower and within-1 high; catches
guard against a judge that agrees by being lenient; the constant-judge baseline guards against agreement that
comes only from a skewed label spread.

## D-120 · Rubric amendment 9 after judge v3's first calibration round; judge prompt v4 · 2026-12-28 · human (tester records)

**Decision** (the human, 2026-12-28; rubric `evals/graders/agent_answer_rubric.md` status line, §3, §4.1–§4.3, §6.11):
- **A.** `explains_why` scores the answer text only; a cause on the fact sheet that the answer doesn't state earns nothing.
- **B.** `explains_why` level 3 no longer needs the "breaks on" input class: naming what was done, what was needed and
  the fix is level 3. (Level 2 as one half of that, what was done or what was needed, is the tester's proposal,
  marked as not yet decided in the rubric.)
- **C.** `covers_the_points` scores only what the answer states; a must-say point that is a conclusion is covered only
  when the answer states the conclusion, not numbers it could be read from.
- **D.** "Weakest" for `worst_first` is fewest passed in time, the fact sheet's ranking (D-075), not solve rate; a
  wrong top item is 0.
- **E.** Confirmed: a session is a source for `nothing_made_up` only when its id appears in an `ok` tool-result row.
- **F.** Confirmed: the judge is given today's date.
- **G.** `mistakes_match_sessions` checks only whether the fact sheet's repeated mistakes appear in the sessions they
  cite, not the why fields (those belong to `explains_why`).
- **H.** No double counting: `nothing_made_up` fails only on invented or unsupported details; a wrong order
  (`worst_first`) or a false "nothing found" (`answers_the_question`) does not fail it.

**Also.** The human relabelled 12 grades after round 1 (commit ee200a8): calibration set v2 is now sha256
`ce7322a8e594f7beabf86ec39ceca7230dedd4ba55ea361b906c58984d0d3d29` (D-119 measured round 1 on `30ca3cba…`; same file
path and 34 items, so every later number names the new hash). Judge prompt `judges/agent_answer/v4` carries
amendment 9 as general rules (rule 9; no calibration item named, checked by `tests/acceptance/test_t088_judge_v4.py`);
v3 stays unchanged. This is D-119 revision round 2 of 6.
**Why.** Round 1's three failing criteria came from the judge and the labels reading these points differently
(T-088 log); the human settled each once, in the rubric, so the prompt and the labels follow one rule.
**Reverse by.** Re-pin judge prompt v3 and the round-1 rubric text (§6.11 keeps the superseded level-3 row as history).

## D-121 · Rubric amendment 10 (proposed) after judge v4's calibration round; judge prompt v5 · 2026-12-29 · tester (provisional, pending the human)

**Decision (provisional, pending the human).** Judge prompt `judges/agent_answer/v5` carries rubric amendment 10
(`evals/graders/agent_answer_rubric.md` status line, §3, §4.1, §4.2, §6.12), each point a general rule read from
calibration set v2's labels (sha256 `ce7322a8…`), no item named (rule 9; checked by
`tests/acceptance/test_t088_judge_v5.py`): (A) a "why" answer whose only reason is the topic's weakness, verdict
or counts fails `answers_the_question`; (B) when a case has must-say points, the points for `covers_the_points` are
those plus any gap topic they don't name, not the repeated mistakes or other topics; a "why" question's own topic
is not a point; (C) a plain fact in other words covers its point, and amendment 9 C applies to judgements only;
(D) on a gap whose sessions passed but went over time, naming the specific step the time went into is
`explains_why` level 3, fix optional; (E) a dominant failure kind in words is level 1, bare labels or counts 0;
(F) what was needed may be said as why the step fails. (G) **Proposed amendment to D-119, not accepted:** a gate
with no human fail in the calibration set has its catch check moved to the planted-error test (D-112). Kept: the
lower-on-a-tie rule, level 2 = one half (still the tester's proposal), "weakest" = the fact sheet's rate order.
This is D-119 revision round 3 of 6; v1–v4 unchanged.
**Why.** Round 2 (judge v4, 3 runs) failed on `explains_why` (exact 0.57–0.62 vs constant 0.71): in 5 of its 9
disagreements the human gave 3 to an answer naming the step a passed-but-slow solve lost time on, which v4 scored 2
for lacking a fix. `covers_the_points`' 2 steady disagreements match counting only must-say points (the human's
reason: "covers 1 of 4"). Items the labels can't agree on under any one general rule are listed for the human in
the T-088 log, not fitted.
**Reverse by.** Re-pin judge prompt v4; drop §6.12 and the amendment-10 notes in §3, §4.1, §4.2.

## D-122 · The human accepts amendment 10 and the zero-fail gate rule; 4 more calibration labels fixed · 2026-12-29 · human (coordinator records)
**Decision.** The human accepted the coordinator's recommendations after round 3 (judge v5, 1 run):
(1) **D-121 G accepted, amending D-119:** a gate with no human fail in the calibration set passes calibration on
agreement alone (still ≥ 85%); its catch check moves to the planted-error test (D-112), which must catch it.
`agreement.check_passes` implements it and `rubric_agreement` lists such gates in `catch_deferred`, so the
deferral is never silent. Gates with human fails keep the ≥ 80% catch bar; D-102's `passes` for older judges is
unchanged. (2) **Amendment 10 (D-121 A–F) accepted**, including level 2 = one half of level 3; it is no longer
provisional. (3) **Labels:** cand-11 `explains_why` 2 → 3 and cand-68 1 → 3 (the same binary-search wording the
human graded 3 on other items; cand-68's old grade was a proposal made under the superseded level-3 row);
cand-32 `worst_first` 3 → 2 (the same misplacement the human scored 2 elsewhere); cand-18 `covers_the_points`
3 → 2 (it gives a different main cause; the loop-boundary point appears only in passing). Each fix rests on the
human's own rules or similar grades, not on the judge's grade. Left as they are: cand-13 and cand-23
(`explains_why`, judge within 1).
**Why.** `mistakes_match_sessions` has no human fail left, so a catch rate of 0/0 failed every run however well
the judge agreed; the planted-error test plants exactly that error. Round 3 met every other bar on one run.
**Reverse by.** Restore `passes`-style catch rule in `rubric_passes`; restore the four labels from the grade-sheet
backups.

## D-123 · Judge v5 passes calibration 3 of 3; planted-error test fails on one false alarm; judge prompt v6 · 2026-12-29 · coordinator
**Measured.** `agent-answer-judge-v5 @ openai:gpt-5.5, calibration set v2 sha256 578f370a, rubric-v1 + amendments
1–10`: PASS on 3 of 3 runs (20261229T170044Z-2b14de0f, 170046Z-a1e8c780, 170048Z-e087f56a; $6.78): gates
agreement 0.94–1.00, every human fail caught (mistakes_match_sessions 0/0, deferred by D-122); covers_the_points
exact 0.97, explains_why 0.90–0.95 (constant 0.81), worst_first 0.89–1.00. Planted-error test (D-112) on v5
(`planted_errors_t088.py --version v5`, 20261229T171028Z-81f6f18d, $4.78): every planted answer caught in every
run, each by its intended gate, including P4–P6 for mistakes_match_sessions; **FAIL** because one control was
failed once (run 1) on nothing_made_up for "appears only once in the provided history", which is true: 1 of its 4
retrieved sessions shows that step.
**Decision.** Judge prompt v6 changes one sentence (D-119 revision round 4 of 6): a count of the person's practice
that's on no fact-sheet entry stays unsupported (the human's decision, rubric "aggregate tool results"), but a
tally of the retrieved sessions themselves follows directly from their text and fails only when wrong. This
matches the rubric's "what follows directly" source; it names no item.
**Reverse by.** Re-pin v5.
