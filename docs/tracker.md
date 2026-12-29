# Tracker — LeetCode Tutor Agent

> **The only place work status lives.** Owned by `/pm`. `/build` moves its own task to 🔄;
> only `/test` moves a task to ✅. Every status change gets a dated log line with evidence.

**Last reviewed:** 2026-11-03 (`/pm review`, M1 close)
**Active milestone:** M10 (D-117; T-082 – T-085 planned, the rest one line). M9 ✅ 2026-12-13.
**Cost of one full dev eval run:** agent suite, 3 repeats: **$4.61** ($3.34 agent + $1.27 judge; run 20261127T204856Z-0e613a28, T-069). Part 1 per-field costs are in the Model comparison table.

Status: ⬜ Not started · 🔄 In progress · ⏸ Blocked (name who/what) · ✅ Done (by `/test` only)
Size: S (under an hour) · M (one session) · no L — split it

---

## Milestones

| # | Milestone | Status | Checkpoint |
|---|---|---|---|
| M0 | Foundation: capture in repo + submit fix, config, logging, LLM client (OpenAI), models, read-only loader | ✅ 2026-11-03 (T-007) | One captured session loads, validates, and one logged LLM call runs |
| M1 | Deterministic pieces: condenser, problem, time to finish, attempted at, **status** (D-014), `analysis.db` | ✅ 2026-11-03 (T-012) | Unit tests green on real + hand-built sessions; token budget measured |
| M2 | Dataset + eval runner: 28 cases (8 real + 20 synthetic, D-045), split, eval runner (adapter deferred to M7, generator dropped: D-048) | ✅ 2026-11-07 (T-023) | Runner writes a versioned result record for a trivial grader |
| M3 | Algorithm type, failure reason (status is no longer an LLM field) | ✅ 2026-11-07 (T-028) | Dev baseline recorded per field |
| M4 | Timeline summary + judge | ✅ 2026-11-08 | Judge agreement ≥ 85% recorded |
| M5 | Fixture DB + Progress Agent + `run_sql` + harness (T-053 – T-060) | ✅ 2026-11-21 (T-060) | One fixture question answered with a logged trajectory |
| M6 | Part 2 evals: question set + reference SQL, the 7 graders of §17.7, answer-judge calibration, dev baseline (T-061 – T-069) | ✅ 2026-11-28 (T-069) | All seven graders produce a dev baseline |
| M7 | Model comparison + test split — **Part 1 only** for now; dataset v2 first (T-038 – T-041) | ✅ 2026-11-19 (T-049) | Comparison table below |
| M8 | Part 2 model comparison + the agent's first test-split run (M7's Part 2 half, moved out of M6 2026-11-21); agent-v2 median rule first (T-070) | ✅ 2026-12-12 (T-070 – T-078) | Part 2 rows in the comparison table; test-split aggregates logged |
| M9 | Ask page (D-116): `tutor.agent.ask`, `tutor serve` + `POST /api/ask` (T-080), the page (T-081) | ✅ 2026-12-13 (T-081) | A question typed on the page is answered by the agent with its steps shown |
| M10 | Rubric answer judge + answers that explain why (D-117; `docs/eval-upgrade-plan.md`): subagent roles, judge v3 calibrated on 0–3 scores, "why" fields for each repeated mistake, agent tuned against the frozen judge (T-082 – T-091) | 🔄 | `explains_why` and `covers_the_points` above the judge-v3 baseline by more than the spread, every pass/fail check and code check inside its band, holdout in the same direction |

---

## Tasks — M0 (✅ done 2026-11-03)

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
Two tracks run side by side. **Capture** (T-002 → T-001) needs the human at the browser;
**Python** (T-003 → T-004, T-003 → T-005 → T-006 → T-007) does not. T-007 closes M0 and
needs T-004 and T-006; it does not need T-001 (it reads the frozen copy).

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-002 | Move capture (extension + ingest server) into this repo | build | M | required | ✅ 2026-11-02 | D-015; D-011 |
| T-001 | Fix submit capture in the extension | build | M | required | ✅ 2026-11-03 `/test run` | eval-plan build order 1; D-014 |
| T-003 | Python project skeleton, config, JSON-lines logging, test harness | build | M | required | ✅ 2026-11-02 | arch §2, §11, §12, §13 |
| T-004 | Inference-side data models + read-only capture loader | build | M | required | ✅ 2026-11-03 `/test run` | arch §4.1, §4.4; D-005, D-011, D-016 |
| T-005 | Prompt loader + manifest | build | S | required | ✅ 2026-11-03 `/test run` | arch §7; rule 6 |
| T-006 | LLM client wrapper (`structured()`), OpenAI adapter, pricing, call log | build | M | required | ✅ 2026-11-03 `/test run` | arch §6; rule 5; D-008, D-018 |
| T-007 | M0 checkpoint: load one session, make one logged call | build | S | required | ✅ 2026-11-03 `/test run` | M0 checkpoint |

### T-002 · Move capture (extension + ingest server) into this repo
**Milestone:** M0 · **Size:** M · **Owner:** build
**Traces to:** D-015; D-011 (capture DB read-only to `src/tutor/`; path is config).
**Done when:**
1. `ux-extension/` holds only the capture code listed in D-015, plus the `package.json`,
   lockfile and `tsconfig.json` it needs. `server/src/agent/`, `server/src/mcp/` and the
   dashboard are gone. `ingest.ts` no longer imports them and runs no analysis on session end.
2. `npm install` then the ingest server's start command, both run from this repo, serve
   `localhost:7777`. The command is written in `ux-extension/README.md`.
3. Chrome loads the unpacked extension from this repo's `ux-extension/extension/`, and the
   old unpacked copy is removed from Chrome (the human does this and confirms in the log).
4. The server writes `data/capture.db` in this repo. It is seeded by an SQLite `.backup`
   of `leetcode-analyzer/data/leetcode.db` taken with the old server stopped. Row counts per
   table match the source, the old file is left untouched, and the query is saved in
   `scripts/discovery/`.
5. One real Run event arrives in `data/capture.db` after the move (read-only query).
6. `.gitignore` covers `node_modules/` and `logs/` and still ignores `data/`, but not
   `docs/data/` (`/data/`). Because `ux-extension/data/` is no longer used, that is enough.
7. Node is pinned: `ux-extension/.nvmrc` = `20.19.5` and `package.json`
   `"engines": {"node": ">=20.19.5 <21"}` (architecture §2).
**Not included:** the submit fix (T-001); any change to what capture records; the loader
(`src/tutor/capture/`); keeping the old analyzer, MCP or dashboard working.
**Test assets:** required. `/test write T-002` writes the row-count check and the
Run-event check.
**Log**
- 2026-11-02 `/pm idea` — added by the human's decision (D-015). Gate: plumbing, not
  harness or eval learning, but it blocks T-001 and the loader's live-DB path. It delays
  M0 by about one session. Scope warning: M0 has two capture tasks and no harness work yet.
- 2026-11-02 `/test write T-002`. Written: `tests/contract/test_capture_fence.py` (5 tests,
  capture fence §4.3 #5); `tests/acceptance/test_t002_capture_move.py` (20 tests: Done-when 1, 2,
  4, 6, 7; 4 of them `live_capture`, skipped by default); `tests/acceptance/conftest.py`
  (`live_capture` gate); `evals/fixtures/capture/run_check_success.json` (hand-built Run
  response) + README. Conventions agreed with the human: the server starts with
  `npm --prefix ux-extension start`, and seeding writes `data/capture.seed.json`
  (`source_path`, `source_sha256` of db + wal, `seeded_at`, `row_counts`). The count query
  goes in `scripts/discovery/16_capture_seed_counts.sql`. Run with
  `uv run --no-project --with pytest pytest tests/contract/test_capture_fence.py tests/acceptance/test_t002_capture_move.py`
  (plain `uv run pytest` once T-003 lands). Result: 13 failed + 2 errors (server fixture: no
  `node_modules`), all for the right reason. 8 pass already as guards (`.env`/`data/` ignored,
  no Python reaches into `ux-extension/`); 4 skipped. The two server-probe tests can't be
  exercised until the build exists. Done-when 3 stays a human confirmation in this log.
- 2026-11-02 `/build` → 🔄. Removed `server/src/agent/`, `mcp/`, `dashboard.*` and `diff.ts`.
  `ingest.ts` has no analyzer queue and no dashboard routes. `db.ts`: `endSession` no longer
  sets `analysis_status`, `markAccepted` no longer deletes `attempts` rows, and the
  attempt-writing helpers are gone (D-021). `config.ts`: only `PORT` / `LCA_DB` (default
  `<repo>/data/capture.db`) / `LCA_IDLE_MINUTES`, no `.env`. The popup's dashboard buttons
  and Analysis row were removed (they pointed at the deleted dashboard). Added
  `package.json` (start/typecheck/test/seed:problems, engines), lockfile, `tsconfig.json`,
  `.nvmrc`, README. `.gitignore` → `/data/`, `logs/`, `node_modules/`, Python caches.
  **Seeded** `data/capture.db` with `scripts/seed_capture_db.py` (rehearsed on a scratch copy
  first): 4091 problems, 38 sessions, 971 snapshots, 33 judge events, 13 attempts, 22 gaps.
  The source `.db` and `-wal` are unchanged (hash 01d45f73…). Tests: Python suite 62 passed,
  4 skipped; capture unit tests 4/4 (`npm --prefix ux-extension test`); typecheck clean;
  `-m live_capture`: 3 passed, 1 failed = Done-when 5, waiting for a real Run.
  **Waiting on the human:** load the unpacked extension from `ux-extension/extension`, remove
  the old one (Done-when 3), start the server, click Run once (Done-when 5).
- 2026-11-02 Human: duplicate-zeros session at 04:12–04:20Z captured by the new server
  (41 snapshots, 5 Runs; Submit missing, which is the T-001 bug). **Done-when 3 confirmed by the
  human:** Chrome has the unpacked extension from `ux-extension/extension` loaded (renamed
  "LeetCode Tutor Agent" in `manifest.json` to tell it apart), not the old copy.
- 2026-11-02 `/test run` → ✅. Commit f8d38d7; no judging files in the builder's diff. Capture
  fence 5/5; T-002 acceptance 18 passed + 4 `live_capture` passed (row superset, old DB hash
  unchanged, seed counts, Run after seeding); capture unit 4/4; `tsc --noEmit` clean.
  Done-when 1–7 met. Scope: the popup edits and the `db.ts` write changes follow from removing
  the analyzer (D-021); not creep. Uncommitted: the human's `manifest.json` name change.

### T-001 · Fix submit capture in the extension
**Milestone:** M0 · **Size:** M · **Owner:** build, in this repo's `ux-extension/` (D-015) · **Depends on:** T-002
**Traces to:** `eval-plan.md` build order step 1 — "save the LeetCode verdict at capture
time"; D-014 (status is the verdict); `architecture.md` §4.4 (loader expects submit rows).
**Problem:** 0 of 24 captured judge events are submits; all `submission_id`s are
`runcode_…` (`scripts/discovery/10_submit_timing.sql`). The extension's hook
(`page-hook.js`) sees LeetCode's `/submissions/detail/<id>/check/` polls, but submits
(numeric IDs) are never written.
**Done when:**
1. A written finding names where submits are dropped in the extension (file + line).
2. On a real Submit, the extension writes exactly one `judge_events` row with
   `kind='submit'`, numeric `submission_id`, `ts` = result arrival, `status` = LeetCode's
   verdict text, `tests_passed`, `tests_total`, and `error_detail` for failures. Only the
   final poll (`state = SUCCESS`) is recorded; repeat polls don't create duplicates.
3. Verified by three deliberate submits — Accepted, Wrong Answer, Time Limit Exceeded —
   each checked with a read-only query saved in `scripts/discovery/`.
4. No LeetCode user profile data (`user` block) is stored.
5. `capture.submits_reliable_since` value proposed for `tutor.toml` (the human sets it;
   it lands in the file once T-003 creates it).
**Not included:** capturing GraphQL `submissionDetails` (submitted code, raw `statusCode`)
— a possible follow-up via `/pm idea`; backfilling old submissions from LeetCode history;
moving the extension into this repo (that is T-002); any change to this repo's loader.
**Test assets:** required — `/test write T-001` writes the acceptance query and expected
row shape before the fix.
**Log**
- 2026-11-02 `/pm idea` — added. Gate: capture work (not harness/eval learning), but it is
  eval-plan build-order step 1 and every real session's status depends on it under D-014.
  Displaces nothing yet; delays M0 by ~1 session. Blocked until the human gives the
  extension's source location.
- 2026-11-02 investigation (read-only) — Source: `/Users/milestucker/dev_work/leetcode-analyzer`
  (running copy; `ux-extension/` here is byte-identical). Findings so far:
  (a) on paper the whole path handles submits — `page-hook.js` matches numeric `check/` IDs,
  `judge.ts` classifies them as `submit`, `ingest.ts` inserts them;
  (b) the live DB still has 0 submit rows after ~9 resubmits on 2026-11-02, while snapshots from
  the same tabs arrived. Two traced cases: coin-change submissions at 22:30:33Z and 22:51:38Z
  (LeetCode timestamps) left no judge event; the second was followed by a new session only at
  22:53:09Z (`scripts/discovery/13_live_submits.sql`, `14_live_today.sql`, `15_live_latest.sql`).
  [Corrected: an earlier note said ~21:30Z — wrong timezone conversion.]
  (c) replaying an Accepted submit event through `Ingest.handle` against a scratch copy stores it
  correctly (kind=submit, 191/191, end_reason=accepted).
  ⇒ The event is lost in the browser, between LeetCode's response and the background worker.
  (d) The final submit `check/` response has `state: SUCCESS`, numeric `submission_id`,
  `task_name: judger.judgetask.Judge` — `judge.ts` would classify it as a submit. No `[LCA]`
  console warnings on submit, so the message likely never reached `relay.js`.
  (e) `page-hook.js:68` swallows every error after the response (`.catch(() => {})`), so a
  failure there is invisible. Leading hypothesis (unconfirmed): `readCode()` (`page-hook.js:17-21`)
  throws on a disposed Monaco model while LeetCode switches to the submission view, so the
  judge message is never posted. Next: human runs a one-line Monaco-model check after a submit.
  (f) Monaco check: two healthy, non-disposed models — hypothesis (e) **rejected**.
- 2026-11-02 **Finding (done-when 1 met):** submits poll a different URL than runs —
  Submit `/submissions/detail/<numeric>/v2/check/`, Run `/submissions/detail/runcode_…/check/`
  (human's DevTools Network tab, submission 2188140749, Accepted 191/191). `page-hook.js:53`
  `CHECK_URL = /\/submissions\/detail\/[^/]+\/check\/?/` does not match the `/v2/` segment,
  so every submit poll is skipped before parsing (regex tested against both URLs: submit
  `false`, run `true`). Secondary: `server/src/judge.ts:59` URL fallback for `submission_id`
  has the same blind spot (body field is used first, so not triggered today).
  Status → ⬜ ready for `/test write T-001`.
- 2026-11-02 `/test write T-001`. Fixtures (`evals/fixtures/capture/`): Accepted and OLE submit
  responses **transcribed** from the human's screenshots, a RUNNING_TESTS poll (screenshot);
  **hand-built** WA, TLE, PENDING, and an Accepted response with a SENTINEL `user` block.
  Provenance is in the README. Contract `tests/contract/capture/submit_capture.test.ts` (20):
  `page-hook.js` loaded unchanged in `node:vm` with stubbed fetch/monaco/postMessage, plus
  `normalizeJudge`. **Agreed with the human:** the result must still be posted when reading the
  editor throws (code = null). Acceptance `tests/acceptance/test_t001_submit_capture.py` (8: Done-
  when 2 and 4 on the real server with a temp DB; Done-when 3 `live_capture` via the new
  `scripts/discovery/17_t001_submit_rows.sql`). Result: contract 8 fail for the right reason
  (6 × `/v2/` not matched, 1 × editor error drops the result, 1 × `judge.ts` URL fallback),
  12 pass as guards. Acceptance: 6 pass as guards (the server already stores submits),
  **1 fails: a new defect.** A repeated final poll of an Accepted submit opens a phantom session
  holding a second copy (the Accepted ended the first session). Live: fails until the human
  submits. Builder must also add the `test:contract` script (architecture §12); until then
  run `cd ux-extension && npx tsx --test ../tests/contract/capture/*.test.ts`.
- 2026-11-02 `/build` → 🔄. `page-hook.js`: `CHECK_URL` accepts an optional `v<digits>/` segment
  (Submit polls `/v2/check/`); the code read is wrapped so an editor error posts the result with
  `code = null` and doesn't drop it. `judge.ts`: the same optional segment in the
  `submission_id` URL fallback. `ingest.ts` / `db.ts`: before a session is chosen, a result
  whose `submission_id` is already stored for that problem is ignored (`sessionWithJudgeEvent`
  replaces the per-session `hasJudgeEvent`), so a repeated Accepted can't open a phantom
  session (D-023). `package.json`: `test:contract`. Unit tests: 4 added (8 total). Results:
  capture contract 20/20, capture unit 8/8, `tsc` clean, `uv run pytest` 69 passed, 5 skipped
  (`live_capture`). No judging files edited. **Waiting on the human:** restart the ingest server,
  reload the extension and the LeetCode tab, make the 3 deliberate submits (Done-when 3);
  then propose `capture.submits_reliable_since` (Done-when 5).
- 2026-11-03 live verification (human at the browser, server restarted 12:09:52Z with the fix).
  `17_t001_submit_rows.sql` on the live DB: 7 submits, each stored once with a numeric id —
  Time Limit Exceeded 259/286, Output Limit Exceeded 260/286, Accepted ×2 (min-cost-climbing-stairs);
  Accepted 72/72, Wrong Answer 55/72 ×2 with distinct ids (contains-duplicate-ii). Failures carry
  `error_detail`, Accepted don't; each Accepted ended its session. `pytest -m live_capture`
  `test_dw3_three_deliberate_submits_were_captured`: 1 passed (Done-when 3).
  **Done-when 5 — human confirmed:** `capture.submits_reliable_since = 2026-11-04`. The fix went live
  mid-day 2026-11-03 and the setting holds a date, so the next full day is used; setting it to
  2026-11-03 would label the 04:12Z duplicate-zeros session (submitted, not captured) as
  not_submitted. Not yet written to `tutor.toml`: `test_t003_skeleton.py` asserts it is unset, so
  writing it needs `/test write` to update that expectation (reason: human set the value per T-001
  DW 5). For `/pm`. Status: ready for `/test run`.
- 2026-11-03 `/test run` → **✅ PASS.** Build diff (a244c08..69e7848) touches no judging files.
  Capture contract 20/20, capture unit 8/8, `tsc` clean, `uv run pytest` 69 passed / 5 skipped
  (`live_capture`, run separately: 5 passed against the live DB). Done-when 1–5 met (finding at
  `page-hook.js:53`; DW 2/4 acceptance on a temp-DB server; DW 3 live, 7 real submits incl. Accepted,
  WA, TLE, OLE; no `user` block stored; DW 5 human set 2026-11-04). Not run: Python lint/type
  check (none configured in `pyproject.toml`), grader tests (none exist yet), evals (no LLM field
  touched). Out of scope, not the builder's: the human's uncommitted `manifest.json` rename.

### T-003 · Python project skeleton, config, JSON-lines logging, test harness
**Milestone:** M0 · **Size:** M · **Owner:** build
**Traces to:** architecture §2 (directory map), §11 (config), §12 (test layout), §13 (logs).
**Done when:**
1. `pyproject.toml` (uv, Python 3.13, pydantic v2, python-dotenv, pytest) with console
   scripts `tutor` and `tutor-eval` that print help. `uv sync` and `uv run pytest` succeed
   on a clean checkout.
2. `tutor.toml` holds every §11 key with its default. `config.py` loads it into a frozen
   `Settings`, where `TUTOR__SECTION__KEY` env vars override any key. Secrets are read only
   from env/`.env`. An unknown key in `tutor.toml` raises.
3. `tests/conftest.py`: the default run is `-m "not llm"`, and a network-blocking fixture
   makes any unmarked provider call fail.
4. A JSON-lines log helper writes `logs/pipeline.jsonl` (one object per line, `ts`,
   `run_id`, `event`, plus fields). `logs/` is gitignored (T-002 does the file edit).
**Not included:** models, loader, LLM client, migrations, any CLI subcommand beyond help.
**Test assets:** required. `/test write T-003` covers config precedence, the secrets-only-
from-env rule, the unknown-key error, and the network block.
**Log**
- 2026-11-02 `/test write T-003`. **Ownership change:** Done-when 3 (`tests/conftest.py`: network
  block, default `-m "not llm"`, `llm` marker) is test infrastructure that judges the builder,
  so the tester wrote it (rule 11). The builder must not edit it. Interfaces agreed with the
  human: `tutor.config.load_settings(toml_path=None, env=None, dotenv_path=None) -> Settings`
  (frozen, attribute access, no secret fields), `tutor.config.ConfigError` (names the key),
  `tutor.logs.new_run_id()`, `tutor.logs.log_event(event, *, run_id, path=None, **fields)`
  (default `<paths.logs>/pipeline.jsonl`). Written: `tests/conftest.py`;
  `tests/contract/test_network_block.py` (6, **pass**); `tests/contract/test_config_secrets.py`
  (5); `tests/acceptance/test_t003_skeleton.py` (14, Done-when 1, 2, 4). Result: 19 fail for
  the right reason (no `pyproject.toml`, no `tutor.toml`, no `tutor` package, no console
  scripts); the 6 harness tests pass. Whole `tests/` tree: 14 passed, 32 failed, 2 errors,
  4 skipped (T-002 + T-003 combined; T-002's localhost server probe is not blocked).
- 2026-11-02 `/build` → 🔄. `pyproject.toml` (hatchling, src layout, Python ≥ 3.13, pydantic ≥ 2.7,
  python-dotenv, pytest dev group) + `uv.lock`; `tutor.toml` with the §11 defaults;
  `src/tutor/config.py` (frozen pydantic sections with `extra="forbid"`, no in-code defaults,
  errors name the key and never the value); `src/tutor/logs.py`; `src/tutor/cli.py`
  (argparse, help only). Unit tests: `tests/unit/test_config.py` (9), `tests/unit/test_logs.py` (4).
  `uv run pytest`: 62 passed, 4 skipped (`live_capture`). No judging files edited.
- 2026-11-02 `/test run` → ✅. Commit f8d38d7; no judging files in the builder's diff.
  Contract 16/16; acceptance 32 passed + 4 `live_capture` skipped (those 4 pass with
  `-m live_capture`); Python unit 14/14; capture unit 4/4; `tsc --noEmit` clean. **Gate not
  run:** Python lint/types — none configured (the architecture names none). Fresh clone of the
  branch: after `uv sync` alone, all T-003 and contract tests pass. The 3 problems are T-002 Node
  tests that need `npm --prefix ux-extension install` (2 errors + 1 failure, each with that
  message); after it, 62 passed, 4 skipped. **Finding for `/pm`:** Done-when 1 says "`uv sync` and
  `uv run pytest` on a clean checkout", but the repo now needs both installs. The wording
  should name both. Not a build defect.

### T-004 · Inference-side data models + read-only capture loader
**Milestone:** M0 · **Size:** M · **Owner:** build
**Traces to:** architecture §4.1 (models: `Session`, `Snapshot`, `RunEvent`, `SubmitEvent`,
`Problem`), §4.4 (loader rules); D-005, D-011, D-016.
**Done when:**
1. `models.py` holds the §4.1 inference-side models: frozen, typed and validated.
2. `capture/loader.py` opens a capture DB read-only, with the path and mode given by the
   caller. `immutable=1` on `paths.capture_db` raises. It never writes, and never reads
   `attempts*` or `sessions.analysis_*`.
3. On the frozen copy (`data/reference/capture.db`), `iter_sessions()` yields exactly the 8
   real sessions and logs the 14 non-attempts as excluded, each with its reason, to
   `pipeline.jsonl`.
4. `verdicts.csv` rows become `SubmitEvent(ts=None, source="human_resubmit")`. A conflicting
   captured verdict raises `VerdictConflict`, and `EXCLUDE` rows mark non-attempts.
5. A bad timestamp raises `CaptureFormatError` naming the session and row.
**Not included:** `CondensedSession`, `Moment` and `SessionAnalysis` (M1); status mapping
(M1); synthetic-session loading (M2).
**Test assets:** required. `/test write T-004` covers loader contract tests on tiny SQL
fixtures, the extension-analysis fence (§4.3 #3), and an acceptance check of 8 kept / 14
excluded on the frozen copy.
**Log**
- 2026-11-03 `/test write T-004`. Interfaces and edge rules agreed with the human: D-024
  (verdict is verbatim text; reliable-since compared in New York time; captured submit wins
  over an agreeing CSV row, a disagreement raises; CSV matches by session id only).
  Shared builder `tests/_capture_fixture.py` (capture DDL as frozen, optional analyzer tables
  with a sentinel). Acceptance `tests/acceptance/test_t004_loader.py` (26 + 1 `live_capture`:
  DW 1 models, DW 2 modes / sorting / since / live-path refusal / analyzer sentinel / session-id
  matching / reliable-since timezone, DW 3 exclusion reasons, DW 4 CSV rules, DW 5 timestamps;
  the frozen-copy check expects the 8 ids in verdicts.csv and 14 exclusions). Contract
  `test_capture_loader_readonly.py` (5: file unchanged, missing file not created, `ro` sees WAL
  rows) and `test_extension_analysis_fence.py` (2, with its own grading test). Result: all
  T-004 tests fail for the right reason (`tutor.models` / `tutor.capture` missing); the fence
  passes. Note for the architecture: "no test reads `data/`" (§12) vs this task's frozen-copy
  check, which is `live_capture` like T-001's.
- 2026-11-03 `/build` → 🔄. `src/tutor/models.py` (§4.1 models + `Verdict`; frozen, `extra=forbid`,
  timestamps must be aware and are normalised to UTC; `events` discriminated by `kind`).
  `src/tutor/capture/loader.py`: `CaptureLoader` opens a SQLite URI (`mode=ro`, or
  `mode=ro&immutable=1`), selects named columns from sessions / snapshots / judge_events /
  problems only, merges verdicts.csv per D-024, logs `session_excluded`. Rows the models can't
  take (missing problem, NULL language or difficulty, unknown kind) raise `CaptureFormatError`
  naming the session (D-025). Unit tests: 13 (`tests/unit/test_loader_internals.py`). Results:
  T-004 acceptance 26/26 + frozen copy 1/1 (`live_capture`: 8 kept, 14 excluded, file
  unchanged), contract read-only 5/5, fences 7/7. No judging files edited.
- 2026-11-03 `/test run` → **✅ PASS.** Build diff (77863fc..b4b6869) touches no judging files.
  T-004 acceptance 26/26 + frozen copy 1/1 (`live_capture`), contract 26/26 (whole dir),
  builder unit 13. Done-when 1–5 met. Not run: Python lint/type check (none configured),
  grader tests (none exist), evals (no LLM field).

### T-005 · Prompt loader + manifest
**Milestone:** M0 · **Size:** S · **Owner:** build
**Traces to:** architecture §7; rule 6.
**Done when:** `load_prompt(name, version)` returns a `LoadedPrompt` (text, sha256,
declared variables) from `prompts/<name>/v<N>.md` front matter. `substitute` raises on a
missing or extra variable. `prompts/manifest.json` records each file's sha256, and
`tutor prompts check` fails when a file no longer matches it.
**Not included:** any field prompt; the agent system-prompt builder (M5).
**Test assets:** required. `/test write T-005` adds the manifest-hash contract test and the
templating errors.
**Log**
- 2026-11-03 `/test write T-005`. Interfaces: D-024 items 6–7. Acceptance
  `tests/acceptance/test_t005_prompts.py` (17: fields, `$$` escape, missing/extra variables,
  missing file, front matter vs path and body, `tutor prompts check` pass / edited / unlisted /
  gone / no manifest). Contract `test_prompt_manifest.py` (3, on the real `prompts/`). Result:
  all fail for the right reason (`tutor.prompts` and the `prompts` subcommand missing,
  `prompts/manifest.json` missing) except the naming check, which passes on an empty tree.
  For `/pm`: nothing says how a manifest entry is written for a new prompt (`tutor prompts
  lock`?); the tests write their own manifests, so this doesn't block T-005.
- 2026-11-03 `/build` → 🔄. `src/tutor/prompts.py`: `load_prompt`, `LoadedPrompt.substitute`,
  `PromptError`, `check_manifest`; front matter read by a small flat `key: value` / `key: [a, b]`
  parser, no YAML dependency (D-025). `tutor prompts check [--root]` in `cli.py`.
  `prompts/manifest.json` = `{}` (no prompts yet). Unit tests: 9
  (`tests/unit/test_prompts_internals.py`). Results: T-005 acceptance 17/17, contract manifest
  3/3, `tutor prompts check` exit 0 on the repo. Whole suite: `uv run pytest` 142 passed,
  6 skipped; `-m live_capture` 6 passed; capture contract 20/20, unit 8/8, `tsc` clean.
- 2026-11-03 `/test run` → **✅ PASS.** Same diff, no judging files. T-005 acceptance 17/17,
  contract manifest 3/3, builder unit 9, `tutor prompts check` exit 0. Done-when met. Whole
  suite 142 passed / 6 skipped, `live_capture` 6/6, capture contract 20/20, capture unit 8/8,
  `tsc` clean. Not run: Python lint/type check (none configured), evals (no LLM field).

### T-006 · LLM client wrapper (`structured()`), OpenAI adapter, pricing, call log
**Milestone:** M0 · **Size:** M · **Owner:** build
**Traces to:** architecture §6.1, §6.4, §6.5; rule 5; D-008 as amended by D-018.
**Done when:**
1. `LLMClient.structured()` works per §6.1, always validating the output with pydantic.
   The model comes from config, and a `model=` argument overrides it (`model=` >
   `llm.fields.<field>` > `llm.default`). The `--model` CLI flag moved to T-007 (D-027).
2. `adapters/openai.py` uses OpenAI's native structured output. Nothing outside
   `tutor/llm/` imports a provider SDK (SDK fence, §4.3 #2).
3. The retry and error table in §6.4 is implemented and unit-tested with `FakeAdapter`.
   A missing key, unknown model or missing price raises `LLMConfigError` before any call.
4. Every attempt writes one `logs/llm_calls.jsonl` line with all §6.5 fields. Bodies go to
   `logs/llm_bodies/<call_id>.json`, and cost comes from `config/pricing.toml`.
**Not included:** `chat()` and tool calls (M5); Anthropic adapter (M2); Gemini adapter (M7).
**Blocked on the human (resolved 2026-11-03, see log):** (a) confirm the OpenAI model id (`gpt-5.5` was taken from the old
repo); (b) enter its prices and `as_of` date in `config/pricing.toml`.
**Test assets:** required. `/test write T-006` covers the SDK-fence contract test, the
log-line schema, the retry table, and config errors.
**Log**
- 2026-11-03 Unblocked by the human: `gpt-5.5` confirmed as a listed OpenAI model id (pricing
  page screenshot), prices entered in `config/pricing.toml` — input $5.00 / 1M, output
  $30.00 / 1M, `as_of = 2026-11-03` (cached input $0.50 / 1M noted, not used). Ready for
  `/test write T-006`.
- 2026-11-03 `/test write T-006`. Interfaces agreed with the human (D-027): `model=` arg >
  `llm.fields` > `llm.default` (the `--model` flag moves to T-007); tester-owned FakeAdapter plus a
  fake OpenAI server on loopback; usage sums all attempts. Written: `tests/_llm_fake.py`;
  `tests/contract/test_llm_sdk_fence.py` (2: the fence, and grading the fence);
  `tests/contract/test_openai_adapter.py` (10: native JSON-schema output, tokens/cost, client-only
  retries on 5xx/429/timeout, no retry on 400/401, key from env and never logged, missing key and
  no-adapter provider fail before any request); `tests/acceptance/test_t006_llm_client.py` (35:
  Done-when 1, 3, 4). Result: 45 fail, all `ModuleNotFoundError: tutor.llm` (right reason); the
  2 fence tests pass. Rest of the suite unchanged (144 passed, 6 skipped). The builder adds the
  `openai` dependency.
- 2026-11-03 `/test write T-006` (fix). `test_openai_adapter.py`: the fake server now stores
  header names lower-cased, and the key check reads `authorization`. Reason: HTTP header names
  are case-insensitive (RFC 9110). The SDK sends `authorization`, and the test wrongly assumed
  `Authorization`. The request did carry the right key; nothing the test checks was loosened.
- 2026-11-03 `/build T-006`. Built `src/tutor/llm/`: `errors.py`, `messages.py` (§6.2),
  `pricing.py`, `client.py` (`ModelRef`, `Usage`, `LLMResult`, `LLMClient.structured()` with the
  §6.4 retry loop and §6.5 logging), `adapters/__init__.py` (`AdapterResponse`, `Adapter`),
  `adapters/openai.py` (Responses API, strict `json_schema`, SDK retries off, `store=False`).
  Added dependency `openai` 3.44.0 (on `httpx2`). Unit tests: `tests/unit/test_llm_internals.py`
  (18). Suite: 205 passed, 6 skipped (`live_capture`) — T-006 contract 12/12, acceptance 35/35.
  Decisions: D-028. Eval: n/a (no field uses the client yet). Cost: $0.
- 2026-11-03 `/test run` → ✅. The builder's diff (`5a0ba0f`) touches no judging files.
  Python: contract 38, acceptance 115 (+6 `live_capture` skipped; run with `-m live_capture`:
  6/6), unit 52; total 205 passed. Capture: unit 8/8, contract 20/20, `tsc` clean.
  `tutor prompts check` ok. Done-when 1–4 met (model choice, pydantic validation, SDK fence,
  §6.4 retry table, config errors before any call, §6.5 log lines, bodies, cost from
  `pricing.toml`). Skipped gate: Python lint/types, not set up yet (open `/pm` follow-up).
  Evals: none apply. Cost: $0.

### T-007 · M0 checkpoint: load one session, make one logged call
**Milestone:** M0 · **Size:** S · **Owner:** build
**Traces to:** M0 checkpoint.
**Done when:**
1. `tutor smoke --session <id>` loads one real session from the frozen copy,
validates it, and makes one `structured()` call through the wrapper with a throwaway
prompt `prompts/smoke/v1.md` (returning `{problem_slug}` from the problem title). One
complete line appears in `llm_calls.jsonl` with a non-zero `cost_usd`.
2. `tutor smoke --model provider:model` overrides the configured model for that run: the
   call and its log line use the given model. A malformed value, or a provider with no
   adapter, exits non-zero with the `LLMConfigError` message before any call. (Moved from
   T-006 Done-when 1, D-027.)
**Not included:** any real field; the smoke prompt is never used by a field; `--model` on
other commands (each adds it when it is built, e.g. the eval runner for M7).
**Test assets:** required. `/test write T-007` writes an acceptance test marked `llm` that
checks the log line and the validated output, and non-`llm` tests for `--model` using the
fake OpenAI server from `tests/contract/test_openai_adapter.py`.
**Log**
- 2026-11-03 `/pm idea` — Done-when 2 added: the `--model` flag, moved from T-006 because no
  command called an LLM there (D-027). Not new scope: it was already in M0. Size stays S.
- 2026-11-03 `/test write T-007`. Interface pinned with the human (D-029). Written:
  `tests/acceptance/test_t007_smoke.py`: 9 default tests (Done-when 1: the load, the call, one
  complete log line with cost, the frozen copy read and unchanged, the smoke prompt in the
  manifest, an unknown or excluded session failing before any call; Done-when 2: `--model`
  overrides config, and a bad value fails before any call), plus 1 `llm` test, the real call
  (≈ $0.001, `uv run pytest -m llm tests/acceptance/test_t007_smoke.py`, for the human to run).
  The fake OpenAI server moved to the shared `tests/_fake_openai.py`; the T-006 contract test's
  checks are unchanged (10/10). Result: 9 fail for the right reason (`smoke` isn't a command
  yet, and there's no `prompts/smoke/v1.md`). Rest of the suite unchanged (205 passed).
- 2026-11-03 `/build T-007` → 🔄. `src/tutor/smoke.py` (`SmokeOutput`, `run_smoke`), `tutor smoke`
  in `cli.py`, `prompts/smoke/v1.md` + its manifest entry (by hand), and `LLMClient.model_for()`
  made public so smoke reports the model without repeating the lookup order. Unit tests:
  `tests/unit/test_smoke_internals.py` (3). Suite: 217 passed, 6 skipped, 1 deselected. **Real
  call, run with the human's OK:** the `llm` test passed; `tutor smoke --session ebd80323…` →
  `{"problem_slug": "two-sum"}`, call `a78fa7f3e49a78b2`, 88 in / 37 out tokens, $0.00155,
  1.7 s, one complete `llm_calls.jsonl` line. Cost this session: ≈ $0.003 (2 calls). D-030.
- 2026-11-03 `/test run` → ✅. The builder's diff (`fd193a4`) touches no judging files. Python:
  contract 38, acceptance 124 (+6 `live_capture` skipped; run with `-m live_capture`: 6/6), unit
  55. The `llm` real-call test, rerun by the tester: 1/1 (≈ $0.0015). Capture: unit 8/8,
  contract 20/20, `tsc` clean. `tutor prompts check` ok. Done-when 1 and 2 met. Scope: the
  change making `LLMClient.model_for()` public is small and serves Done-when 2 (D-030); not
  scope creep. Skipped gate: Python lint/types, not set up (open `/pm` follow-up). **M0
  checkpoint met:** one captured session loads and validates, and one logged LLM call runs.

## Tasks — M1 (✅ done 2026-11-03)

M0 closed 2026-11-03. Planned in detail 2026-11-03 (`/pm plan`). Order:
**T-013 → T-008 → T-009 → T-010 → T-011 → T-012**. T-010 reuses T-009's time helper (§5.1),
and T-011 needs T-008, T-009 and T-010. Each `required` task goes `/test write` → `/build` →
`/test run`.

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-013 | Python lint + type gate: choose the tools with the human, configure them, make the current code pass, and give `/test run` the command | build | S | none | ✅ 2026-11-03 `/test run` | `/test run` gate table ("Lint + types", blocking); skipped in every verdict T-003 – T-007 |
| T-008 | `analysis.db` migrations: `0001_init.sql` + `migrate.py` (refuses the capture path) | build | M | required | ✅ 2026-11-03 `/test run` | arch §3.2–3.3 |
| T-009 | Condenser `c1`: `condense` / `render` / `change_summary`, `CondensedSession`, `Moment`, budget truncation | build | M | required | ✅ 2026-11-03 `/test run` | arch §5; eval-plan condensing tests; D-006, D-013 |
| T-010 | Deterministic fields: problem, time to finish, attempted at (UTC + local date), status table + `status_source`; set `capture.submits_reliable_since = 2026-11-04` in `tutor.toml` (D-024), whose T-003 test `/test write T-010` updates | build | M | required | ✅ 2026-11-03 `/test run` | arch §4.3, §5.1; D-014, D-019, D-020 |
| T-011 | Deterministic pipeline: `tutor analyze` writes `sessions` + `condensed_timelines`; `tutor rebuild-timelines`; `tutor check` | build | M | required | ✅ 2026-11-03 `/test run` | arch §5.6, §13; D-012 |
| T-012 | M1 checkpoint: all unit/contract tests green on the 8 real + hand-built sessions; token budget measured (max / median est. tokens recorded here) | test | S | required | ✅ 2026-11-03 `/test run` | M1 checkpoint; eval-plan condensing tests |

### T-013 · Python lint + type gate
**Milestone:** M1 · **Size:** S · **Owner:** build
**Traces to:** the `/test run` gate table ("Lint + types", blocking). Skipped in every verdict
from T-003 to T-007 because nothing was configured.
**Done when:**
1. A linter and a type checker, chosen with the human at `/build` and recorded in
   `docs/decisions.md`, are dev dependencies configured in `pyproject.toml`.
2. One command runs both and exits 0 on the current code: lint over `src/` and `tests/`, types
   over `src/` only (narrowed by the human at `/build`, D-031). The command is written in this
   task's log, and `/test run` uses it from then on.
3. The suite still passes (217 + 6 `live_capture`).
**Not included:** TypeScript lint (the capture code already has `tsc`); pre-commit hooks;
CI; rewriting code beyond what the tools flag.
**Test assets:** none. The gate is the check.
**Log**
- 2026-11-03 `/build T-013` → 🔄. The human chose the lean gate with mypy (D-031). Dev deps:
  ruff 0.17.3, mypy 2.4.1. `pyproject.toml`: `[tool.ruff.lint] select = ["E4","E7","E9","F"]`
  (named explicitly: ruff 0.17's default set is wider and flagged 24), and `[tool.mypy]` on
  `src/` with the pydantic plugin. Fixed the 2 mypy findings in builder code: the OpenAI adapter
  now builds its request with the SDK's typed params (a `tool` message raises), and
  `LLMResult(...)` is no longer subscripted at runtime. **Gate command:**
  `uv run ruff check src tests && uv run mypy` → all checks passed; no issues in 16 files.
  Suite: 217 passed, 6 skipped, 1 deselected.
- 2026-11-03 `/test run` → ✅. The builder's diff (`5460917`) touches no judging files.
  **Lint + types (first time this gate ran):** `uv run ruff check src tests && uv run mypy`, all
  checks passed, no issues in 16 files. Python: contract 38, acceptance 124 (+6 `live_capture`:
  6/6), unit 55. The adapter's request code changed, so the `llm` real-call test was rerun: 1/1
  (≈ $0.0015). Capture: unit 8/8, contract 20/20, `tsc` clean. `tutor prompts check` ok. Done-when
  1–3 met, with Done-when 2 narrowed to types on `src/` by the human (D-031). Note, not
  blocking: the adapter's new "a `tool` message raises" guard has no unit test. No caller sends
  one before `chat()` (M5).

### T-008 · `analysis.db` migrations
**Milestone:** M1 · **Size:** M · **Owner:** build
**Traces to:** architecture §3.2, §3.3; §2 (`db/migrate.py`, `tutor migrate`).
**Done when:**
1. `src/tutor/db/migrations/0001_init.sql` holds the §3.2 DDL exactly, with a header comment
   saying what happens to existing rows (§3.3). No migration file contains `IF NOT EXISTS`.
2. `tutor migrate` on a missing file creates `paths.analysis_db` with every §3.2 table and
   index, and records version 1 in `schema_migrations`. Running it again applies nothing and
   changes nothing.
3. Each migration runs in one transaction. A migration that fails partway leaves the database
   at the previous version, with no partial tables.
4. `migrate` refuses a target that resolves to `paths.capture_db` or `paths.eval_capture_db`,
   and opens neither file.
5. `src/tutor/db/migrations/manifest.json` records each migration's sha256. A contract test
   fails when a file and its entry differ.
6. The CHECK constraints reject bad values: an unknown `status`, `status_source`,
   `failure_type` or algorithm label, and a `truncated` other than 0 or 1.
**Not included:** writing any rows (T-011); the read-only connection for the Progress Agent
(M5, Part 2); the fixture DB (M5).
**Test assets:** required. `/test write T-008` writes the migration-manifest contract test, the
capture-path refusal, and acceptance tests for Done-when 2, 3 and 6.
**Log**
- 2026-11-03 `/test write T-008`. Interfaces pinned with the human (D-032). Written:
  `tests/contract/test_migrations.py` (11 tests: at least one migration; hashes match
  `migrations/manifest.json`; numbering with no gaps; no `IF NOT EXISTS`; refusal of both
  capture DBs by plain path, `..` path and symlink, and of a capture DB that doesn't exist yet,
  without creating it); `tests/acceptance/test_t008_migrations.py` (17 tests: Done-when 1, the
  schema equals architecture §3.2's DDL, plus a header about rows; Done-when 2, creates every
  table and index, version 1 recorded, second run a no-op, CLI default and `--db`, refusal exit
  1; Done-when 3, a failing `0002` rolls back to version 1 with no partial table or rows, then
  applies once fixed; Done-when 6, valid rows accepted, and 8 bad values rejected). Checked the
  tests against the §3.2 DDL directly: they pass on it. Result: 26 fail for the right reason
  (no `tutor.db`, no `migrate` command, no `0001_init.sql`); 2 contract tests pass vacuously
  while there are no files, and the at-least-one test covers that. Rest of the suite unchanged.
- 2026-11-03 `/test write T-008` (fix). The two Done-when 3 tests' hand-built `0001` now creates
  `schema_migrations`. Reason: in §3.2, `0001` creates `schema_migrations` itself; the tests'
  fake migrations didn't, so `migrate` failed before reaching the broken `0002`. Nothing the
  tests check was loosened: rollback to version 1, no partial table, no leftover rows, and
  the fixed migration then applies.
- 2026-11-03 `/build T-008` → 🔄. `src/tutor/db/`: `migrations/0001_init.sql` (§3.2 DDL copied
  programmatically from the architecture, plus a header on existing rows and rebuild cost),
  `migrations/manifest.json`, `migrate.py` (`discover`, `current_version`, `migrate`,
  `MigrationError`). `tutor migrate [--db]` added to `cli.py`. Each file runs as `BEGIN;` + file
  via `executescript` on an autocommit connection, the version row is inserted with bound
  params, then `COMMIT`; any error → `ROLLBACK` + `MigrationError` naming the file. Unit tests:
  `tests/unit/test_migrate_internals.py` (12). Gate clean (ruff; mypy 18 files). Suite: 257
  passed, 6 skipped, 1 deselected — T-008 contract 11/11, acceptance 17/17. D-033.
- 2026-11-03 `/test run` → ✅. The builder's diff (`6f1a31b`) touches no judging files; the one
  test change (`2fff4df`) came through `/test write` with a written reason. Lint + types clean
  (ruff; mypy 18 files). Python: contract 49, acceptance 141 (+6 `live_capture`: 6/6), unit 67.
  Capture: unit 8/8, contract 20/20, `tsc` clean. `tutor prompts check` ok. Done-when 1–6 met;
  also checked that the body of `0001_init.sql` is byte-identical to the §3.2 SQL block. Cost: $0.

### T-009 · Condenser `c1`
**Milestone:** M1 · **Size:** M · **Owner:** build
**Traces to:** architecture §5.1–§5.5, §4.1 (`ChangeSummary`, `Moment`, `CondensedSession`);
eval-plan condensing step and its unit tests; D-006, D-013, D-026.
**Done when:** `condense`, `render` and `change_summary` in `src/tutor/condense.py` meet §5,
checked on hand-built sessions:
1. **Every run and submit is kept, with its result** (eval plan). A backfilled submit
   (`ts=None`) comes after `final` as "SUBMIT (time not captured)".
2. **A snapshot every 2 minutes while the code changes, plus one at each run and submit**
   (eval plan). A tick whose code equals the last kept code is skipped. A run or submit on
   unchanged code gets `code=None` with `code_ref`. `opened` and `final` are always present.
3. **Elapsed times match the raw timestamps** (eval plan): `t0`, `t_end` and `duration_min`
   follow §5.1, and ties order `timed < run < submit < final`.
4. `change_summary` follows §5.3. A rewrite (≥ 50% changed) sets `rewrite`.
5. `render` follows §5.5. `error_detail` is cut at `condenser.error_max_chars` with
   "… [truncated]".
6. **A hand-built 60-minute session fits 16,000 estimated tokens** (eval plan). An
   over-budget session drops `timed` code earliest first, keeps its change summary, and sets
   `truncated`. If it's still over, `CondenseBudgetError` is raised.
7. Pure: the same input gives byte-identical `render` output. No I/O, clock or randomness.
**Not included:** storing timelines (T-011); measuring real sessions (T-012); stuck periods
(deferred, D-026); any LLM field.
**Test assets:** required. `/test write T-009` writes hand-built sessions with known
timestamps. Each eval-plan condensing test is a named acceptance test.
**Log**
- 2026-11-03 `/test write T-009`. Three spec gaps settled by the human (D-034, architecture
  §4.1/§5.2/§5.5 updated): `Moment.submit`, FINAL always last, and ` · REWRITE` in the render.
  Written: `tests/acceptance/test_t009_condenser.py` (28 tests): two hand-worked sessions
  checked moment by moment (captured submit, backfilled submit); the 4 eval-plan condensing
  tests by name (every run and submit kept; a snapshot every 2 min while code changes, plus
  each run and submit; elapsed times match; a 60-min worst-rate session fits 16k untruncated);
  opened and final always present; snapshot lag; `code_ref` targets; t0 and t_end; tie order;
  `change_summary` on 5 hand-worked cases (checked against `difflib` directly); render
  header, moment lines, backfilled line, REWRITE, error truncation, `est_tokens`; budget
  truncation (earliest timed first) and `CondenseBudgetError`; determinism. Result: 28 fail
  for the right reason (`No module named 'tutor.condense'`). Rest of the suite unchanged
  (257 passed).
- 2026-11-03 `/build T-009` → 🔄. `src/tutor/condense.py`: `CONDENSER_VERSION = "c1"`,
  `CondenseBudgetError`, `session_times` (the §5.1 helper T-010 reuses), `change_summary`,
  `condense` (one sorted walk over opened / ticks / events / final candidates, then backfilled
  submits, then budget truncation), `render`. `models.py`: `ChangeSummary`, `Moment` (with
  `submit`), `CondensedSession` (plus `language`, D-035). Unit tests:
  `tests/unit/test_condense_internals.py` (6). Gate clean (mypy, 19 files). Suite: 291 passed,
  6 skipped, 1 deselected; T-009 acceptance 28/28. Builder smoke run on the 8 frozen sessions
  (read-only): every run and submit kept, none truncated, est. tokens max 5,956 / median
  2,256. T-012 records these officially. D-035.
- 2026-11-03 `/test run` → ✅. The builder's diff (`e6227da`) touches no judging files. Lint + types
  clean (mypy, 19 files). Python: contract 49, acceptance 169 (T-009 28/28; +6 `live_capture`:
  6/6), unit 73. Capture: unit 8/8, contract 20/20, `tsc` clean. `tutor prompts check` ok.
  Purity checked by reading the module: it imports only `bisect`, `difflib`, `datetime`,
  `typing` and `tutor.models`, with no I/O, clock or randomness. Done-when 1–7 met. Scope: the
  added `CondensedSession.language` field is needed for §5.5's code fences and is recorded as
  D-035. Not creep, but architecture §4.1 doesn't list it yet (for `/architect`). Cost: $0.

### T-010 · Deterministic fields: problem, time to finish, attempted at, status
**Milestone:** M1 · **Size:** M · **Owner:** build
**Traces to:** architecture §4.2, §4.3, §5.1; eval-plan field table; D-014, D-019, D-022, D-024.
**Done when:** `src/tutor/fields/deterministic.py`:
1. **Problem** returns the session's slug, title, difficulty and tags.
2. **Time to finish** uses the same §5.1 helper as the condenser, so it equals
   `duration_min`: first event to the last captured submit, else the last event. It is
   rounded to 1 decimal.
3. **Attempted at** gives the first event in UTC and the local date in `time.timezone`
   (America/New_York). A session after 8 pm New York time gets the earlier local date, and a
   session on 2026-11-01 (the DST change) gets the right date.
4. **Status** follows every row of the §4.3 table, including `failed_output_limit` (D-022),
   `not_submitted` versus `unknown` by `submit_capture_reliable`, and an unmapped verdict:
   `unknown`, logged as `unmapped_verdict` without raising. `leetcode_verdict`, the test counts
   and `status_source` come from the final submit.
5. `tutor.toml` sets `capture.submits_reliable_since = "2026-11-04"` (D-024, the human's T-001
   decision). `/test write T-010` updates the T-003 test that asserts it is unset, with a
   written reason.
6. Nothing in this module calls an LLM or imports `tutor.llm`.
**Not included:** failure type or any LLM field (M3); writing rows (T-011).
**Test assets:** required. `/test write T-010` writes one acceptance test per status-table row
and the time zone and DST date cases.
**Log**
- 2026-11-03 `/test write T-010`. Interfaces pinned with the human (D-036). Written:
  `tests/acceptance/test_t010_deterministic.py` (31 tests):
  - Done-when 1: problem.
  - Done-when 2: time to finish ends at the last captured submit, or the last event; equals
    `condense().duration_min` on 4 sessions.
  - Done-when 3: 5 New York date cases checked against the IANA tz database (the day before in
    New York; 01:30 EDT and 01:30 EST across the DST change; 22:30 EST; after 8 pm), plus
    first event before the first snapshot, and the timezone read from settings.
  - Done-when 4: all 7 table rows, an unmapped verdict logged, `not_submitted` vs `unknown` by
    reliability, the final submit decides, runs aren't submits, backfill is `human_resubmit`,
    and the enum values.
  - Done-when 5: `submits_reliable_since` loads as 2026-11-04.
  - Done-when 6: no `tutor.llm` import.
  Also updated two asserts in `test_t003_skeleton.py` that required the cutoff to be unset.
  Reason: the human set 2026-11-04 in T-001 and T-010 writes it (Done-when 5); the T-003
  checks were written before that decision. Result: 33 fail for the right reason (no
  `tutor.fields`, no enums, cutoff not yet in `tutor.toml`). Rest of the suite unchanged.
- 2026-11-03 `/test write T-010` (fix). `test_t004_loader.py`'s `settings_for(since=None)` now
  loads a copy of `tutor.toml` without `submits_reliable_since`. Reason: its "unset → never
  reliable" case relied on the real file having no cutoff, which T-010 changes (Done-when 5).
  An env var can't unset a key, so the copy is the only true "unset". A miss in this task's
  first `/test write`, which updated the two T-003 checks but not this one. Nothing the test
  checks was loosened.
- 2026-11-03 `/build T-010` → 🔄. `models.py`: `Status`, `StatusSource`. New
  `src/tutor/fields/deterministic.py`: `problem`, `time_to_finish` (through `session_times`),
  `attempted_at` (`zoneinfo`), `status` (a `STATUS_BY_VERDICT` dict that reads row for row like
  §4.3, keyed by `Verdict`, plus the no-submit rules; unmapped verdicts logged), and
  `StatusResult`, kept in the field module because nothing else needs it before T-011.
  `tutor.toml`: `submits_reliable_since = "2026-11-04"`. Unit tests:
  `tests/unit/test_deterministic_internals.py` (3). Gate clean (mypy, 21 files). Suite: 325
  passed, 6 skipped, 1 deselected; `live_capture` 6/6, so the frozen sessions are still "not
  reliable". T-010 acceptance 31/31.
- 2026-11-03 `/test run` → ✅. The builder's diff (`34a4ed7`) touches no judging files; the one
  test change (`57b3c82`) came through `/test write` with a written reason. Lint + types clean
  (mypy, 21 files). Python: contract 49, acceptance 200 (T-010 31/31; +6 `live_capture`: 6/6),
  unit 76. Capture: unit 8/8, contract 20/20, `tsc` clean. `tutor prompts check` ok. Done-when
  1–6 met. Extra check on real data (read-only, frozen copy): status gives 7 `passed` + 1
  `failed_wrong_answer`, all `human_resubmit`, which matches the human's `verdicts.csv` for the
  8 sessions. Cost: $0.

### T-011 · Deterministic pipeline: `tutor analyze`, `rebuild-timelines`, `check`
**Milestone:** M1 · **Size:** M · **Owner:** build
**Traces to:** architecture §5.6, §13, §2 (`analyzer/pipeline.py`, `cli.py`); D-012.
**Done when:**
1. `tutor analyze [--since DATE]` loads sessions from `paths.capture_db` (`mode=ro`). In one
   transaction it upserts `problems`, `sessions` (T-010's facts, plus run and submit counts)
   and `condensed_timelines` (T-009 output, `est_tokens`, `truncated`) into a migrated
   `paths.analysis_db`. It refuses to run on an unmigrated DB.
2. Running it twice on the same capture leaves identical rows, except `loaded_at` and
   `built_at`.
3. `pipeline.jsonl` gets one line per session: `loaded`, `excluded` with its reason, or
   `condensed`.
4. `tutor rebuild-timelines` re-condenses every loadable session in one transaction. A stored
   timeline whose session no longer loads is kept and logged as `orphaned`.
5. `tutor check` lists `session_analysis` rows whose `condenser_version` differs from their
   timeline's, and exits non-zero when any exist.
6. The capture DB file is byte-identical after any of these commands. No `session_analysis`
   column is written.
**Not included:** LLM fields (M3–M4); the eval runner (M2); `--since` beyond a start-date
filter.
**Test assets:** required. `/test write T-011` writes acceptance tests on a tiny capture DB
for each Done-when.
**Log**
- 2026-11-03 `/test write T-011`. Interfaces pinned with the human (D-037). Written:
  `tests/acceptance/test_t011_pipeline.py` (18 tests, run in-process on a 4-session capture DB:
  passed, runs-only before the cutoff, excluded, and a later session for `--since`):
  - Done-when 1: hand-worked `sessions`, `problems` and `condensed_timelines` rows; the stored
    JSON re-renders to the stored text; refuses a missing or unmigrated DB without creating it;
    one transaction, with a config budget that fails on the 3rd session and leaves nothing
    written.
  - Done-when 2: a second run gives identical rows; a new submit updates in place.
  - Done-when 3: one log outcome per session, one run id.
  - Done-when 4: rebuild rewrites every timeline; orphan kept and logged; a failed rebuild
    changes nothing.
  - Done-when 5: `check` passes, passes when versions match, fails and names a stale session.
  - Done-when 6: capture DB byte-identical; no analysis rows written.
  - `--since` local date.
  Checked the expected values against the already-verified loader, condenser and fields
  first: all 3 sessions match, and the 600-token budget fails only on the 3rd. Result: 18 fail
  for the right reason (`analyze` is not a command yet). Rest of the suite unchanged.
- 2026-11-03 `/build T-011` → 🔄. `src/tutor/analyzer/pipeline.py`: `open_analysis_db` (`mode=rw`,
  so it never creates the file; refuses capture paths and old migrations), `analyze`,
  `rebuild_timelines`, `check`, `PipelineError`. Each command loads and condenses in memory,
  then writes everything in one `BEGIN … COMMIT` of upserts. CLI: `analyze [--since]`,
  `rebuild-timelines`, `check`. `migrate.refuse_capture` made public for reuse. Unit tests:
  `tests/unit/test_pipeline_internals.py` (7). Gate clean (mypy, 23 files). Suite: 350 passed,
  6 skipped, 1 deselected; T-011 acceptance 18/18. **Run on the live capture DB, read-only,
  into a scratch analysis.db:** 24 sessions stored and rebuilt, `check` ok, capture hash
  unchanged. Statuses: 11 `passed`, 2 `failed_too_slow`, 2 `failed_wrong_answer`, 9 `unknown`
  (`not_captured`: before the cutoff, no captured submit). Max 5,956 est. tokens, none
  truncated. D-038.
- 2026-11-03 `/test run` → ✅. The builder's diff (`c702044`) touches no judging files. Lint + types
  clean (mypy, 23 files). Python: contract 49, acceptance 218 (T-011 18/18; +6 `live_capture`:
  6/6), unit 83. Capture: unit 8/8, contract 20/20, `tsc` clean. `tutor prompts check` ok.
  Done-when 1–6 met. Read the code: the capture DB is only reached through `CaptureLoader(...,
  mode="ro")`; the one `mode=rw` connection is `analysis.db`. The small change in `migrate.py`
  (`refuse_capture` made public) is reuse, not creep. Cost: $0.

### T-012 · M1 checkpoint: real sessions condensed, token budget measured
**Milestone:** M1 · **Size:** S · **Owner:** test
**Traces to:** M1 checkpoint; eval-plan condensing tests and token budget.
**Done when:**
1. Every test is green: contract, acceptance, unit, `live_capture`, and lint/types (T-013).
2. All 8 frozen sessions condense with every run and submit kept and within budget. Max and
   median `est_tokens` are recorded in this task's log, against the ≈ 2,400 average in
   `session-format.md`.
3. The human reads the rendered timeline of 2 real sessions and confirms in this log that it
   matches what happened. This is a tester-owned task, so it can't close without that.
**Not included:** live-DB sessions beyond the frozen 8; any LLM call.
**Test assets:** required. A `live_capture` acceptance test over the frozen copy.
**Log**
- 2026-11-03 `/test write T-012`. Written: `tests/acceptance/test_t012_m1_checkpoint.py`
  (4 tests, `live_capture`, frozen copy opened immutable): all 8 condense; every run and submit
  is in its timeline; each fits the budget untruncated; the stored JSON re-renders identically.
  These check code that already exists, so they pass now: 4/4.
  **Token budget measured (Done-when 2), c1, default settings:** est. tokens per session
  484 / 773 / 1,209 / 1,352 / 3,160 / 3,419 / 4,952 / 5,956. **Max 5,956, median 2,256**,
  vs the ≈ 2,400 average in `session-format.md` and the 16,000 budget; none truncated.
  Two rendered timelines written locally (scratchpad, not committed: they hold the human's
  code) for the human's Done-when 3 review: `sort-colors` 81224169 (the Wrong Answer
  59/90 session, 24.3 min, 5 runs, 18 moments) and `coin-change` be762faa (6 runs, the most).
  Note: architecture §5.5's example of this sort-colors session says 24.4 min; the real
  duration is 24 min 20 s = 24.3, so the example was approximate. **Waiting on the human's
  confirmation.**
- 2026-11-03 **Human confirmation (Done-when 3):** the human read both rendered timelines
  (`sort-colors` 81224169, `coin-change` be762faa) and confirmed: "these timelines look
  correct". Ready for `/test run`.
- 2026-11-03 `/test run` → ✅. Since T-011's ✅, only tester commits (`1ed2b66`, `bf29755`).
  Done-when 1, every gate green: lint + types clean (ruff; mypy 23 files); contract 49;
  acceptance 218 (+10 `live_capture`: 10/10, including T-012's 4); unit 83; capture unit 8/8,
  contract 20/20, `tsc` clean; `tutor prompts check` ok. Done-when 2: measured and recorded
  above (c1: max 5,956, median 2,256 est. tokens, none truncated). Done-when 3: the human's
  confirmation is in this log. **M1 checkpoint met.** Cost: $0.

**Stuck periods → course correction (2026-11-03, D-026).** Measured on 26 real sessions
(`scripts/discovery/18_stuck_periods.py`), the "no edits for 6+ min" rule never fired, so stuck
periods are deferred. The timeline summary instead says whether the first approach was on the
right track and whether / when the user course-corrected. No condenser change (rewrite flags,
D-013, already show new approaches); M2 labels gain `course_correction`; M4's checklist checks it.

## Tasks — M2 (✅ done 2026-11-07)

Planned 2026-11-07. Already done ahead of the plan (in the session log): the `synthetic-spec`
skill, the spec checker, and 20 human-approved specs, each with LeetCode-checked final code
(D-039 – D-045). Order (after D-048): **T-016 → T-017 → T-019 (the human writes sessions; can start now) → T-021 → T-022 → T-023**; T-014 ✅; T-015 deferred to M7.
T-020 (labelling the real sessions) is human work and can happen any time before T-021.

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-014 | Migration `0002_add_prefix_sum.sql`: recreate `session_algorithms` with `prefix_sum` in the label CHECK, keeping rows; `AlgorithmLabel` gets the value | build | S | required | ✅ 2026-11-07 `/test run` | D-044; arch §3.3 |
| T-015 | Anthropic adapter (`adapters/anthropic.py`), the same contract as OpenAI's | build | M | required | ✅ 2026-11-14 `/test run` | arch §6; D-008, D-018 |
| T-016 | Eval cases + split guard (`tutor/evals/cases.py`) | build | M | required | ✅ 2026-11-07 `/test run` | arch §8.1, §8.2, §4.3 #1 |
| T-017 | Session checks (`evals/generate/checks.py`): validate the human's session files | test | M | required | ✅ 2026-11-07 `/test run` (the human confirmed) | arch §8.5; D-043 |
| ~~T-018~~ | ~~Session generator~~: dropped, the human writes the sessions (D-048) | — | — | — | dropped | arch §8.5; D-017, D-043 |
| T-019 | The human writes the 20 session files; each passes T-017's checks | test | M | required | ✅ 2026-11-07 `/test run` (the human confirmed) | arch §8.5; D-017 |
| T-020 | Label the 8 real sessions | test | M | required | ✅ 2026-11-07 (the human confirmed) | eval plan "Dataset"; D-026, D-039 |
| T-021 | Assemble `dev-v1` + test split, `cases.jsonl` per suite | test | S | required | ✅ 2026-11-07 `/test run` (the human confirmed) | arch §8.1; eval plan "Dataset" |
| T-022 | Eval runner, result record, `estimate`; overlap grader + keyword baseline | build | M | required | ✅ 2026-11-07 `/test run` | arch §8.2 – §8.4; eval plan algorithm metric |
| T-023 | M2 checkpoint: keyword baseline on `algorithm` dev-v1 → versioned record + baseline row | test | S | required | ✅ 2026-11-07 `/test run` (the human confirmed) | M2 checkpoint |

### T-014 · Migration 0002: `prefix_sum` label
**Milestone:** M2 · **Size:** S · **Owner:** build · **Traces to:** D-044; arch §3.3.
**Done when:**
1. `0002_add_prefix_sum.sql` recreates `session_algorithms` with `'prefix_sum'` added to the
   CHECK, in one transaction, copying existing rows. Its header says what happens to them.
2. The manifest gets 0002's hash. `tutor migrate` takes a version-1 DB to 2, and a fresh DB to 2.
3. Rows present before 0002 are still present after it. `prefix_sum` is accepted, an off-list
   label is still rejected, and `AlgorithmLabel` includes `prefix_sum`.
**Not included:** any other schema change.
**Test assets:** required (upgrade-with-rows and CHECK tests).
**Log**
- 2026-11-07 `/test write T-014`. Written: `tests/acceptance/test_t014_prefix_sum.py` (7 tests:
  0002 exists with a header on rows; fresh DB → [1, 2], then idempotent; v1 → [2]; v1 rows with
  algorithm labels survive; `prefix_sum` accepted, all 18 old labels accepted, `hashmap`
  rejected; primary key and `algorithms_label` index survive; `AlgorithmLabel` = the 19
  labels). Checked side effects on existing tests first (M1 lesson) and updated two T-008
  checks with this reason: 0002 legitimately changes the schema and the version list.
  "0001 is the §3.2 DDL" now compares a DB with only 0001 applied; "fresh migrate" expects
  [1, 2] and rows (1, init), (2, add_prefix_sum). Result: 6 fail for the right reason (no 0002,
  CHECK rejects `prefix_sum`, no `AlgorithmLabel`, T-008's [1, 2]); the rows and key/index tests
  pass vacuously until 0002 exists. Rest of the suite unchanged.
- 2026-11-07 `/build T-014` → 🔄. `0002_add_prefix_sum.sql`: the standard SQLite rebuild (new table
  with a 19-label CHECK, copy rows, drop, rename, recreate `algorithms_label`), with a header on
  rows and cost; manifest updated. `models.AlgorithmLabel` (19 values). Unit test: the enum
  equals the CHECK list of the newest migration that defines it. Gate clean. Suite: 358 passed,
  10 skipped, 1 deselected; `live_capture` 10/10; T-014 7/7, T-008 17/17.
- 2026-11-07 `/test run` → ✅. The builder's diff (`df9f1c5`) touches no judging files. Lint + types
  clean. Python: contract 49, acceptance 225 (+10 `live_capture`: 10/10), unit 84. Capture: unit
  8/8, contract 20/20, `tsc` clean. `tutor prompts check` ok. Extra: a copy of the M1 live-check
  `analysis.db` (version 1, 24 sessions and timelines) upgraded with `tutor migrate` → applied
  [2], all 24 + 24 rows intact. Done-when 1–3 met. Cost: $0.

### T-015 · Anthropic adapter
**Milestone:** M2 · **Size:** M · **Owner:** build · **Traces to:** arch §6.1, §6.4, §6.5; D-008, D-018.
**Done when:**
1. `adapters/anthropic.py` implements the D-027 adapter interface with native structured output
   (JSON schema). The SDK's own retries are off, the key is read from `ANTHROPIC_API_KEY`, and a
   missing key is `LLMConfigError`.
2. The same contract tests as OpenAI pass against a loopback fake Anthropic server: the
   schema is sent, 429, 5xx and timeouts are retried by the client only, 4xx is not retried, and
   the key is never logged.
3. `config/pricing.toml` has the generator model's price, entered by the human. One `llm`-marked
   real call succeeds and is logged with its cost.
**Not included:** `chat()` / tool use (M5); using Claude for any Part 1 field.
**Blocked on the human:** confirm `llm.generator` (`anthropic:claude-opus-5-5`) and its prices.
**Test assets:** required.
**Log**
- 2026-11-07 Unblocked. The human confirmed `llm.generator` = `anthropic:claude-opus-5-5` ("yes you
  can proceed"). Price from Anthropic's model table (claude-api reference, cached 2026-10-06):
  $4.00 input / $20.00 output per 1M tokens, entered in `config/pricing.toml` with `as_of =
  2026-11-07`. API facts for the tests: structured output is `output_config.format =
  {type: "json_schema", schema}` on `messages.create`, and the JSON comes back as the first `text`
  block. Opus 5.5 thinking is always on and can't be disabled (`thinking` omitted). Effort
  defaults to `medium`. `ANTHROPIC_BASE_URL` sets the base URL; `max_retries=0` turns off SDK
  retries.
- 2026-11-07 `/test write T-015`. Written: `tests/_fake_anthropic.py` (a loopback Messages API whose
  replies carry a thinking block before the text, plus refusals and errors);
  `tests/contract/test_anthropic_adapter.py` (13 tests: native `output_config.format` JSON schema
  with every object closed; no thinking-disable or sampling params; JSON read past the thinking
  block; tokens and cost at $4/$20; 500 → exactly 4 requests (SDK retries off); 429/529/timeout
  retried; 400/401 not; refusal → non-retryable error (D-047); key from env, never logged;
  missing key → config error before any request); `tests/acceptance/test_t015_anthropic_live.py`
  (1 `llm` test: a real logged call to `llm.generator`). Checked existing tests for an
  "anthropic has no adapter" assumption: none. Result: 13 fail for the right reason ("no adapter
  for provider 'anthropic' yet"). Rest of the suite unchanged.
- 2026-11-14 resumed in M7. `/test write` correction (the human approved): the deferral skip mark removed; the key assertion accepts `Authorization: Bearer` (anthropic SDK 2.x) as well as `x-api-key`.
- 2026-11-14 `/build`: `adapters/anthropic.py` (Messages API, `output_config.format` json_schema with every object closed and keywords outside the structured-output subset dropped, pydantic still enforces them; no thinking or sampling params; JSON from the first `text` block; `max_retries=0`; refusal → non-retryable error; key scrubbed), `adapters/schema.py` (the schema rewrite, shared, no SDK import), the client routes `anthropic:` models to it, `anthropic` 2.8.0 added. Unit tests: the existing schema tests cover the shared rewrite.
- 2026-11-14 `/test run` → ✅. Builder files touch no judging files (the correction above is the tester's). Contract 13/13 against the loopback fake; the `llm`-marked live call to `anthropic:claude-opus-5-5` passed and was logged with cost (< $0.01). Suite: 649 passed; ruff, mypy clean. Done-when 1–3 met.

### T-016 · Eval cases + split guard
**Milestone:** M2 · **Size:** M · **Owner:** build · **Traces to:** arch §8.1, §8.2 (split guard), §4.3 #1 (label fence).
**Done when:**
1. `tutor/evals/cases.py` loads `evals/data/<suite>/<split>/cases.jsonl` into a `Case` model.
   Real cases load their `Session` from the frozen copy, opened immutable. Synthetic cases load
   theirs from `synthetic_path`, and are refused unless `<id>.meta.json` says
   `"verdict": "accepted"`.
2. **Split guard:** reading `test` is refused unless `--split test --milestone <id>` is given and
   `<id>` is listed in `evals/test_approvals.json`. Paths are checked after resolving.
3. **Label fence (contract):** no module under `src/tutor/` outside `tutor/evals/` reads
   `evals/data/`, and the runner hands field functions a `Session`, never a `Case` or `expected`.
**Not included:** running fields or grading (T-022); writing cases (T-021).
**Test assets:** required (split-lock and label-fence contract tests).
**Log**
- 2026-11-07 `/test write T-016` (D-049). `tests/contract/test_eval_split_and_label_fence.py` (10:
  dev loads; test refused without a milestone, for an unapproved milestone, and with no approvals
  file; loads when approved; four path or case tricks refused; label fence) and
  `tests/acceptance/test_t016_cases.py` (15: all fields; 7 malformed cases; duplicate ids;
  synthetic session loads; unaccepted or missing meta refused; path escape refused; a real case
  from the frozen copy, unchanged, live DB untouched; missing file). Result: 24 fail on
  `No module named 'tutor.evals'`, and the label fence passes already.
- 2026-11-07 `/build T-016` → 🔄. `src/tutor/evals/cases.py`: `Case`, `SessionRef`, `load_cases` (the split
  lock in the loader, on resolved paths), `load_case_session` (frozen copy for real cases; a
  synthetic session is confined to its folder and needs an accepted meta), `CaseError`,
  `SplitLockedError`. Unit tests: 2. Gate clean.
- 2026-11-07 `/test run` → ✅. The builder's diff touches no judging files. T-016: contract 10/10,
  acceptance 15/15. Full suite green (T-015's tests skipped, deferred). Done-when 1–3 met. $0.

### T-017 · Session checks
**Milestone:** M2 · **Size:** M · **Owner:** test · **Traces to:** arch §8.5 checks; D-043.
**Done when:** `evals/generate/checks.py` rejects a generated session, with a logged reason, if:
1. it doesn't validate as `Session`, offsets don't increase, snapshots are under 5 s apart, or two
   snapshots in a row are identical;
2. its duration or run count is more than ±20% off the spec;
3. its final snapshot differs from `final_code/<id>.py`, or its submit verdict and counts differ
   from the spec;
4. **leak check:** a comment or any run output names a label (failure type, an algorithm label or
   its display name) or quotes a key fact. Code identifiers like `stack` or `heapq` are allowed,
   because real code has them;
5. it doesn't condense within the token budget.

Each rule is graded on hand-made passing and failing sessions.
**Not included:** generation (T-018).
**Test assets:** required (the check's own tests). Closes with the human's confirmation in the log.
**Log**

### T-018 · Session generator
**Milestone:** M2 · **Size:** M · **Owner:** test · **Traces to:** arch §8.5; D-017, D-043.
**Done when:**
1. `uv run python -m evals.generate.sessions --spec <id> | --all [--estimate]` calls
   `llm.generator` through `LLMClient.structured` with `prompts/generators/session/v1.md`. It
   refuses to run when the generator and `llm.default` share a provider.
2. The model writes only the lead-up snapshots (offsets plus code) and each Run's status and
   output. Code assembles the `Session`: a fixed base time, problem metadata, the human's final
   code as the last snapshot, and the submit copied from the spec.
3. Each session passes T-017's checks, or is rejected and logged. `<id>.json` and an unreviewed
   `<id>.meta.json` are written with their provenance. `--estimate` prints the cost and makes
   no calls.
4. One spec is generated end to end, with a real call (`llm` marker), and its cost recorded.
**Not included:** reviewing (T-019); a `tutor-eval` subcommand (the entry point is the tester's
module; D-046 amends §8.5).
**Test assets:** required (a fake-adapter run, the provider refusal, the estimate). Closes with
the human's confirmation.
**Log**

### T-019 · Generate and review the 20 sessions
**Milestone:** M2 · **Size:** M · **Owner:** test · **Traces to:** arch §8.5 human review; D-017.
**Done when:**
1. `--estimate` is shown to the human and approved before the `--all` run. The actual cost is
   recorded here.
2. All 20 sessions pass the checks. The human reads each rendered timeline, and `meta.json`
   records `accepted` or `rejected`. A rejected session is regenerated after a *general*
   prompt fix (rule 9), and the prompt version is bumped.
3. 20 are accepted, with the human's confirmation in this log.
**Not included:** splitting (T-021).
**Test assets:** required (the reviewed sessions are the asset). Closes with the human's
confirmation.
**Log**

### T-020 · Label the 8 real sessions
**Milestone:** M2 · **Size:** M · **Owner:** test · **Traces to:** eval plan "Dataset" (the human
labels algorithm, failure type, course correction, key facts); D-026, D-039.
**Done when:** for each frozen session the tester proposes `failure_type`, `algorithms`,
`course_correction`, `on_track_algorithms` and 2–4 key facts, each with a one-line reason read off
the rendered timeline. The human confirms or corrects every one, and they are stored as label
records for T-021. `check_specs.py --with-real` then counts their failure types and algorithms in
the balance.
**Not included:** new real sessions (a frozen-copy refresh is a later dataset version).
**Test assets:** required (the labels are the asset). Closes with the human's confirmation.
**Log**

### T-021 · Assemble dev-v1 and the test split
**Milestone:** M2 · **Size:** S · **Owner:** test · **Traces to:** arch §8.1; eval plan "Dataset".
**Done when:**
1. The 28 cases split **19 dev / 9 test** (D-045 re-proportions 20/10), balanced by status and
   by real vs synthetic. The human approves the split.
2. `evals/data/{failure,algorithm,timeline}/{dev,test}/cases.jsonl` are written in the §8.1
   format, with provenance and `dataset_version: dev-v1`, and their hashes are committed.
3. Test cases are reported by count only, anywhere a builder reads.
**Not included:** the `agent` suite (Part 2).
**Test assets:** required. Closes with the human's confirmation.
**Log**

### T-022 · Eval runner, result record, estimate
**Milestone:** M2 · **Size:** M · **Owner:** build · **Traces to:** arch §8.2 – §8.4; eval plan
algorithm metric ("any overlap counts", keyword baseline).
**Done when:**
1. `tutor-eval estimate` and `tutor-eval run --suite <s> --split dev [--model] [--repeats]` call
   the same field functions as the pipeline. They write `evals/results/<suite>/<run_id>.json`
   plus an `index.jsonl` line in the §8.3 format: every version, per-case outputs, cost, and
   aggregates overall / real / synthetic.
2. Every printed number carries its versions.
3. Tester-owned: `evals/graders/` with the §8.4 `Grader` interface, an algorithm overlap grader,
   and the keyword-matching baseline, each graded on hand-made outputs.
**Not included:** LLM fields (M3); judges (M4).
**Test assets:** required (grader tests, the result-record schema, the split lock through the runner).
**Log**
- 2026-11-07 `/test write T-022` (D-051). `evals/graders/{base,algorithm_overlap,keyword_baseline}.py`;
  `tests/acceptance/test_t022_graders.py` (16: the overlap rule including "nothing is not a hit",
  9 keyword cues; this caught a wrong bit-trick cue, now fixed); `tests/contract/test_eval_runner.py`
  (9: split lock through the runner, writing nothing; §8.3 fields; Session-only predictors;
  accuracy overall, real and synthetic; errors count as wrong; repeats and consistency; summary
  versions; estimate makes no calls; approved test run saves aggregates only). Result: the runner
  tests fail on `No module named 'tutor.evals.runner'`.
- 2026-11-07 `/build T-022` → 🔄. `src/tutor/evals/runner.py` (`run`, `estimate`, `summary_line`,
  `graders_for`, `predictor_named`), plus `tutor-eval run|estimate --suite --split --predictor
  [--repeats] [--milestone]`. A predictor exception becomes a scored error, and a test run keeps
  aggregates only. Gate clean (mypy, 26 files).
- 2026-11-07 `/test run` → ✅. The builder's diff (runner.py, cli.py) touches no judging files.
  Runner contract 9/9, graders 16/16, split lock and label fence 10/10. Full suite: 434 passed,
  23 skipped. $0.

### T-023 · M2 checkpoint
**Milestone:** M2 · **Size:** S · **Owner:** test · **Traces to:** M2 checkpoint.
**Done when:** `tutor-eval run --suite algorithm --split dev` with the keyword baseline as the
"model" writes a versioned result record ($0). The number goes in the Baselines table as
`algorithm — keyword baseline @ dataset dev-v1`, with its real-only and synthetic-only values.
**Test assets:** required.
**Log**

**Later milestones (one line each until M1 closes):** M2: specs + Claude generator
+ review loop, Anthropic adapter, dataset split, runner and result record with real/synthetic
breakdown. M3: algorithm and failure-reason fields with dev baselines. M4: timeline +
judge calibration. M5–M6 (Part 2) deferred until Part 1 is done (human, 2026-11-03).
M7: Gemini adapter, Part 1 model comparison, first test-split run.

## Tasks — M3 (✅ done 2026-11-07)

Planned 2026-11-07. Order: **T-024 → T-025 → T-026 → T-027 → T-028**. Algorithm first, because it
already has a bar to beat (keyword baseline 0.83). Model: `openai:gpt-5.5` (D-018). Estimated dev
cost at $5/$30 per 1M tokens: algorithm ≈ $0.30 per run, failure ≈ $0.65 per run; a 3-repeat run
(for the noise band) ≈ $1 and ≈ $2. `tutor-eval estimate` gives the real figure before each run.
The failure explanation is stored but not scored in M3: it needs the judge built in M4 (D-052).

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-024 | Algorithm field: `prompts/algorithm/v1.md` + `fields/algorithm.py`; runner predictor `algorithm` with `--model` | build | M | required | ✅ 2026-11-07 `/test run` | eval plan "Algorithm type"; arch §2, §6.3, §7, §8.2 |
| T-025 | Failure type rules + `FailureType`; `failure_type_exact` grader with rule/LLM split | build | S | required | ✅ 2026-11-07 `/test run` | eval plan "Failure type"; arch §6.3, §8.1, §8.3 |
| T-026 | Failure field (LLM part): `prompts/failure/v1.md` + `fields/failure.py`, type + explanation in one call; runner predictor `failure` | build | M | required | ✅ 2026-11-07 `/test run` | eval plan "Failure reason"; arch §6.3, §7 |
| T-027 | `tutor analyze` writes algorithms and failure fields to `analysis.db` | build | M | required | ✅ 2026-11-07 `/test run` | arch §1, §3.2, analyzer pipeline |
| T-028 | M3 checkpoint: both baselines with noise bands; a written finding on dev misses vs the keyword baseline | test | S | required | ✅ 2026-11-07 `/test run` (the human confirmed) | M3 checkpoint |

### T-024 · Algorithm field
**Milestone:** M3 · **Size:** M · **Owner:** build · **Traces to:** eval plan "Algorithm type"; arch §6.3, §7, §8.2; D-051.
**Done when:**
1. `algorithm(session, *, client) -> AlgorithmOutput` returns 1–2 `AlgorithmLabel`s from one
   `LLMClient.structured` call. The input is the final code plus the problem's title and tags (as
   hints, §6.3), never the verdict, run results or any `evals/data/` file.
2. `prompts/algorithm/v1.md` follows §7: front matter, `$` variables, a manifest entry; its
   version is pinned in `tutor.toml [prompts]`.
3. `tutor-eval run --suite algorithm --split dev --predictor algorithm --model openai:gpt-5.5`
   writes a result record that names the prompt version and sha, the model and the dataset, with
   real and synthetic accuracy listed separately.
4. Contract: a verdict sentinel never reaches the algorithm prompt; the label and SDK fences still
   pass. Acceptance tests use the fake LLM client, with no network.
5. One dev run (repeats 1) is recorded in the task log with versions, next to 0.83 @ keyword-v1.
**Not included:** tuning past v1 (that comes after the baseline); the noise band (T-028); writing
to `analysis.db` (T-027).

**Log**
- 2026-11-07 `/test write` — `tests/contract/test_algorithm_input.py` (1: no verdict, test count, run result or earlier code reaches the model, checked with sentinels) and `tests/acceptance/test_t024_algorithm.py` (14: labels from one call; final code, title and tags in the input; 0, 3 or unknown labels retried; logged with field and prompt version; explicit model; prompt pinned and in the manifest; every label offered and no dataset problem named; runner record names provider, model, prompt version and sha, cost and tokens per case, accuracy; no label reaches the field; provider error scored, not a crash; `predictor_named` takes a model; `--model` flag). Interfaces in D-054. All 15 fail for the right reason: the module, prompt and flag are missing.
- 2026-11-07 `/test write` correction (two test bugs found during `/build`; no expectation changed): `AlgorithmLabel.hash_map` → `HASH_MAP` (the enum's member names are uppercase), and the explicit-model test now gives its probe model a price, because the client correctly refuses an unpriced model (T-006).

- 2026-11-07 `/build T-024` → 🔄. `prompts/algorithm/v1.md`: the 19 labels, each with a one-line meaning, and the rules "label what the code does, not what the problem needs" and "tags are hints". It's in the manifest and pinned in `tutor.toml`. `fields/algorithm.py` (`AlgorithmOutput`, 1–2 labels; `algorithm()`, one `structured()` call). `runner.AlgorithmPredictor`: per-case cost and tokens from `last_usage`, and calls logged under the record's run id. The summary line names the prompt and model. `tutor-eval run|estimate --model`; `run` prints the estimate first. Tests: 15 from `/test write` + 5 unit; suite 449 passed / 23 skipped; ruff and mypy clean. **Dev eval:** `algorithm algorithm_overlap 0.94 @ prompt algorithm-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge — | real 1.00 (n=5), synthetic 0.92 (n=13) | errors 0 | consistency 1.00 | $0.0939 | run 20261108T015121Z-b0f94c13`, vs **0.83 @ keyword-v1** (+0.11). One miss (algorithm-dev-017, syn-019): it predicted `dfs_backtracking` for a recursive two-ends palindrome check labelled `two_pointers`, so the v1 description of dfs_backtracking ("including plain recursion") may be pulling it. Left for T-028's finding, not tuned now. The LLM fixed two keyword misses (dev-007 greedy, dev-013 sliding window). The estimate ($0.45) was 5× the actual: 861 tokens in and 31 out per call on average.
- 2026-11-07 `/test run` → ✅. Gates: 454 passed, 23 skipped (the T-015 tests, deferred), ruff and mypy clean. The builder's commit `36859db` touches no judging files (the `a7c88a9` test fix is the tester's own). Independent dev rerun: `algorithm algorithm_overlap 0.94 @ prompt algorithm-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge — | real 1.00 (n=5), synthetic 0.92 (n=13) | errors 0 | $0.0911 | run 20261108T015430Z-9bbe4850`, the same as the builder's run; +0.11 over 0.83 @ keyword-v1. Noise band: none recorded, and there is no earlier LLM number to regress from; T-028 measures it (3 repeats). Same single miss (algorithm-dev-017). Done-when 1–5 met.

### T-025 · Failure type rules + grader
**Milestone:** M3 · **Size:** S · **Owner:** build · **Traces to:** arch §6.3 rule table, §8.3 `by_decider`.
**Done when:**
1. `FailureType` (`StrEnum`, the six values in §3.2's CHECK) is in `models.py`.
2. `failure_rule(status) -> FailureType | None`: `passed` → `none`, `failed_too_slow` → `too_slow`,
   anything else → `None` (meaning the LLM decides).
3. The tester's `failure_type_exact` grader scores exact match. The runner reports `by_decider.rule`
   and `by_decider.llm` separately, so rules can't inflate the LLM number.
4. A dev run with a rules-only predictor (the LLM cases scored as errors) records rule-decided
   accuracy with versions.
**Not included:** the LLM call (T-026).

**Log**
- 2026-11-07 `/test write` — `evals/graders/failure_type_exact.py` (tester grader) and `tests/acceptance/test_t025_failure_rules.py` (16): FailureType = the CHECK list; the rules for all 7 statuses; 5 grader cases (exact match; a missing type scores 0; the explanation is not graded); the rules predictor through the runner (rule 1.00 n=2, llm 0.00 n=1, 1 error, summary shows both); the decider split taken from the case, not the output; the algorithm suite has no split. Interfaces in D-055. 10 fail for the right reason (missing `FailureType`, `fields/failure.py`, failure graders and predictor); the 6 grader and no-split tests pass.
- 2026-11-07 `/build T-025` → 🔄. `models.FailureType`; `fields/failure.py` (`RULES`, `failure_rule`); runner: `graders_for("failure")`, `FailureRulesPredictor` (`rules-v1`, uses `deterministic.status`), each row's `decider` taken from the case's `rule_decided` tag, `aggregates.by_decider`, and the summary line shows both halves. Tests: 16 from `/test write` + 3 unit; suite 473 passed / 23 skipped; ruff and mypy clean. **Dev eval (rules only):** `failure failure_type_exact 0.53 @ predictor failure_rules@rules-v1, dataset dev-v1, condenser c1, judge — | real 0.83 (n=6), synthetic 0.38 (n=13), rule 1.00 (n=10), llm 0.00 (n=9) | errors 9 | $0.0000`. The rules agree with every rule-decided human label; the 9 LLM cases are errors until T-026.
- 2026-11-07 `/test run` → ✅. Gates: 473 passed, 23 skipped (T-015, deferred), ruff and mypy clean. The builder's commit `53ee0b3` touches only `src/` and `tests/unit/`. Independent rerun: `failure failure_type_exact 0.53 @ predictor failure_rules@rules-v1, dataset dev-v1, condenser c1, judge — | rule 1.00 (n=10), llm 0.00 (n=9) | errors 9 | $0.0000`, the same as the build. Rule-decided baseline row added. Done-when 1–4 met.

### T-026 · Failure field (LLM part)
**Milestone:** M3 · **Size:** M · **Owner:** build · **Traces to:** eval plan "Failure reason"; arch §6.3, §7.
**Done when:**
1. `failure(session, *, client) -> FailureOutput(type, source, explanation)`. The rule from T-025
   runs first; otherwise one structured call reads the rendered condensed timeline (`condense` +
   `render`, rule 3) plus the verdict, test counts and error.
2. When status is `not_submitted` or `unknown`, `none` is not allowed, and the prompt says the
   outcome was unknown or not submitted. When status is `passed`, the explanation is NULL.
3. `prompts/failure/v1.md` follows §7 and is pinned.
4. A dev run records failure type accuracy, LLM-decided and rule-decided, with versions.
   Explanations are kept in the record, unscored (D-052).
5. Contract: the human's labels (`expected`) never reach the prompt; one condenser.
**Not included:** judging the explanation (M4).

**Log**
- 2026-11-07 `/test write` — `tests/acceptance/test_t026_failure.py` (12): passed → none by rule with no call; too_slow keeps the rule type and takes only the LLM explanation; wrong answer decided by the model; the model may not answer `none` (3 statuses); not submitted / unknown named in the prompt; the input is `render(condense())` unchanged plus verdict, counts and error; logged with field and prompt version; prompt pinned, in the manifest, offering all 5 non-none types and naming no dataset problem; runner record (deciders split, versions, $0 for the no-call case, cost 0.04); no key fact, note or label reaches the model. Interfaces in D-056. All 12 fail for the right reason (no `failure()`, prompt or predictor).
- 2026-11-07 `/build T-026` → 🔄. `prompts/failure/v1.md`: 5 type definitions; the rules "base the answer only on the timeline" and "never-submitted is usually did_not_finish unless the code shows a clearer cause"; `$decided` tells the model when the verdict already fixed the type. It's pinned and in the manifest. `fields/failure.py`: `failure()` (passed: no call; too slow: rule type plus LLM explanation; otherwise the LLM decides; `none` is not in the model's schema) and `FailureLLMOutput`, `FailureOutput`, `FailureResult`. `runner.FailurePredictor`. Tests: 12 from `/test write` + 3 unit; suite 488 passed / 23 skipped; ruff and mypy clean. **Dev eval:** `failure failure_type_exact 0.95 @ prompt failure-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge — | real 0.83 (n=6), synthetic 1.00 (n=13), rule 1.00 (n=10), llm 0.89 (n=9) | errors 0 | consistency 1.00 | $0.2176 | run 20261108T021736Z-cc3302f2` (estimate $0.34). One LLM miss: failure-dev-003 (real) is labelled `wrong_approach`; the model said `edge_case_missed`, citing a `while L < R` bound that skips the last element. It's a judgment boundary, and is left for T-028's finding. The 13 explanations are stored, unscored (D-052).
- 2026-11-07 `/test run` → ✅. Gates: 488 passed, 23 skipped (T-015, deferred), ruff and mypy clean. The builder's commit `393a83d` touches only `src/`, `prompts/` (not judges), `tutor.toml` and `tests/unit/`. Independent rerun: `failure failure_type_exact 0.89 @ prompt failure-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge — | rule 1.00 (n=10), llm 0.78 (n=9) | errors 0 | $0.2360 | run 20261108T022658Z-c7af78b0`, against the build run's llm 0.89. Same code and prompt, so it's **noise, not a regression**: one case flipped, failure-dev-016 (labelled did_not_finish; run 1 did_not_finish, run 2 implementation_bug, citing real link bugs in unfinished code). Its `consistency` of 1.00 is within a run only (repeats 1); across runs the answer changed. This is the first sign of the noise band, which T-028 measures with 3 repeats. failure-dev-003 missed both times. Done-when 1–5 met.

### T-027 · Pipeline writes the LLM fields
**Milestone:** M3 · **Size:** M · **Owner:** build · **Traces to:** arch §1, §3.2 (`session_analysis.failure_*`, `session_algorithms`).
**Done when:**
1. `tutor analyze [--model]` fills `failure_type`, `failure_type_source`, `failure_explanation` and
   `session_algorithms` rows, through the same field functions the runner calls (§8.2).
2. Re-running is idempotent: there are no duplicate algorithm rows, and `field_provenance` records the prompt
   version and model per field.
3. An LLM error on one session is logged and leaves that session's LLM fields NULL; the run goes
   on to the other sessions.
4. Acceptance tests run on a hand-built session with the fake client; no network.
**Not included:** the timeline summary (M4); re-analysis triggers.

**Log**
- 2026-11-07 `/test write` — `tests/acceptance/test_t027_pipeline_llm.py` (8, fake LLM that answers by schema): fields written for passed / unknown / wrong-answer sessions (rule `none`, LLM type and explanation, labels, condenser_version); no failure call for a passed session; provenance names prompt, model, run and a `call_id` that joins to `llm_calls.jsonl`; a re-run replaces rows; an LLM error leaves one field NULL, the run goes on, and `llm_field_failed` is logged; a config error writes nothing; without `--llm` there are no calls and no LLM rows; the CLI has `--llm` and `--model`. Interfaces in D-057 (opt-in `--llm`). All 8 fail for the right reason. The T-011 tests stay unchanged (analyze without `--llm`).
- 2026-11-07 `/build T-027` → 🔄. `pipeline.analyze(..., llm, client, model)`: with `llm`, `client.price_for` checks both fields first (a config error writes nothing); `_llm_rows` runs `failure()` and `algorithm()` per session (the runner's functions), catches `LLMError` per field (logged as `llm_field_failed`, field left NULL), and builds the `session_analysis` upserts, a delete + insert for `session_algorithms` and `field_provenance`, all in the facts' one transaction. `FailureResult.call_id`; `LLMClient.price_for`; `tutor analyze --llm --model`. Tests: 8 from `/test write` + 3 unit; T-011 / T-012 unchanged and passing; suite 499 passed / 23 skipped; ruff and mypy clean. Dev eval: n/a (field functions unchanged). Not run on real data: that costs money and is the human's call.
- 2026-11-07 `/test run` → ✅. Gates: 499 passed, 23 skipped (T-015, deferred), ruff and mypy clean. The builder's commit `5346d95` touches only `src/`, `tests/unit/` and the tracker. No dev eval: the field outputs are unchanged (`FailureResult` only gains `call_id`; `LLMClient.price_for` only reads), and the T-024 / T-026 acceptance tests still pass. Done-when 1–4 met (idempotent re-run, per-field error isolation, provenance joining to `llm_calls.jsonl`, fake client only). Not run on real data (the human's call).

### T-028 · M3 checkpoint
**Milestone:** M3 · **Size:** S · **Owner:** test · **Traces to:** M3 checkpoint "dev baseline recorded per field".
**Done when:**
1. Algorithm and failure dev runs with `--repeats 3`: value, noise band and consistency recorded
   in Baselines with versions.
2. A written finding in the task log: which dev cases the model misses, which the keyword baseline
   misses, and whether the model beats it where there is no code cue (e.g. DP, backtracking; the
   human's note, 2026-11-07).
3. The human confirms the finding.
**Not included:** prompt v2 (a new task, after the finding); the test split (M7).

**Log**
- 2026-11-07 `/test` (one pass, at the human's request): `--repeats 3` on both fields.
  `algorithm algorithm_overlap 0.94 @ prompt algorithm-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge — | real 1.00 (n=5), synthetic 0.92 (n=13) | errors 0 | $0.2928 | run 20261108T024058Z-27b953d5`
  and `failure failure_type_exact 0.96 @ prompt failure-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge — | rule 1.00 (n=10), llm 0.93 (n=9) | errors 0 | $0.6867 | run 20261108T024206Z-5e2a1fa7`.
  The record's `consistency` (0.94, 0.32) compares whole outputs; for failure that includes the explanation's wording, so 0.32 understates it. Type and label consistency, computed from the records, are in Baselines.
  **Finding** (5 runs per field: 2 single + 3 repeats):
  1. **Algorithm: one stable miss, no noise.** All 5 runs scored 0.94. algorithm-dev-017 (Valid Palindrome, a recursive two-ends check, labelled `two_pointers`) was answered `dfs_backtracking` 5/5. v1 describes dfs_backtracking as "including plain recursion that explores choices"; recursion that explores no choice is read as backtracking. A rule-level fix exists ("recursion that walks inward from both ends is two_pointers"), but it is unproven on n=1. The human decides: v2 task, relabel, or leave.
  2. **Algorithm: the label choice varies, the score doesn't.** dev-011 (1 or 2 graph labels) and dev-014 (bfs vs bfs + tree_traversal) change between runs. "Any overlap counts" absorbs it, so it is correct 5/5.
  3. **Failure: dev-003 is a stable disagreement.** It is right 1/5: `edge_case_missed` 4 times vs the human's `wrong_approach` (real Sort Colors session; an off-by-one loop bound in a selection sort). It's a label-boundary case: is the idea wrong, or an edge case of a workable idea? The human decides whether the label stands.
  4. **Failure: dev-016 is noise.** It's right 4/5 (`did_not_finish`, once `implementation_bug`): an unfinished LRU Cache that also has real link bugs. Both readings are visible in the session, so this is the source of the ±0.11 band and is not a prompt fix.
  5. **vs the keyword baseline (the human's DP / backtracking point).** The model beats keywords where the code has no cue: dev-007 (greedy, keyword found nothing) and dev-013 (sliding window, keyword said two_pointers). But in this dev set, the dynamic_programming and dfs_backtracking cases (dev-003, dev-010, dev-011) *do* have cues the keywords catch. So the dev set barely tests the human's concern, and the +0.11 margin rests on 2 cases. That is a coverage gap for the next dataset version (cue-free DP / backtracking), not something to tune.
  Cost: $0.98. Needs the human's confirmation of findings 1 – 5 (and a decision on 1 and 3) to close.
- 2026-11-07 **The human confirmed findings 1 – 5.** Labels are unchanged (no decision to relabel dev-003 or dev-017, so `dev-v1` stands), and there is no prompt v2 now. → ✅; **M3 ✅**. Gates at close: 499 passed, 23 skipped; ruff and mypy clean.

## Tasks — M4 (✅ done 2026-11-08)

Planned 2026-11-07. Order: **T-029 → T-030 → T-031 → T-032 → T-033 → T-034 → T-036 → T-037 → T-035** (T-036 added 2026-11-08; T-037 added 2026-11-08, it blocks T-035). The
timeline is the hardest field to label and grade (eval plan, build order), so the judge is
trusted only after it agrees with the human's hand grades at ≥ 85% (rule 8). **Human work in
M4:** approaches and final approach for the 8 real sessions (T-029), hand grades for 20 timeline
summaries (T-033) and 20 failure explanations (T-034). Judge model: `openai:gpt-5.5`, the same
model as the fields, because the Anthropic adapter is deferred to M7 (D-048). Calibration measures
whether that matters (D-058). Estimated dev cost: timeline ≈ $0.40 per run, the judge ≈ $0.40 per
graded run; the checkpoint with 3 repeats ≈ $3.

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-029 | Timeline labels for the 8 real sessions: approaches, final approach (the human's) | test | M | required | ✅ | eval plan "Dataset", "Summary checklist"; arch §8.1 |
| T-030 | `timeline` suite: dev/test `cases.jsonl` on the existing split, frozen by hash | test | S | required | ✅ | arch §8.1; D-050 |
| T-031 | Timeline field: `prompts/timeline/v1.md` + `fields/timeline.py`; runner predictor; `analyze --llm` writes `timeline_summary` | build | M | required | ✅ | eval plan "Timeline summary"; arch §6.3, §7 |
| T-032 | Runner support for LLM-judge graders: client in `GradeContext`, judge versions in the record, `(uncalibrated)` from `evals/calibration.json` | build | S | required | ✅ | arch §8.3, §8.4; rule 8 |
| T-033 | Timeline judge + calibration: `prompts/judges/timeline/v1.md`, checklist grader, 20 hand-graded summaries, agreement recorded | test | M | required | ✅ | eval plan "Checking the judge"; rule 8 |
| T-034 | Failure-explanation judge + calibration: 20 hand-graded explanations from the stored M3 runs | test | M | required | ✅ | eval plan "Failure explanation"; D-052 |
| T-036 | Timeline prompt v2: a general definition of "on the right track"; measured against v1 with the calibrated judge | build | S | required | ✅ | eval plan "Summary checklist" (first approach on the right track); T-033 finding |
| T-037 | Runner: failure suite graded by the explanation judge; "calibrated" needs an accepted decision | build | S | required | ✅ | eval plan "Failure explanation"; rule 8; D-063, D-067 |
| T-035 | M4 checkpoint: timeline checklist and explanation baselines on dev with calibrated judges, 3 repeats | test | S | required | ✅ | M4 checkpoint |

### T-029 · Timeline labels for the real sessions
**Milestone:** M4 · **Size:** M · **Owner:** test · **Traces to:** eval plan "For each session, I write … whether the first approach was on the right track … key facts"; arch §8.1 `timeline` expected.
**Done when:**
1. Each of the 8 real sessions in `evals/data/sessions/real/labels.jsonl` has `story.approaches[]`
   (in order, plain words) and `story.final_approach`. The tester proposes them from the session;
   the human confirms or corrects each one.
2. `course_correction` and `key_facts` (already the human's, T-020) are unchanged, or changed with a
   written reason.
3. The human's confirmation is in the log.
**Not included:** the synthetic sessions (their specs already have the story); the test split's
content in any log (counts only).

**Log:**
- 2026-11-08 · `/test write` — `tests/acceptance/test_t029_real_timeline_labels.py` (5 tests): approaches and final approach present for all 8, a correction means ≥ 2 approaches, the T-020 labels pinned by hash. 2 fail as expected (no approaches yet), 3 pass. Tester proposes the 6 dev sessions' labels; the 2 test-split sessions are written by the human without the tester opening them.
- 2026-11-08 · human confirmation — the human confirmed the tester's 6 dev-session proposals (approaches + final approach) and wrote the 2 test-split sessions' labels by hand; the tester did not open them. T-020 labels unchanged (hash pin passes). Manifest rebuilt: only `labels.jsonl`'s hash changed; every cases file is byte-identical, so `dev-v1`/`test-v1` stand. Tests 504 passed, ruff + mypy clean. Awaiting `/test run`.
- 2026-11-08 · `/test run` ✅ — contract 72, acceptance 332, unit 100 passed; ruff + mypy clean. Diff is labels, manifest, the T-029 test and tracker only (no application code; no builder diff). No eval run: no LLM field changed, and the failure/algorithm cases are byte-identical. Human confirmation in the log above.

### T-030 · Timeline suite
**Milestone:** M4 · **Size:** S · **Owner:** test · **Traces to:** arch §8.1.
**Done when:**
1. `evals/data/timeline/{dev,test}/cases.jsonl` holds one case per session. Each session stays in the
   split it has in dev-v1, so no test session moves. `expected = {checklist: {approaches,
   course_correction, final_approach, outcome}, key_facts}`; `outcome` comes from the verdict (a fact).
2. The timeline files are added to `evals/data/manifest.json`, and the frozen-dataset contract test covers them.
3. `dataset_version` is `dev-v1` / `test-v1` (a new suite; no existing case changes).
**Not included:** grading (T-033).
**Log:**
- 2026-11-08 · `/test write` — `evals/build/build_dataset.py` now also writes `evals/data/timeline/{dev,test}/cases.jsonl` (19 dev / 9 test, one per session, same split as dev-v1; outcome from the verdict, D-059); manifest updated; failure/algorithm cases byte-identical. `tests/acceptance/test_t030_timeline_suite.py` (10 tests) and the frozen-dataset contract test now covers the timeline suite: 13 pass. No new labels: the checklist is assembled from the human's confirmed specs and T-029 labels. Needs the human's confirmation of the assembled suite to close.
- 2026-11-08 · human confirmation — the human accepted the assembled suite (asked for /test run after reviewing the summary; the corrected-session gap went to Deferred as dataset v2).
- 2026-11-08 · `/test run` ✅ — contract 72, acceptance 342, unit 100 passed; ruff + mypy clean. Diff: builder script, timeline cases, manifest, tests, docs; no application code. failure/algorithm cases unchanged, so the M3 baselines stand. No eval run: no LLM field exists for this suite yet (T-031).

### T-031 · Timeline field
**Milestone:** M4 · **Size:** M · **Owner:** build · **Traces to:** eval plan "Timeline summary … 3–5 sentences"; arch §6.3, §7.
**Done when:**
1. `timeline(session, *, client, settings, run_id, model=None)` makes one structured call on
   `render(condense(session))` (rule 3) and returns a 3–5 sentence summary.
2. The prompt follows §7 and is pinned. The contract checks that no label from `expected` reaches it.
3. The runner predictor `timeline` writes a result record (ungraded until T-033, apart from the
   sentence count). `tutor analyze --llm` fills `timeline_summary` plus a `timeline_summary`
   provenance row.
4. One dev run, recorded with versions.
**Not included:** the judge (T-032, T-033); tuning.
**Log:**
- 2026-11-08 · `/test write` — `tests/acceptance/test_t031_timeline.py` (6: one call, the one condenser's render, empty summary retried, logging, prompt pinned and length-stating with no dataset slug, runner record with versions/cost/sentence grade), `tests/acceptance/test_t031_pipeline.py` (5: summary + provenance per session, rendered input, a timeline error NULLs only that field, nothing without --llm, schema already has the column), `tests/contract/test_timeline_input.py` (no `expected` label or case text reaches the model), grader `evals/graders/sentence_count.py` + `tests/acceptance/test_t031_sentence_grader.py` (14, pass). **Changed with reason:** `test_t027_pipeline_llm.py` — its Router now answers the timeline schema and its call/provenance counts include the timeline field (5→8), because T-031 adds a third field to `analyze --llm`. Interfaces D-060. 13 fail as expected (no `tutor.fields.timeline`, no `timeline` predictor, nothing written); 14 grader tests pass.
- 2026-11-08 · `/build` — `prompts/timeline/v1.md` (pinned, manifest), `src/tutor/fields/timeline.py`, `TimelinePredictor` + `graders_for("timeline")`, `analyze --llm` writes `timeline_summary` + provenance (call order failure → timeline → algorithm; each field fails alone) and price-checks the timeline up front. Unit: `tests/unit/test_timeline_field.py` (5), `test_pipeline_llm_rows.py` updated for the third field (+1). 546 passed; ruff + mypy clean. Dev run `20261108T141431Z-4b33ea4c`: **timeline at_most_5_sentences 1.00 @ prompt timeline-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge —** (real 1.00 n=6, synthetic 1.00 n=13), errors 0, $0.44. Not tuned (out of scope). Seen for T-033, not acted on: on the Sort Colors dev case the summary calls the first approach on track, where the human's label says off track.
- 2026-11-08 · `/test run` ✅ — contract 73, acceptance 367, unit 106 passed; ruff + mypy + `prompts check` clean. Builder diff touches no judging file; failure/algorithm field code and prompts unchanged (manifest only gained `timeline/v1.md`, keys re-sorted). Tester dev run `20261108T141804Z-9a806311`: timeline at_most_5_sentences **1.00** @ prompt timeline-v1, model openai:gpt-5.5, dataset dev-v1, condenser c1, judge — (real 1.00 n=6, synthetic 1.00 n=13), errors 0, $0.44; matches the builder's run. Content is unscored until the judge (T-033).

### T-032 · Runner support for judge graders
**Milestone:** M4 · **Size:** S · **Owner:** build · **Traces to:** arch §8.3 `judge`, §8.4 `GradeContext.client`; rule 8.
**Done when:**
1. A grader with `kind == "llm_judge"` receives `GradeContext(client=…)`. Its calls are logged and
   their cost is added to the record.
2. `record["judge"] = {name, version, provider, model, calibrated}`. `calibrated` is true only if
   `evals/calibration.json` lists that judge version with agreement ≥ 0.85.
3. `summary_line` prints `judge <name>-<version>` and `(uncalibrated)` when it applies.
**Not included:** any judge prompt (tester-owned, T-033).
**Log:**
- 2026-11-08 · `/test write` — `tests/acceptance/test_t032_judge_runner.py` (16: judge gets the injected client; calls logged under the record's run id; judge cost per row and in the total; a failing judge is a scored error; `by_metric`; `record["judge"]` with provider/model; `calibrated` needs the exact version at ≥ 0.85, 6 cases; `summary_line` judge name and `(uncalibrated)`; the committed calibration file is well formed) and `evals/calibration.json` (empty `entries`). Interfaces D-061; `by_metric` added because a judge emits several metrics and `accuracy` reads only the first. 15 fail as expected (`run()` takes no `graders`), 1 passes.
- 2026-11-08 · `/build` — `run(..., graders=None, judge_client=None)`: judges get `GradeContext(client=…)` and the record's `run_id`; per-row `judge_cost_usd` folded into `cost_usd_total`; a raising judge is a scored `judge: …` error; `aggregates.by_metric`; `record["judge"]` via `_judge_info` / `_is_calibrated` (exact version, ≥ 0.85, missing or malformed file = uncalibrated); `summary_line` prints `judge <name>-<version> (uncalibrated)`. Unit: `tests/unit/test_runner_judge_internals.py` (4). 566 passed; ruff + mypy clean. No eval run: no field or prompt changed, and suites with no judge still print `judge —`.
- 2026-11-08 · `/test run` ✅ — contract 73, acceptance 383, unit 110 passed; ruff + mypy clean. Builder diff: runner, its unit test, tracker; no judging file. Free regression check through the changed runner: algorithm keyword baseline 0.83 @ keyword-v1, dev-v1, judge — (= baseline); failure rule-decided 1.00 @ rules-v1, dev-v1, judge — (= baseline). $0.

### T-033 · Timeline judge and calibration
**Milestone:** M4 · **Size:** M · **Owner:** test · **Traces to:** eval plan "Summary checklist", "Checking the judge".
**Done when:**
1. `prompts/judges/timeline/v1.md` grades the six checklist items one by one: every approach;
   first-approach / course-correction; no invented correction; final approach and outcome; no
   invented events; ≤ 5 sentences, counted by code, not the judge. Metric: % of items met.
2. Calibration set: 20 timeline summaries from **dev** runs. The tester proposes a grade per item;
   the human decides every one. Agreement is measured item by item.
3. The agreement is recorded in `evals/calibration.json`, the tracker's Judge calibration table and
   `docs/decisions.md`. If it is under 85%, the judge is revised (v2) and re-measured; the summaries
   are never edited to fit the judge.
4. The human's confirmation is in the log.
**Not included:** the timeline prompt (T-031); test-split outputs.
**Log:**
- 2026-11-08 · `/test write` — judge prompt `prompts/judges/timeline/v1.md` (pinned), `evals/graders/timeline_judge.py`, `GradeContext.session` in `evals/graders/base.py`, `evals/calibrate/agreement.py` + `calibrate_judge.py`, `tests/acceptance/test_t033_timeline_judge.py` (11: scoring, code-counted length the judge can't overrule, n/a correction item, judge inputs, prompt pinned with no dataset slug, agreement maths incl. the always-yes check; 9 pass, 2 runner-wiring tests fail as expected and need a short `/build`). Interfaces D-062. Calibration set drafted: 20 dev summaries (all 19 from run `20261108T141431Z-4b33ea4c` + dev-008 from `20261108T141804Z-9a806311`, chosen because it claims a switch that didn't happen); 97 graded items, tester proposes 90 met / 7 not met; awaiting the human's grades (`v1.draft.jsonl`, not committed).
- 2026-11-08 · human grades — the human reviewed all 20 (notes on #3, #9, #11, #16, #17, #20; the rest confirmed). Their definition of on track (no pivot needed; too slow is off track) is D-063 and goes into T-036. **Dataset change (rule 10):** the human relabelled syn-003 as a pivot at minute 8 to a second, still-wrong approach → `timeline/dev` is now **dev-v2** (failure / algorithm / timeline-test cases byte-identical); spec checker rule relaxed to "wrong_approach ⇒ first approach off track"; T-030 and frozen-dataset tests updated for dev-v2. Calibration set committed and frozen: 95 graded items, 90 met / 5 not met (all "first approach"). Pass condition: agreement ≥ 0.85 and ≥ 70% of the not-met items caught (4 of 5).
- 2026-11-08 · calibration run `20261108T154739Z-dd1be3e6`: **timeline-judge v1 @ openai:gpt-5.5 agreement 1.00 (n=95), misses caught 5/5** (pass condition D-063: ≥ 0.85 and ≥ 4/5), $0.64. Reasons read for the misses and the relabelled session: each names the disagreement with the account. Recorded in `evals/calibration.json` (accept), the Judge calibration table and D-064. One run: the judge's own repeat noise is measured at T-035. Left for `/build`: the 2 runner-wiring tests (session in `GradeContext`, `graders_for("timeline")` → the judge).
- 2026-11-08 · `/test write` correction — `test_t031_timeline.py::test_the_runner_records_versions_cost_and_the_sentence_count` now passes `graders=[SentenceCount()]`: T-033 makes the judge the timeline suite's default grader, and that test checks the predictor's record, not the default grader.
- 2026-11-08 · `/build` — runner builds `GradeContext(client, session)` per case; `graders_for("timeline")` → `[TimelineJudge()]`. Unit +1 (a case that fails to load isn't graded). 578 passed; ruff + mypy clean. Judged dev run `20261108T155454Z-386d4dd4`: **timeline checklist 0.95 @ prompt timeline-v1, model openai:gpt-5.5, dataset dev-v2, judge timeline-judge-v1 (calibrated)**; first approach 0.74, every other item 1.00; the misses are the same 5 sessions as the calibration set. $1.04 (field $0.44 + judge $0.60).
- 2026-11-08 · `/test run` ✅ — contract 73, acceptance 394, unit 111 passed; ruff + mypy + `prompts check` clean. Builder diff: runner + its unit test only (the T-031 test correction was a logged `/test write`). Done when: judge grades the 6 items (5 judged, length by code) ✓; 20 dev summaries, every grade the human's ✓; agreement in `calibration.json`, tracker, D-064 ✓; human confirmation in the log ✓. Tester judged run `20261108T160313Z-73d36a5c`: **timeline checklist 0.93 @ prompt timeline-v1, model openai:gpt-5.5, dataset dev-v2, judge timeline-judge-v1 (calibrated)** vs 0.95 in the builder's run; the field's fresh summaries moved two cases (Sort Colors now also claims a switch; Number of LIS says "never switched", against the relabel), and the judge's reasons for both are right. No band yet (T-035). $1.08.

### T-034 · Failure-explanation judge and calibration
**Milestone:** M4 · **Size:** M · **Owner:** test · **Traces to:** eval plan "Failure explanation: consistent with the real failure, no invented causes"; D-052.
**Done when:**
1. `prompts/judges/failure_explanation/v1.md` grades two items: consistent with the real failure, and
   no invented cause.
2. 20 explanations from the stored M3 dev records, hand-graded by the human; agreement is recorded
   as in T-033.
3. The human's confirmation is in the log.
**Not included:** changing the failure prompt.
**Log:**
- 2026-11-08 · `/test write` — `prompts/judges/failure_explanation/v1.md` (2 items: consistent, no_invented_cause; reads the human's failure type + key facts and the condensed timeline), `evals/graders/failure_explanation_judge.py` (`explanation_checklist` + per-item grades; no grades for a passed session), `calibrate_judge.py` now takes `failure_explanation`, prompt pinned in the manifest. `tests/acceptance/test_t034_failure_explanation_judge.py` (12): 9 pass; 3 calibration-set tests fail as expected (no human grades yet). 20 explanations picked from the 65 stored in the three M3 dev runs: one per failing case from `20261108T021736Z-cc3302f2` (13) plus 7 from the other runs, chosen for variety (3 more on the case the field mislabels, the implementation_bug variant, specific-detail variants). Tester proposes grades (6 not-met); the human decides. Runner wiring (`graders_for("failure")`) is not in this task: T-035 needs it.
- 2026-11-08 · human grades — the human reviewed all 20 in the review file (notes on 16; #6, #13, #18 confirmed with "go ahead"). Rulings: an input the timeline never shows is invented even if right (#2–#4); #17 (implementation_bug wording for a did_not_finish session, same cause) is consistent. #14's note — the explanation could tell the person the fix — is a failure-prompt idea, logged under Deferred. **Dataset change (rule 10):** the human relabelled Sort Colors `implementation_bug`, first approach on track (D-066): `failure/dev` → dev-v2, `timeline/dev` → dev-v3, T-020 pin re-pinned (`/test write` correction), timeline cal-tl-03 `first_approach` → met. Calibration set committed and frozen in the manifest: 40 items, 36 met / 4 not met.
- 2026-11-08 · calibration — **failure-explanation-judge v1 @ openai:gpt-5.5: 0.90 (n=40), misses caught 0/4 → rejected** (`20261108T213704Z-7a947e9b`, $0.63). v2 (two general rules, D-067): **1.00 (n=40), misses caught 4/4 → accepted** (`20261108T214135Z-b3cedb3e`, $0.61); optimistic, since tuned and measured on the same set. **timeline-judge v1 re-measured after the relabel: 1.00 (n=95), 4/4** (`20261108T213904Z-76a37ed6`, $0.63). Recorded in `evals/calibration.json`, the Judge calibration table, D-067. Found for `/build`: `_is_calibrated` ignores `decision`/misses caught; `graders_for("failure")` doesn't run the judge yet. Both needed before T-035.
- 2026-11-08 · `/test run` ✅ — all gates pass (see the commit); ruff + mypy + `prompts check` clean. Done when: judge prompt grades the 2 items ✓ (v2); 20 explanations from stored M3 dev records, human-graded, agreement recorded as in T-033 ✓; human confirmation in the log ✓. No builder diff. Eval spend this task: $1.87.

### T-036 · Timeline prompt v2: define "on the right track"
**Milestone:** M4 · **Size:** S · **Owner:** build · **Traces to:** eval plan "Says whether my first approach was on the right track"; finding in T-033's calibration review.
**Why:** in both T-031 dev runs, timeline-v1 called the first approach "on the right track" on all 5 sessions the human labelled off track (10/10 summaries). The facts were right; v1 never defines the term, and the model reads it as "a sensible idea that could be fixed", where the human means "would pass within the problem's limits if implemented correctly".
**Done when:**
1. `prompts/timeline/v2.md` defines "on the right track" as a general rule (an idea that would pass within the problem's limits if implemented correctly; correct-but-too-slow, or needing a rewrite to pass, is not on track). No problem, slug or dataset example is named (rule 9). v1 stays as it is; `tutor.toml` pins v2.
2. The prompt states the human's definition (D-063): on track = only bug fixes needed; a pivot to a different algorithm, or too slow, = off track. A dev run of v2 graded by the **calibrated** timeline judge, with `checklist.first_approach` and `timeline_checklist` compared to v1 under the same judge version.
3. No other checklist item drops outside the noise band.
**Not included:** the failure prompt; any change to labels or the judge; test-split runs.
**Test assets:** required (`/test write T-036` before `/build`).
**Log:**
- 2026-11-08 · `/test write` — `tests/acceptance/test_t036_timeline_v2.py` (9): v2 pinned and in the manifest; v1 unchanged; same variables and output shape as v1; states the D-063 definition (only bug fixes = on track; a different algorithm or too slow for the limits = off track); still asks for the rest of the checklist; names no dataset problem (slugs and titles, rule 9); judge, timeline cases and calibration set untouched. 7 fail as expected (no v2 yet), 2 pass. `/test write` corrections, same reason: `test_t027_pipeline_llm`, `test_t031_pipeline`, `test_t031_timeline` asserted the literal "v1" for the timeline prompt; they now read the pinned version, so pinning v2 doesn't break them (v1's own checks stay). **Eval half, checked at `/test run`:** the timeline dev set is now dev-v3 (D-066), so v1's 0.95/0.93 aren't comparable. The builder runs **both v1 and v2 on dev-v3** under timeline-judge-v1 (calibrated) and reports `checklist.first_approach`, `timeline_checklist` and each item for both (≈ $1 per judged run).
- 2026-11-08 · `/build` → 🔄 — `prompts/timeline/v2.md` (point 2 states D-063 as a general rule: on track = passes within the limits once bugs are fixed; off track = needs a different algorithm, or too slow / too much memory even when coded correctly; judge the idea, not the ending), pinned in `tutor.toml` and the manifest; v1 unchanged. No code, so no unit tests. 599 passed; ruff + mypy + `prompts check` clean. Dev runs, same judge: **v1: timeline checklist 0.96, first approach 0.79 (15/19) @ prompt timeline-v1, model openai:gpt-5.5, dataset dev-v3, judge timeline-judge-v1 (calibrated)** (`20261108T215516Z-42148b01`, $1.06; misses 009, 011, 016, 017, all "on track" for a labelled off-track start). **v2: timeline checklist 0.98, first approach 0.89 (17/19) @ prompt timeline-v2, same versions** (`20261108T215931Z-8e3268e3`, $1.11); all four v1 misses fixed; two new misses, 010 and 018, where v2 calls a too-slow first approach off track and the labels say on track. Every other item 1.00 in both runs. **Open, for the human:** D-063 says too slow = off track, but those two sessions are labelled too_slow *and* on track (the right idea with an inefficient implementation: scanning the whole stack instead of popping; slicing instead of indices). The definition or those labels need a ruling before a v3; the builder doesn't tune toward two dev cases (rule 9).
- 2026-11-08 · human ruling D-068 (a slow algorithm is off track; the right algorithm implemented wastefully is on track; adding a memo is a new technique) → `/test write` correction: `test_t036_timeline_v2.py` checks the pinned version (v2 or later) and, for v3+, that it separates a slow algorithm from a slow implementation (10 tests); `test_t031_timeline` accepts any pinned version. `/build`: `prompts/timeline/v3.md` (v2 + the D-068 rule, general wording, no dataset problem), pinned; v1 and v2 unchanged. 600 passed; ruff + mypy + `prompts check` clean. **v3: timeline checklist 1.00, first approach 1.00 (19/19) @ prompt timeline-v3, model openai:gpt-5.5, dataset dev-v3, judge timeline-judge-v1 (calibrated)** (`20261108T221302Z-d9ba7d53`, $1.22: field $0.56, judge $0.65). Every item 1.00. One run; band at T-035. Caveat: v2 → v3 was written after seeing v2's two misses on dev, so dev now flatters the prompt; the sealed test split (M7) is the honest check.
- 2026-11-08 · `/test run` ✅ — contract 73, acceptance 416, unit 111 passed; ruff + mypy + `prompts check` clean. Builder diff: `prompts/timeline/v2.md`, `v3.md`, `tutor.toml`, manifest, docs. Judging files in the diff: the T-036/T-031 test edits in `f501a4c` are the logged `/test write` correction for D-068 (accept a later pin; add a slow-algorithm vs slow-implementation check). They were committed with the build rather than separately, which is a process slip, but they add a check rather than loosen one. Done when: (1) v2 defines on track generally, v1 unchanged, no dataset problem named ✓; the pin is v3, not v2, by the human's D-068 ruling; (2) D-063 stated, v1 vs v2/v3 measured on dev-v3 under the same calibrated judge ✓; (3) no other item dropped: all 1.00 in every run ✓. No new eval run: the builder's three judged runs on dev-v3 are the evidence ($0 this step). Baseline updated. Repeat noise at T-035.

### T-037 · Runner: explanation judge on the failure suite; calibration honours the decision
**Milestone:** M4 · **Size:** S · **Owner:** build · **Traces to:** eval plan "Failure explanation: consistent with the real failure, no invented causes"; rule 8; D-063 (pass needs misses caught), D-067 (finding).
**Why:** T-035 needs an explanation baseline, but `graders_for("failure")` runs only the type grader; and `_is_calibrated` reads only `agreement`, so a judge the human rejected at 0.90 (explanation-judge v1, 0/4 misses) would be labelled calibrated. Added by `/pm` 2026-11-08: blocks the open milestone, displaces nothing.
**Done when:**
1. `graders_for("failure")` → `[FailureTypeExact(), FailureExplanationJudge()]`; `accuracy` and `by_decider` still read the failure type; a passed session's row has no judge grades and makes no judge call; the record's `judge` names the explanation judge.
2. A judge version counts as calibrated only when its latest entry in `calibration.json` has agreement ≥ 0.85 **and** a decision that is `accept`. With the committed file: timeline-judge v1 and failure-explanation-judge v2 are calibrated; failure-explanation-judge v1 is not.
**Not included:** any judge, prompt or label change; real eval runs (T-035).
**Test assets:** required.
**Log:**
- 2026-11-08 · `/test write` — `tests/acceptance/test_t037_failure_judge_runner.py` (10): graders_for("failure") order; a fake-LLM failure run judges only the explanation (no call for the passed session), accuracy still the type, `by_metric.explanation_checklist`, `record.judge`, judge cost per row; `_is_calibrated` needs the latest entry for that exact version at ≥ 0.85 *and* `accept` (6 cases); the committed file reads timeline v1 ✓, explanation v2 ✓, explanation v1 ✗. 5 fail as expected, 5 pass.
- 2026-11-08 · `/test write` correction — `test_t026_failure.py::test_the_runner_records_both_deciders_versions_and_cost` now passes `graders=[FailureTypeExact()]`: T-037 makes the explanation judge a default failure grader, and that test checks the predictor's record, not the default graders (same reason as the T-031 correction).
- 2026-11-08 · `/build` → 🔄 — `graders_for("failure")` → `[FailureTypeExact(), FailureExplanationJudge()]`; `_is_calibrated` takes the latest entry for the exact version and needs agreement ≥ 0.85 and decision `accept` (case-insensitive; no decision = uncalibrated). Unit: one existing test's fixture said decision "a" → "accept"; +1 test. 610 passed; ruff + mypy clean. No eval run: no field or prompt changed (T-035 runs the judged failure suite).
- 2026-11-08 · `/test run` ✅ — contract 73, acceptance 425, unit 112 passed; ruff + mypy + `prompts check` clean. Builder diff (`e594957`): runner + its unit test + tracker only; no judging files (the T-026 correction is its own `/test write` commit, `43e2df9`). Done when: (1) failure graders type → judge, accuracy/by_decider read the type, no judge call for a passed session, `record.judge` names the judge ✓; (2) latest entry, ≥ 0.85 and `accept`; committed file reads timeline v1 ✓, explanation v2 ✓, explanation v1 ✗ ✓. No eval: no field or prompt changed. $0.

### T-035 · M4 checkpoint
**Milestone:** M4 · **Size:** S · **Owner:** test · **Traces to:** M4 checkpoint "Judge agreement ≥ 85% recorded".
**Done when:**
1. Both judges are recorded at ≥ 85% agreement (or the shortfall is written up as a finding).
2. Timeline checklist and failure explanation baselines on dev, with `--repeats 3`, noise band and
   versions (prompt, model, dataset, judge) in Baselines.
3. The human confirms.
**Not included:** prompt v2s; the test split (M7).
**Log:**
- 2026-11-08 · `/test write` — `evals/report/repeat_band.py` (per-repeat mean of any metric over the rows that have it; accuracy per repeat; band = max − min) and `tests/acceptance/test_t035_repeat_band.py` (3, hand-built records): all pass. Plan, human-approved ("run everything the right way"): fresh `repeats=3` runs of both judged suites on dev, no reuse of earlier runs; ≈ $5.60.
- 2026-11-08 · checkpoint runs (3 fresh repeats each, judges calibrated): **failure** `20261108T223407Z-3a7b9478` ($1.55): **explanation checklist 0.97 ±0.04, failure type 0.93 ±0.05 (LLM-decided 0.85, rule 1.00) @ prompt failure-v1, model openai:gpt-5.5, dataset dev-v2, judge failure-explanation-judge-v2**. **timeline** `20261108T223907Z-076b0b7a` ($3.55): **timeline checklist 1.00 (mean 0.997) ±0.01, first approach 0.98 ±0.05, ≤5 sentences 1.00 @ prompt timeline-v3, model openai:gpt-5.5, dataset dev-v3, judge timeline-judge-v1**. 0 errors. Misses read: the explanation judge flagged the unseen `[2,0,1]` input on Sort Colors as the human ruled; the timeline judge's one miss is a Daily Temperatures summary calling a wasteful-implementation start off track (the D-068 line, 1 of 3 repeats). `consistency` (byte-identical outputs across repeats) is 0.00 for timeline and 0.32 for failure: free text never repeats word for word, so it says nothing about quality here. Both judges ≥ 0.85 with misses caught (Done when 1 ✓); baselines with bands and versions in the table (Done when 2 ✓). Caveats carried: timeline-v3 and explanation-judge v2 were each revised after seeing dev, so these dev numbers are optimistic (D-067, D-068); the sealed test split at M7 is the honest check. **Waiting on: the human's confirmation (Done when 3).** Total $5.11.
- 2026-11-08 · human confirmation ("lets move forward") → `/test run` ✅ — 613 passed; Done when 1–3 met. **M4 closed.** M4 eval spend ≈ $19.

---

## Tasks — M7 (Part 1) (✅ done 2026-11-19): dataset v2, model comparison, first test-split run

Planned 2026-11-11 (`/pm plan`). Dataset v2 comes first because M7's test score can't measure
course-correction reporting while the test split holds 0 corrected sessions (T-030), and because
LLM-decided failure type has only 9 dev cases (one case = ±0.11). **Rules for v2:** no existing
session changes split (dev stays dev, test stays sealed); new sessions only; every label the human's.
**Human work:** approve 8 specs, review 8 session files, confirm the split. Estimated eval spend:
T-041 ≈ $7; the comparison and test run are costed when planned (≈ $10–20).

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-038 | Dataset v2 specs: 8 new synthetic specs aimed at the gaps, approved by the human | test | M | required | ✅ 2026-11-14 `/test run` (the human confirmed) | eval plan "Dataset"; Deferred row (T-028, T-030 findings) |
| T-039 | Session files for the 8 specs: drafted, reviewed by the human, passing the T-017 checks | test | M | required | ✅ 2026-11-14 `/test run` (the human confirmed) | eval plan "Dataset"; D-048; arch §8.5 |
| T-040 | Dataset v2 build: add the 8 to dev/test without moving any existing session; bump versions; freeze | test | S | required | ✅ 2026-11-14 `/test run` (the human confirmed) | eval plan "split 20 dev / 10 test"; arch §8.1; rule 10 |
| T-042 | `sorting` label everywhere the list lives, via an `algorithm_labels` table; one contract test keeps every copy identical | build | M | required | ✅ 2026-11-14 `/test run` | D-070; eval plan "Algorithm labels"; D-050 Deferred row |
| T-041 | Dev re-baseline on dataset v2: all four Part 1 metrics, 3 repeats, current prompts and judges | test | S | required | ✅ 2026-11-14 `/test run` (the human confirmed) | eval plan "measure a baseline"; tuning rules |
| T-043 | Model comparison on dev: `anthropic:claude-sonnet-5-5` vs `openai:gpt-5.5`, the three Part 1 suites, 3 repeats, gpt-5.5 judges | test | S | none (runner, adapter and graders already tested) | ✅ 2026-11-15 `/test run` (the human confirmed) | eval plan "Model comparison"; build order step 6 |
| T-044 | The same comparison for `anthropic:claude-opus-5-5`; **runs only after the human approves it** | test | S | none | ✅ 2026-11-15 `/test run` (the human confirmed) | eval plan "Model comparison" |
| T-045 | `/test run milestone`: the sealed test split, aggregates only, the human's approval in this conversation | test | S | none | ✅ 2026-11-15 `/test run milestone` (the human approved: "we can do the sealed test split", option A, `evals/test_approvals.json` written by the human) | eval plan "test split"; rule 2 |
| T-050 | Move the 8 unsealed test sessions to dev in all three suites (rule 2), new dataset versions, contract test lists the moved sessions | test | S | required | ✅ 2026-11-17 `/test run` (the human confirmed) | rule 2; eval plan "If I look at a test case's failures, move it into dev"; T-046 log 2026-11-17 |
| T-051 | 8 replacement test specs in the D-079 taxonomy, mix fixed by the human before drafting, problems drawn by rule, drafted by Claude and approved by the human; before T-047 | test | M | required | ✅ 2026-11-18 `/test run` (the human confirmed) | rule 2 ("…and gets a replacement"); eval plan "Dataset" |
| T-052 | Session files for T-051's specs: drafted, reviewed by the human, passing the T-017 checks; added to test | test | M | required | ✅ 2026-11-18 | rule 2; D-048; arch §8.5 |
| T-046 | Failure types v2 labels: remap script (edge case → bug; not submitted → did not finish; no verdict → unknown), dev and test remapped mechanically, new dataset versions, counts-only report | test | S | required | ✅ 2026-11-17 `/test run` (the human confirmed) | D-079; eval plan "Failure types"; rule 10 |
| T-047 | Failure types v2 code: migration 0004 for the `failure_type` CHECK, enum, rule table, LLM output limited to wrong approach / bug, prompt `failure/v2`, architecture §3.2/§4/§17.5 | build | M | required | ✅ 2026-11-19 | D-079; D-081; D-082; eval plan "Failure types" |
| T-048 | Dev re-baseline: failure suite on the v2 dataset, gpt-5.5, 3 repeats (≈ $2) | test | S | none | ✅ | D-079; eval plan "measure a baseline" |
| T-049 | Test split, failure suite only, gpt-5.5, 3 repeats (≈ $1); **runs only with the human's approval** | test | S | none | ✅ | D-079; eval plan "Run test at milestones"; rule 2 |

### T-038 · Dataset v2 specs
**Milestone:** M7 · **Size:** M · **Owner:** test · **Traces to:** eval plan "Cover every failure type…; include a few sessions where the first approach was already right"; T-028 finding (cue-free DP / backtracking); T-030 finding (0 corrected sessions in test).
**Done when:**
1. 8 new specs in `specs.jsonl` (`syn-021`+ ids continue; no problem reused), drafted with the `synthetic-spec` skill, each approved by the human in the log. Together they hold at least:
   - 3 course-corrected sessions (2 of them intended for test);
   - ~~2 cue-free dynamic-programming or backtracking sessions~~ dropped 2026-11-14 by the human ("let's not worry about dp/backtracking specifically");
   - 4 failing sessions whose type the model decides (not Accepted, not TLE/MLE): spread over edge_case_missed, implementation_bug, wrong_approach, did_not_finish.
   (Compile Error dropped 2026-11-11: LeetCode reports a Python SyntaxError as Runtime Error, D-069.)
2. `check_specs.py --with-real` reports no errors and no new skew lines.
3. The intended split of each new spec is recorded in the log by count only for test-bound specs.
**Not included:** session files (T-039); any change to an existing spec or label.
**Log:**
- 2026-11-14 the human wrote 7 specs, all `"split": "test"` (Claude-drafted code, `ai_assistance` recorded; D-018): 5 course-corrected, 2 off track and not corrected; 4 failing with a model-decided type (implementation_bug 2, wrong_approach 1, edge_case_missed 1). Cue-free DP/backtracking dropped by the human. `check_specs --with-real`: 27 valid, 0 errors. **Differs from Done-when 1:** 7 specs, not 8, and the 4 model-decided failures are in test, so dev's count stays 9. Needs the human's confirmation to close.
- 2026-11-14 `/test run` → ✅. The human confirmed ("okay sounds good"), including the differences from the plan (7 test-bound specs, 19/16 split, D-072). Suite 636 passed; `checks.py` 27/27; `check_specs` 0 errors.

### T-039 · Session files for the new specs
**Milestone:** M7 · **Size:** M · **Owner:** test · **Traces to:** D-048 (the human writes or approves each file; an AI drafter is Claude, named in `meta.json`); arch §8.5.
**Done when:**
1. 8 `evals/data/sessions/synthetic/syn-0nn.json` + `.meta.json`, each passing `evals/generate/checks.py`, its final code checked by the human on LeetCode where a verdict is claimed.
2. The human confirms each file in the log (test-bound files by count only).
**Not included:** splitting (T-040).
**Log:**
- 2026-11-14 7 session files + `meta.json` (verdict `accepted`, reviewed by the human), final code checked on LeetCode by the human; fixes to repeated snapshots, the problem block and submit counts made by the human (counts only reported). `checks.py`: 27 passed, 0 failed. Needs the human's confirmation to close.
- 2026-11-14 `/test run` → ✅. The human confirmed ("okay sounds good"), including the differences from the plan (7 test-bound specs, 19/16 split, D-072). Suite 636 passed; `checks.py` 27/27; `check_specs` 0 errors.

### T-040 · Dataset v2 build and freeze
**Milestone:** M7 · **Size:** S · **Owner:** test · **Traces to:** arch §8.1; rule 2, rule 10.
**Done when:**
1. The 8 new sessions are added to the failure, algorithm and timeline suites; every existing case keeps its split and its expected values byte-for-byte (a contract test proves it).
2. The test split holds ≥ 2 course-corrected sessions; counts per split by status reported, test by count only.
3. All six cases files get a new `dataset_version` (`dev-v3`/`dev-v4`/`test-v2` per suite), the manifest and frozen-dataset tests updated, the reason in `docs/decisions.md`.
**Not included:** any eval run (T-041).
**Log:**
- 2026-11-14 `/test write T-040` + build (tester-owned): `build_dataset.py` appends instead of re-splitting (D-072); `v1_case_digests.json` frozen; `tests/contract/test_dataset_v2.py` (6: every v1 case unchanged in its split, ids continue, v2 versions, no session in both splits, ≥ 2 corrected in test, every spec once). Version pins updated in `test_frozen_dataset.py` and T-030. Result: 19 dev / 16 test sessions; added 7 to each test file, 1 to algorithm/dev (Merge Sorted Array, `sorting`). Test split corrected sessions: 5 (was 0). By status, dev/test: Accepted 6/5, WA 5/4, TLE 3/2, RE 1/3, MLE 1/1, OLE 1/0, not submitted 2/1. Suite 636 passed. Needs the human's confirmation to close.
- 2026-11-14 `/test run` → ✅. The human confirmed ("okay sounds good"), including the differences from the plan (7 test-bound specs, 19/16 split, D-072). Suite 636 passed; `checks.py` 27/27; `check_specs` 0 errors.

### T-041 · Dev re-baseline on dataset v2
**Milestone:** M7 · **Size:** S · **Owner:** test · **Traces to:** eval plan "measure a baseline, then set targets".
**Done when:**
1. Fresh `repeats=3` dev runs of algorithm, failure (type + explanation) and timeline with the current prompts (algorithm-v1, failure-v1, timeline-v3), gpt-5.5, and the calibrated judges; each metric with its noise band and versions in Baselines.
2. Every new-case miss is read and named in the log (no prompt changes in this task).
3. The human confirms.
**Not included:** prompt v2s (only if T-041 shows a miss pattern, through `/pm idea`); the test split.
**Log:**
- 2026-11-14 `/test` (the human approved the ≈ $7 run): 3 repeats each on dev, gpt-5.5. No new test assets: runner, graders and judges are covered by T-022 – T-037.
  - `algorithm algorithm_overlap 0.95 @ prompt algorithm-v2, model openai:gpt-5.5, dataset dev-v2, condenser c1, judge —` ±0.00 (run 20261114T155044Z-93fcd60d, $0.31). vs 0.94 @ algorithm-v1, dev-v1: the same single miss (dev-017); the new `sorting` case right in all 3. v2's extra line cost nothing measurable.
  - `failure failure_type_exact 0.95 @ prompt failure-v1, model openai:gpt-5.5, dataset dev-v3, condenser c1, judge failure-explanation-judge-v2` ±0.00; explanation checklist 0.96 ±0.00 (run 20261114T155044Z-19b4cf08, $1.59). vs 0.93 ±0.05 and 0.97 ±0.04 at M4: inside the bands. Only miss Sort Colors, as at M4.
  - `timeline timeline-judge 0.98 @ prompt timeline-v3, model openai:gpt-5.5, dataset dev-v4, condenser c1, judge timeline-judge-v1` ±0.03 (run 20261114T155044Z-dc92cf79, $3.49). vs 1.00 ±0.01 at M4: a 0.02 drop, outside M4's band, with nothing changed (same prompt, byte-identical cases). Misses: Daily Temperatures' first approach called off track in all 3 (1 of 3 at M4), Coin Change misread in 1 repeat. Read as noise the 3-repeat M4 band understated; recorded as the new band, not tuned (no prompt change in this task).
  - New dev cases: 1 (algorithm-dev-019); no misses on it. Test split untouched. Total $5.40.
  - Waiting on the human's confirmation.
- 2026-11-14 `/test run` → ✅. The human confirmed the baselines ("okay let's proceed").

### T-042 · `sorting` label, label table, one label list
**Milestone:** M7 · **Size:** M · **Owner:** build · **Test assets:** required · **Order:** before T-040 (the v2 dataset holds a `sorting` label) · **Traces to:** D-070; eval plan "Algorithm labels"; D-050's Deferred row (trigger met).
**Done when:**
1. Migration `0003` creates `algorithm_labels(label TEXT PRIMARY KEY)` holding the 20 labels and rebuilds `session_algorithms` so `label` references it instead of a CHECK; every existing row is kept; tested on a copy first; architecture §3 updated.
2. `sorting` is in `AlgorithmLabel`, `check_specs.ALGORITHMS`, `checks.py`'s cue words, the keyword baseline, the `synthetic-spec` skill and architecture §4.2.
3. Prompt `algorithm/v2` = v1 plus one `sorting` line, pinned in `tutor.toml`; v1 unchanged; no dataset problem named (rule 9). Its dev eval is T-041's run (algorithm-v2 replaces algorithm-v1 there).
4. A contract test fails if the label set differs between `AlgorithmLabel`, `check_specs.ALGORITHMS`, the pinned algorithm prompt and the migrated `algorithm_labels` rows.
5. The human decides whether Merge Sorted Array's empty label becomes `sorting` (rule 10); the decision is in the log.
**Not included:** any other new label; changing any other existing label; an eval run (T-041).
**Log:**
- 2026-11-14 `/pm idea` keep `sorting` (the human): **Add** as T-042. The human's checker-only edit (`check_specs.py:36`) is uncommitted; `/test write T-042` adopts it with the reason, since `evals/generate/` is tester-owned.
- 2026-11-14 `/test write T-042`: `tests/acceptance/test_t042_sorting_label.py` (14: migration 0003 keeps rows, `algorithm_labels` holds the 20, an off-list label refused on a plain connection with no PRAGMA, a new label is a row insert, PK and index kept, architecture and skill list it, prompt v2 pinned and = v1 + one `sorting` line, v1 unchanged, no dataset problem named) and `tests/contract/test_label_lists.py` (4: enum = pinned prompt = migrated table = spec checker = session checker = keyword baseline). Tester-owned lists updated: the human's `check_specs.py` edit adopted with its reason; `checks.py` giveaway words and the keyword baseline (now `keyword-v2`, cues `.sort(` / `sorted(`) gain `sorting`; the `synthetic-spec` skill lists it. Corrections (pinned version instead of v1, migration lists as prefixes): T-008 (2 lines), T-014 (4), T-024 (3). Suite: 14 fail for the right reason (no 0003, no table, enum and prompt lack `sorting`) + `test_frozen_dataset` (specs changed; T-040); 615 pass. All 27 synthetic sessions still pass `checks.py`.
- 2026-11-14 Done-when 5, the human: Merge Sorted Array (real, dev) becomes `sorting` ("that's what i used to solve the problem"). `labels.jsonl` changed (rule 10 reason: D-070 adds the label its final code uses). It joins the algorithm dev suite in T-040's build (it had no case there: no label).
- 2026-11-14 `/test write` correction (the human approved): 4 T-024 assertions read the pinned algorithm version; the off-list example is `hashmap` (missed in `/test write T-042`).
- 2026-11-14 `/build`: migration `0003_algorithm_labels.sql` (table seeded with 20 labels; `session_algorithms` rebuilt with `label` REFERENCES it, rows copied; two triggers refuse an unknown label on any connection, since REFERENCES needs `PRAGMA foreign_keys`), `AlgorithmLabel.SORTING`, `prompts/algorithm/v2.md` (= v1 + one `sorting` line) pinned, both manifests, architecture §3.3/§4.2. Unit: the old enum-vs-CHECK test replaced by a trigger-syntax test (the contract test covers the list). Suite 629 pass; 1 expected fail (`test_frozen_dataset`, specs changed, T-040). Lint, types, `prompts check` clean. Dev eval: none here; algorithm-v2 is first measured in T-041. Cost $0.
- 2026-11-14 `/test run` → ✅. Builder commit `844be27` touches no judging files. Gates: 636 passed, 23 skipped; ruff, mypy, `prompts check` clean (first run blocked only by `test_frozen_dataset`, the tester's own relabel; cleared by T-040's refreeze, `c752f96`). Done-when 1–5 met. Eval (free): `algorithm_overlap 0.83 @ predictor keyword_baseline@keyword-v2, dataset dev-v1, condenser c1` = 0.83 @ keyword-v1, no change (run 20261114T154155Z-fc5d368b). algorithm-v2 (LLM) is measured in T-041. Cost $0.

### T-043 · Model comparison on dev (Sonnet 5.5)
**Milestone:** M7 · **Size:** S · **Owner:** test · **Traces to:** eval plan "Model comparison".
**Done when:**
1. algorithm, failure and timeline dev runs with `--model anthropic:claude-sonnet-5-5`, 3 repeats, same prompts (algorithm-v2, failure-v1, timeline-v3), same dataset (dev-v2 / dev-v3 / dev-v4), same gpt-5.5 judges, against T-041's gpt-5.5 runs.
2. The Model comparison table holds both models: per-field accuracy with noise band, cost per session, latency, consistency, and each metric real-only and synthetic-only (the synthetic sessions were drafted with Claude Opus 5.5, D-018: a synthetic-only advantage that real-only doesn't show is read as generator bias).
3. Every case where the two models disagree is named in the log. The human confirms.
**Not included:** prompt changes for Claude (the prompts are shared); the test split (T-045).
**Log:**
- 2026-11-14 Sonnet 5.5 runs, 3 repeats each ($4.50 including the gpt-5.5 judges; the field calls cost $0.19 + $0.33 + $0.66). Table above. Where the models disagree:
  - **algorithm:** none; both miss only dev-017.
  - **failure type:** Sonnet also misses failure-dev-016 (syn-016, labelled did_not_finish → implementation_bug in all 3); on Sort Colors (dev-003) it says wrong_approach where gpt-5.5 says edge_case_missed (label implementation_bug).
  - **explanation:** Sonnet loses on invented detail in dev-003, -010, -012, -014, -016, -018 (judge-graded, in some repeats), consistent 0.92 vs 1.00.
  - **timeline:** Sonnet worse on dev-008 (syn-003) and dev-016 (syn-016): first approach misread in all 3, plus one over-length summary (code-counted) and one invented event each; slightly worse on -005, -009, -011; better on -004 (Coin Change) and -010 (Daily Temperatures), gpt-5.5's two misses.
  - **Generator bias (D-018):** not seen. Sonnet does no better on the Claude-drafted synthetic sessions; it is lower there than on real ones (failure 0.92 vs 0.83 real equal to gpt's 0.83; timeline 0.94 synthetic vs 0.98 real).
  - **Judge bias:** can't be ruled out (gpt-5.5 judges). The code-counted and exact-match metrics don't depend on it: failure type 0.89 vs 0.95 and the ≤ 5-sentence item 0.96 vs 1.00 favour gpt-5.5 too.
  - Waiting on the human's confirmation; the Opus 5.5 run (T-044) waits on the human's approval.
- 2026-11-15 the human confirmed the comparison and the disagreements above ("i reviewed the comparison for t 43 and t44 already"), and decided against a Sonnet judge for now ("i don't want it right now to use sonnet judge"); the option row is left for `/pm review` to defer. `/test run` → ✅. Done-when 1–3 met. Gates: 649 passed, 10 skipped; `ruff check src tests`, mypy, `prompts check` clean. No code changed since the runs; no new eval run (cost $0).

### T-044 · Model comparison on dev (Opus 5.5)
**Milestone:** M7 · **Size:** S · **Owner:** test · **Traces to:** eval plan "Model comparison". Done when: as T-043, for `anthropic:claude-opus-5-5`.
**Log:**
- 2026-11-14 the human approved the run ("we can see how opus performs sure"). Opus 5.5 runs, 3 repeats each: $5.65 total = Anthropic $2.44 (field calls 0.41 + 0.65 + 1.39) + OpenAI $3.21 (judges). Table above. Against gpt-5.5 / Sonnet:
  - **algorithm:** 1.00, the only model to get dev-017 (palindrome recursion) right.
  - **failure type:** misses dev-003 like both others (wrong_approach, as Sonnet) and dev-016 in 2 of 3 (implementation_bug, as Sonnet in 3 of 3).
  - **explanation:** invented-detail item on dev-003 (all three models), -010, -012, -018, in some repeats; consistent item misses dev-003 (as Sonnet).
  - **timeline:** main loss is length: > 5 sentences in 13 of 57 summaries across 11 sessions (code-counted, no judge). First approach misread on dev-008 (syn-003, as Sonnet) and dev-012 in all 3, dev-018 once. No invented corrections; approaches and final/outcome 1.00.
  - **Generator bias (D-018):** not seen on timeline (synthetic 0.92 < real 0.95). Failure synthetic 0.95 vs real 0.83, but real equals the other two models' 0.83 (same real miss), and the synthetic gap is gpt-5.5's 1.00 as well.
  - Waiting on the human's confirmation.
- 2026-11-15 the human confirmed (see T-043). `/test run` → ✅. Done-when 1–3 met. Gates: 649 passed, 10 skipped; `ruff check src tests`, mypy, `prompts check` clean. No code changed since the runs; no new eval run (cost $0).

### T-050 · Move the unsealed sessions to dev
**Milestone:** M7 · **Size:** S · **Owner:** test · **Test assets:** required · **Order:** first; then T-046 · **Traces to:** rule 2; eval plan tuning rules.
**Done when:**
1. syn-009, -013, -018, -023, -025, -027, -029, -030 are in dev in the failure, algorithm and timeline suites, appended with the next dev case ids; no other session moves.
2. Every changed file gets a new `dataset_version`, with the reason (rule 10): unsealed at the human's request, 2026-11-17.
3. `test_dataset_v2.py` still holds every other v1 case byte-for-byte; the 4 moved v1 test cases (syn-009, -013, -018, -023) are listed by name as moved, with this reason. A contract test fails if any other session changes split.
4. Counts reported: dev 27, test 8 sessions per suite (all 8 test sessions rule-decided for failure).
**Not included:** relabeling (T-046); replacements (T-051, T-052).
**Log:**
- 2026-11-17 `/test write T-050` (tester-owned, so it is also the work; the human chose dev over quarantine after seeing the cost: ≈ +40% per dev run). `evals/data/split_v2.json` frozen first (35 sessions: 19 dev, 16 test). `build_dataset.py`: `MOVED` set with the reason; moved sessions leave test and are appended to dev with the next ids; remaining test cases keep their ids. Specs syn-025/-027/-029/-030 `split` test → dev. Versions: failure dev-v4 / algorithm dev-v3 / timeline dev-v5, every test file test-v3; manifest rewritten. Tests: new `tests/contract/test_t050_moved_sessions.py` (6); `test_dataset_v2.py` exempts exactly the moved v1 test cases (per-file count) and allows id gaps only in test files; version pins in `test_frozen_dataset.py` and T-030. Result (counts): 27 dev / 8 test per suite; test by status Accepted 5 (2 real, 3 synthetic), TLE 2, MLE 1, all rule-decided for failure. Suite 655 passed, 10 skipped; ruff, mypy clean. Cost $0. **Needs the human's confirmation of these counts to close.**
- 2026-11-17 the human confirmed the counts ("sounds good"). `/test run` → ✅: no change since `ef54a23`; contract suite green; full suite 655 passed earlier today. Done-when 1–4 met.

### T-051 · Replacement test specs
**Milestone:** M7 · **Size:** M · **Owner:** test · **Test assets:** required · **Order:** after T-046 (the spec checker knows the D-079 types), **before T-047 and T-048**, so the specs are written without seeing how prompt v2 behaves · **Traces to:** rule 2.
**Mix (fixed by the human 2026-11-17, before any drafting):**
| Category | Count |
|---|---|
| implementation_bug, edge-case flavored (empty input, duplicates, a boundary) | 2 |
| implementation_bug, plain (wrong variable or index, typo on ordinary input) | 2 |
| wrong_approach | 3 |
| did_not_finish (not submitted) | 1 |

Verdicts: Wrong Answer 4 · Runtime Error 3 · not submitted 1. Difficulty: at least 1 Easy and 1 Hard, the rest Medium. Course correction: at least 2 corrected and 2 on track from the start.
**Done when:**
1. The 8 problems are drawn at random (a recorded seed) from LeetCode problems not yet in the dataset, before any story is written; the draw is recorded here.
2. 8 specs with `"split": "test"`, drafted by Claude with the `synthetic-spec` skill (D-017) to the mix above, each approved by the human; labels are the human's.
3. `check_specs --with-real` passes with no errors, and its coverage table matches the mix.
**Not included:** session files (T-052).
**Log:**
- 2026-11-17 `/test write T-051` — **problem draw, before any story** (Done-when 1): `evals/generate/draw_problems.py --seed 51`. Pool, fixed before the draw: LeetCode #1–1000 in the capture DB, free, not SQL / shell / concurrency / interactive, not used by any dataset session (33 excluded) → 777 problems; sorted by slug, shuffled with seed 51, first 1 Easy · 6 Medium · 1 Hard taken. Drawn: Bulb Switcher (M), Find the Closest Palindrome (H), Maximum Depth of Binary Tree (E), Count Primes (M), K-th Symbol in Grammar (M), Domino and Tromino Tiling (M), N-ary Tree Level Order Traversal (M), Find the Duplicate Number (M). Which problem gets which category is proposed next and is the human's call.
- 2026-11-18 **seed 51 draw replaced** (the human: "you're using a lot of math algorithm problems. use some iterative problems or even linkedlist"). Seed 51 drew 3 Math & Geometry + 1 Bit Manipulation + 2 Trees and no array, two-pointer or linked-list problem. Rule added before the redraw: `--spread`, every problem from a different `category`, the first Linked List problem (shuffled order) taken first; same pool. **Draw: `draw_problems.py --seed 52 --spread`**: Copy List with Random Pointer (M, Linked List), Minimum Falling Path Sum (M, 2-D DP), Largest Triangle Area (E, Math & Geometry), Longest Absolute File Path (M, Graphs), Sliding Window Median (H, Heap), Lowest Common Ancestor of a BST (M, Trees), Reorder Data in Log Files (M, Arrays & Hashing), Minimum Cost For Tickets (M, 1-D DP). The seed-51 specs were drafted in scratch only, never approved or committed.
- 2026-11-18 the human approved the category assignment, then all 8 specs ("yes this sounds good"). Written by Claude with the `synthetic-spec` skill; each final-code design checked locally against the problem's sample tests, and each wrong approach against a brute-force counterexample. Held in `evals/data/sessions/synthetic/specs.t051.jsonl` (ids syn-031 – syn-038, `"split": "test"`) because every spec in `specs.jsonl` must have its session file; T-052 moves them into `specs.jsonl` with the files. `check_specs --with-real` over both files: 35 valid, 0 errors; 2 new warnings of the kind syn-027 has (off track, same algorithm label as the on-track one), intended. The 8 match the mix exactly (counts: bug edge 2, bug plain 2, wrong approach 3, did not finish 1; WA 4 · RE 3 · not submitted 1; Easy 1, Hard 1; corrected 2, on track 3). implementation_bug is 40% of failure labels overall (skew line, max 30%), from the mix + D-079, reported not worked around. **Test counts are estimates; two verdicts are uncertain until the human's LeetCode run in T-052** (a crash vs a wrong answer, and a recursion limit); a changed verdict gets a written reason (rule 10). Suite 677 passed. Waiting on: `/test run T-051`.
- 2026-11-18 `/test run T-051`: **✅ PASS.** Done-when 1: `draw_problems.py --seed 52 --spread` reproduces and its 8 problems are exactly the specs' (the seed-51 draw and the reason it was replaced are logged above). Done-when 2: 8 specs, all `"split": "test"`, ids new and unique, the human's approval logged. Done-when 3: `check_specs --with-real` 35 valid, 0 errors; counts match the mix (implementation_bug 4, wrong_approach 3, did_not_finish 1; WA 4 · RE 3 · not submitted 1; Medium 6, Easy 1, Hard 1; on track 3, corrected 2, not corrected 3). The edge vs plain split of the 4 bugs is not a spec field: it is the assignment the human approved. Gates: contract 124, acceptance 441 (10 skipped), unit 112, full suite 677; ruff, mypy, prompts check clean. No eval run (none affected). Carried to T-052: the specs move into `specs.jsonl` with their session files; test counts and two verdicts are confirmed on LeetCode by the human.

### T-052 · Replacement session files
**Milestone:** M7 · **Size:** M · **Owner:** test · **Test assets:** required · **Traces to:** rule 2; D-048.
**Done when:** 8 session files + meta drafted from T-051's specs, reviewed by the human, final code checked on LeetCode by the human, `checks.py` passing; appended to every test file with new versions (counts only reported).

**Log:**
- 2026-11-18 `/test write T-052` (tester-owned, so it is also the work; the human chose: Claude drafts, the human checks every final code on LeetCode). 8 session files + meta + final code drafted by Claude (D-048: `meta.json` names it; not the evaluated provider, D-018). Every code version was executed on the problem's sample tests, so each run's output in the files is what that code produces. **The human submitted every final code on LeetCode** (2026-11-18); the real verdicts and counts replace the T-051 estimates, and WA results use LeetCode's text as the capture tool recorded it. Changes to the approved specs, each with its reason (rule 10): 031 the recursive copy was Accepted on LeetCode, so its final code became a two-loop dict copy that crashes on an empty list (the human's call; still edge, RE); 032 changed to crash on identical contents (the human's call, to keep 3 REs; same edge case); 035 really is Wrong Answer, not RE, and 032's change restores the mix; 033/035/036/037 key facts use LeetCode's real failing case; 038 final-approach wording fixed after running the code (returns the parent), and its last snapshot made valid code (the human caught a half-typed line); every final-approach sentence rewritten in the human's shape (what it does → why it fails → the fix), approved. Counts: verdicts and test counts all confirmed by the human ("The verdicts and test pass count for each id is correct"). Mix as fixed: bug 4 (edge 2, plain 2), wrong approach 3, did not finish 1; WA 4 · RE 3 · not submitted 1. Specs moved from `specs.t051.jsonl` into `specs.jsonl` (holding file deleted). Dataset rebuilt: **27 dev / 16 test per suite, test → test-v4 in every suite, dev files byte-identical.** `checks.py` 35/35; `check_specs` 35 valid. Tests: new `tests/contract/test_t052_replacement_sessions.py` (5); T-050 contract test allows exactly the 8 additions; version pins → test-v4. Suite 682 passed; ruff clean.
- 2026-11-18 Two sessions lengthened at the human's request ("most of them have only 4 logged events. do it for 32 and 33"). syn-032: 14 → 24 min, 2 → 5 runs (11 events). syn-033: 36 → 40 min, 6 → 9 runs (18 events). The added steps are earlier code versions and runs, each executed on the sample tests. Final code, submit, verdicts, labels and key facts are unchanged. Spec change (rule 10): `duration_min` and `runs` only, for these two, so the spec matches the longer file; the human approved both timelines ("sounds good"). Rebuilt: case files byte-identical, so only the manifest's specs hash changed. test-v4 is kept, not bumped, because no eval result uses it yet and T-052 is still open. `checks.py` 35/35; `check_specs` 35 valid. Suite 682 passed. ruff's only errors are in the human's untracked `solutions.py`.
- 2026-11-18 **Live capture DB, not eval data:** checking the final code on LeetCode created 10 sessions in `data/capture.db` (2026-11-18 22:27–22:39 UTC; 9 of the replacement problems, one empty Search Insert Position): `2b9e86d9`, `7120d24b`, `6731166a`, `39ba8688`, `569f8513`, `887cdacf`, `2dafb2fa`, `4c694688`, `612dd04c`, `bcb953de` (id prefixes). Evals read only the frozen copy, so they are unaffected; exclude these from the human's practice history before Part 2 uses it. A mistake in the process: the tester's rebuild overwrote the human's result comments in 7 scratch files; the results were recovered from the capture DB.
- 2026-11-18 `/test run T-052`: **✅ PASS.** Done-when: 8 session files + meta drafted from T-051's specs (8 meta files present); **reviewed by the human**: 032/033 as full timelines ("sounds good"), the other 6 as timelines ("yes"); final code checked on LeetCode by the human (logged above); `checks.py` 35/35, `check_specs` 35 valid; every suite 27 dev / 16 test, test at test-v4, dev unchanged (failure dev-v5, algorithm dev-v3, timeline dev-v5). Gates: contract 129, acceptance 441 (10 skipped), unit 112, full suite 682; ruff (excluding the human's untracked `solutions.py`), mypy, `tutor prompts check` clean. No eval run (none affected). Next: T-047.

### T-046 · Failure types v2: labels
**Milestone:** M7 · **Size:** S · **Owner:** test · **Test assets:** required · **Traces to:** D-079; eval plan "Failure types"; rule 10.
**Done when:**
1. A tester-owned script in `evals/build/` remaps every failure label by D-079's table, from the session's status alone, and refuses any label it has no rule for.
2. failure dev and test files rebuilt with new `dataset_version`s; the change and its reason recorded (rule 10). Every tester-owned failure-type list (graders, `check_specs.py`, judge prompts, the `synthetic-spec` skill) matches the new list; a contract test keeps them identical.
3. Report by count only: per split, labels changed by each rule. Expected after T-050's move: dev 6 (5 edge case → bug, 1 wrong approach → did not finish), test 0.
4. The human confirms the counts in this log, including the one test case that becomes `did_not_finish`.
**Not included:** any code change (T-047); an eval run (T-048).
**Log:**
- 2026-11-17 `/pm idea` (the human): **Add** as T-046 – T-049, inside M7 because Part 2's claims schema and fixture use failure types (§17.5), so the change has to land before M5. Counts measured by `/pm` from status + label pairs only.
- 2026-11-17 the human confirmed the one test case that changes by rule (a not-submitted session labelled `wrong_approach` becomes `did_not_finish`): "that's correct it was never submitted". Identified to the human by id and label only; no model output exists or was read, so it stays in test. Done-when 4 is met for this case; the full count report still comes from T-046's script.
- 2026-11-17 **Test split unsealed for failure (the human, rule 2):** the human asked to see the test failure details, including correct ones ("we know the ones in test weren't overfitted compared to the dev ones that passed"). The 8 LLM-decided test sessions (syn-009, -013, -018, -023, -025, -027, -029, -030) were re-run, 3 repeats, gpt-5.5, failure-v1 (run 20261117T230849Z-8aefd8c9, $0.27; details in `evals/results/unsealed/`, gitignored). **All 8 move to dev in every suite and need 8 replacement test sessions** (a `/pm` task). Finding: 12/24 correct (0.50; M7 run 0.58); **all 12 misses are the two confusions D-079 removes**: implementation bug ↔ edge case missed (merge intervals 0/3, rotting oranges 0/3, min stack 0/3, median 2/3) and not submitted → did_not_finish (edit distance 2 of 3 said did_not_finish against the wrong_approach label). No wrong approach ↔ bug confusion on any case. Read: the gap is taxonomy ambiguity in the v2 sessions' labels, not overfitting to dev. T-046 paused until `/pm` re-plans the move.
- 2026-11-17 `/test write T-046` (tester-owned, so it is also the work). `evals/build/remap_failure_types.py` (D-079 table from status alone; refuses anything else) rewrote `specs.jsonl`: **dev 6 changed (5 edge_case_missed → implementation_bug, 1 wrong_approach → did_not_finish), test 0**; real labels unchanged. `build_dataset.py` accepts a label change only when it is exactly that remap; failure dev → dev-v5 (test unchanged, test-v3). `check_specs.py`: v2 list + rules (never submitted ⇒ did_not_finish; WA/RE/CE/OLE ⇒ wrong_approach or implementation_bug; `unknown` never in a spec); 27 specs valid. `synthetic-spec` skill section 3 rewritten. Judge `failure_explanation/v3` (v2 with the v2 type list, corner cases inside implementation_bug, a did_not_finish rule) + manifest. Tests: new `tests/contract/test_failure_types_v2.py` (23); `test_dataset_v2.py` accepts a v1 failure row only if it differs by a D-079 remap (digest of the rebuilt v1 row); pins updated. Suite 676 passed, 10 skipped; ruff, mypy, prompts check clean. **Calibration of judge v3** on the 20-item set (your grades): agreement **0.97** (n=40), always-yes 0.90, **misses caught 3/4** (v2: 4/4); consistent 19/20, no_invented_cause 20/20; run 20261117T234646Z-a1978171, $0.64 (I had said ≈ $0.20; the estimate printed $0.60). The miss: cal-fx-04 (Sort Colors), your grade consistent ✗, judge v3 ✓. 3 items' labels changed (dev-007, -013, -015): judge v3 agrees with your grades on all 3. Grader not yet pinned to v3: waits on the human.
- 2026-11-17 the human: v3's Sort Colors miss is real (re-run `20261118T010802Z-bcc260de`: same 0.97, same miss, $0.64). The human gave definitions for wrong approach / implementation bug / edge case bug (edge case stays inside implementation_bug; key `wrong_approach` kept). Judge **v4** written from them (D-080) + manifest; contract test checks v3 and v4 define the D-079 types; `synthetic-spec` skill uses the wording; eval plan failure types line updated with the human's OK. **v4 @ openai:gpt-5.5: 1.00 (n=40), misses caught 4/4 on 3 of 3 runs** ($1.86). The human confirmed all 40 grades stand (incl. dev-007/-013/-015 relabelled, and Sort Colors' unseen sample input staying ✗ on no_invented_cause). Grader pinned to v4; `calibration.json` has v3 (not chosen) and v4 (accept). T-034 acceptance pins moved v2 → v4 (reason: D-079/D-080). Waiting on: the human's confirmation of the remap counts (dev 6, test 0) to close via `/test run T-046`.
- 2026-11-17 the human invoked `/test run T-046` after being asked to confirm the counts (dev 6: 5 edge_case_missed → implementation_bug, 1 wrong_approach → did_not_finish, the not-submitted case the human confirmed earlier; test 0). Taken as the human's confirmation (Done-when 4).
- 2026-11-17 `/test run T-046`: **✅ PASS.** Counts re-derived independently from git (26c12cf → HEAD, label sources): dev 5 + 1, test 0, and no field other than `failure_type` changed on any row. `build_dataset.py` rebuild is byte-identical (27 dev / 8 test per suite); failure dev-v5, failure test unchanged at test-v3 (no test label changed, so no version bump). `check_specs.py --with-real`: 27 valid. Gates: contract 124, acceptance 441 (10 skipped), unit 112, full suite 677 passed; ruff, mypy, prompts check clean. No `src/` change (code is T-047). Grader `failure-explanation-judge` v4, calibrated 1.00 / 4/4 (D-080). No eval run (T-048).

### T-047 · Failure types v2: code
**Milestone:** M7 · **Size:** M · **Owner:** build · **Test assets:** required (`/test write T-047` first) · **Traces to:** D-079.
**Done when:**
1. Migration `0004` (D-081; was `0005`) rebuilds the `failure_type` CHECK without `edge_case_missed` and with `unknown`, remapping stored rows and stating what happens to them; `FailureType` enum matches.
2. The rule table decides `none`, `too_slow`, `did_not_finish` and `unknown` with no LLM call; the LLM output allows only `wrong_approach` and `implementation_bug`. Calls (D-081): `none` and `unknown` make none; `too_slow` and `did_not_finish` make one, for the explanation only.
3. Prompt `failure/v2` (general rules only, no dataset case named, rule 9) pinned; v1 unchanged.
4. Architecture §3.2, §4 and §17.5 (`FailureKey`) updated.
**Not included:** an eval run (T-048); the on-track field (not yet through `/pm idea`).

**Log:**
- 2026-11-19 `/test write T-047`. The human chose (D-081, "proceed"): migration **0004**, not 0005 (only 0001 – 0003 exist and `migrate.py` refuses a gap; Part 2's scoring migration is renumbered 0005 in architecture §17.4); `unknown` makes no call and stores no explanation; `did_not_finish` keeps one call for the explanation, like `too_slow`. Written: `tests/acceptance/test_t047_failure_types_v2_code.py` (enum; 0004 header, stored-row remap by status, other columns and algorithm rows kept, CHECK accepts the 6 and refuses `edge_case_missed`; rule table; which statuses call the model; the model's output only `wrong_approach` / `implementation_bug`, anything else retried; `failure_rules` decides a not-submitted dev session; prompt v2 pinned, offers exactly the two types, names no dataset problem; v1 byte-for-byte unchanged) and `tests/contract/test_t047_failure_type_lists.py` (enum = rule table + the two LLM types = migrated CHECK = the tester list; §17.5 `FailureKey` = failure types + `over_time`, without `none` / `unknown`; §3 / §4 name the 0004 file; the `rule_decided` tag follows the rule table). Older tests that pinned v1 behaviour updated, each with a T-047 note: T-025 (enum, rule table), T-026 (types the model picks, v2 pin, unknown makes no call), T-027 (the no-verdict session stores `unknown` by rule with no failure call: calls 8 → 7). **Dataset (rule 10):** `build_dataset.py` tags not-submitted failure cases `rule_decided` so `by_decider` follows the code; tags only, no label changed: dev 3 and test 1 cases changed, failure dev-v6 / test-v5; contract pins (`test_dataset_v2`, `test_frozen_dataset`, `test_t052`, `test_failure_types_v2`) moved with the reason. Result: 42 T-047 tests fail for the missing code (no 0004, no `failure/v2.md`, old enum / rules / pin; checked one by one), 688 pass; ruff and mypy clean. For `/build`: the enum, rule table, `FailureLLMOutput`, `failure()` call rules, `FailureRulesPredictor`, migration 0004 (+ migrations manifest), prompt `failure/v2.md` (+ prompts manifest, `tutor.toml` pin), architecture §3.2 / §4 / §17.5.
- 2026-11-19 `/build`: `FailureType` v2 (6 values); `RULES` decides passed / too slow / not submitted / unknown, `NO_CALL` = none, unknown; two output forms (D-082, the human's choice): `FailureLLMOutput` (the two types) for WA / RE / OLE, `FailureExplanationOutput` for too_slow / did_not_finish; `failure()` makes no call for none / unknown. `FailureRulesPredictor` unchanged (it reads `failure_rule`). Migration `0004_failure_types_v2.sql` (+ manifest): rebuilds `session_analysis`, remaps stored rows by status, keeps every other column; no `data/analysis.db` exists yet, so no real rows to migrate. Prompt `failure/v2` (D-080 definitions as general rules, the "perfect implementation" question, no dataset problem named; `$answer` variable) pinned in `tutor.toml`, in the prompts manifest; v1 unchanged. Architecture §3.3 (0004), §4 (enum), §6.3 (rules, two forms), §17.5 (`FailureKey`). Unit tests: rule coverage, `$answer` / `decided` per status, v1 still fills, output form per status (115 unit). Suite: 731 passed, **2 failed: `test_t042_sorting_label.py` `test_dw1_a_fresh_db_migrates_to_version_3` and `test_dw1_a_version_2_db_upgrades_and_keeps_every_row` pin the exact applied list (`== [1, 2, 3]`, `== [3]`), so any new migration fails them; tester-owned, not edited (rule 11), needs a `/test write T-047` correction like T-042's own to T-008 (`[:2]`).** ruff, mypy, `tutor prompts check` clean. No dev eval: T-048 is the re-baseline (≈ $2.80).
- 2026-11-19 `/test write T-047` correction: `test_t042_sorting_label.py`'s two migrate assertions pinned the whole applied list (`== [1, 2, 3]`, `== [3]`), which any later migration breaks; now `[:3] == [1, 2, 3]` and `[:1] == [3]`, as T-042 did for T-008 (`[:2]`). What they check is unchanged: 0001 – 0003 apply in order and a v2 database upgrades through 0003 keeping every row. Suite 733 passed; ruff clean.
- 2026-11-19 `/test run T-047`: **✅ PASS.** Builder's diff (11d4276) touches no judging file. Done-when 1: migration `0004_failure_types_v2.sql` remaps stored rows by status and says so in its header, CHECK accepts the 6 v2 types and refuses `edge_case_missed`, enum matches. Done-when 2: rule table decides none / too_slow / did_not_finish / unknown; the two-type form allows only `wrong_approach` / `implementation_bug`; none and unknown make no call; too_slow and did_not_finish use the explanation-only form (D-082). Done-when 3: `failure/v2` pinned and in the manifest, offers exactly the two types, names no dataset problem (rule 9); v1 byte-for-byte unchanged. Done-when 4: §3.3 names 0004 with the v2 list (§3.2 keeps 0001's DDL, which T-008 checks word for word), §4 lists the v2 enum, §17.5 `FailureKey` = failure types + `over_time`; §6.3 also updated (it described the old rules, so in scope). T-047 tests 50/50. Gates: contract 136, acceptance 482 (10 skipped), unit 115, full suite 733; ruff, mypy, `tutor prompts check` clean; `checks.py` 35/35. **Eval: not run, by the task ("Not included: an eval run (T-048)").** The failure prompt changed, so T-048's dev re-baseline is the rule-6 eval for it, and no failure number is current until it runs.

### T-048 · Dev re-baseline, failure suite v2
**Milestone:** M7 · **Size:** S · **Owner:** test · **Traces to:** D-079; eval plan "measure a baseline".
**Done when:** the failure suite runs on dev v2 with gpt-5.5, 3 repeats; failure type (rule / LLM) and the explanation checklist recorded in Baselines with versions; noted as not comparable to dev-v3.

- 2026-11-19 `/test run T-048`: **✅ PASS.** Run `20261119T051846Z-6c33067d`, $2.39, 3 repeats, errors 0. Failure type, all **1.00** in all 3 (rule 1.00 n=13, LLM 1.00 n=14; real 1.00 n=6, synthetic 1.00 n=21); type consistency 27/27. Sort Colors, the one miss under failure-v1 (`edge_case_missed` every run), is `implementation_bug` in all 3. Explanation checklist **0.99** (1.00, 1.00, 0.98; n=21 explanations per repeat); consistent 1.00; no invented cause 0.98 (1.00, 1.00, 0.95: Sort Colors names the unseen input `[2,0,1]` in repeat 3). Whole-output consistency 0.22 is expected: it compares the explanation text too; the type is consistent 27/27. Baselines recorded, **not comparable to dev-v3** (new types, D-079; new dataset). **Calibration flag:** the run saved `judge.calibrated: false` because the T-046 v4 entry in `evals/calibration.json` held a note in `decision`, so the runner's exact `accept` check failed; judge v4 itself was calibrated (1.00, 4/4, D-080) and unchanged since 41b49b8. Fixed: `decision` is `accept`, the note moved to `note`; `test_the_pinned_judge_reads_as_calibrated` (T-034 acceptance) pins it, fails on the old entry, passes now. The human set `calibrated: true` in the result record by hand (2026-11-19; records are gitignored, so the correction is recorded here) rather than re-run. The human accepted the run.

### T-049 · Test split, failure suite v2
**Milestone:** M7 · **Size:** S · **Owner:** test · **Traces to:** D-079; rule 2.
**Depends on:** T-052 (without the replacements, test has no LLM-decided failure case). **Reported as a second-generation test split:** the failure types changed after the M7 test run and 8 test sessions were unsealed, so this is not a first look at unseen data. **Done when:** with the human's approval in the conversation, the failure suite runs on the rebuilt test split, aggregates only; the Test-split log gets the dev/test pair. Closes M7.

- 2026-11-19 `/test run milestone` (the human approved in the conversation; `test_approvals.json` holds M7): **✅ PASS.** Run `20261119T130320Z-804fa070`, $1.03, 3 repeats, errors 0, judge v4 read as calibrated by the runner. **Second-generation test split** (types changed after the first M7 run; 8 sessions unsealed and replaced). Aggregates only: failure type, all **1.00** (n=16 cases × 3 = 48; rule 1.00 n=9, LLM 1.00 n=7; real 1.00 n=2, synthetic 1.00 n=14), so every case got its label in all 3 repeats (type consistency 16/16). Explanation checklist **1.00** (n=33 explanations); consistent 1.00, no invented cause 1.00. Gap vs dev (T-048, dev-v6): type 0.00, LLM-decided 0.00, checklist +0.01; the first M7 run's −0.31 LLM-decided gap (failure-v1, test-v2) is gone. Caveat: small samples (LLM-decided n=7, real n=2), so 1.00 here means 7/7, not a ceiling. Test-split log updated. **M7 closed.**

## Tasks — M5 (Part 2) (✅ done 2026-11-21): fixture DB, `run_sql`, Progress Agent, harness

Planned 2026-11-19 (`/pm plan`), after M7 closed (the Deferred trigger "Part 1's M7 model comparison ✅" is met).
The design is already settled in architecture §9, §10 and §17 (D-073 – D-078); M5 builds it, M6 grades it.
**Order:** T-053 (views) first, because the fixture is built through the same migrations and its patterns are
checked through the views. T-054 and T-055 don't depend on anything else in M5 and can come in either order. Then T-056 → T-057 (fixture),
T-058 → T-059 (agent), T-060 (checkpoint). **Human work:** approve the fixture's planted rows and texts
(T-056, T-057), read the checkpoint trajectory (T-060). **Estimated spend:** under $0.50 (T-055 smoke call,
T-060's one question); no eval runs in M5.

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-053 | Migration 0005: scoring rules, time targets, `problem_topics` and `counted_attempts` views | build | M | required | ✅ | arch §17.4; D-073 – D-075 |
| T-054 | `run_sql` + read-only connection, every guardrail in code | build | M | required | ✅ | arch §10; rule 4; eval plan "Tools" |
| T-055 | `LLMClient.chat()` with tool calls, OpenAI adapter, logged | build | M | required | ✅ | arch §6.1, §6.2, §6.5; rule 5 |
| T-056 | Fixture DB: `build_fixture.py`, sessions and planted patterns | test | M | required | ✅ | arch §17.8; D-078; eval plan "Fixture database" |
| T-057 | Fixture texts: failure explanations, timeline summaries, gap theme and decoys; fixture frozen | test | M | required | ✅ | arch §17.7 (judge reads them), §17.8; D-076 |
| T-058 | Agent prompt v1, `final_answer` tool and claims models, definitions rendered from the DB | build | M | required | ✅ | arch §7, §17.5, §17.6; D-077 |
| T-059 | Agent loop + trajectory log | build | M | required | ✅ | arch §9, §9.1, §17.5; eval plan "Harness" |
| T-060 | M5 checkpoint: `tutor ask` answers one fixture question with a logged trajectory | build | S | required | ✅ | M5 checkpoint |

### T-053 · Migration 0005: scoring rules and views
**Milestone:** M5 · **Size:** M · **Owner:** build · **Test assets:** required · **Traces to:** arch §17.4; D-073 – D-075.
**Done when:**
1. `0005_part2_scoring.sql` (+ migrations manifest) applies on a fresh DB and on a version-4 DB, keeping every existing row; its DDL matches §17.4.
2. `scoring_rules` and `time_targets` hold §17.4's values.
3. `counted_attempts` is right on hand-built sessions: same-day retry, retry on day 13 vs day 14, a chain of daily retries (one window), an `unknown` cold attempt (`scorable = 0`), passed over target (`solved = 1`, `passed_in_time = 0`), `is_latest` on the last window only.
4. `problem_topics` uses passed sessions' labels when the problem ever passed, otherwise all its labels; a two-label problem counts in both.
**Not included:** the fixture (T-056); anything that queries the views for an answer (the agent).

- 2026-11-21 `/test write T-053`. Written: `tests/contract/test_t053_scoring_migration.py` (6: 0005 named `0005_part2_scoring.sql`, its SQL equals §17.4's DDL with comments and whitespace aside, in the migrations manifest; `scoring_rules` = the 6 decided keys and values, `time_targets` = Easy 15 / Medium 25 / Hard 40, an unknown difficulty refused) and `tests/acceptance/test_t053_scoring_views.py` (29: fresh DB migrates through 5; header says existing rows are untouched; a v4 DB with rows upgrades with every table unchanged, second run applies nothing; `counted_attempts`: same-day retry, fail-then-pass scored as the fail, 13 d 23:59 retry vs exactly 14 d new window, daily retries days 0 – 13 one window, retries never extend a window (days 0 / 10 / 20 → 2 windows), next window anchored at its own start, `is_latest` last window only, `unknown` not scorable, `passed_in_time` at each target inclusive (6 cases), a fast failure not solved, cold session's facts carried, same-instant tie by session id, problems windowed independently, one row per window with two labels; `problem_topics`: passed labels only once passed, an over-target pass still `passed`, never-passed takes all, two labels in both topics, repeated label once, no labels no topics). **Correction (reason: 0005 follows 0004):** `test_t047_failure_types_v2_code.py` now checks a v3 DB applies 4 first (`[:1] == [4]`), as T-042's did for 0004. Result: the 35 new tests fail for the missing migration (no 0005, no views or rule tables; grouped by error), 734 pass. Probe: with §17.4's DDL dropped in as 0005 in a throwaway worktree, all 78 (T-053 + T-047) pass, so the tests match the design. ruff clean. For `/build`: `0005_part2_scoring.sql` (+ manifest), and the windowing unit tests §17.4 lists.
- 2026-11-21 `/build`: `0005_part2_scoring.sql` = §17.4's DDL statement for statement, under a header saying existing rows are untouched (adds 2 tables + 2 views, rebuilds nothing); migrations manifest entry. No `data/analysis.db` exists, so no real rows to migrate or back up; capture DB not touched. Unit tests `tests/unit/test_scoring_views.py` (6): window numbers without gaps over a long chain, `sessions_in_window` per window, an `unknown` latest window is `is_latest = 1` but `scorable = 0` (the agent filters on `scorable`), the window length and the time target are read from `scoring_rules` / `time_targets` (changing a row moves the answer). T-053 tests 35/35 (+ T-047's 43); full suite 775 passed, 10 skipped; ruff, mypy, `tutor prompts check` clean. No eval (no prompt or LLM field touched).
- 2026-11-21 `/test run T-053`: **✅ PASS.** Builder's diff (80c7940) touches only `0005_part2_scoring.sql`, the migrations manifest, `tests/unit/test_scoring_views.py` and this tracker: no judging file. Done-when 1: fresh DB migrates through 5, a v4 DB with rows upgrades with every table unchanged, re-run applies nothing; 0005's SQL equals §17.4's DDL (re-checked independently). Done-when 2: `scoring_rules` / `time_targets` hold the decided values. Done-when 3: `counted_attempts` windowing, cold attempt, timed pass at each target, `unknown` unscorable, `is_latest`. Done-when 4: `problem_topics` passed / unpassed, two labels. Builder unit tests: 6. Gates: contract 142, acceptance 512 (10 skipped, pre-existing; grader tests live here), unit 121; ruff, mypy, `tutor prompts check` clean. Eval: none needed (no prompt or LLM field). Scope: nothing outside the task.

### T-054 · `run_sql` and the read-only connection
**Milestone:** M5 · **Size:** M · **Owner:** build · **Test assets:** required · **Traces to:** arch §10; rule 4.
**Done when:**
1. Contract tests pass for each §10 guardrail, enforced by the connection or authorizer, not by string matching: INSERT, UPDATE, DELETE, DROP, ATTACH and PRAGMA writes refused as `not_allowed`; a slow query stopped at 5 s as `timeout`; 1,000 rows return 200 with `truncated`; multi-statement and empty queries return errors; `open_readonly` refuses a path that isn't the analysis or fixture DB.
2. `run_sql` never raises: every failure is a `SqlResult` with an error.
3. `as_message()` matches §10's five formats.
**Not included:** the agent loop; an MCP adapter (D-010).

- 2026-11-21 `/test write T-054`. The human chose (D-084): `open_readonly(db_path, *, settings)` reads the two allowed paths from settings; `as_message()` shows the 200 rows under the truncation line, `1 row`, `NULL` (architecture §10 amended). Written: `tests/contract/test_t054_run_sql_guardrails.py` (32: 14 writes refused as `not_allowed`, incl. lowercase, a leading comment, a write after WITH, REPLACE, temp table, a scoring-rule UPDATE; 4 PRAGMAs incl. `query_only = OFF`; ATTACH of the capture DB; `load_extension`; a second statement never runs; the connection itself refuses writes without `run_sql`; the DB file's hash unchanged after every attack; default 5 s timeout stops an endless query between 5.0 and 7.0 s with §10's message and the connection still works; 1,000 rows → 200 truncated, exactly 200 not truncated; `open_readonly` accepts fixture, analysis and a `..` path resolving to the fixture, refuses capture / frozen / other / outside paths and a symlink to the capture DB, creating nothing) and `tests/acceptance/test_t054_run_sql.py` (19: bad SQL, missing table / column, unclosed string, empty and whitespace queries, unicode, a 500-term query, a closed connection all return results; short timeout and `max_rows` honoured; the scoring views and `sqlite_master` readable; columns, plain-list rows, `elapsed_ms`; §10's five formats plus D-084's, and `RUN_SQL` exactly). Result: all 51 fail on the missing `tutor.db.readonly` / `tutor.agent`. Probe in a throwaway worktree: a §10 implementation passes 51/51; removing the authorizer fails 20, removing the path allowlist fails 4 of 5 refusals (strengthened after a first probe showed refusals of non-existent files passed vacuously). ruff clean. The 5 s timeout test is the suite's one slow test. For `/build`: `src/tutor/db/readonly.py`, `src/tutor/agent/tools.py` (`run_sql`, `SqlResult`, `SqlError`, `RUN_SQL`).
- 2026-11-21 `/build`: `tutor/db/readonly.py` — `open_readonly(db_path, *, settings)` checks the resolved path against `paths.analysis_db` / `paths.fixture_db` before connecting (`ReadOnlyPathError` otherwise), opens `mode=ro`, sets `query_only`, then an authorizer allowing only SELECT / READ / FUNCTION / RECURSIVE. `tutor/agent/tools.py` — `run_sql` (progress-handler deadline removed after every query, `fetchmany(max_rows + 1)`, refusal classified by `SQLITE_AUTH`, never raises), `SqlResult.as_message()` per §10 + D-084, `RUN_SQL`. Conventions D-085 (the human approved). Unit tests `tests/unit/test_run_sql_internals.py` (9): refusal by error code not text, a stray `ValueError` is a result, the deadline doesn't outlive its query, integer timeout text, cell formatting, the authorizer's allow set, `ReadOnlyPathError` is a `ValueError`. T-054 tests 51/51; full suite 835 passed, 10 skipped; ruff, mypy, `tutor prompts check` clean. No eval.
- 2026-11-21 `/test run T-054`: **✅ PASS.** Builder's diff (ac39a6d) touches `tutor/db/readonly.py`, `tutor/agent/{__init__,tools}.py`, its unit tests, the tracker and decisions: no judging file. Done-when 1: every §10 guardrail holds by the connection / authorizer (32 contract tests). Done-when 2: `run_sql` never raises. Done-when 3: `as_message()` = §10 + D-084. Extra attacks tried by the tester, not in the tests: VACUUM, VACUUM INTO a file, SAVEPOINT, BEGIN IMMEDIATE, CREATE VIEW, CREATE TRIGGER, REINDEX, ANALYZE, DETACH and the `pragma_table_info()` table function — all `not_allowed`, the DB file unchanged, no file written. **Note for T-058:** `pragma_table_info()` is refused, so the agent can't list columns by PRAGMA; it has the schema in its system prompt and `sqlite_master.sql`. Builder unit tests: 9. Gates: contract 174, acceptance 531 (10 skipped, pre-existing), unit 130; ruff, mypy, `tutor prompts check` clean. Eval: none needed. Scope: nothing outside the task.

### T-055 · `LLMClient.chat()` with tool calls
**Milestone:** M5 · **Size:** M · **Owner:** build · **Test assets:** required · **Traces to:** arch §6.1, §6.2, §6.5; rule 5.
**Done when:**
1. `chat()` matches §6.1's signature and returns `ChatResult` with text and/or tool calls.
2. The OpenAI adapter translates `Message` (incl. `tool_calls`, `tool_call_id`, `is_error`) and `ToolSpec` both ways; `tool_choice="none"` offers no tool. Checked with scripted responses, no network.
3. Every chat call is logged like `structured()`: run id, purpose, model, prompt version, tokens, cost, latency.
3a. The OpenAI request turns parallel tool calls off (`parallel_tool_calls=false`, D-083).
4. No SDK import outside `tutor/llm/` (the existing contract test still passes).
5. One live smoke call with a tool returns a parsed tool call (cost recorded).
**Not included:** Anthropic and Gemini `chat()` (Part 2 model comparison, after M6); the loop (T-059).

- 2026-11-21 `/test write T-055`. The human chose (D-086; architecture §6.1 amended): adapters gain `chat()` returning raw-JSON tool-call arguments; the client parses them, and text that isn't a JSON object is `invalid_output` resent unchanged within the output-retry budget, while arguments that parse but miss the tool's schema go to the loop; OpenAI tool errors are plain `function_call_output` text; `parallel_tool_calls` always false in the adapter. Written: `tests/acceptance/test_t055_chat.py` (26, scripted FakeAdapter: tool call parsed, text reply, both together, messages / tools / tool_choice / model / timeout passed through, a full conversation with tool results passed unchanged; model choice argument > `llm.fields.<purpose>` > default; 5 kinds of unreadable arguments resent unchanged, twice → `LLMOutputInvalid`, budget from config, schema-mismatched arguments returned for the loop; transient retries with backoff, past the limit, non-retryable, no price / no adapter fail before calling; one log line per attempt with `kind: chat`, `field` = purpose, prompt name / version / sha, tokens, cost; usage sums paid attempts; bodies in their own file; distinct call ids; `structured()` still logs `kind: structured`) and `tests/contract/test_t055_openai_chat.py` (13, real adapter + SDK against the loopback server: every message kind in Responses API shape with call ids tying results to calls, order kept; strict function tool, `parallel_tool_calls` false, `tool_choice` auto / none; function-call reply parsed, text + call, text only; tokens and cost from the response and `config/pricing.toml`; malformed API arguments retried; 500 retried by the client only, 400 / 401 not; the key never logged). Test helpers extended: `tests/_llm_fake.py` `chat_script` / `chat()`, `tests/_fake_openai.py` `outputs` queue + `text_item` / `function_call_item`; T-006's 45 tests still pass. Result: 38 fail on the missing `LLMClient.chat`, 1 passes (the `structured()` guard). Probe in a throwaway worktree: a `chat()` written to D-086 passes all 86 (T-055 + T-006 + SDK fence), so the real SDK parses the fake server's function calls. ruff clean. **Done when 5 (live smoke call) is not in `tests/`** (no real LLM there): the tester makes it at `/test run`, under $0.01. For `/build`: `AdapterChatResponse` / `AdapterToolCall` in `tutor/llm/adapters/__init__.py`, `OpenAIAdapter.chat`, `LLMClient.chat` + `ChatResult` exported from `tutor.llm`.
- 2026-11-21 `/build`: `AdapterToolCall` / `AdapterChatResponse` and `Adapter.chat` (D-086). `OpenAIAdapter.chat`: messages → Responses API items (role items, `function_call`, `function_call_output` by `call_id`), strict function tools, `parallel_tool_calls` false, no tools for `tool_choice="none"`; SDK errors translated by one helper shared with `structured()` (which catches exactly the two error kinds it did before). `LLMClient.chat` + `ChatResult` (exported): same model choice, price check, transient retries, log line (`kind: chat`, `field` = purpose) and bodies as `structured()`; unreadable tool-call arguments resent unchanged within `max_output_retries`, then `LLMOutputInvalid`; backoff and usage sums now shared helpers. `AnthropicAdapter.chat` is a stub raising `LLMConfigError` (Anthropic chat is "Not included"; the stub keeps the adapter interface whole for the type checker). Unit tests `tests/unit/test_chat_internals.py` (13): item order and no empty assistant message, tool error as text, call order, strict tool, argument parsing and its error text, shared backoff, the Anthropic stub. T-055 tests 39/39 plus T-006's and the SDK fence (99 in that set); full suite 887 passed, 10 skipped; ruff, mypy, `tutor prompts check` clean. No eval. Done when 5 (live smoke call) is the tester's at `/test run`.
- 2026-11-21 `/test run T-055`: **✅ PASS.** Builder's diff (4cea61a) touches `tutor/llm/{__init__,client}.py`, `tutor/llm/adapters/{__init__,openai,anthropic}.py`, its unit tests and the tracker: no judging file. Done-when 1 – 4 by the tests (26 acceptance + 13 contract; T-006's client / adapter tests and the SDK fence unchanged and passing). **Done when 5, live smoke call** (tester, outside `tests/`): `chat()` → openai:gpt-5.5 with `run_sql` offered, "How many Hard problems are there?" → one `run_sql` call, arguments parsed (`SELECT COUNT(*) AS hard_count FROM problems WHERE difficulty = 'Hard';`), no text; 164 in / 46 out tokens, **$0.0022**, 3.2 s; one log line `kind: chat`, outcome ok; the body file shows `parallel_tool_calls: false` and a strict tool. Builder unit tests: 13. Gates: contract 187, acceptance 557 (10 skipped, pre-existing), unit 143; ruff, mypy, `tutor prompts check` clean. Scope: the Anthropic `chat()` stub is a config error, not an implementation, so it stays inside "Not included". Cost of this run: $0.0022.

### T-056 · Fixture DB: sessions and planted patterns
**Milestone:** M5 · **Size:** M · **Owner:** test · **Test assets:** required (this task's output is the asset) · **Depends on:** T-053 · **Traces to:** arch §17.8; D-078; eval plan "Fixture database".
**Done when:**
1. `evals/fixtures/build_fixture.py` is seeded and builds `progress.db` through the real migrations, as of a fixed `as_of` in `fixture.json`; rebuilt twice gives byte-identical rows.
2. Each of §17.8's 10 patterns is one commented block in the script.
3. A check per pattern, run through the T-053 views, gives the pattern's expected verdict (e.g. DP → struggle, heaps → strength, the tied topics both at 3rd).
4. **The human approves the planted rows and expected verdicts in the log** before anything is frozen.
**Not included:** explanation and summary texts (T-057); questions, reference SQL and expected answers (M6).

- 2026-11-21 · **The human approved the fixture plan** ("this looks good"): today = **2026-12-01**; planted, 60-day lookback (problems / solved / passed in time → verdict): DP 10 / 4 / 4 → struggle (fails 4 wrong_approach + 2 failed retries, 1 implementation_bug, 1 too_slow); two pointers 10 / 10 / 10 → strength, fast, plus one `unknown`-only problem not scored; binary search 6 / 6 / 2 → struggle; heap 6 / 6 / 6 → strength, with 5 old fails ~6 months back; stack 5 / 3 / 3 → struggle, one fail-then-pass inside a window; greedy 5 / 3 / 3 → struggle, tied with stack at 3rd; hash map 5 / 4 / 4 → strength at exactly 80%; trie 3 / 3 / 3 → needs more reps; bfs 4 problems last seen 75 – 120 days ago → not seen / not practiced in the lookback; 11 unused labels → not practiced. No two-label problem (not in §17.8; T-053 covers the rule). 55 problems, 63 sessions.
- 2026-11-21 `/test write T-056`. Written: `evals/fixtures/fixture.json` (as_of 2026-12-01, seed, fixture-v1) and `evals/fixtures/build_fixture.py` (seeded; builds through every real migration; one commented block per pattern stating its answer and its trap; the seed picks only days and minutes inside ranges; UTC mid-day timestamps; no session within 3 days of the lookback edge; retries ≤ 5 days apart, new windows ≥ 30; `applied_at` pinned and VACUUM so two builds are byte-identical; texts NULL for T-057). `tests/acceptance/test_t056_fixture.py` (24): as_of, byte-identical rebuild, every migration, 55 / 63, dates, boundary clearance, retry spacing, status agrees with failure type, texts empty, one block per pattern; every topic's counts and verdict = the approved table through the views, DP failure-type mix, worst 3 = 4 topics with the tie, best 3 exclude trie, bfs not seen oldest first and 70+ days, not-practiced lists (60 days and all time); **each trap's wrong method gives a different answer** (latest session flips stack, solved flips binary search, every session flips heap, the unknown changes two pointers' count, LIMIT 3 drops a tied topic, > 80% flips hash map, no minimum puts trie in the best, all time differs for bfs). 24/24 pass on the built fixture, matching the approved plan exactly. `progress.db` is not committed yet: T-057 adds the texts and freezes it. Closing needs `/test run` and the human's confirmation in this log (rule 11).
- 2026-11-21 · **The human confirmed the built fixture** ("this looks good"), after seeing the per-topic counts read back through the views (identical to the approved plan).
- 2026-11-21 `/test run T-056`: **✅ PASS.** Test-owned task: the diff since T-055 ✅ is the tester's own (`evals/fixtures/build_fixture.py`, `fixture.json`, `tests/acceptance/test_t056_fixture.py`, tracker); no `src/` change. Done-when 1: seeded, built through every real migration as of `fixture.json`'s 2026-12-01, byte-identical rebuilds. Done-when 2: one commented block per pattern. Done-when 3: each pattern's verdict through the views, and each trap's wrong method gives another answer. Done-when 4: the human's approval (plan) and confirmation (built rows) are in this log. `python -m evals.fixtures.build_fixture` builds `evals/fixtures/progress.db` (55 problems, 63 sessions); the file is left uncommitted for T-057 to add texts and freeze. Gates: contract 187, acceptance 581 (10 skipped, pre-existing), unit 143; ruff, mypy, `tutor prompts check` clean. Eval: none (no LLM). Cost: $0.

### T-057 · Fixture texts and freeze
**Milestone:** M5 · **Size:** M · **Owner:** test · **Test assets:** required · **Depends on:** T-056 · **Traces to:** arch §17.7, §17.8; D-076.
**Done when:**
1. Every failed fixture session has a `failure_explanation`, and every session has a `timeline_summary`, consistent with its planted failure type. *(Corrected 2026-11-21, the human agreed: was "every failed or over-time session"; Part 1 makes no explanation for a pass (D-081), so an over-time pass's reason is in its summary.)*
2. The recurring gap theme appears in 3 failed DP sessions, and each decoy in only one.
3. **The human approves the texts in the log.**
4. Fixture and `fixture.json` hashes are committed; the frozen-expectations contract test checks them.
**Not included:** the answer judge or its calibration (M6).

- 2026-11-21 · **The human approved the texts** (wording, step by step in the conversation): DP theme "commits to one choice at each step instead of comparing all options" in 5 failed DP sessions across 3 problems (edit-distance, coin-change ×2, word-break ×2), decoys once each (longest-increasing-subsequence, partition-equal-subset-sum, burst-balloons); **no text refers to another session** (the human: "again" / "still" removed, test added); **decision 2 yes**: 3 of 4 slow binary-search summaries share "spends a long time adjusting the loop boundaries", the 4th started with a linear scan; **decision 3 yes**: two old heap fails (k-closest, last-stone) share "a min-heap where a max-heap was needed", recurring only in May 2026, so the 60-day answer is "nothing recently" (the human then chose: also mentioning that dated history **passes**, D-087, for M6's judge); **rebalanced failure types** (the human): candy and kth-largest became implementation bugs (edge-case style), k-closest became an implementation bug (WA) and last-stone a WA, after the human caught two texts that didn't fit their type and two that didn't share a theme. Mix now 9 wrong approach / 9 implementation bug / 2 too slow (60 days: 8 / 4 / 1); no verdict or count changed.
- 2026-11-21 `/test write T-057`. Written: `evals/fixtures/texts.json` (63 entries keyed `<slug>#<n>`: 20 failure explanations as approved, 4 slow-pass summaries, the rest from the approved templates), `evals/fixtures/themes.json` (the 3 planted themes and the DP decoys, for M6's findings), `build_fixture.py` (writes the texts, refusing a missing or extra entry and an explanation on a non-failed session; the type changes; a fail's status may be WA for an implementation bug), `evals/fixtures/manifest.json` (sha256 of the script, `fixture.json`, `texts.json`, `themes.json` and `progress.db`), and **`evals/fixtures/progress.db` committed**. Tests: `tests/contract/test_t057_frozen_fixture.py` (4: manifest covers the files, every hash matches, a rebuild reproduces the committed file byte for byte, `paths.fixture_db` is that file) and `tests/acceptance/test_t057_fixture_texts.py` (14: summaries everywhere, explanations exactly on failed sessions, one entry per session, no cross-session words, no failure-type or verdict words, slow passes explain in the summary, 20 distinct explanations; DP theme in the lookback across 3 problems, theme + decoys = every failed DP session, no other topic recurs, binary-search theme in 3 of 4 slow passes, heap theme only outside the lookback, the type mix). **Corrections (reason: T-057 writes the texts and the approved type changes):** `test_t056_fixture.py` now allows an implementation bug as a Wrong Answer and checks the texts are present. 42 fixture tests pass. Closing needs `/test run` and the human's confirmation (rule 11).
- 2026-11-21 · **Refreeze (rule 10, reason: the human asked for realism).** At `/test run` the human reviewed the 20 failed sessions' summaries and asked whether none should change course. Pivots added to 5 failed-session summaries (burst-balloons, partition-labels, largest-rectangle-in-histogram, subarray-sum-equals-k, word-ladder), each ending on the cause its approved explanation names; the DP theme sessions unchanged; the corrected-theme trap **not** added (the human). The human approved the 5 sentences ("looks good"). `texts.json`, `progress.db` and the manifest hashes changed; explanations, failure types, verdicts and counts did not. Tests added: those 5 summaries show a switch and end on their cause; the theme sessions don't pivot.
- 2026-11-21 · **The human confirmed the texts** (reviewed the failed-session summaries, then the pivots: "looks good").
- 2026-11-21 `/test run T-057`: **✅ PASS.** Test-owned task: the diff since T-056 ✅ is the tester's own (`evals/fixtures/*`, the T-056 / T-057 tests, tracker, decisions D-087); no `src/` change. Done-when 1 (as corrected): every failed session has an explanation, every session a summary, consistent with its type. Done-when 2: the DP theme in 5 failed sessions across 3 problems, the decoys once each (plus the binary-search and heap themes, decisions 2 and 3). Done-when 3: the human approved and confirmed the texts. Done-when 4: `progress.db` and its inputs hashed in `evals/fixtures/manifest.json`; the frozen-fixture contract test re-checks the hashes and that a rebuild reproduces the file byte for byte. Gates: full suite 931 passed, 10 skipped (pre-existing); ruff, mypy clean. Eval: none (no LLM). Cost: $0.

### T-058 · Agent prompt v1, `final_answer` and definitions
**Milestone:** M5 · **Size:** M · **Owner:** build · **Test assets:** required · **Depends on:** T-053 · **Traces to:** arch §7, §17.5, §17.6; D-077; rules 6, 9.
**Done when:**
1. The §17.5 models (`FinalAnswer`, `TopicClaim`, `ProblemClaim`, `GapClaim`, `Theme`, `FailureKey`, `FailureCounts` (D-088)) exist, and `FINAL_ANSWER`'s parameters are generated from `FinalAnswer`'s schema.
2. `prompts/agent/v1.md` (+ manifest, pinned) fills `$schema` from the DB, `$definitions` from `scoring_rules` + `time_targets` (changing a row changes the text), and "Today is YYYY-MM-DD." from `agent.today`.
3. The prompt states the guardrails but nothing depends on it to enforce them, and it names no fixture problem or planted pattern (rule 9).
4. No human label reaches the prompt (the verdict-isolation contract test covers the agent prompt).
**Not included:** the loop (T-059).

- 2026-11-21 `/test write T-058`. **Design change found (D-088; §17.5 amended):** OpenAI strict mode turns `failure_types: dict[FailureKey, int]` into an object that allows no keys, so every gap claim could only be `{}`. The human chose `FailureCounts` (the five keys, all required, ≥ 0); Done when 1 now names it (reason: the dict can't be sent). Also chosen: models + `FINAL_ANSWER` in `tutor/agent/answer.py`; `build_system_prompt(conn, *, settings) -> SystemPrompt` (`prompt`, `text`, `today`, `schema_sha256`) and `agent_today(settings)` in `tutor/agent/system_prompt.py`; `agent.today` in config; `$schema` = verbatim DDL of 9 objects (`schema_migrations`, `field_provenance`, `condensed_timelines` hidden); a fourth variable `$limits` from `sql.*`. Written: `tests/contract/test_t058_prompt_contents.py` (13: `agent/v1.md` in the manifest and pinned, exactly 4 variables; the prompt identical on an empty DB and the fixture; no fixture text value in it; a sentinel in every data column never reaches it; no fixture slug or multi-word title, no planted theme phrase, in template or rendered text; no PRAGMA; after `strict_schema` every object in `final_answer` keeps its fields; no open-ended map) and `tests/acceptance/test_t058_agent_prompt.py` (23: §17.5 fields; failure keys = failure types − none/unknown + over_time; parameters = `FinalAnswer.model_json_schema()`; full and minimal answers validate and round-trip; a 1-session theme, unknown label, missing / negative / unknown failure key, unknown verdict rejected; every verdict accepted; pinned version and schema hash; the 9 objects' DDL verbatim and the 3 hidden ones absent; schema read from the DB (a changed view shows); every rule and target number shown, and new values for all 9 rows change the text; `Today is 2026-12-01.` from `agent.today`, another date changes only that; `agent.today` parses as a date, unset → local date in `time.timezone`; both tools, read-only, SELECT, 200 rows and 5 s named; `sql.max_rows` / `timeout_s` changes follow). Result: all 36 fail for the missing modules, config key and prompt; 931 others pass. Probe in a throwaway worktree: a minimal implementation passes 36/36; leaking slugs fails 4, hard-coded rules 1, hard-coded limits 1, the dict shape 5, showing `condensed_timelines` 1, ignoring `agent.today` 4. ruff clean. **Risk for T-060:** `Theme.session_ids` has `minItems: 2`; if OpenAI strict mode rejects it, the first live call will say so. For `/build`: `tutor/agent/answer.py`, `tutor/agent/system_prompt.py`, `prompts/agent/v1.md` (+ manifest, `[prompts] agent = "v1"`), `Agent.today` in `tutor/config.py`.
- 2026-11-21 `/build`: `tutor/agent/answer.py` — §17.5 models with `FailureCounts` (D-088), all frozen and forbidding unknown keys; `FINAL_ANSWER` = `FinalAnswer.model_json_schema()`. `tutor/agent/system_prompt.py` — `SCHEMA_OBJECTS`, `SystemPrompt`, `agent_today`, `build_system_prompt`: `$schema` verbatim DDL from `sqlite_master`, `$definitions` rendered from every rule / target row (targets in Easy / Medium / Hard order, 0.8 → `80%`), `$limits` from `sql.*`; a missing object or row raises `ValueError` naming it. `prompts/agent/v1.md` (the human approved the wording; manifest entry; pinned `agent = "v1"`). `Agent.today: date | None` in config. Rendered on the fixture: 7,720 chars, ~1,930 tokens. Unit tests `tests/unit/test_system_prompt_internals.py` (14): number and percent formatting, target order, missing rule / target / schema object errors, schema order, schema hash covers only `$schema`. T-058 tests 36/36; full suite 981 passed, 10 skipped; ruff, mypy, `tutor prompts check` clean. No eval (the agent has none until M6).
- 2026-11-21 `/test run T-058`: **✅ PASS.** Builder's diff (23ec5f0) touches `tutor/agent/{answer,system_prompt}.py`, `tutor/config.py`, `prompts/agent/v1.md` + manifest, `tutor.toml`, its unit tests and the tracker: no judging file. Done-when 1: §17.5 models with `FailureCounts`, parameters generated from `FinalAnswer`, strict rewrite keeps every object's fields. Done-when 2: verbatim DDL of the 9 objects, every rule / target number shown and following the rows, `Today is …` from `agent.today` (unset → local date). Done-when 3: read-only, one SELECT, row cap and timeout stated from config; enforcement stays in the connection and `run_sql` (T-054's contract tests unchanged and passing); no fixture problem, planted phrase or PRAGMA in the template or rendered text. Done-when 4: identical prompt on an empty DB and the fixture; sentinels absent; the label fence still passes. Builder unit tests: 14. Gates: contract 203, acceptance 621 (10 skipped, pre-existing), unit 157; ruff, mypy, `tutor prompts check` clean. Eval: none (no agent eval until M6). Scope: nothing outside the task. Open for T-060: whether OpenAI strict mode accepts `minItems: 2` on `Theme.session_ids`.

### T-059 · Agent loop and trajectory log
**Milestone:** M5 · **Size:** M · **Owner:** build · **Test assets:** required · **Depends on:** T-054, T-055, T-058 · **Traces to:** arch §9, §9.1, §17.5; eval plan "Harness".
**Done when** (scripted adapter, no network):
1. A valid `final_answer` ends the run `answered`; invalid arguments come back as `ERROR (invalid_answer)` and the loop continues.
2. A SQL error goes back as a tool message, never an exception; a provider error ends the run `error`.
3. A text-only reply gets "Finish by calling final_answer." and uses a step; on step 10 only `FINAL_ANSWER` is offered; no call → `step_cap`.
3a. **No answer without data (D-083):** a `final_answer` before any `run_sql` returned OK — first step, or after only failed queries — gets `ERROR (no_query)`, uses a step, is logged, and the run continues; a valid answer after one OK query ends it `answered`.
3b. **One call per step (D-083):** a reply with two tool calls runs only the first; the second gets `ERROR (one_call_per_step)`.
4. The trajectory file has §9.1's events in order, with full rows in each `tool_result`.
5. The loop is one file.
**Not included:** graders (M6); `tutor ask` (T-060).

- 2026-11-21 `/test write T-059`. The human chose (D-089; §9, §9.1 amended): `run_agent` takes `settings`, `max_steps=None` → `agent.max_steps`; `AgentResult.answer: FinalAnswer | None`; loop errors (`invalid_answer`, `no_query`, `one_call_per_step`, `unknown_tool`, `invalid_arguments`) are tool messages logged as `tool_result` with `ok: false`; a nudge is its own event; provider / unreadable-output errors end `error`, config errors and a refused path raise before the run; on the last step a text reply or rejected answer ends `step_cap`; a valid answer first among several calls ends `answered`. Written: `tests/_agent_harness.py` (scripted world: fixture copy, logs, pricing, `LLMClient` over FakeAdapter; `sql` / `final` / `text` / `calls` replies), `tests/contract/test_t059_loop_boundaries.py` (13: a non-allowed path refused before any model call; 5 scripted writes `not_allowed` with the DB hash unchanged; 5 scripts that never reach an OK query never end `answered`; every model call through the client and in the trajectory; each `tool_result` equals the query's rows and rebuilds exactly what the model was shown) and `tests/acceptance/test_t059_agent_loop.py` (34: valid answer ends `answered` as a `FinalAnswer`; 4 invalid answers → `ERROR (invalid_answer)` and continue; SQL error and refused write as tool messages then recovery; provider error and unreadable arguments end `error`; nudge message and event; both tools offered before the last step, only `final_answer` on it, no nudge there; step cap 10 from config and 2 when changed; rejected or unqueried answer on the last step → `step_cap`; `no_query` on step 1 and after only failed queries; a truncated result counts; two calls → first runs, second `one_call_per_step` (not run), every call id answered; valid answer first ends the run with the extra logged; unknown tool, missing query; trajectory path, event order and steps, `start` versions, `db` fixture / analysis, system prompt then question, `model_call` fields and cost, full rows (63) and 200 truncated rows in `tool_result`, loop errors with no rows, `end` sums = `AgentResult.usage`, client log call ids match; loop in `tutor/agent/loop.py` under 250 lines). Result: all 47 fail on the missing `tutor.agent.loop`. Probe in a throwaway worktree: a loop written to D-089 passes 47/47; dropping the `no_query` check fails 9, running every call 3, no nudge event 3, rows cut in the log 3, both tools on the last step 2, provider errors raised 2, a writable connection 7. ruff clean. For `/build`: `src/tutor/agent/loop.py` (`run_agent`, `AgentResult`).
- 2026-11-21 `/build`: `src/tutor/agent/loop.py` (173 lines) — `run_agent` + `AgentResult` per §9 / D-089: read-only connection, system prompt, model and price checked before any trajectory; per step one `chat()` (only `final_answer` on the last), `model_call` logged, a text reply nudged (not on the last step), the first call handled (`run_sql` with `sql.*` limits, or `final_answer` gated on an OK query and validated), extra calls refused; `end` always written, connection always closed. Beyond D-089: an unexpected exception (a bug, not agent behaviour) is written as `end` `stop_reason: error` with the exception, then re-raised. Unit tests `tests/unit/test_loop_internals.py` (7): lines flushed as written, connection closed after a run / a setup failure / a crash, no trajectory on a setup failure, a crash recorded as `error` and re-raised, `run_sql` gets the configured limits, the model sees its own text before the nudge, a refused answer doesn't count as data. T-059 tests 47/47; full suite 1035 passed, 10 skipped; ruff, mypy, `tutor prompts check` clean. No eval.
- 2026-11-21 `/test run T-059`: **✅ PASS.** Builder's diff (20db721) touches `tutor/agent/loop.py`, `tests/unit/test_loop_internals.py` and the tracker: no judging file. Done-when 1 – 5 by the tests (13 contract, 34 acceptance); `loop.py` is 173 lines. Extra checks by the tester, not in the tests: a query stopped by a 1 s timeout comes back `timeout` and the run recovers; an answer with an unknown key is `invalid_answer`; an empty query and a two-statement query (`empty_query`, `sql_error`) don't count as data, so the next answer is `no_query`. Builder's addition beyond D-089 (a crash is written as `end` `error`, then re-raised) stays inside the task: it only makes the trajectory truthful. Builder unit tests: 7. Gates: contract 216, acceptance 655 (10 skipped, pre-existing), unit 164; ruff, mypy, `tutor prompts check` clean. Eval: none (graders are M6). Scope: nothing outside the task.

### T-060 · M5 checkpoint: one fixture question end to end
**Milestone:** M5 · **Size:** S · **Owner:** build · **Test assets:** required · **Depends on:** T-056, T-057, T-059 · **Traces to:** M5 checkpoint.
**Done when:**
1. `tutor ask "<question>" --db fixture` runs with `agent.today` from `fixture.json`, against the fixture through `open_readonly`.
2. With openai:gpt-5.5, one fixture question ends `answered` with a valid `FinalAnswer`, and the trajectory is in `logs/trajectories/`.
3. The run's cost, steps and latency are recorded here, and **the human reads the trajectory and confirms it in the log**.
**Not included:** whether the answer is *right* (M6's graders); `tutor ask` against the real `analysis.db`.

- 2026-11-21 `/test write T-060`. The human chose (D-090; §9 amended): `tutor ask "<q>" [--db fixture|analysis] [--model P:M] [--question-id ID]`, `--db` default `analysis`; `--db fixture` always uses `fixture.json`'s `as_of`; stdout = answer prose then one JSON summary line; exit 0 only when `answered`; checkpoint question "What are my three weakest topics?". Written: `tests/contract/test_t060_ask_readonly.py` (4: `ask --db fixture` against the committed fixture, with a scripted write, leaves it matching its manifest hash) and `tests/acceptance/test_t060_ask.py` (12 + 1 live: fixture opened and its date used, a configured today ignored for the fixture, `--db analysis` uses the analysis DB and the configured today, analysis is the default, an unknown `--db` refused, a model with no price is a setup error with no request, `--model` reaches the request, prose + summary fields, `--question-id` names the trajectory, trajectory under `logs/trajectories/<run_id>/`, a new run id per run, `step_cap` and provider error exit 1 but report; live `@pytest.mark.llm`: gpt-5.5 answers the checkpoint question `answered` with a valid `FinalAnswer` and an OK query). All run the real OpenAI adapter against the loopback fake server. Result: 15 fail on the missing `ask` command; 1 (unknown `--db`) passes already, vacuously, until `ask` exists. Probe in a throwaway worktree: an implementation to D-090 passes 16/16; config today winning over the fixture fails 1, exit 0 on `step_cap` 2, no prose 1, ignoring `--model` 1; a hard-coded question id first passed, so the test now also checks the trajectory file name. ruff clean. For `/build`: `tutor ask` in `src/tutor/cli.py`. At `/test run`: the live call (≈ $0.02 – 0.05), its cost / steps / latency recorded here, and the human reads the trajectory.
- 2026-11-21 `/build`: `tutor ask` in `src/tutor/cli.py` per D-090 — `--db fixture|analysis` (default analysis), `--model`, `--question-id`; `--db fixture` copies the settings with `agent.today` = `fixture_as_of()` (read from the repo's `evals/fixtures/fixture.json`); a thin layer over `run_agent`; prose then one JSON summary line (`latency_ms` read from the trajectory's `end`, since `AgentResult` has no latency field); exit 0 only for `answered`. Setup errors (config, missing price, refused path, prompt, an un-migrated DB's `ValueError`) are one line on stderr, exit 1. Unit tests `tests/unit/test_ask_internals.py` (4): fixture date from the repo file, summary latency = trajectory's, the date override keeps every other setting, an un-migrated analysis DB is a one-line error. T-060 tests 16/16 offline (the live test is the tester's at `/test run`); full suite 1055 passed, 10 skipped; ruff, mypy, `tutor prompts check` clean. No eval, no live call.
- 2026-11-21 `/test run T-060` (part 1, **awaiting the human's trajectory read**): builder's diff (38d5c31) touches `src/tutor/cli.py`, `tests/unit/test_ask_internals.py` and the tracker: no judging file. Gates: contract 220, acceptance 667 (10 skipped, pre-existing), unit 168; ruff, mypy, `tutor prompts check` clean. Live `-m llm` test passed. **Checkpoint run** `tutor ask "What are my three weakest topics?" --db fixture --question-id m5-checkpoint` @ prompt agent-v1, openai:gpt-5.5, fixture-v1 (as of 2026-12-01): `answered`, exit 0, **2 steps** (one `run_sql` returning 4 rows, then `final_answer`), 5,846 in / 942 out tokens, **$0.0575**, **15.8 s**; trajectory `logs/trajectories/20261122T005400Z-22e64833/m5-checkpoint.jsonl`. The OpenAI strict schema with `minItems: 2` on `Theme.session_ids` was accepted (T-058's open risk closed). Live spend this run ≈ $0.11 (pytest live test + checkpoint). Whether the answer is right is M6's (Not included).
- 2026-11-21 `/test run T-060` (part 2): **the human read the checkpoint trajectory and confirmed it** ("this looks right"). **✅ PASS.** Done-when 1 – 3 met. Cost of this run ≈ $0.11 (live test + checkpoint). **M5 closed:** one fixture question answered with a logged trajectory.

## Tasks — M6 (Part 2 evals) (✅ done 2026-11-28): question set, the seven graders, answer-judge calibration, dev baseline

Planned 2026-11-21 (`/pm plan`), right after M5 closed. The design is already settled in architecture §17.7 and
the eval plan's "Part 2 evals" table; M6 builds the exam and grades the M5 agent against it. M5's fixture
(`progress.db`, its texts, `themes.json`) is the agent's **input**; T-061 and T-062 write the **answer key** against it:
factual answers come from reference SQL (never typed by hand), and judgment findings point at the named themes
T-057 already planted and the human already approved.
**Decisions (the human, 2026-11-21):** about 20 questions, **14 dev / 6 test** (the test split stays sealed and is
reported by count only); the Part 2 model comparison moves out of M6 to its own milestone line (M8); the
checkpoint is "all seven graders produce a dev baseline" (the eval plan's table has seven rows; the old "five"
predates D-077).
**Order:** T-061 → T-062 (the question set; nothing grades without it) → T-063 (the runner runs the agent suite and
writes the efficiency numbers) → T-064, T-065, T-066 (deterministic graders, any order) → T-067 → T-068 (the judge,
then its calibration on real dev outputs from T-063) → T-069 (checkpoint). **Human work:** approve every expected
result and finding (T-061, T-062), hand-grade 20 answers (T-068), read the failing trajectories (T-069).
**Estimated spend:** about $6–10 in all: one dev agent run ≈ 14 × $0.06 ≈ $0.85 plus judge calls; T-068 needs
2 runs' outputs plus 20 judge calls; T-069 is 3 repeats with the judge. No test-split run in M6 (M8).

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-061 | Factual questions: ~12 cases, one reference query each, results frozen by hash | test | M | required | ✅ | arch §17.7; eval plan "Question set"; D-078 |
| T-062 | Judgment questions: ~8 cases, expected and forbidden findings tied to named themes | test | S | required | ✅ | arch §17.7; eval plan "Question set"; D-076 |
| T-063 | Runner: the `agent` suite in `tutor-eval run` / `estimate`, trajectory paths and efficiency in the result record | build | M | required | ✅ | arch §8.2, §8.3, §17.7 (`efficiency`); rule 7 |
| T-064 | `claims` and `lookback` graders | test | M | required | ✅ | arch §17.7; eval plan "Claims", "Lookback" |
| T-065 | `theme_citations` and `grounding` graders | test | M | required | ✅ | arch §17.7; eval plan "Theme citations", "Grounding" |
| T-066 | `trajectory` grader | test | M | required | ✅ | arch §17.7, §9.1; eval plan "Trajectory" |
| T-067 | Answer judge `prompts/judges/agent-answer/v1` and its grader | test | M | required | ✅ | arch §17.7 (`answer_judge`); rule 8 |
| T-068 | Answer-judge calibration: 20 dev outputs hand-graded, ≥ 85% agreement | test | M | required | ✅ | rule 8; eval plan "Answer judge … calibrated first" |
| T-069 | M6 checkpoint: 3-repeat dev baseline for all seven graders, noise bands, failing trajectories read | test | S | required | ✅ | M6 checkpoint |

### T-061 · Factual questions
**Milestone:** M6 · **Size:** M · **Owner:** test · **Test assets:** required (this task's output is the asset) · **Depends on:** M5 ✅ (frozen fixture) · **Traces to:** arch §17.7; eval plan "Question set"; D-078.
**Done when:**
1. About 12 factual cases in `evals/data/agent/{dev,test}/cases.jsonl` in §17.7's shape (`kind: factual`, a `check` of `topic_set | topic_ranking | problem_list | topic_counts`, `expected_lookback_days`), split with T-062 to 14 dev / 6 test overall.
2. Every case has one `reference_sql` run on the fixture as of `fixture.json`'s `as_of`; its `reference_result` is written by code, never typed.
3. Between them the cases exercise each §17.8 pattern that a factual answer can show (ranking ties at the cutoff, needs-more-reps, not practiced, the 70-day gap, the old heap fails, the retry-window fail, a non-default lookback).
4. A contract test re-runs every `reference_sql` and fails on any difference; the cases files and results are hashed in `evals/data/manifest.json`.
5. **The human approves each dev case's question and expected result in the log**; test cases are approved too but reported by count only.
**Not included:** judgment questions (T-062); any grader (T-064+); running the agent.

- 2026-11-22 · **The human approved all 12 factual questions and their results** ("sounds good"), after checking 8 of them against the approved T-056 table and the other 4 (not-touched, slowest, last 30 days, BFS all time) against hand counts from raw rows. Also approved: "last 30 days" reworded to "each topic I practiced"; that window keeps one session a day outside it (a date-arithmetic test; the fixture is frozen); slowest = median over solved problems, topics with fewer than 5 problems included; **D-091** (result columns per check; seeded split by check, 4 of 12 to test). Test cases approved too; reported here by count only.
- 2026-11-22 `/test write T-061`. Written: `evals/build/build_agent_cases.py` (12 reference queries that read thresholds from `scoring_rules`; results computed on the frozen fixture as of 2026-12-01, never typed), `evals/data/agent/dev/cases.jsonl` (8 factual) and `test/cases.jsonl` (4 factual), both hashed in `evals/data/manifest.json`; `build_dataset.py` now keeps the agent hashes when it rewrites the manifest. `tests/contract/test_t061_agent_cases_frozen.py` (15): hashes, every reference query reproduces its stored result, params = `as_of` + lookback, §17.7 shape, columns per check (D-091 a), unique ids and no question in both splits, the 8 / 4 split by check (D-091 b), all 7 Done-when-3 patterns covered, a rebuild writes the committed files byte for byte. Failed 15/15 before the files existed; 15/15 pass now. Full suite 1070 passed, 10 skipped; ruff, mypy clean. **For T-063:** `tutor.evals.cases.Case` doesn't accept the §17.7 agent shape yet (it requires `source`, `session` and `label_source: human_written`). Closing needs `/test run` and the human's confirmation (rule 11). Cost: $0.
- 2026-11-22 `/test run T-061`: **❌ FAIL.** Gates all pass (contract 235, acceptance 667 + 10 skipped, unit 168; ruff, mypy, prompts check clean; no `src/` change), but the seeded draw put D-090's M5 checkpoint question in the sealed test split. The agent ran it at T-060 and the human read the trajectory, so it is seen (rule 2). Back to `/test write`.
- 2026-11-22 `/test write T-061` (correction; reason: rule 2, D-092; the human approved it). `build_agent_cases.py` never draws a question in `DEV_ONLY` (the checkpoint question) and the files are now **dev-v2 / test-v2** (v1 never run). No question or result changed; the re-draw also moved the set and counts slots (2 to dev, 2 to test, none ever run). Still 8 dev / 4 test. Contract test: +1 (the checkpoint question is in dev and never in test), version check now v2; 3 failed on the v1 files as expected, 16/16 pass after the rewrite. Contract 236, acceptance + unit 835 passed, 10 skipped; ruff, mypy clean. Closing needs `/test run` and the human's confirmation of the committed cases.
- 2026-11-22 · **The human confirmed the committed dev-v2 cases as final** (the 8 dev questions listed; test by count, 4).
- 2026-11-23 · **Expected answers changed (rule 10; reason: D-096, the human: an expected answer covers every plain reading of the question).** Q4 now expects trie plus the 12 not-practiced topics, each with its own verdict; Q10's median is over every counted problem, solved or not (result unchanged, binary search 37.4). dev-v4; the test file is byte-identical (test-v3). Found at `/test write T-064` from reading the first dev run's answers; no score existed.
- 2026-11-22 `/test run T-061`: **✅ PASS.** Test-owned task; the diff since T-060 ✅ is the tester's own (`evals/build/build_agent_cases.py`, `build_dataset.py`, `evals/data/agent/*`, the manifest, `tests/contract/test_t061_agent_cases_frozen.py`, tracker, D-091, D-092); no `src/` or `prompts/` change. Done-when 1: 12 factual cases in the §17.7 shape, 8 dev / 4 test (the overall 14 / 6 completes with T-062). Done-when 2: every result is written by its reference query as of 2026-12-01, and a rebuild reproduces the files byte for byte. Done-when 3: all 7 patterns tagged and checked. Done-when 4: the contract test re-runs every query, and the files are hashed in `evals/data/manifest.json`. Done-when 5: the human approved every question and result and confirmed the committed cases. Gates: contract 236, acceptance 667 (10 skipped, pre-existing), unit 168; no grader tests yet (T-064+); ruff, mypy, prompts check clean. Eval: none (no LLM). Cost: $0.

### T-062 · Judgment questions
**Milestone:** M6 · **Size:** S · **Owner:** test · **Test assets:** required (this task's output is the asset) · **Depends on:** T-061 (shares the split and the manifest) · **Traces to:** arch §17.7; eval plan "Question set"; D-076.
**Done when:**
1. About 8 judgment cases (`kind: judgment`, `check: gaps` or a verdict question) in the same files, completing the 14 / 6 split.
2. Every `expected_findings` and `forbidden_findings` entry names a theme or decoy from T-057's `themes.json` (or a §17.8 pattern); no finding is free text the fixture doesn't contain.
3. Each judgment case also carries the factual parts a code grader can check (topics, counts, lookback), with a `reference_sql` like T-061's.
4. **The human approves each case's expected and forbidden findings in the log.**
**Not included:** new themes or fixture edits (rule 10: the fixture is frozen); the judge (T-067).

- 2026-11-22 · **The human approved the 8 judgment questions**, every must-say / must-not-say sentence, and each case's factual part (gap counts or verdicts from a reference query). The human asked for findings that state the issue plainly, with the numbers; citations and counts stay with code graders. Kept **6 dev / 2 test** after weighing it (2 test cases is a coarse check; the judgment test result is reported as a count). **D-093.** Approved 4 edits that make sentences stand on their own (the judge sees one case).
- 2026-11-22 `/test write T-062`. Written: `build_agent_cases.py` gains the 8 judgment questions, their gap / verdict reference queries and their findings, drawn after the factual draw; `evals/data/agent/{dev,test}/cases.jsonl` now **dev-v3 / test-v3** (14 / 6; factual cases unchanged apart from the version); `evals/data/agent/{dev,test}/findings.json` (20 dev / 6 test findings, each with its theme, decoy or §17.8 pattern), all hashed in the manifest; `build_dataset.py` keeps them. `tests/contract/test_t062_judgment_cases.py` (7): findings hashes, the 6 / 2 split by group and 14 / 6 overall, every finding id resolves in its own split with no orphans, no test finding in a dev file, every finding names a real theme, decoy or pattern, findings leave citations and counts to code, every judgment case has a gap or verdict factual part. 8 failed before the files existed; 7/7 pass now. **Corrections to T-061's contract test** (reason: T-062 adds to the same files, as planned; and a latent bug): version check v3, the rebuild check uses `build_files()` and covers the findings, and it now imports on its own (it passed only when an earlier test had put the repo on the path). Full suite 1078 passed, 10 skipped; ruff, mypy clean. **For T-063:** load agent cases and their split's `findings.json`. **For T-067:** the judge reads finding sentences by id. Closing needs `/test run` and the human's confirmation. Cost: $0.
- 2026-11-22 · **The human confirmed the committed judgment cases as final** (6 dev listed; test by count, 2).
- 2026-11-23 · **Expected answer changed (rule 10; reason: D-096).** J8 now requires all four graph topics (bfs, dfs_backtracking, graph_topological_sort, union_find), all not practiced 0 / 0 / 0; its findings are unchanged and still true (BFS was last seen 79 days ago; the other three were never practiced). dev-v4.
- 2026-11-22 `/test run T-062`: **✅ PASS.** Test-owned task; the diff since T-061 ✅ is the tester's own (`evals/build/*`, `evals/data/agent/*`, the manifest, the T-061 and T-062 contract tests, tracker, D-093); no `src/` or `prompts/` change. Done-when 1: 8 judgment cases (`gaps` ×5, verdict ×3) in the same files, 6 dev / 2 test, 14 / 6 overall. Done-when 2: every finding names a theme or decoy in `themes.json` or a §17.8 pattern (checked by code). Done-when 3: each case's gap counts or verdicts come from a reference query, re-run by the T-061 contract test. Done-when 4: the human approved every finding and confirmed the committed cases. None of the 6 test questions appears in any agent log (0 of 6), so none has been seen. Gates: contract 243, acceptance 667 (10 skipped, pre-existing), unit 168; no grader tests yet (T-064+); ruff, mypy, prompts check clean. Eval: none (no LLM). Cost: $0.

### T-063 · Runner: the agent suite
**Milestone:** M6 · **Size:** M · **Owner:** build · **Test assets:** required · **Depends on:** T-061 · **Traces to:** arch §8.2, §8.3, §17.7 (`efficiency`); rule 7.
**Done when:**
1. `tutor-eval run --suite agent --split dev` runs `run_agent` once per case on the fixture (today = `as_of`), and `--repeats N` works as for Part 1.
2. The result record names prompt (`agent-v1`), model, dataset version, fixture version and judge version, stores each case's `FinalAnswer`, stop reason and trajectory path, and passes them to the graders through the §8.4 interface.
3. Efficiency is in the record per case and aggregated: steps, input/output tokens, cost, latency (median and max), step-cap and error counts.
4. `tutor-eval estimate --suite agent` prices a run before it starts; `--split test` is still refused without the milestone flag.
**Not included:** any grader's logic (T-064 – T-067); parallel tool calls (Deferred); model comparison (M8).
**Not settled by the architecture:** the agent-suite fields in §8.3's result record — `/test write T-063` proposes them for the human and records a decision.

- 2026-11-22 · **The human chose D-094** (all seven): `AgentCase` + locked `load_findings`; `--predictor agent` on the fixture as of its date, trajectories `<case_id>.r<repeat>`; graders get answer, stop reason, steps and trajectory, step-cap and error runs graded; the record fields and efficiency block; estimate from the last matching run, else an upper bound; test-split trajectories in a temporary directory, removed after grading; null metric until T-064.
- 2026-11-22 `/test write T-063`. Written: `tests/contract/test_t063_agent_suite_boundaries.py` (9: the committed cases load as `AgentCase`, 14 with 8 / 6 kinds; dev findings load and match the cases; the test split's cases and findings are locked, and an approved milestone opens them; a case with fields outside its shape is refused; **a sentinel planted in the reference SQL, result, notes, tags and findings reaches neither the model nor the trajectory, while the question does**; the runner calls `tutor.agent.loop` and never the model itself; the agent runs on the fixture as of its date when config says otherwise). `tests/acceptance/test_t063_agent_suite_runner.py` (16, one or more per Done-when: once per case; repeats with separate trajectories under the run id; every version in the record; each row's answer, stop reason and trajectory; graders get case, output and trajectory through §8.4; step-cap and provider-error runs graded, not errors; a valid record with no graders; consistency ignores prose; the summary line's versions; efficiency per case and aggregated, by hand at $0.002 a step; a row matches its trajectory's end; estimate's upper bound and history basis, both making no calls; the test split refused without a milestone; a test-split run keeps aggregates only and leaves no trajectory; the CLI estimates the committed dev suite). Helper `tests/_agent_suite.py`. **24 fail as expected** (no `AgentPredictor`, `AgentCase` or `load_findings`; the runner doesn't call the loop; the CLI has no `agent` predictor); 1 already passes (a case with extra fields is refused, today via `Case`'s required fields). Fixed in the run: my helper didn't put the repo on the path for `evals.graders`. Everything else: 1079 passed, 10 skipped; ruff clean. Cost: $0.
- 2026-11-22 `/build T-063` (🔄). Built: `tutor.evals.cases` `AgentCase` (typed overloads keep Part 1 callers on `Case`) and `load_findings` behind the test-split lock; `tutor.evals.runner` `AgentPredictor` (settings with today = the fixture's `as_of`, the rendered prompt's versions and schema hash, one `run_agent` call per run), `_run_agent_suite` (one row per case × repeat: the question only goes to the agent; trajectory, stop reason, steps, tokens, cost, latency from the trajectory's end; graders through §8.4; test split: trajectories in a temporary directory removed afterwards, aggregates only), `efficiency` and `by_kind` aggregates, claims-only consistency, `estimate` by history or upper bound, the agent summary line, a suite / predictor pairing check; `graders_for("agent") = []`; `tutor-eval --predictor agent` and the estimate's basis in the CLI. Unit tests `tests/unit/test_agent_suite_internals.py` (16). T-063's contract (9) and acceptance (16) tests pass unedited. Full suite **1119 passed**, 10 skipped; ruff, mypy, prompts check clean. `tutor-eval estimate --suite agent --split dev --predictor agent --repeats 3` → 42 calls, **$24.53 (upper_bound)**: $0.58 a case at 10 steps vs $0.057 measured at M5 (D-095). No LLM call made. Cost: $0.
- 2026-11-22 `/test run T-063`: **✅ PASS.** No judging file in the builder's commit (a76b294 touches `src/`, `tests/unit/`, docs; the T-063 tests are the tester's fc5d10f). Gates: contract 252, acceptance 683 (10 skipped, pre-existing), unit 184 (+16 builder); T-063's 25 pass unedited; no grader tests yet (T-064+); ruff, mypy, prompts check clean. **First real dev run (the human approved the spend):** `agent — — @ prompt agent-v1, model openai:gpt-5.5, dataset dev-v3, fixture fixture-v1, judge — | answered 14/14, step_cap 0, error 0 | steps median 2 max 5 | latency median 19.9 s max 37.7 s | errors 0 | consistency 1.00 (1 repeat) | $1.0884 | run 20261122T220528Z-c06a37c9` — $0.078 per case, tokens 115,137 in / 17,092 out. No graded metric (no graders until T-064). Estimate afterwards: 14 × 3 = $3.27 (history basis). **Trajectories read, all 14** (findings for the grader tasks, not fixes): every run queried before answering, used the lookback the question asked (13 × 60, 1 × 30), repeated no query and needed no nudge; one SQL error (`no such column: pt.label`, dev-014) recovered by the next query. Factual claims equal the reference rows in dev-001, 003–008. Things the graders must decide: dev-002 and dev-014 also list topics the reference doesn't (not-practiced labels; other graph labels): T-064's precision rule. dev-009 and dev-010 fold longest-increasing-subsequence (a decoy) into the DP theme's citations, and dev-010 makes a second DP theme from the two other decoys (partition-equal-subset-sum, burst-balloons), which a ≥ 2-citation check alone passes: only the judge's item (a) can catch it (T-065, T-067). Cost: $1.09.

### T-064 · `claims` and `lookback` graders
**Milestone:** M6 · **Size:** M · **Owner:** test · **Test assets:** required · **Depends on:** T-061 · **Traces to:** arch §17.7; eval plan "Claims", "Lookback".
**Done when:**
1. `claims` scores a `FinalAnswer` against `reference_result` per `check`: claim precision (an invented topic or problem lowers it), recall, counts exact, verdicts exact, ties at the cutoff kept.
2. `lookback` is exact: the lookback the question asks for, else 60.
3. Each grader has its own tests with hand-made answers whose right score is known, including one invented item, one missed tie and a correct answer in a different order.
**Not included:** judgment findings (the judge, T-067); grounding of prose numbers (T-065).

- 2026-11-23 · **The human set the grading rules (D-096):** true extras allowed (ranking and problem lists strict); the six metrics, any that don't apply left out, no answer = 0; a "keep missing" answer must name every topic that keeps recurring; medians match at one decimal and are over every counted problem in the window. Along the way the human widened Q4 and J8 to every plain reading of the question (T-061, T-062 logs).
- 2026-11-23 `/test write T-064`. Written: `evals/graders/agent_claims.py` (`claims` v1: precision against the fixture itself for the case's window, with the reference queries' own SQL; recall, counts, verdicts, order against the reference; recurring gap topics from themes.json + session dates) and `evals/graders/agent_lookback.py` (`lookback` v1). Grader tests `tests/acceptance/test_t064_claims_lookback.py` (34): the three Done-when-3 cases (an invented item lowers precision, a missed tie lowers recall only, a correct set in another order scores 1), a true extra fine in a set but not in a ranking, a wrong count, tied vs untied order, medians (rounding; over all counted problems), Q4's two readings and their verdicts, the 30-day window's truth, J8's four topics, problem lists (order, a wrong date, a true but recent extra), gaps (every recurring topic required, a one-off not required, wrong counts, nothing recurring → no recall, all time requires the May theme), no answer = 0 on what applies, lookback exact and all time. **33 pass; 1 fails as expected** (`graders_for("agent")` doesn't list them yet: the builder's wiring). Grading the T-063 dev run with them (no calls): every metric 1.00 — not evidence (D-096 why). Full suite 1152 passed, 10 skipped; ruff, mypy clean. Cost: $0.
- 2026-11-23 · **The human set the median back to solved problems only (D-097, supersedes D-096 (2)):** the pass rate already shows what needs practice. Q10's reference query reverts (result unchanged), dev-v5; test-v3 byte-identical. Grader and its median test updated (stack 17.2 true, 19.7 false). The T-063 dev run now grades `claims.precision` **0.83** (n=14), every miss a median the agent took over all problems; recall, counts, verdicts, order and lookback 1.00. **Finding for `/pm`:** the agent's definitions don't say how to compute a median. Full suite 1152 passed (1 expected failure: the wiring), ruff, mypy clean.
- 2026-11-23 `/test write T-064` (correction; reason: the builder found that registering the agent graders, as planned, broke T-063's runner tests: one asserted "no graders before T-064", and the rest now graded their placeholder answer keys, recording `grader: KeyError` on every row without failing). `tests/_agent_suite.run_suite` now runs with `graders=[]` unless a test passes some; the outdated test is now "a run with no graders still records"; new end-to-end test: a scripted run on a copy of a real dev case through the suite's own graders is graded with no grader error. Without the builder's wiring, 2 T-064 tests fail (the wiring check and the end-to-end test); with it, the full suite passes (1156, 10 skipped). Cost: $0.
- 2026-11-23 `/build T-064` (🔄). `graders_for("agent")` returns `[AgentClaims(), AgentLookback()]`; the agent suite's `accuracy` is null and its summary line prints each metric's mean (D-098, the human). Unit tests +2 (a graded run has no blended accuracy and prints each metric; the summary says when there are no graders). T-064's 35 tests and T-063's 25 pass, unedited by the builder. Full suite **1156 passed**, 10 skipped; ruff, mypy, prompts check clean. No LLM call. Cost: $0.
- 2026-11-24 · **The human confirmed the committed graders and closing T-064** ("sure"), after asking whether the median misses came from an uncalibrated judge (no: `claims` is deterministic; agent-v1's definitions never say how to compute a median). The median definition is deferred until after T-069 (`/pm idea`, 967b8c7).
- 2026-11-24 `/test run T-064`: **✅ PASS.** The builder's commit cf47cae touches only `src/tutor/evals/runner.py`, `tests/unit/`, docs; no judging file. Gates: contract 252, acceptance 718 (10 skipped, pre-existing; 3 `llm` deselected), unit 186 (+2 builder); T-064's 35 and T-063's 25 pass unedited; ruff clean (excluding the untracked `solutions.py`, not project code), mypy (src) clean, prompts check ok. Done-when 1–3: covered by the 35 grader tests (an invented item, a missed tie, a correct set in another order, true extras, counts, verdicts, medians, gaps, no answer). **Regrade of the stored T-063 dev answers through `graders_for("agent")`** (no calls, $0; answers from dev-v3, graded against dev-v5, so a check of the graders, not a baseline): `claims.precision 0.83 (n=14), recall 1.00 (n=13), counts_exact 1.00 (n=9), verdicts_exact 1.00 (n=7), order 1.00 (n=3), lookback.exact 1.00 (n=14) @ prompt agent-v1, model openai:gpt-5.5, fixture fixture-v1, claims v1, lookback v1`. All 11 false claims (dev-001, 005, 008, 013) have right counts and verdicts and a median over every problem instead of solved ones (e.g. stack 19.7 vs 17.2; dev-008 greedy 35.9 with none solved). No fresh dev run: the diff changes no prompt or agent code; the baseline is T-069's. Cost: $0.

### T-065 · `theme_citations` and `grounding` graders
**Milestone:** M6 · **Size:** M · **Owner:** test · **Test assets:** required · **Depends on:** T-061 · **Traces to:** arch §17.7; eval plan "Theme citations", "Grounding".
**Done when:**
1. `theme_citations`: each theme cites ≥ 2 distinct sessions that exist, are in the topic and the lookback, and failed or ran `over_time`; metric = % themes valid.
2. `grounding`: every number in `answer` and the claims appears in some `tool_result` of the trajectory, or is a rate derivable from claimed counts; metric = % numbers grounded.
3. Grader tests catch a cited session outside the lookback, one passed in time, one invented number, and accept a derived percentage.
**Not included:** whether a theme's wording matches its sessions (the judge, T-067).

- 2026-11-24 · **The human set the rules (D-099):** citations are checked against the question's window (the same truth as `claims`); a theme is valid only when every cited session qualifies and ≥ 2 distinct are cited; grounded = a value in an `ok` result (rounding down in precision only), a result's row count, a percentage from claimed counts, or a number the agent was given (the question, the definitions' numbers, today, the window's start date); no answer → no grade from either.
- 2026-11-24 `/test write T-065`. Written: `evals/graders/agent_theme_citations.py` (`theme_citations` v1, metric `theme_citations.valid`) and `evals/graders/agent_grounding.py` (`grounding` v1, metric `grounding.grounded`), both reading the frozen fixture read-only and the run's trajectory, never the reference SQL. Grader tests `tests/acceptance/test_t065_citations_grounding.py` (30): Done-when 3's four (a session outside the question's window, one passed in time, an invented number, a derived percentage accepted), plus over-time passes qualify, another topic / an invented id / a duplicate id fail, a failed retry qualifies, all time, the ratio across gaps, the known limit (a theme from two real decoy failures passes; the judge's job), rounding only toward less precision, row counts, a failed query grounds nothing, the agent's given numbers, the question's numbers, ids and slugs aren't numbers, claimed numbers checked, each number counted once, no answer / no themes / no numbers → no grade; wiring; end to end through the runner on a copy of a real dev gaps case. **28 pass; 2 fail as expected** (`graders_for("agent")` doesn't list them yet: the builder's wiring); with the wiring applied in a scratch check, the full suite passes (1186). **Correction to T-064's end-to-end test** (reason: registering more graders, as planned, adds grades to the same row): it now pins only the `claims.*` and `lookback.*` grades. Grading the T-063 dev run with them (no calls): `theme_citations.valid` 1.00 (5 themes in 3 cases; includes dev-010's decoy-built theme, as expected), `grounding.grounded` 1.00 (14 cases; one row count, one empty result and one window start date among them, all grounded under D-099). Full suite 1184 passed, 2 expected failures, 10 skipped; ruff clean. Cost: $0.
- 2026-11-24 `/build T-065` (🔄). `graders_for("agent")` returns `[AgentClaims(), AgentLookback(), AgentThemeCitations(), AgentGrounding()]`: claims stays first, so the record's `metric` is still `claims` (D-098); the runner already passed each grader the run's trajectory path (T-063), so nothing else changed. Unit test +1 (claims stays the record metric; grounding appears in `by_metric` and the summary line). T-065's 30 and T-064's 35 pass, unedited by the builder. Full suite **1187 passed**, 10 skipped; ruff, mypy, prompts check clean. No LLM call. Cost: $0.
- 2026-11-24 · **The human confirmed the committed graders and closing T-065** ("ok").
- 2026-11-24 `/test run T-065`: **✅ PASS.** The builder's commit de28e87 touches only `src/tutor/evals/runner.py`, `tests/unit/`, the tracker; no judging file. Gates: contract 252, acceptance 748 (10 skipped, pre-existing; 3 `llm` deselected), unit 187 (+1 builder); T-065's 30 and T-064's 35 pass unedited; ruff (excluding the untracked `solutions.py`), mypy, prompts check clean. Done-when 1–3 met by the grader tests. **Regrade of the stored T-063 dev answers through all four registered graders, each with its run's own trajectory** (no calls, $0; dev-v3 answers, so a check of the graders, not a baseline): `claims.precision 0.83 (n=14), recall 1.00 (n=13), counts_exact 1.00 (n=9), verdicts_exact 1.00 (n=7), order 1.00 (n=3), lookback.exact 1.00 (n=14), theme_citations.valid 1.00 (n=3; 5 themes), grounding.grounded 1.00 (n=14) @ prompt agent-v1, model openai:gpt-5.5, fixture-v1, claims v1, lookback v1, theme_citations v1, grounding v1`. The wrong medians are grounded (the agent's own query returned them): grounding catches invented numbers, `claims` catches wrong ones. Cost: $0.

### T-066 · `trajectory` grader
**Milestone:** M6 · **Size:** M · **Owner:** test · **Test assets:** required · **Depends on:** T-059's trajectory format · **Traces to:** arch §17.7, §9.1; eval plan "Trajectory".
**Done when:**
1. Rules on the §9.1 events, each reported separately and as a pass rate: queried before answering; recovered after a SQL error (a later OK query); no repeated query (normalised text); no nudge needed; no loop error (`one_call_per_step`, `unknown_tool`, …); not step-capped.
2. Grader tests use hand-written trajectories: one repeated query, one error then recovery, one error never recovered, one nudge, one clean run.
**Not included:** efficiency numbers (T-063 logs them); changing the loop.

- 2026-11-24 · **The human set the rules (D-100):** a premature answer (`no_query`) fails `queried_first` only; a malformed answer (`invalid_answer`) is a loop refusal; a run the provider ended (`error`) gets no trajectory grade; any repeat counts, including re-running a query that failed.
- 2026-11-24 `/test write T-066`. Written: `evals/graders/agent_trajectory.py` (`trajectory` v1: `trajectory.queried_first`, `recovered` (only when a query failed), `no_repeat`, `no_nudge`, `no_loop_error`, `not_capped`, and `trajectory.pass` when all that apply pass; reads only the §9.1 events). Grader tests `tests/acceptance/test_t066_trajectory.py` (26) on hand-written trajectories in the loop's event format: Done-when 2's five (a clean run, a repeated query, an error then recovery, an error never recovered, a nudge), recovery counted from the last failure, each of the four failed-query kinds, a loop refusal isn't a failed query, repeats ignore spacing / case / `;`, a failed query re-run is a repeat, different queries aren't, a refused extra call didn't run, `no_query` fails `queried_first` only, each of the four loop refusals, the step cap, a provider error → no grade, several failures named, no trajectory → an error; wiring; end to end through the runner (a scripted SQL error then recovery). **24 pass; 2 fail as expected** (`graders_for("agent")` doesn't list it yet); with the wiring applied in a scratch check, the full suite passes (1213). Grading the T-063 dev trajectories (no calls): all 14 pass every rule; dev-014's one SQL error is `recovered`. Full suite 1211 passed, 2 expected failures, 10 skipped; ruff clean. Cost: $0.
- 2026-11-24 · **The human kept `no_repeat` strict (D-100 unchanged)** after weighing retries that could legitimately succeed: provider outages never reach the rules (the client retries; a run that still fails ends `error`, ungraded), and a missing DB raises before the run; a mid-run timeout or a file-level SQLite error (`database is locked`, `disk I/O error`, reported as `sql_error`) re-run unchanged would count as a repeat. Not exempted: rare on a read-only fixture copy (0 of 14 runs), and telling them apart would mean matching SQLite's message text; the grade's detail names the query, so a case would show when the trajectory is read.
- 2026-11-24 `/build T-066` (🔄). `graders_for("agent")` adds `AgentTrajectory()` last (claims stays first, D-098); the runner already passed each grader its trajectory path. Unit test +1: a test-split run is trajectory-graded before its scratch directory is removed (`trajectory.pass` in the aggregates, the directory gone afterwards). T-066's 26, T-065's 30 and T-064's 35 pass, unedited by the builder. Full suite **1214 passed**, 10 skipped; ruff, mypy, prompts check clean. No LLM call. Cost: $0.
- 2026-11-24 · **The human confirmed the committed grader and closing T-066** ("ok").
- 2026-11-24 `/test run T-066`: **✅ PASS.** The builder's commit 9b8a1b0 touches only `src/tutor/evals/runner.py`, `tests/unit/`, the tracker; no judging file. Gates: contract 252, acceptance 774 (10 skipped, pre-existing; 3 `llm` deselected), unit 188 (+1 builder); T-066's 26 pass unedited; ruff (excluding the untracked `solutions.py`), mypy, prompts check clean. Done-when 1: six rules reported separately plus `trajectory.pass`; 2: the five named hand-written trajectories. **Regrade of the stored T-063 dev run through all five registered graders** (no calls, $0; dev-v3 answers, a check of the graders, not a baseline): `trajectory.pass 1.00 (n=14); queried_first, no_repeat, no_nudge, no_loop_error, not_capped 1.00 (n=14); recovered 1.00 (n=1, dev-014) @ prompt agent-v1, model openai:gpt-5.5, fixture-v1, trajectory v1`; claims.precision 0.83, all other metrics 1.00. Cost: $0.

### T-067 · Answer judge
**Milestone:** M6 · **Size:** M · **Owner:** test · **Test assets:** required · **Depends on:** T-062 · **Traces to:** arch §17.7 (`answer_judge`); rule 8.
**Done when:**
1. `prompts/judges/agent-answer/v1.md` (manifest entry) grades three items from an explicit checklist: (a) each theme matches its cited sessions' explanations and summaries; (b) expected findings present, forbidden absent; (c) the prose claims nothing the claims block doesn't.
2. The judge sees the answer, the cited sessions' `failure_explanation` and `timeline_summary` from the fixture, and the case's findings — never authorship notes or the reference SQL.
3. `evals/graders/agent_answer_judge.py` returns the 3 sub-scores; its tests (no network) check what the judge is sent and how a verdict is parsed.
4. Scores are reported as **uncalibrated** until T-068.
**Not included:** calibration (T-068); a Claude judge (Deferred).

- 2026-11-24 · **The human set the rules (D-101):** (c) is strict (any statement about the data that isn't in the claims fails it, even a true one); (a) and (b) are all or nothing; the judge runs on every answered case. The prompt lives at `prompts/judges/agent_answer/v1.md`, not `agent-answer`: the manifest's naming contract (`tests/contract/test_prompt_manifest.py`) allows only lowercase and underscores.
- 2026-11-24 `/test write T-067`. Written: `prompts/judges/agent_answer/v1.md` (manifest entry; a three-item checklist: themes, findings, prose) and `evals/graders/agent_answer_judge.py` (`agent-answer-judge` v1, field `agent_answer_judge`, `llm_judge`; grades `answer_judge.themes` / `.findings` / `.prose`; the judge sees the question, prose, claims, each theme's cited sessions with outcome, `failure_explanation` and `timeline_summary` from the fixture, and the findings' text labelled E/F). `evals/graders/base.py`: `GradeContext.findings` (the runner fills it from `load_findings`, keeping the test split's lock). `tests/_agent_suite.py`: `FakeJudgeClient` (records calls, no network). Contract `tests/contract/test_t067_answer_judge_inputs.py` (3): a sentinel in the reference SQL / result, notes, tags and finding sources never reaches the judge; the allowed parts do; the module never reads them. Acceptance `tests/acceptance/test_t067_answer_judge.py` (21): Done-when 1 (versioned, manifest, three-item checklist), 2 (cited sessions from the fixture, a passed session's time vs target, an invented session shown missing, findings as labelled text, claims and prose, findings required, field / prompt / run id), 3 (all good → 1/1/1; one bad theme → 0; a skipped theme → 0; a missing expected or a present forbidden finding → 0; prose beyond the claims → 0 with the reason; factual → prose only; no answer → no call; a reply that breaks the schema is an error), wiring, the runner hands findings to the judge, Done-when 4 (the summary says `(uncalibrated)`). **Corrections to T-064 / T-065 / T-066's end-to-end tests** (reason: registering the judge, as planned, makes every graded run call it): they pass a `FakeJudgeClient`, and T-065's case gets its findings. **21 pass; 3 fail as expected** (not registered; the runner doesn't fill `ctx.findings`). With both applied in a scratch check, everything passes except 2 builder unit tests that run the default graders with no judge client (the builder's to update). No judge call made: the dev numbers come with T-068's calibration. Full suite 1235 passed, 3 expected failures, 10 skipped; ruff, prompts check clean. Cost: $0.
- 2026-11-24 `/build T-067` (🔄). `graders_for("agent")` adds `AgentAnswerJudge()` last (claims stays first, D-098); `_run_agent_suite` reads `load_findings(split, root, milestone)` once, after `load_cases` (the test split's findings stay behind its lock, D-094), and `_agent_row` puts them in `GradeContext.findings`. Unit tests: `_graded_run` passes a `FakeJudgeClient` (no network); +1: the judge's cost lands in `judge_cost_usd` and `cost_usd_total`, and the record names the judge. T-067's 24 and T-064 – T-066's tests pass, unedited by the builder. Full suite **1239 passed**, 10 skipped; ruff, prompts check clean. **mypy: 2 errors, both in the tester-owned `evals/graders/agent_answer_judge.py`** (line 69 `ids` needs a type annotation; line 104 indexes `findings`, typed `dict | None`); mypy now follows the runner's import into it. Not edited by the builder (rule 11): needs a `/test write` fix before `/test run`. No LLM call. Cost: $0.
- 2026-11-24 `/test write T-067` (correction). `evals/graders/agent_answer_judge.py`: `ids` / `blocks` annotated `list[str]`; `findings_text` reads `findings or {}` into a local before indexing. Reason: registering the judge put the file under mypy for the first time (the runner imports it), and its 2 type errors would block `/test run`. No behaviour change: a missing findings dict still raises first. Tests unchanged. Full suite 1239 passed, 10 skipped; ruff, mypy clean. Cost: $0.
- 2026-11-24 `/test run T-067`: **✅ PASS** (the human confirmed the judge's rules and assets). No judging file in the builder's commit (4d28862: `src/tutor/evals/runner.py`, `tests/unit/`, tracker). Gates: contract 255, acceptance 795 (10 skipped, pre-existing), unit 189 (+1 builder); T-067's 24 pass; full suite 1239 passed, 10 skipped; ruff, mypy, prompts check clean. `graders_for("agent")` = claims, lookback, theme_citations, grounding, trajectory, agent-answer-judge. Done-when 1 met at `prompts/judges/agent_answer/v1.md` (path per the naming contract, D-101); 2–4 met (sentinel contract test; three sub-scores; summary says `(uncalibrated)`). No dev eval: judge scores can't count before calibration (rule 8); first real judge numbers come with T-068. Cost: $0.

### T-068 · Answer-judge calibration
**Milestone:** M6 · **Size:** M · **Owner:** test · **Test assets:** required · **Depends on:** T-063, T-067 · **Traces to:** rule 8; eval plan "Answer judge … calibrated first".
**Done when:**
1. 20 agent outputs from **dev** runs (covering both kinds and some known-bad answers) in `evals/data/calibration/`.
2. The tester proposes a grade per item and sub-score; **the human decides every grade**.
3. Judge-vs-human agreement is measured per sub-score; ≥ 85% is recorded in `docs/decisions.md` and the Judge calibration table. Below 85%: a v2 judge prompt with a written reason, re-measured.
**Not included:** test-split outputs (sealed).
- 2026-11-25 · Judge v1 measured on the 20 human-graded answers (run 20261125T191703Z-3350f446, $0.59, commit 742e014): **rejected** (D-102). prose 0.75 (misses caught 6/6), themes 0.67 (3/5), findings 0.82 (5/7). Two patterns: prose too strict (5 answers the human passed, failed for naming a cited session's problem or the window's start date); themes and findings too lenient on cal-aa-09 / 10 (a broad "local shortcut" theme accepted although the LIS consecutive-runs session is a different mistake).
- 2026-11-25 · **The human loosened the prose rule (D-103, supersedes D-101 (c)):** prose may also state what the cited sessions shown to the judge contain and what follows directly from the claims and the window; history outside the window, uncited session detail and unclaimed trends still fail. **A trial** (revisit per D-103 if prose misses the bar or its T-069 noise band is wider than one answer). Next: `/test write T-068` judge v2 (prose per D-103; themes: every cited session must show the same mistake), re-measured on the same 20.
- 2026-11-25 `/test write T-068` (v2). Written: `prompts/judges/agent_answer/v2.md` (manifest entry; v1 unchanged): prose per D-103's three sources; themes checked session by session, one specific mistake, no broad label stretched over different mistakes; findings treat each theme as a claim (a one-off folded into a recurring theme implies the forbidden finding). General rules, no calibration item named (rule 9). Grader pinned to v2; T-067's four `"v1"` asserts moved to `"v2"` (reason: the pinned judge version changed, as T-046). `tests/acceptance/test_t068_answer_judge_v2.py` (7). Full suite 1266 passed, 10 skipped; ruff, mypy, prompts check clean. **Calibration, 3 runs @ openai:gpt-5.5, set agent_answer/v1.jsonl:** passes D-102 on all 3: prose 0.95 / 0.95 / 0.95 (6/6), themes 1.00 / 1.00 / 1.00 (5/5), findings 0.91 / 1.00 / 1.00 (7/7). Every disagreement is the judge stricter than the human (cal-aa-04 prose once, cal-aa-17 prose twice, cal-aa-14 findings once). Cost **$2.07** (0.79 + 0.65 + 0.63). Entry in `evals/calibration.json`, decision pending the human.
- 2026-11-27 · **The human accepted judge v2** ("ok", to accept or reject): calibration entry `decision: accept`, D-104. Done-when 3 met; T-068 goes to `/test run` (a tester-owned task: this line is the human's confirmation).
- 2026-11-27 `/test run T-068`: **✅ PASS.** No builder commit: every commit since T-067's ✅ (888e0f1, 742e014, 45eee9f, d61d4f8) is the tester's, and none touches `src/` or `tests/unit/`. Gates: contract 257, acceptance 820 (10 skipped, pre-existing; 3 `llm` deselected), unit 189; T-068's 27 pass; ruff (excluding the untracked `solutions.py`), mypy (src, evals.graders), prompts check clean. Done-when 1: 20 dev answers (9 factual, 11 judgment; 6 edited known-bad), no test-split case. 2: every grade decided by the human (`graded_by`). 3: v1 rejected (0.75 / 0.67 / 0.82), v2 written with a reason (D-103) and re-measured: passes D-102 on 3 of 3 runs (prose 0.95, themes 1.00, findings 0.91 – 1.00, every miss caught) @ openai:gpt-5.5; recorded in D-104 and the Judge calibration table; the runner reads v2 as calibrated, v1 not. Human confirmation: the line above. No dev eval run (no agent or prompt change; T-069 takes the baseline). Cost of this run: $0 (calibration spend $2.66: v1 $0.59 + v2 $2.07).

### T-069 · M6 checkpoint: dev baseline
**Milestone:** M6 · **Size:** S · **Owner:** test · **Test assets:** required · **Depends on:** T-063 – T-068 · **Traces to:** M6 checkpoint.
**Done when:**
1. `tutor-eval run --suite agent --split dev --repeats 3` on openai:gpt-5.5; every one of the seven graders reports a number.
2. Each metric is in the Eval baselines table with its noise band and versions (prompt agent-v1, model, dataset, fixture, judge).
3. For each failing dev case, where the run went wrong is written down from the trajectory (wrong query, no query, ungrounded number, repeat, step cap); **the human reads them and confirms in the log**.
4. The run's cost is recorded as the tracker's cost of one agent dev run.
**Not included:** fixing the agent (a finding becomes a task through `/pm`); the test split and model comparison (M8).
- 2026-11-27 `/test run` T-069 (the human approved the spend). `tutor-eval run --suite agent --split dev --predictor agent --repeats 3` → `agent @ prompt agent-v1, model openai:gpt-5.5, dataset dev-v5, fixture fixture-v1, judge agent-answer-judge-v2 (calibrated) | answered 42/42, step_cap 0, error 0 | steps median 2 max 5 | latency median 11.0 s | consistency 0.50 | $4.61 | run 20261127T204856Z-0e613a28`. Every one of the seven graders reports a number (Done-when 1); baselines with noise bands in the table (2); cost recorded at the top (4). **Where the 10 failing dev cases went wrong, from their trajectories (Done-when 3, for the human to read):** trajectory rules all 1.00: every run queried first, no repeats, no step cap, the one SQL error recovered. The failures are in what the queries computed and what the answer says. (1) **Wrong query, medians:** dev-001, 005, 008, 009, 013 take the median over every problem, not solved only (D-097); counts and verdicts right; the Deferred agent-v2 median row. (2) **Answer scope:** dev-007 is a grader conflict, not a wrong topic set ("longest" = the median minutes over solved latest cold attempts in the window, D-097; expected binary_search 37.4): r1 and r2 claim binary_search only (precision 1.00; the judge fails r1's prose for an unsupported "longest", passes r2's), r3 claims all 8 practiced topics, true numbers, as the comparison (prose passes, precision 0.12, the extras "not asked" in a ranking, by T-064's rule); whichever way the agent answers, one grader can fail it (the human's call, through `/pm`: let true supporting topics through in a ranking, or let the judge read a superlative from the question plus the top claim); dev-002 (all 3) answers "not enough problems to judge" with trie only and leaves out the 12 topics with no problems: the definitions keep `not practiced` separate from `needs more reps`, the reference counts both (an agent-prompt question or a reference question; the human's call, through `/pm`). (3) **Themes that fold in a different mistake:** dev-009 (all 3), 010 (all 3), 013 r1 put the one-off LIS session in the recurring DP theme; dev-010 also groups two different stack mistakes. `theme_citations` passes them (the sessions qualify); the judge catches what code can't, and it fails the forbidden finding ("a one-off as recurring") on 009 and 010. (4) **Prose beyond the claims:** dev-009 r2, r3 describe uncited sessions (a correct fail under D-103); dev-001 r1, r2 state the tie at the cutoff and dev-007 r1 says "longest" with one topic claimed (both judge-strict: derivable, but no tie or rank field). (5) **Missed findings:** dev-013 r3 omits "most DP failures are wrong approach"; dev-014 (all 3) omits "79 days ago": the human passed this answer at calibration (cal-aa-14) and v2 disagreed once there, so this reads as judge strictness, not agent error. (6) **Ungrounded numbers (0.98):** zeros the agent filled into `failure_types` for types with no rows (dev-009 r1, 011 r1), its own count of cited sessions (dev-011), and a list numeral "3." (dev-010 r2, a `grounding` false positive). Findings for `/pm` (not fixes): agent-v2's median rule; the claims-vs-judge conflict on rankings (dev-007); dev-002's definition overlap; theme specificity in the agent prompt; the judge's strictness on dev-014 and on derivable ties; grounding counting list numerals. D-103's revisit line is not met (prose band ±0.07, one answer): the loose rule stays. **Waiting on the human:** read the six groups above and confirm in this log before ✅.
- 2026-11-28 · **The human read the six groups and confirmed** ("ok"), after one correction: dev-007 is a claims-vs-judge conflict on rankings, not a wrong topic set (group (2) reworded). Finding (1) became T-070 (`/pm idea`, same day); the rest wait for `/pm idea` one at a time, themes specificity next, judged against agent-v2.
- 2026-11-28 `/test run T-069`: **✅ PASS.** No code change since T-068's ✅ (0b205fc; the only diff is the tracker). Gates: full suite 1266 passed, 10 skipped (pre-existing), 3 `llm` deselected; ruff (excluding the untracked `solutions.py`), mypy clean. Done-when 1: all seven graders report a number (run 20261127T204856Z-0e613a28). 2: every metric in the Eval baselines table with its noise band and versions (agent-v1, openai:gpt-5.5, dev-v5, fixture-v1, agent-answer-judge-v2 calibrated). 3: the failing dev cases' trajectories written down and confirmed by the human (the line above). 4: $4.61 recorded as the cost of one agent dev run. **M6 ✅.**

## Tasks — active milestone: M8 (Part 2): agent-v2, model comparison, first agent test-split run (planned one task ahead)
Added 2026-11-28 (`/pm idea`, the human). Starts after T-069 ✅ (M6 closed). The model comparison and the test split
stay one line in the milestone table until T-070 closes.

| ID | Task | Owner | Size | Test assets | Status | Traces to |
|---|---|---|---|---|---|---|
| T-070 | agent-v2: median minutes over solved problems only | build | M | required | ✅ | D-097; arch §17.5 "Solve time is a fact"; T-069 finding (1) |
| T-071 | Claims grader rounds minutes like SQLite (half away from zero); re-grade the stored agent-v1 and v2 runs | test | S | required | ✅ | arch §17.7 (`claims`); T-070 finding (a); rule 7 |
| T-072 | Define what one theme is (the human's decision), then the agent states it (v3 ❌ → v4, D-107) | build | M | required | ✅ | D-076; arch §17.5 "Gaps"; T-069 finding (3); T-070 run |
| T-073 | Prose writer: the agent sends claims only; a separate call writes the prose (agent-v5 + agent_prose-v1) | build | M | required | ✅ | D-108; arch §17.9 |
| T-074 | Code checks the claims (D-109); findings, worded as the conclusion only, check the prose (D-111) | test | M | required | ✅ |
| T-075 | Prose writer v2: no re-ranking or false comparisons | build | M | required | ✅ |
| T-076 | M8: the agent's first sealed test-split run (aggregates only) | test | S | none | ✅ |
| T-077 | M8: Part 2 model comparison on dev (gpt-5.5 vs Sonnet 5.5 vs Opus 5.5) | test | M | none | ✅ |
| T-078 | Anthropic `chat()` for the agent loop (D-114, arch §17.10) | build | M | required | ✅ |
| T-079 | Replace the 2 read sealed judgment questions (D-115) | test | S | required | ✅ |

### T-070 · agent-v2: median minutes over solved problems only
**Milestone:** M8 · **Size:** M · **Owner:** build · **Test assets:** required · **Depends on:** T-069 ✅ · **Traces to:** D-097; arch §17.5 ("Solve time is a fact, not a verdict"); T-069's finding (1).
**Why:** agent-v1's definitions don't say how a median is computed, so its SQL takes it over every counted problem. Every median miss in T-069 (dev-001, 005, 008, 009, 013, all 3 repeats) is this, and it is most of `claims.precision` 0.77. The human, 2026-11-28: only solved problems count, because a failed problem already has a failure verdict and is already in the pass rate (D-097's reason).
**Done when:**
1. `prompts/agent/v2.md` (manifest entry; v1 unchanged) states the rule once, in the definitions, as a general rule (rule 9, no case or topic named): median minutes are over the window's counted problems **that were solved**; a topic with no solved problem has no median (`null`), not 0.
2. The eval runner records `agent-v2`; architecture §17.5's solve-time line names the rule (D-097), with `/architect`'s OK.
3. `tutor-eval run --suite agent --split dev --predictor agent --repeats 3` @ agent-v2, openai:gpt-5.5, dev-v5, fixture-v1, judge agent-answer-judge-v2: `claims.precision` reported against agent-v1's **0.77 ±0.06**, and every other metric's delta against its T-069 band; a drop outside a band is named.
4. The five median cases are re-read from their trajectories: fixed, or where the SQL still goes wrong.
**Not included:** T-069's other findings (theme specificity, dev-002's `not practiced` vs `needs more reps`, the claims-vs-judge conflict on rankings, the judge's strictness on dev-014 and ties, `grounding` counting list numerals): each goes through `/pm idea` on its own, so this run measures one change. No fixture or reference change (the references are solved-only since D-097). No test split (later in M8).
**Test assets:** `/test write T-070`: the v2 prompt is in the manifest with v1 unchanged, its definitions state the solved-only and no-solved → `null` rule, and the runner's record names `agent-v2`. Estimated spend: one 3-repeat dev run ≈ $4.61 (T-069's cost).
- 2026-11-28 `/test write T-070`. Written: `tests/acceptance/test_t070_agent_v2.py` (6): v2 in the manifest with v1's committed hash unchanged; v2 differs from v1 only in its version line and inside `## Definitions` (one change per run); the added text says median, solved, and `null`; it names no topic label, problem slug or eval case (rule 9); `tutor.toml` pins v2 and the built system prompt carries the rule beside the rendered definitions; the runner's record and trajectory name `agent-v2`. **The rule goes in `prompts/agent/v2.md`, after `$definitions`, not in `render_definitions`**: a sentence added in code would change the agent while the record still said agent-v1 (rule 7). Five wiring assertions in T-059, T-060 and T-063 that named `agent-v1` now read the pinned version (`tests/_agent_harness.py: pinned_agent()`; reason: they check that the version is recorded, not which one, and would otherwise break at every prompt bump; they pass before and after). All 6 new tests fail for the right reason (no v2, pin v1); the rest of the suite passes (1266, 10 skipped); ruff clean. For `/build`: write `prompts/agent/v2.md` and its manifest entry, pin `agent = "v2"`, and amend arch §17.5's solve-time line (Done-when 2, with `/architect`'s OK).
- 2026-11-28 `/test write T-070` (correction). `tests/contract/test_t058_prompt_contents.py::test_agent_v1_is_in_the_manifest_and_pinned` asserted the pin is `v1`; it now asserts v1 stays in the manifest and the pinned agent version is a registered one. Reason: a sixth version-naming assertion the first write missed, found by `/build T-070` (it contradicts Done-when 2); the test's purpose (v1 registered, every prompt matching its hash) is unchanged. Full suite 1272 passed with the build in place.
- 2026-11-28 `/build T-070` (🔄). Built: `prompts/agent/v2.md` = v1 + one definitions line after `$definitions` (median minutes over the topic's problems in the lookback whose latest cold attempt was solved, `counted_attempts.solved = 1`; unsolved problems are counted by the pass rate, not the median; no solved problem → `median_min` null, not 0) and version v2; manifest entry; `tutor.toml` pins `agent = "v2"`; arch §17.5's solve-time line names the rule (the human approved the edit in place of `/architect`). No code change, so no unit tests. T-070's 6 pass; full suite 1272 passed, 10 skipped; prompts check, ruff, mypy clean. **No dev eval at build** (the human: one measurement, at `/test run T-070`). Cost: $0.
- 2026-11-28 `/test run T-070`: **✅ PASS.** Builder's commit b7f4833 touches `prompts/agent/v2.md`, `prompts/manifest.json`, `tutor.toml`, `docs/architecture.md`, the tracker: no judging file (the T-058 contract fix is the tester's own 5c6f316). Gates: contract 257, acceptance 826 (10 skipped, pre-existing; 3 `llm` deselected), unit 189; T-070's 6 pass; ruff, mypy (src, evals.graders), prompts check clean. **Dev eval (one measurement, the human's choice)** `agent @ prompt agent-v2, model openai:gpt-5.5, dataset dev-v5, fixture fixture-v1, judge agent-answer-judge-v2 (calibrated) | answered 42/42, step_cap 0 | steps median 2 max 4 | consistency 0.64 | $4.40 | run 20261128T233959Z-1c2fec85` (the estimator's $24.67 was its no-history upper bound). Against agent-v1 (T-069): **claims.precision 0.77 ±0.06 → 0.96** (0.96, 0.95, 0.98): **+0.19, outside the band, the intended change**. Inside their bands: prose 0.88 ±0.07 → 0.86 (0.71, 0.93, 0.93), themes 0.36 ±0.25 → 0.56 (n=3 cases), findings 0.44 ±0.17 → 0.44, grounding 0.98 → 0.99, recall 0.93 → 0.93 (dev-002 unchanged), counts / verdicts / order / lookback / citations / trajectory 1.00. Efficiency: $0.076 per run, latency median 10.7 s. **The five median cases re-read (Done-when 4):** dev-001, 005, 013 now give solved-only medians (stack 17.2 vs v1's 19.7) and pass; dev-008 gives greedy `null` (none solved) and passes; dev-013 gives `null` for unpracticed topics. dev-009 and 010's remaining precision misses are **a grader bug, not the agent**: the DP median 14.25 (4 solved, mean of the middle two) is right, but `agent_claims` compares with Python's `round()` (half to even: 14.2) against a reference rounded by SQLite's `ROUND` (14.3). Pre-existing since T-064; it hit no v1 answer because v1's medians were wrong anyway. **Findings for `/pm` / `/test write` (not fixes):** (a) the claims grader's rounding must match SQLite's half-away-from-zero; with it fixed, precision would read ≈ 1.00 on these runs; (b) agent-v2's prose spread is 0.21 (repeat 1 at 0.71: dev-003, 004, 005, 011 fail once each, all judge-strict or uncited-detail calls), wider than one answer: D-103's revisit line was set on T-069's band, so the human decides whether this re-opens it; the mean is inside agent-v1's band. Cost of this run: $4.40.

### T-071 · Claims grader: round minutes like the reference
**Milestone:** M8 · **Size:** S · **Owner:** test · **Test assets:** required · **Traces to:** arch §17.7 (`claims`); T-070's finding (a); rule 7.
**Why:** `agent_claims._same_minutes` rounds the claimed median with Python's `round()` (half to even: 14.25 → 14.2) and compares it with a reference rounded by SQLite's `ROUND` (half away from zero: 14.3), so a correct median on an exact half fails. Found at `/test run T-070` (dev-009, 010). A measurement bug, so it goes before any agent change (the human, 2026-11-29).
**Done when:**
1. `claims` rounds the claimed minutes half away from zero to one decimal, as SQLite does; grader version **claims v2** (v1's numbers stay as recorded, with their version).
2. Grader tests: 14.25 against a 14.3 reference passes; 37.35 against 37.4 still passes; 37.3 against 37.4 still fails; T-064's tests pass unedited.
3. The stored T-069 (agent-v1) and T-070 (agent-v2) runs are re-graded through `claims` v2 with no model calls ($0), and both precision rows are recorded @ claims v2 beside the v1 rows. The human confirms in the log (a tester-owned task).
**Not included:** any other grader; the agent; the themes and findings work (next, through `/pm idea`).
- 2026-11-29 `/test write T-071` + re-grade. `evals/graders/agent_claims.py`: `_same_minutes` rounds both sides to one decimal half away from zero (`Decimal(repr(x))`, `ROUND_HALF_UP`), as SQLite's `ROUND` does; non-numbers and bools never match; grader **claims v2**. `tests/acceptance/test_t071_claims_rounding.py` (5): 14.25 matches 14.3 and not 14.2; DP's 14.25 median is true in the fixture; 37.35 / 37.4 still match, 37.3 still fails; missing or non-numeric values never match. T-064's 35 pass unedited. Full suite 1277 passed, 10 skipped; ruff, mypy (evals.graders) clean. **Re-grade of the stored runs through claims v2 (no model calls, $0):** agent-v1 (run 20261127T204856Z-0e613a28) precision **0.77** unchanged (0.79, 0.79, 0.73: every miss a real wrong median); agent-v2 (run 20261128T233959Z-1c2fec85) precision **0.96 → 1.00** (1.00 all 3: its only misses were the rounding bug); recall, counts, verdicts, order unchanged for both. **Waiting on the human:** confirm in this log (a tester-owned task).
- 2026-11-29 · **The human confirmed** ("you can mark 071 as done").
- 2026-11-29 `/test run T-071`: **✅ PASS.** No builder commit (16bcf0f is the tester's: `evals/graders/agent_claims.py`, its test, the tracker). Gates: full suite 1277 passed, 10 skipped (pre-existing), 3 `llm` deselected; ruff, mypy clean. Done-when 1: claims v2 rounds half away from zero. 2: T-071's 5 tests; T-064's 35 unedited. 3: both stored runs re-graded @ claims v2 and recorded (agent-v1 0.77, agent-v2 1.00); human confirmation above. Cost: $0.


### T-072 · Define what one theme is, then the agent states it (agent-v3 ❌, now agent-v4)
**Milestone:** M8 · **Size:** M · **Owner:** build · **Test assets:** required · **Depends on:** T-071 ✅ · **Traces to:** D-076; arch §17.5 ("Gaps"); T-069 finding (3).
**Why:** D-076 says a theme is "kept missing" when it appears in ≥ 2 failed or over-time sessions, but nothing says what makes two sessions show **the same** mistake. The judge has a working rule (agent-answer-judge v2: one specific mistake every cited session shows, no broad label stretched over different ones); the agent's prompt has none. In the agent-v2 run (claims v2) every themes failure, and two of the findings failures, are one grouping error: the one-off LIS session (counted consecutive runs instead of a subsequence) folded into the recurring DP theme (commits to one choice instead of comparing all options), dev-009 all 3 repeats and dev-010 once. The human, 2026-11-29: "we need to think about how we can more clearly define what falls under a specific theme."
**Done when:**
1. **The human decides the definition** (a new D-entry): what makes sessions share one theme, how specific a theme's wording must be, and whether one session can support two themes. Written as a general rule, naming no case or topic (rule 9).
2. The judge's themes rule (agent-answer-judge v2, item 1) is checked against that definition. If they agree, nothing changes; if they differ, the judge is re-written and re-calibrated as its own task first (rule 8), since a judge that grades by another rule can't measure this one.
3. ~~`prompts/agent/v3.md` = v2 plus D-105~~ (measured, failed: log 2026-12-03). **Now:** `prompts/agent/v4.md` = **v2** plus D-107's rule with D-105 (2) and (3), in the definitions (v2 and v3 unchanged; one change per run against v2). Names no topic, problem, algorithm label or case (rule 9).
4. 3-repeat dev run @ **agent-v4**, openai:gpt-5.5, dev-v5, fixture-v1, judge agent-answer-judge-v2, claims v2, against agent-v2's rows. **Success, set before the run:** dev-009 and dev-010 `answer_judge.themes` pass in all 3 repeats, and their forbidden finding ("a one-off reported as recurring") is absent; every other metric inside its agent-v2 band, which includes `trajectory.no_nudge` at 1.00 (v3's dev-012 nudge must not recur). The themes average alone can't show it (n=3 cases, band ±0.33).
**Not included:** dev-013's missing "most DP failures are wrong approach" and dev-014's "79 days ago" (Deferred below, each its own change); the fixture's planted themes and their sessions (frozen, rule 10).
**Log:** 2026-12-02 Done when 1 and 2: the human decided the definition (D-105: same fix; specific enough to name the fix; one theme per session for now). Judge v2's themes rule agrees: no judge change, no re-calibration.
2026-12-02 `/test write`: `tests/acceptance/test_t072_agent_v3.py` (6 tests: v3 in the manifest with v2's committed sha unchanged; differs from v2 only inside the definitions, which keep v2's whole section first; the added text states D-105's same fix / specific / one theme per session; names no topic, problem or case; pinned v3 in the built prompt; record and trajectory name agent-v3). All 6 fail for the right reason (no v3). Correction: T-070's two pin tests now check the *pinned* prompt keeps the median rule and the record names the pin (they asserted pin == v2). Dry run with a sample v3 in a throwaway worktree: 775 agent / contract / unit tests pass. Real repo: 1277 passed, 6 failed (T-072's). No eval assets: judge unchanged (D-105), fixture and findings frozen.
2026-12-02 `/build`: `prompts/agent/v3.md` = v2 plus one Definitions bullet (D-105: same fix, specific enough to name the fix, one theme per session; names no topic or case); manifest entry; `tutor.toml` pins v3; arch §17.5 Gaps line points to D-105. No code change, no unit tests (prompt only). Suite: 1283 passed, 10 skipped; ruff clean. Dev eval: one measurement at `/test run` (as T-070).
2026-12-03 `/test run` **❌** (run 20261203T173003Z-97c103d7 @ agent-v3, openai:gpt-5.5, dev-v5, fixture-v1, judge agent-answer-judge-v2, claims v2; $4.56). Tests 1283 passed. Success line missed: dev-009 themes 2/3, dev-010 0/3; forbidden finding in 4 of 6 answers (LIS still grouped with the greedy DP sessions; once a theme per problem). New outside the band: `trajectory.no_nudge` / `pass` 1.00 → 0.93, dev-012 all 3 (final answer written as text, nudged, then called `final_answer`). Inside the bands: precision 0.98, recall 0.93, grounding 0.98, prose 0.86 (±0.14), findings 0.44, themes 0.58.
2026-12-03 The human withdrew "LIS into the DP theme" (Dropped) and revised the definition: **D-107** (wrong approach by the same wrong algorithm; implementation bugs by the same kind of bug; too slow / over time by the same cause), superseding D-105 (1). Judge v2 agrees: no change. Done when 3–4 now target agent-v4 = v2 + D-107. Next: `/test write T-072` corrects the acceptance tests to v4 and D-107, then `/build`, then `/test run` (≈ $4.50).
2026-12-03 `/test write` (correction for D-107): `tests/acceptance/test_t072_agent_v4.py` replaces `test_t072_agent_v3.py` (its pin and record tests required v3). 7 tests: v4 in the manifest, v2 and v3 at their committed sha; v4 differs from **v2** only inside the definitions, v2's section first; the added text states D-107 by failure type (wrong approach / algorithm or technique; implementation bug / kind of bug; too slow or over time / cause; different failure types) and D-105 (2) specific, (3) one theme per session; names no topic, algorithm label (also spaced: "dynamic programming"), problem or case; pinned v4 in the built prompt; record and trajectory name agent-v4. All 7 fail for the right reason (no v4). Dry run with a sample v4 in a throwaway worktree: 776 agent / contract / unit tests pass. No eval assets (judge unchanged, D-107).
2026-12-03 `/build` (v4): `prompts/agent/v4.md` = **v2** plus one Definitions bullet (D-107 by failure type: same wrong algorithm or technique / same kind of bug / same cause; different failure types never share; D-105 (2) specific, (3) one theme per session; no label, problem or case named); manifest entry; `tutor.toml` pins v4; arch §17.5 Gaps line points to D-107 and v4. v2, v3 unchanged. No code change, no unit tests. Suite: 1284 passed, 10 skipped; ruff clean. Dev eval: one measurement at `/test run`.
2026-12-04 `/test run` **✅ PASS** (v4). Builder's diff (47081de): `prompts/agent/v4.md`, manifest, `tutor.toml`, arch §17.5, tracker; no judging file. Gates: 1284 passed, 10 skipped (pre-existing); ruff, mypy (src, evals.graders) clean. **Dev eval** `agent @ prompt agent-v4, model openai:gpt-5.5, dataset dev-v5, fixture fixture-v1, judge agent-answer-judge-v2 (calibrated), claims v2 | answered 42/42, step_cap 0 | $4.28 | run 20261204T002431Z-fcab7430`. **Success line met:** dev-009 and dev-010 themes pass in all 3 repeats (themes 0.56 ±0.33 → **1.00**, LIS cited in none of the 6 answers); the DP-decoy forbidden finding absent in all 6 (findings 0.44 ±0.17 → **0.67**, outside the band; only dev-013 / 014 fail, both Deferred); `trajectory.no_nudge` / `pass` **1.00** (v3's dev-012 nudge gone). Inside agent-v2's bands: precision 1.00 (claims v2: 1.00), recall 0.93 (dev-002), grounding 0.99, prose 0.83 (0.86, 0.79, 0.86) vs 0.86 ±0.21. **Findings (Deferred below):** (a) 2 of 6 dev-009 / 010 answers split the one DP mistake into a theme per problem (coin change; word break): D-107 groups them, but the judge grades each theme alone (D-105's known limit), so it passes; (b) prose now names the one-offs it kept out of the themes (DP table off-by-one, missing memoization, LIS), uncited, so D-103 fails it (dev-009 r1–2, 010 r2–3): the move from themes to prose. Prose spread 0.07 = one answer: D-103's revisit trigger (wider than one answer) not met. Cost: $4.28 (T-072 total $8.84 with v3's run).
**Test assets:** `/test write T-072`: v4 in the manifest with v2 (and v3) unchanged, differs from v2 only inside the definitions, the added text states D-107 and D-105 (2)/(3) and names no topic, problem, label or case, the pin and record name agent-v4.


### T-073 · Prose writer: the agent sends claims only; a separate call writes the prose
**Milestone:** M8 · **Size:** M · **Owner:** build · **Test assets:** required · **Depends on:** T-072 ✅ · **Traces to:** D-108; architecture §17.9 (and the §9 / §17.5 amendments).
**Why:** agent-v4's prose named things no claim backs (one-offs kept out of themes, topics not asked about: dev-009, 010, 013), prose 0.83; the rule "claims nothing the other fields don't support" is a prompt line the agent can break. A writer that only ever receives the question and the claims can't. The human chose LLM writer, claims-only input (trial), no agent draft (2026-12-04).
**Done when:**
1. `Claims` / `FinalAnswer(Claims)` / `ProseOutput` in `tutor/agent/answer.py`; `FINAL_ANSWER.parameters` is `Claims`'s schema (an `answer` argument is rejected).
2. `write_prose(question, claims, *, client, settings, run_id, model=None)` in `tutor/agent/prose.py`: one `client.structured` call, field `agent_prose`, prompt `agent_prose` pinned; it receives nothing but the question and the claims (contract test: a sentinel in an uncited session's explanation and in a tool result never reaches the writer's prompt or logged request).
3. The loop calls it once after a valid `final_answer`; the result's `FinalAnswer.answer` is the writer's prose; not a step; writer failure → `stop_reason = "error"`, `answer = None`; `step_cap` / loop `error` skip it; a `prose` trajectory event; `end` and `usage` include its cost.
4. `prompts/agent_prose/v1.md` and `prompts/agent/v5.md` (= v4 minus the instructions to write `answer`), both in the manifest and pinned; the agent result record names both versions (`prompt_versions`, `prompt_sha256`).
5. 3-repeat dev run @ agent-v5 + agent_prose-v1, openai:gpt-5.5, dev-v5, fixture-v1, judge agent-answer-judge-v2, claims v2, against agent-v4's rows. **Success, set before the run:** `answer_judge.prose` above agent-v4's band (0.83 ±0.07, so ≥ 0.91), with no prose failure for uncited detail; every claims, grounding, trajectory, themes and findings metric inside its agent-v4 band.
**Not included:** cited sessions as writer input (the trial's fallback); dev-013 / 014; judge or grader changes; the threshold single-source fix.
**Log:** 2026-12-04 `/test write`: `tests/contract/test_t073_prose_boundary.py` (2: `write_prose` takes only the question and claims; a sentinel in an uncited session's explanation, read by the loop's `run_sql`, never reaches the writer's request or its logged body, nor the system prompt's schema). `tests/acceptance/test_t073_prose_writer.py` (11: Claims / FinalAnswer(Claims) / ProseOutput and `FINAL_ANSWER` = Claims' schema; an `answer` argument rejected; `write_prose` one structured call on field `agent_prose` with the pinned prompt; the run returns writer prose + claims, steps unchanged; one `prose` event before `end`, `end` / usage include the writer; writer failure → `error`, no answer, claims kept; step_cap never calls it; v5 = v4 minus the `answer` lines, v4 at its sha; both prompts pinned and in the manifest; the record names both). **Tester corrections (the agent no longer writes prose, D-108):** `tests/_agent_harness.py` — `final()` sends claims, `final(prose=…)` scripts the writer, `valid_claims()`, `WRITER_COST`, a fake whose `structured` plays the writer; T-059 (end / usage + writer; the `answer`-argument case now an invalid answer), T-060 ask + contract (fake server's default output is the writer's), T-063 (record names both prompts; summary $0.0120; efficiency + one writer call per run), T-065 / T-067 (`final(prose=)`), T-070 / T-072 (record and pin follow the pin, like T-070's correction at T-072). Suite now: 82 failed (missing implementation: claims-only `final_answer` rejected by the current schema, no `prose` module / prompts), 1214 passed. Builder's unit tests (`tests/unit/`) fail for the same reason and are the builder's to update.
2026-12-04 `/test write` correction (found when `/build` first ran the suite; the builder stopped, the tester corrected): five assertions still encoded the agent writing prose — T-058 (`FinalAnswer` field order → `Claims` fields; `FINAL_ANSWER.parameters` → `Claims`' schema), T-059 (event order + `prose`, which has no step; the `final_answer` arguments are `valid_claims()`), T-063 (the history estimate's per-case mean includes the writer: 7 × $0.002 / 2). Missed at the first `/test write`; no other change.
2026-12-04 `/build`: `tutor/agent/answer.py` (`Claims`; `FinalAnswer(Claims)` adds `answer`; `ProseOutput`; `FINAL_ANSWER` = Claims' schema); `tutor/agent/prose.py` (`write_prose`: one `client.structured`, field `agent_prose`); `loop.py` (validates `Claims`; after a valid one, `_write` makes the writer call with the agent's model unless `llm.fields.agent_prose` is set, logs a `prose` event, adds its usage; writer failure → `error`, no answer); runner's `AgentPredictor` records both prompts; `prompts/agent/v5.md` (v4 minus its two `answer` lines), `prompts/agent_prose/v1.md`; manifest; `tutor.toml` pins agent v5, agent_prose v1. Unit: `test_prose_internals.py` (3: writer model = agent's by default, a configured one wins, the claims are sent as JSON without `answer`); `test_ask_internals.py` scripted server answers the writer. Suite: 1299 passed, 10 skipped; ruff, mypy (src, evals.graders), `tutor prompts check` clean. Dev eval: one measurement at `/test run`.
2026-12-04 `/test run` (first verdict): ❌ on grounding 0.99 → 0.96, outside agent-v4's band; the human to choose the trade.
2026-12-12 `/test run` **✅ PASS with an explicit trade** (D-113, the human: "we can accept the grounding drop for now"). Run 20261204T014337Z-d81e5783 @ agent-v5 + agent_prose-v1, openai:gpt-5.5, dev-v5 → re-graded dev-v7 (claims v3, judge v2 re-calibrated): success line met: prose 0.83 ±0.07 → 1.00 at the run, 0.95 re-graded on dev-v7, no failure for uncited detail; themes 1.00, findings 1.00, trajectory 1.00, recall 0.93, counts / verdicts 1.00. Traded: grounding 0.96 (correct numbers derived from claims, D-113). Named, not counted: claims.precision 0.98 = dev-007 repeat 2, the same one-case flip as agent-v3's run (Deferred: rankings conflict). Open finding → T-075: the writer mis-states comparisons (dev-001: leaves binary search out of "three weakest"; "lowest solved count" 4 vs 3).
**Test assets:** `/test write T-073`: contract test for the writer's input boundary; acceptance tests for the models, the loop wiring (fake client), the trajectory event, the record's versions, the prompts' pins.


### T-074 · Computable judgment conclusions graded by code; findings keep only what needs reading text
**Milestone:** M8 · **Size:** M · **Owner:** test · **Test assets:** required · **Traces to:** D-109; architecture §17.7; eval plan (Part 2: exact answers by reference SQL, judgment by judge).
**Why:** The human, 2026-12-11: an answer passes when (1) it answers the question and (2) nothing it says is false; computable conclusions should be checked against the data ("the findings should look at the results returned from the sql results"), and details that don't make an answer wrong are not required. Today dev-013 / 014 fail only on bundled details their own code checks already cover ("79 days ago", "it takes 5"); dev-011 / 012's verdicts ("binary search is a weakness", "heap is a strength") are checked only by the judge reading a sentence.
**Done when:**
1. Judgment cases whose answer includes a topic verdict carry a second, code-checked reference (`expected.topics_reference`: reference SQL + result), and `claims` grades it (`claims.topic_recall`, `claims.topic_verdicts_exact`); the grader's own tests prove both, and that a wrong verdict still fails precision.
2. Findings keep only conclusions code can't compute (themes and their decoys); a finding is removed only when a code check covers it, each named with its covering check in the log. No new finding text (rule 11): nothing is added, only removed. Dataset **dev-v6**; test split untouched.
3. Judge agent-answer-judge v2 re-calibrated on the changed dev findings; D-102's bar still met.
4. Stored runs re-graded on dev-v6 (no agent calls): agent-v4 (20261204T002431Z-fcab7430) and agent-v5 + agent_prose-v1 (20261204T014337Z-d81e5783).
**Success, set before any run:** on both re-graded runs, (a) dev-013 and dev-014 pass every grade that applies, in all 3 repeats, with no finding failing on a detail; (b) the new verdict checks pass for dev-011 and dev-012 in all 3 repeats (they state the right verdict today, judged by reading); (c) a deliberately wrong answer (trie called a strength, heap a weakness) fails a code check in the grader's tests; (d) every other metric equal to its value before the change (the change must not move what it doesn't touch).
**Not included:** new findings text; the per-statement judge (v2 of the idea); T-073's grounding decision; the test split.
**Attempts** (hypothesis → change → result → next), appended as they happen:
- **Attempt 1, setup (2026-12-11, `/test write`).** *Hypothesis:* the dev-013 / 014 findings failures are bundled details code already checks; dev-011 / 012's verdicts can be code-checked. *Change:* `build_agent_cases.py` → **dev-v6**: `TOPICS_REFERENCE` (dev-011 binary_search struggle 6/6/2; dev-012 heap strength 6/6/6), `CODE_COVERED` removes 14 of 20 dev findings, each with its covering check named in the builder (dev-010 must-not.2; dev-011 must.2, must-not.1; dev-012 all 3; dev-013 all 6; dev-014 both); 6 theme / decoy findings left, no text added; test split byte-identical. `claims` **v3** adds `claims.topic_recall` / `claims.topic_verdicts_exact`. Calibration set: findings grade → null on the 5 items whose case has no findings now (cal-aa-12, 13, 14, 18, 19; human prose / themes grades unchanged); cal-aa-18 / 19 `meant_to_fail` findings → prose (their false sentences are prose-graded false by the human). New tests `test_t074_conclusions.py` (10); corrected T-061 (dev-v6, optional `topics_reference`), T-062 (a judgment case may have no findings), T-063 (6 findings), T-064 (dev-012's new metrics), T-068 (no edit targets findings now; ≥ 4 human findings fails remain), T-071 (claims v2 or v3). Suite 1309 passed. *Open for the human:* dev-013's "most DP failures are the wrong approach" is dropped with its findings (D-109); restorable as a code check on DP's failure counts. *Next:* re-calibrate judge v2 on dev-v6, then re-grade the two stored runs.
- **Attempt 1, result (2026-12-11, `/test run`).** *Calibration* judge v2 on dev-v6: **PASS 3 / 3** (prose 0.95 / 0.90 / 0.90, misses 6/6; themes 1.00, 5/5; findings 1.00 on n=6, 4/4), $1.67. *Re-grade, no agent calls* (claims v3, judge v2, dev-v6; $1.63): agent-v4 run 20261204T002431Z-fcab7430 → findings **0.67 → 1.00**, topic_recall / topic_verdicts_exact 1.00 (dev-011, 012, all 3), every code metric unchanged, prose 0.83 → 0.81 (judge re-run, inside ±0.07); agent-v5 + agent_prose-v1 run 20261204T014337Z-d81e5783 → findings **0.67 → 1.00**, new verdict checks 1.00, prose 1.00, every other metric unchanged (grounding 0.96 is T-073's open question). *Against the success line:* (a) dev-013 / 014 have no findings failure on either run; v5 passes every grade; v4's dev-013 repeat 1 still fails **prose** for "hash_map, two_pointers … are strengths", a statement no claim backs, which D-109 (4) is meant to fail, so it stands (the line's "every grade" over-reached: it should have said every findings / claims grade). (b) met. (c) met (`test_t074_conclusions.py`: trie as strength, heap as weakness fail by code). (d) code metrics identical; judge grades re-run, so "equal" could only mean "inside the band": prose moved inside its band. *Nothing hidden:* every findings failure before the change (dev-013 must.1 / must.3, dev-014 must.1, both runs) was the judge citing a missing detail, by its own reasons; no removed finding was catching a false statement. *Verdict:* the eval does what D-109 asks; no attempt 2 needed. Waits on the human to confirm the asset changes (owner: test), including dev-013's dropped "most DP failures are the wrong approach".
- **Attempt 1, challenged (2026-12-12).** The human: "it sounds like you adjusted it to make it pass." Agreed test, error list fixed before running: **planted errors** in copies of agent-v5 + agent_prose-v1's stored correct answers (run 20261204T014337Z-d81e5783, repeat 1; dev-011 – 014), graded by the old eval (dev-v5 findings, git 69df944) and the new (dev-v6), claims v3 + judge v2; caught = any grade below 1. **Pass condition: the new eval catches every error the old one catches, and fails no unchanged control.** Result ($0.65): old fails 2 correct controls (dev-013, dev-014: findings on optional details), new passes them; both catch trie / heap / binary-search wrong verdicts, "trie is ready" in prose, a missing claim, a false date, a "recurring min-heap mistake" in prose. **The new eval misses 2 the old caught:** (#3) the prose leaves out trie and graphs while the claims hold them: nothing checks that the prose states the conclusions; (#5) "graphs are a weakness" in prose only (claims: not_practiced): the prose grade passed it this time, the old forbidden finding caught it. **Fails the pass condition: T-074 (dev-v6) not accepted.** *Hypothesis for attempt 2:* restore the removed findings worded as the conclusion only (optional details out), keeping the new code checks; expected: controls pass, #3 and #5 caught. Rewording expected findings is the human's call (rule 11): drafts go to the human before the re-test.
- **Attempt 2, setup (2026-12-12).** *Hypothesis:* findings check what the prose tells the person, code checks the claims; restore the findings worded as the conclusion only. *Change (D-111, the human approved the tester's recommendations; rollback tags `t074-before-dev-v5`, `t074-attempt1-dev-v6`):* **dev-v7**: 19 of 20 original findings back; trimmed: dev-014 must.1 (no "79 days ago"), dev-013 must.1 ("DP is a weakness."), dev-013 must.3 (no "it takes 5"), dev-012 must.1 (no "6 of 6"); left out: dev-011 must.2 (verdict not asked), with dev-011's required topic reference; dev-012's kept. Calibration set back to the original except cal-aa-13 (findings grade kept at the human's original, flagged for re-grade). Tests: T-074 rewritten for D-111 (approved wording checked verbatim; every other finding word for word the original); T-061 dev-v7; T-063 19 findings; T-068 back to an edit per grade; T-062 word guard ≥ 4. Suite 1309 passed. *Next:* re-calibrate, re-run the planted-error test (same errors, same pass condition, + controls must pass), re-grade the stored runs.
- **Attempt 2, result (2026-12-12).** *Planted-error test, 3 runs* (same 9 errors + 4 controls; old = dev-v5, new = dev-v7; $2.44): **new catches all 9 errors in 3 / 3 runs**, including #3 (prose leaves conclusions out: findings) and #5 (prose-only "graphs are a weakness": findings and / or prose; each alone missed it once across attempts, together never); **new passes every correct control 3 / 3** (dev-011's grounding "3" aside, T-073); old fails the two correct controls 3 / 3. **Pass condition met.** *Calibration* judge v2 on dev-v7: PASS 3 / 3 (prose 0.90, 6/6; themes 1.00, 5/5; findings 0.91 on n=11, 6/7); the one disagreement is cal-aa-13, the human's pre-D-111 grade, awaiting re-grade ($1.94). *Re-grade on dev-v7* (no agent calls; $1.81): agent-v4: findings 0.94 (0.83, 1.00, 1.00: dev-013 r1 doesn't say binary search is weak because it's slow, must.2, kept by D-111), topic checks 1.00, prose 0.83, code metrics unchanged; agent-v5 + agent_prose-v1: findings **1.00**, themes 1.00, prose **0.95** (0.93, 1.00, 0.93), grounding 0.96, precision 0.98. *New finding (for T-073):* the two v5 prose fails are real writer errors earlier grading passed: dev-001 r1 names DP, greedy, stack as the three weakest and leaves out binary search (the claims rank it first); r3 says DP has "the lowest solved count at 4 of 10" while greedy and stack have 3: agent_prose-v1 can mis-state comparisons. *Verdict:* the eval now catches every planted error, fails no correct answer, and caught two real errors the earlier grading missed. **👀 Awaiting the human:** confirm D-111's asset changes; re-grade cal-aa-13's findings under the trimmed wording.
- 2026-12-12 **Human confirmation** (rule 11, owner: test): the human, "ok", to confirm D-111's asset changes (dev-v7 findings, calibration set, code checks). **✅ T-074 done.** cal-aa-13's re-grade moved to Deferred (calibration passes with or without it).


### T-075 · Prose writer v2: no re-ranking or false comparisons
**Milestone:** M8 · **Size:** M · **Owner:** build · **Test assets:** required · **Depends on:** T-073 ✅, T-074 ✅ · **Traces to:** D-108; arch §17.9; T-073's open finding.
**Why:** Re-graded on dev-v7, agent_prose-v1 mis-stated comparisons the claims get right: dev-001 ("three weakest") named DP, greedy, stack and left out binary search, which the claims rank first; another said DP has "the lowest solved count at 4 of 10" while greedy and stack have 3. The writer prompt says nothing about ranked claims or comparisons. The human, 2026-12-12: "let's address these."
**Done when:**
1. `prompts/agent_prose/v2.md` = v1 plus general rules for order and comparisons (names no topic, problem or case: rule 9); in the manifest, pinned; v1 unchanged.
2. Writer replay (the agent's claims fixed, only the writer re-run): every answer of run 20261204T014337Z-d81e5783 (14 questions × 3) gets new prose from v1 and from v2; both graded on dev-v7 with judge v2 (themes, findings, prose); claims, grounding and trajectory don't change with the writer.
**Success, set before any run:** on the replay, (a) no v2 prose failure is a ranking or comparison error (judge reasons read, every prose failure classified); (b) v2's prose ≥ v1's on the same claims, and findings / themes no lower; (c) dev-001 passes prose in 3 / 3 under v2.
**Not included:** the grounding limit (D-113); agent prompt changes; a full agent run (only if the replay passes, for the record).
**Attempts** (hypothesis → change → result → next):
- 2026-12-12 `/test write`: `tests/acceptance/test_t075_prose_v2.py` (4: v2 in the manifest, v1 at its sha; v2 keeps every v1 line and adds order / comparison rules; names no topic, problem or case; pinned). All 4 fail for the right reason (no v2). Correction: T-073's pin check follows the pin (agent_prose ≥ v1).
- 2026-12-12 `/build`: `prompts/agent_prose/v2.md` = v1 + two rules (keep the claims' ranked order, don't re-rank or drop to match the question's number, name every tie; compare like with like and only when true of the cited numbers, else give the numbers without the comparison); manifest; pinned. Suite 1313 passed; ruff, prompts check clean.
- **Attempt 1, result (2026-12-12, `/test run`, writer replay).** Claims of run 20261204T014337Z-d81e5783 fixed (agent-v5, openai:gpt-5.5); prose re-written by agent_prose-v1 and -v2 (same model); graded dev-v7, claims v3, judge v2 (calibrated). v1: prose 0.98 (dev-001 r3 fails: "lowest solve count" 4 vs 3; r2 says the same and the judge passed it), findings 1.00, themes 1.00. **v2: prose 1.00, findings 1.00, themes 1.00**; dev-001 names all four tied topics in the claims' order in 3/3. Every comparative phrase of v2 read by hand (56): none false (v1: 2 false). *Success line:* (a) met, (b) met, (c) met. Grounding 0.955 → 0.943: one new flag, dev-004 r3 writes correct dates in words ("August 19, 2026" for 2026-08-19), the D-113 class of grader limit. $1.95. **✅ T-075 done.** Finding for the judge: it missed one false comparison in three (v1 r2).


### T-076 · M8: the agent's first sealed test-split run
**Milestone:** M8 · **Size:** S · **Owner:** test · **Traces to:** eval plan (first test-split run); CLAUDE.md rule 2.
**Why:** every agent change since T-069 was tuned on the 14 dev questions; only the sealed split shows whether the scores hold. The human approved M8, 2026-12-12 ("ok do m8"); `evals/test_approvals.json` lists M8.
**Done when:** a 3-repeat run of the pinned config (agent-v5 + agent_prose-v2, openai:gpt-5.5, test-v3, fixture-v1, claims v3, judge v2) is recorded in the Test-split log as **aggregates only**, beside the dev baseline; no test case, question or output is printed or described anywhere.
**Known limit, set before the run:** D-109 / D-111 changed dev only; the test split's 2 judgment questions keep pre-D-111 findings (possibly with optional details bundled, the kind that failed correct dev answers). A dev–test gap in findings may be wording, not overfitting; it can't be checked without reading sealed cases (rule 2).
**Log:** 2026-12-12 `/test run milestone M8` (the human approved): run 20261212T024354Z-e1acb696, aggregates in the Test-split log: every code-checked metric and prose / themes 1.00 on test (dev 0.93 – 1.00): no sign of overfitting on the facts. Findings 0.67 vs dev 1.00: inside the known limit above, not separable without unsealing. **✅** (test-owned; the human's approval of the run is the confirmation). Follow-up for the human: unseal the 2 judgment questions' findings (they move to dev, rule 2, and get replaced) or accept the limit.

### T-077 · M8: Part 2 model comparison on dev
**Milestone:** M8 · **Size:** M · **Owner:** test · **Traces to:** eval plan (model comparison); M7's Part 1 comparison.
**Done when:** a 3-repeat dev run per model (openai:gpt-5.5 = the baseline already recorded, anthropic:claude-sonnet-5-5, anthropic:claude-opus-5-5; the writer follows the agent's model, D-108; the judge stays openai:gpt-5.5, calibrated) is recorded in the comparison table with accuracy metrics, cost per run and latency. Estimate shown before each run.
**Log:** 2026-12-12 runs for anthropic:claude-sonnet-5-5 and -opus-5-5 (20261212T025046Z-fe9c150d, 20261212T025047Z-0fbeb162): every case `LLMConfigError: chat() isn't supported for anthropic`; $0, no model call. The Anthropic adapter's `chat()` was left out at T-055 ("comes with the Part 2 model comparison"). Records renamed `*.failed.json` so the estimator doesn't read a $0 history. **Blocked** on building it, which needs an architecture decision first: in a tool-use conversation Anthropic requires earlier `thinking` blocks to be sent back unchanged, and the provider-neutral `Message` has no place for them.
2026-12-12 runs after T-078: Sonnet 5.5 (20261212T141021Z-bf80bb52, $3.21 incl. judge), Opus 5.5 (20261212T142311Z-a4f4d5fc, $5.11): table in Model comparison → Part 2. gpt-5.5 stays the agent model. **✅**


### T-078 · Anthropic `chat()` for the agent loop
**Milestone:** M8 · **Size:** M · **Owner:** build · **Test assets:** required · **Unblocks:** T-077 · **Traces to:** D-114; arch §17.10; T-055 "Not included".
**Done when:** (1) `provider_content` on `Message` / `AdapterChatResponse` / `ChatResult`, copied by the loop; (2) the Anthropic adapter's `chat()` per §17.10, checked against the fake Anthropic server (no network): request shape, tool_use → tool calls, raw blocks (thinking + signature) sent back unchanged, tool results grouped with `is_error`, refusal / 429 / 5xx; (3) the loop offers the same tools every step, refuses `run_sql` on the last step; (4) one scripted agent run on an `anthropic:` model answers end to end (loop + writer).
**Not included:** server-side fallbacks, streaming, effort tuning (D-114).
**Log:** 2026-12-12 `/test write`: `tests/_fake_anthropic.py` gains `contents` (scripted tool-loop replies) and `thinking` / `tool_use` / `text_block` helpers; `tests/contract/test_t078_anthropic_chat.py` (9: request shape incl. no thinking / effort / sampling / fallbacks; tool_use → calls + raw blocks; blocks sent back unchanged, tool results grouped with `is_error`; another provider's content not sent raw; refusal not retried; 429 retried; key never logged; scripted agent run on claude-sonnet-5-5 answers, same tools every step, writer on the same model). T-059 corrected (D-114): both tools on every step; a `run_sql` on the last step refused (`last_step`) → step_cap. 10 fail for the right reason (no `provider_content`, no Anthropic `chat()`, loop unchanged).
2026-12-12 `/build`: `provider_content` on `Message` / `AdapterChatResponse` / `ChatResult` (client passes it through; loop copies it into assistant messages, text-only and tool replies); loop offers both tools every step, refuses `run_sql` on the last step (`last_step`); `AnthropicAdapter.chat()` per §17.10 (`_chat_turns`, strict closed tools, auto + no parallel calls, raw blocks out as `provider_content`, `_create` error mapping). Unit: `test_chat_internals.py` (the old "not supported" test replaced by 2 turn-translation tests). Suite 1323 passed; ruff, mypy clean. Live smoke (`tutor ask --model anthropic:claude-sonnet-5-5 --db fixture`, run 20261212T140946Z-0b8fa479): answered in 2 steps, $0.044, the real API accepted the strict tools and the returned thinking blocks.
2026-12-12 `/test run` **✅**: builder's diff touches no judging file; T-078's 9 contract tests and T-059's corrected last-step tests pass; Done when 1–4 met (4 also live). T-077 unblocked.


### T-079 · Replace the 2 read sealed judgment questions
**Milestone:** M8 follow-up · **Size:** S · **Owner:** test · **Traces to:** D-115; rule 2.
**Log:** 2026-12-12: the human allowed reading the M8 test split's findings misses; re-run of the 2 sealed judgment questions × 3 with outputs kept ($0.66, `evals/results/agent/unsealed_test_judgment_rerun_t079.json`): all misses are bundled optional details (one question 0/3, the other 3/3) → fine, per the human. Builder: `MOVED_TO_DEV` (appended to dev as dev-015 / dev-016, D-111 wording), `NEW_TEST` (2 new sealed questions, one gaps, one verdict; drawn outside the seeded draw); dev-v8 (16 cases, 24 findings), test-v4 (6 cases; the 4 factual unchanged). Tests updated: T-061 versions, T-062 split 5/3 dev, 1/1 test, 16 / 6; T-063 counts; T-074 originals include the moved findings, test changes only by T-079. Suite 1323 passed. **👀** awaiting the human's confirmation of the new findings wording (rule 11). 2026-12-12: **human confirmed** the new sealed findings wording ("update the test sealed tests to match the new expected findings"). `/test run`: suite green (1323). **✅** Sealed re-run on test-v4 (run 20261212T185647Z-14e59970, $1.73): facts and prose all ≥ 0.94, **findings 0.33 (n=6)**, see the Test-split log.


## Eval baselines (dev)

Every number names its versions. Noise band = spread across 3 runs of the same version.
Each metric is also recorded real-only and synthetic-only in its result record (D-018).
Status accuracy is not an eval any more: status is code (D-014), covered by T-010's tests.

| Metric | Value | Noise band | Prompt | Model | Dataset | Judge | Date |
|---|---|---|---|---|---|---|---|
| failure type accuracy (LLM-decided) | **0.89** median (0.78 – 1.00 over 5 runs; n=9) | **±0.11** = one case (runs: 0.89, 0.78, 0.89, 0.89, 1.00); type consistency 17/19 | failure-v1 | openai:gpt-5.5 | dev-v1 | — | 2026-11-07 |
| failure type accuracy (rule-decided) | **1.00** (n=10) | 0 (deterministic; consistency 1.00) | — | rules-v1 | dev-v1 | — | 2026-11-07 |
| algorithm accuracy | **0.94** overall (real 1.00 n=5, synthetic 0.92 n=13) | **0.00** (0.94 in all 5 runs: 2 single + 3 repeats); label consistency 16/18 | algorithm-v1 | openai:gpt-5.5 | dev-v1 | — | 2026-11-07 |
| algorithm — keyword baseline | **0.83** overall (real 1.00 n=5, synthetic 0.77 n=13) | 0 (deterministic; consistency 1.00) | — | keyword-v1 | dev-v1 | — | 2026-11-07 |
| failure explanation checklist (judge) | **0.97** mean (0.96, 0.96, 1.00; n=13 explanations per repeat); consistent 1.00 in all 3; no invented cause 0.95 (0.92, 0.92, 1.00: Sort Colors names the unseen input `[2,0,1]` in 2 of 3) | **±0.04** checklist; no invented cause ±0.08 (one case) | failure-v1 | openai:gpt-5.5 | dev-v2 | failure-explanation-judge-v2 (calibrated, D-067) | 2026-11-08 |
| failure type accuracy, all (same run) | **0.93** mean (0.95, 0.95, 0.89); rule 1.00 (n=10), LLM 0.85 (n=9). Misses: Sort Colors → edge_case_missed in all 3 (label implementation_bug, D-066), LRU Cache → implementation_bug once | **±0.05** (one case) | failure-v1 | openai:gpt-5.5 | dev-v2 | — | 2026-11-08 |
| timeline ≤ 5 sentences (code-counted) | **1.00** (n=19, all 3 repeats) | 0 | timeline-v3 | openai:gpt-5.5 | dev-v3 | — | 2026-11-08 |
| timeline checklist (judge) | **1.00** mean 0.997 (repeats 1.00, 0.99, 1.00; real 1.00 n=6, synthetic 1.00 n=13); first approach 0.98 (1.00, 0.95, 1.00: one Daily Temperatures summary called its start off track), every other item 1.00 in all 3 | **±0.01** checklist; first approach ±0.05 (one case); others 0 | timeline-v3 | openai:gpt-5.5 | dev-v3 | timeline-judge-v1 (calibrated, D-064/D-067) | 2026-11-08 |
| algorithm accuracy | **0.95** (0.95 all 3 repeats; real 1.00 n=6, synthetic 0.92 n=13); only miss algorithm-dev-017 (two-ends recursion → dfs_backtracking, known since T-024); new case dev-019 (`sorting`) right in all 3 | **0.00**; consistency 1.00 | algorithm-v2 | openai:gpt-5.5 | dev-v2 | — | 2026-11-14 |
| failure type accuracy, all | **0.95** (0.95 all 3); rule 1.00 (n=10), LLM 0.89 (n=9); only miss Sort Colors → edge_case_missed in all 3 (label implementation_bug, D-066) | **0.00** | failure-v1 | openai:gpt-5.5 | dev-v3 | — | 2026-11-14 |
| failure explanation checklist (judge) | **0.96** (0.96 all 3; n=13); consistent 1.00; no invented cause 0.92 (Sort Colors names an unseen input in all 3) | **0.00** | failure-v1 | openai:gpt-5.5 | dev-v3 | failure-explanation-judge-v2 (calibrated) | 2026-11-14 |
| timeline checklist (judge) | **0.98** mean (0.99, 0.99, 0.96; real 0.97 n=6, synthetic 0.99 n=13); first approach 0.93 (Daily Temperatures called off track in all 3), Coin Change misread once (3 items) | **±0.03** (wider than M4's ±0.01: same prompt and byte-identical cases, so model noise; 6 repeats so far span 0.96 – 1.00) | timeline-v3 | openai:gpt-5.5 | dev-v4 | timeline-judge-v1 (calibrated) | 2026-11-14 |
| failure type accuracy, all | **1.00** (1.00 all 3); rule 1.00 (n=13), LLM 1.00 (n=14); real 1.00 (n=6), synthetic 1.00 (n=21). Not comparable to dev-v3 (types v2, D-079) | **0.00**; type consistency 27/27 | failure-v2 | openai:gpt-5.5 | dev-v6 | — | 2026-11-19 |
| failure explanation checklist (judge) | **0.99** mean (1.00, 1.00, 0.98; n=21 explanations per repeat); consistent 1.00; no invented cause 0.98 (1.00, 1.00, 0.95: Sort Colors names an unseen input once). Not comparable to dev-v3 | **±0.02** checklist; no invented cause ±0.05 (one case) | failure-v2 | openai:gpt-5.5 | dev-v6 | failure-explanation-judge-v4 (calibrated, D-080) | 2026-11-19 |
| agent claims.precision | **0.77** (0.79, 0.79, 0.73; n=14). Misses: medians over every problem, not solved only (dev-001, 005, 008, 009, 013; the known agent-v1 gap, D-097), dev-007 r3 claims all 8 practiced topics, true numbers, as the comparison for a one-topic ranking (a conflict with the prose judge, see T-069's log) | ±0.06 (one case) | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v1 | 2026-11-27 |
| agent claims.recall | **0.93** (0.93 all 3; n=13). Only miss dev-002: leaves out the 12 topics with no problems, all 3 repeats (1.00 in the T-063 run) | 0.00 | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v1 | 2026-11-27 |
| agent claims.counts / verdicts / order | **1.00** / **1.00** / **1.00** (n=9 / 7 / 3), all 3 repeats | 0.00 | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v1 | 2026-11-27 |
| agent lookback.exact | **1.00** (n=14), all 3 | 0.00 | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | lookback v1 | 2026-11-27 |
| agent theme_citations.valid | **1.00** (n=4 cases, 11 runs with themes), all 3 | 0.00 | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | theme_citations v1 | 2026-11-27 |
| agent grounding.grounded | **0.98** (0.97, 0.99, 0.99; n=14). Ungrounded: zeros the agent filled into `failure_types` (dev-009 r1, dev-011 r1), its own count of cited sessions (dev-011 r1, r3), a list numeral "3." (dev-010 r2, a grader false positive) | ±0.02 | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | grounding v1 | 2026-11-27 |
| agent trajectory.pass | **1.00** (n=14), every rule 1.00 all 3; recovered 1.00 (n=1) | 0.00 | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | trajectory v1 | 2026-11-27 |
| agent answer_judge.prose | **0.88** (0.86, 0.86, 0.93; n=14). Fails: dev-001 r1, r2 (states the tie at the cutoff), dev-007 r1 ("longest" with one topic claimed), dev-009 r2, r3 (detail of uncited sessions) | **±0.07** = one answer: inside D-103's revisit line, the loose rule stays | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated, D-104) | 2026-11-27 |
| agent answer_judge.themes | **0.36** (0.25, 0.50, 0.33; n=4 cases). Fails: a different mistake folded into a theme (the one-off LIS session in the DP theme: dev-009, 010, 013 r1; two different stack mistakes: dev-010) | ±0.25 (one case of 4) | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-11-27 |
| agent answer_judge.findings | **0.44** (0.50, 0.50, 0.33; n=6). Fails: dev-009, 010 (the folded one-off implies a forbidden finding), dev-014 all 3 (no "79 days ago"; the human passed this answer at calibration, cal-aa-14), dev-013 r3 | ±0.17 (one case) | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-11-27 |
| agent efficiency | steps median 2, max 5; step_cap 0, errors 0; latency median 11.0 s, max 36.7 s; $0.080 per run (agent), tokens 8.6k in / 1.2k out per run; claims consistency 0.50 | — | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | — | 2026-11-27 |
| agent claims.precision | **0.96** (0.96, 0.95, 0.98; n=14). Only misses dev-009, 010: a correct 14.25 median failed by the grader's rounding (see T-070's log) | ±0.04 | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v1 | 2026-11-28 |
| agent claims.precision | **1.00** (1.00 all 3; n=14), re-graded from run 20261128T233959Z-1c2fec85 | 0.00 | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | **claims v2** (T-071) | 2026-11-29 |
| agent claims.precision | **0.77** (0.79, 0.79, 0.73), re-graded from run 20261127T204856Z-0e613a28: unchanged | ±0.06 | agent-v1 | openai:gpt-5.5 | dev-v5 · fixture-v1 | **claims v2** (T-071) | 2026-11-29 |
| agent claims.recall / counts / verdicts / order / lookback / citations / trajectory | 0.93 (dev-002) / 1.00 / 1.00 / 1.00 / 1.00 / 1.00 / 1.00, all 3 repeats | 0.00 | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v1, lookback v1, theme_citations v1, trajectory v1 | 2026-11-28 |
| agent grounding.grounded | **0.99** (0.98, 0.99, 0.99) | ±0.01 | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | grounding v1 | 2026-11-28 |
| agent answer_judge.prose | **0.86** (0.71, 0.93, 0.93). Repeat 1: dev-003, 004, 005, 011 fail once each | **±0.21** (three answers; wider than agent-v1's ±0.07) | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-11-28 |
| agent answer_judge.themes | **0.56** (0.33, 0.67, 0.67; n=3 cases). Fails: the one-off LIS session folded into the DP theme (dev-009 all 3, 010 r1) | ±0.33 (one case of 3) | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-11-28 |
| agent answer_judge.findings | **0.44** (0.33, 0.50, 0.50; n=6). Fails: dev-009, 013, 014 all 3, 010 r1 | ±0.17 | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-11-28 |
| agent efficiency | steps median 2, max 4; step_cap 0; latency median 10.7 s, max 27.9 s; $0.076 per run (agent); claims consistency 0.64; run $4.40 | — | agent-v2 | openai:gpt-5.5 | dev-v5 · fixture-v1 | — | 2026-11-28 |
| agent (all metrics), measured ❌, not pinned | themes 0.58 (0.67, 0.33, 0.75), findings 0.44, prose 0.86 (±0.14), precision 0.98, recall 0.93, grounding 0.98, **trajectory.pass / no_nudge 0.93** (dev-012 all 3); run 20261203T173003Z-97c103d7, $4.56 | — | agent-v3 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v2, agent-answer-judge-v2 | 2026-12-03 |
| agent claims.precision | **1.00** (1.00 all 3; n=14) | 0.00 | agent-v4 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v2 | 2026-12-04 |
| agent claims.recall / counts / verdicts / order / lookback / citations / trajectory | 0.93 (dev-002) / 1.00 / 1.00 / 1.00 / 1.00 / 1.00 / 1.00 (no_nudge 1.00), all 3 repeats | 0.00 | agent-v4 | openai:gpt-5.5 | dev-v5 · fixture-v1 | claims v2, lookback v1, theme_citations v1, trajectory v1 | 2026-12-04 |
| agent grounding.grounded | **0.99** (0.99, 0.99, 0.98) | ±0.01 | agent-v4 | openai:gpt-5.5 | dev-v5 · fixture-v1 | grounding v1 | 2026-12-04 |
| agent answer_judge.prose | **0.83** (0.86, 0.79, 0.86). Fails: uncited one-off detail in prose (dev-009 r1–2, 010 r2–3, 011 r3), dev-003 r2, 013 r1 | ±0.07 (one answer) | agent-v4 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-12-04 |
| agent answer_judge.themes | **1.00** (1.00 all 3; n=3 cases). LIS kept out in all 6 dev-009 / 010 answers; 2 of 6 split the DP theme per problem (graded as matching) | 0.00 | agent-v4 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-12-04 |
| agent answer_judge.findings | **0.67** (0.67 all 3; n=6). Fails: dev-013, 014 all 3 (both Deferred) | 0.00 | agent-v4 | openai:gpt-5.5 | dev-v5 · fixture-v1 | agent-answer-judge-v2 (calibrated) | 2026-12-04 |
| agent efficiency | steps median 2, max 4; step_cap 0; latency median 12.2 s, max 30.1 s; claims consistency 0.50; run $4.28 | — | agent-v4 | openai:gpt-5.5 | dev-v5 · fixture-v1 | — | 2026-12-04 |
| agent (re-graded on **dev-v6**, D-109) | findings **1.00** (n=3 cases); topic_recall / topic_verdicts_exact **1.00** (n=2); prose 0.81 (0.79, 0.79, 0.86); claims / grounding / trajectory / themes as agent-v4's row | — | agent-v4 | openai:gpt-5.5 | **dev-v6** · fixture-v1 | claims v3, agent-answer-judge-v2 (re-calibrated T-074) | 2026-12-11 |
| agent (re-graded on **dev-v6**, D-109) | findings **1.00**; topic_recall / topic_verdicts_exact **1.00**; prose **1.00**; grounding 0.96; precision 0.98 (dev-007 once) | — | agent-v5 + agent_prose-v1 | openai:gpt-5.5 | **dev-v6** · fixture-v1 | claims v3, agent-answer-judge-v2 (re-calibrated T-074) | 2026-12-11 |  *(superseded: dev-v6 missed planted errors)*
| agent (re-graded on **dev-v7**, D-111) | findings 0.94 (0.83, 1.00, 1.00); topic checks 1.00 (n=1); prose 0.83; themes 1.00; claims / grounding / trajectory as agent-v4's row | findings ±0.17 | agent-v4 | openai:gpt-5.5 | **dev-v7** · fixture-v1 | claims v3, agent-answer-judge-v2 (re-calibrated T-074 attempt 2) | 2026-12-12 |
| agent (re-graded on **dev-v7**, D-111) | findings **1.00**; themes 1.00; prose **0.95** (0.93, 1.00, 0.93: dev-001 writer mis-ranks / mis-compares); grounding 0.96; precision 0.98 | prose ±0.07 | agent-v5 + agent_prose-v1 | openai:gpt-5.5 | **dev-v7** · fixture-v1 | claims v3, agent-answer-judge-v2 (re-calibrated T-074 attempt 2) | 2026-12-12 |
| agent (all metrics), **pinned baseline** | findings **1.00**; themes 1.00; prose **0.98** (1.00, 0.93, 1.00); precision 0.96 (0.93, 1.00, 0.94); recall 0.93; verdicts 0.95 (0.86, 1.00, 1.00); counts / order / lookback / citations / trajectory 1.00; grounding 0.97; latency / cost: run $4.81. Misses: dev-005 r1 stack called a strength (3 of 5 in time: computed over solved, not problems), dev-003 r3 read "not practiced recently" as one topic, dev-013 r2 writer "biggest gaps" (unsupported ranking), dev-007 r3 (known), dev-002 (known) | prose ±0.07, precision ±0.07, verdicts ±0.14 | agent-v5 + agent_prose-v2 | openai:gpt-5.5 | dev-v7 · fixture-v1 | claims v3, agent-answer-judge-v2 (calibrated) | 2026-12-12 |
| agent (all metrics), **dev-v8 before-numbers** (T-083; the pins T-089 re-measures with judge v3). **Not directly comparable** to the 2026-12-12 pinned row: dev-v8 has 16 cases, dev-v7 14 (T-079 moved dev-015, dev-016 in) | findings **0.92** (1.00, 0.88, 0.88; n=8 cases); themes **0.94** (1.00, 1.00, 0.83; n=6); prose **1.00** (1.00 all 3); precision **0.99** (1.00, 0.98, 1.00); recall **0.94** (0.94 all 3); topic_recall / topic_verdicts_exact **0.67** (1.00, 0.00, 1.00; n=1 case); counts / verdicts / order / lookback / citations / trajectory **1.00** all 3 (recovered 1.00, n=1); grounding **0.97** (0.98, 0.96, 0.97); run 20261213T154808Z-5022997c | findings ±0.13 (one answer), themes ±0.17 (one answer), precision ±0.02, grounding ±0.01, topic checks ±1.00 (one case, one repeat), the rest 0.00 | agent-v5 + agent_prose-v2 | openai:gpt-5.5 | **dev-v8** · fixture-v1 | claims v3, lookback v1, theme_citations v1, grounding v1, trajectory v1, agent-answer-judge-v2 (calibrated) | 2026-12-13 |
| agent dev-v8 misses (below 1.00, same run) | recall: dev-002 all 3 (the known not-practiced-topics miss). grounding: dev-010 r1–3, dev-011 r1–3, dev-005 r3, dev-015 r2, dev-016 r2–3 (an ungrounded small count, "0" or "3"). findings: dev-009 r3 (must-not: one-off session folded into the recurring theme), dev-012 r2 (must: heaps not called a strength). themes: dev-009 r3 (same fold). topic_recall / topic_verdicts_exact: dev-012 r2 (heap not claimed). precision: dev-016 r2 (dynamic_programming item not true) | — | agent-v5 + agent_prose-v2 | openai:gpt-5.5 | **dev-v8** · fixture-v1 | claims v3, grounding v1, agent-answer-judge-v2 (calibrated) | 2026-12-13 |
| agent efficiency, dev-v8 | steps median 3, max 4; step_cap 0, errors 0; latency median 14.3 s, max 46.9 s; $0.094 per run (agent); tokens 10.1k in / 1.5k out per run; claims consistency 0.25; run $5.60 ($4.53 agent + $1.07 judge); git 982b038 (dirty: the human's untracked files only) | — | agent-v5 + agent_prose-v2 | openai:gpt-5.5 | **dev-v8** · fixture-v1 | — | 2026-12-13 |

## Judge calibration

| Judge | Version | Agreement with hand labels | n | Date |
|---|---|---|---|---|
| timeline-judge (openai:gpt-5.5) | v1 | **1.00** item by item (always-yes would get 0.95); misses caught **5/5**; per item 20/20, 20/20, 15/15, 20/20, 20/20 | 95 items / 20 summaries | 2026-11-08 |
| timeline-judge (openai:gpt-5.5) | v1, re-measured after the Sort Colors relabel (D-066) | **1.00** (always-yes 0.96); misses caught **4/4** | 95 items / 20 summaries | 2026-11-08 |
| failure-explanation-judge (openai:gpt-5.5) | v1 | 0.90 (always-yes 0.90); misses caught **0/4** → **rejected** | 40 items / 20 explanations | 2026-11-08 |
| failure-explanation-judge (openai:gpt-5.5) | v2 | **1.00** (always-yes 0.90); misses caught **4/4**; optimistic: revised on this set (D-067) | 40 items / 20 explanations | 2026-11-08 |
| agent-answer-judge (openai:gpt-5.5) | v1 | prose 0.75 (6/6 caught), themes 0.67 (3/5), findings **0.82** (5/7) → **rejected** (D-102 bar: each ≥ 0.85 and ≥ 80% caught) | 20 answers (prose 20, themes 6, findings 11) | 2026-11-25 |
| agent-answer-judge (openai:gpt-5.5) | v2 (D-103 prose rule, a trial) | prose **0.95** (6/6), themes **1.00** (5/5), findings **0.91** (7/7), run 20261126T032843Z-6cfae427; passes D-102 on 3 of 3 runs (findings 1.00 on runs 2, 3); **accepted** by the human 2026-11-27 (D-104); optimistic: revised on this set | 20 answers (prose 20, themes 6, findings 11) | 2026-11-25 |

## Test-split log

Run only via `/test milestone`. Aggregates only.

| Date | Milestone | Metric | Dev | Test | Gap |
|---|---|---|---|---|---|
| 2026-11-15 | M7 | algorithm overlap @ model openai:gpt-5.5, condenser c1, 3 repeats | 0.95 (algorithm-v2, dev-v2) | **0.98** (test-v2; real 1.00 n=2, synthetic 0.98 n=14); consistency 0.81 vs dev 1.00 | +0.03 |
| 2026-12-12 | M8 | agent @ agent-v5 + agent_prose-v2, openai:gpt-5.5, fixture-v1, claims v3, judge agent-answer-judge-v2, 3 repeats (run 20261212T024354Z-e1acb696, $1.84): claims precision / recall / counts / order / verdicts | 0.96 / 0.93 / 1.00 / 1.00 / 0.95 (dev-v7) | **1.00 / 1.00 / 1.00 / 1.00 / 1.00** (test-v3, n=18 / 18 / 15 / 3 / 12) | ≥ 0 |
| 2026-12-12 | M8 | agent, same run: lookback / trajectory / grounding / themes / citations / prose | 1.00 / 1.00 / 0.97 / 1.00 / 1.00 / 0.98 | **1.00** each (n=18; themes, citations n=6) | ≥ 0 |
| 2026-12-12 | M8 | agent, same run: **findings** | 1.00 (dev-v7, D-111 wording) | **0.67** (n=6: 2 judgment questions × 3) | **−0.33**: test findings keep pre-D-111 wording (sealed, not trimmed); can't tell wording from a real miss without reading the cases (rule 2) |
| 2026-12-12 | M8 | agent, same run: consistency (identical claims across repeats); steps; latency | 0.50; median 2; 12.2 s | 0.17; median 2, max 4; 10.6 s; 18/18 answered | — |
| 2026-12-12 | M8 re-run (T-079, **test-v4**) | agent @ agent-v5 + agent_prose-v2, openai:gpt-5.5, fixture-v1, claims v3, judge agent-answer-judge-v2, 3 repeats (run 20261212T185647Z-14e59970, $1.73): claims precision / recall / counts / order / verdicts; lookback / grounding / trajectory / prose / themes / citations | dev-v7 as above | **0.94 / 1.00 / 1.00 / 1.00 / 1.00** (n=18 / 15 / 12 / 3 / 12); **1.00 / 0.99 / 1.00 / 1.00 / 1.00 / 1.00** (themes, citations n=3) | ≥ −0.02 |
| 2026-12-12 | M8 re-run (T-079, test-v4) | agent, same run: **findings** | 1.00 (dev-v7, D-111 wording) | **0.33** (n=6: 2 new judgment questions × 3, conclusion-only wording) | **−0.67**: wording is no longer the explanation (both splits now D-111 style); n=6 is tiny, but this is outside any band. Cause not separable without unsealing (rule 2): the human's call |
| 2026-12-12 | M8 re-run (T-079, test-v4) | agent, same run: consistency; steps; latency | 0.50; median 2; 12.2 s | 0.50; median 2, max 5; 10.2 s; 18/18 answered, 0 errors | — |
| 2026-11-15 | M7 | failure type, all @ model openai:gpt-5.5, condenser c1, 3 repeats | 0.95 (failure-v1, dev-v3; rule 1.00 n=10, LLM 0.89 n=9) | **0.79** (test-v2; rule 1.00 n=8, **LLM 0.58 n=8**) | **−0.16** (LLM-decided −0.31), outside the ±0.00 band |
| 2026-11-15 | M7 | failure explanation checklist @ model openai:gpt-5.5, condenser c1, 3 repeats | 0.96 (failure-explanation-judge-v2, calibrated) | **0.98** (consistent 0.97, no invented cause 1.00; n=33) | +0.02 |
| 2026-11-15 | M7 | timeline checklist @ model openai:gpt-5.5, condenser c1, 3 repeats | 0.98 ±0.03 (timeline-v3, dev-v4, timeline-judge-v1, calibrated) | **0.97** (first approach 0.92, no invented correction 0.88 n=33, ≤ 5 sentences 1.00, others ≥ 0.98) | −0.01, inside the band |
| 2026-11-19 | M7 (2nd gen, T-049) | failure type, all @ prompt failure-v2, model openai:gpt-5.5, condenser c1, 3 repeats | 1.00 (dev-v6; rule 1.00 n=13, LLM 1.00 n=14) | **1.00** (test-v5; rule 1.00 n=9, LLM 1.00 n=7; real n=2, synthetic n=14) | 0.00, inside the 0.00 band |
| 2026-11-19 | M7 (2nd gen, T-049) | failure explanation checklist @ prompt failure-v2, model openai:gpt-5.5, condenser c1, judge failure-explanation-judge-v4 (calibrated), 3 repeats | 0.99 ±0.02 (dev-v6) | **1.00** (consistent 1.00, no invented cause 1.00; n=33) | +0.01, inside the band |

M7 test run (T-045): runs 20261116T015552Z-a95d2a9f, 20261116T015659Z-002ff9ab, 20261116T020147Z-8aa36695 at git 603375b (working tree dirty only from the tracker and untracked files outside `src/`, `prompts/`, `evals/`). Cost **$3.73** (0.25 + 1.06 + 2.42). Result records hold aggregates only (`cases` empty in all three, checked by count). **Finding:** failure type on LLM-decided cases drops from 0.89 to 0.58 (n=8, 3 repeats). Per the eval plan this reads as overfit to dev, but n is small and the 4 test-only model-decided failures were written by the human in v2 (T-038), so a harder test mix can't be ruled out; telling the two apart would need the case details, which stay sealed. Algorithm consistency also drops (0.81 vs 1.00). Everything else holds. Next step is `/pm`'s: a general failure-type fix tuned on dev only (rule 9), if the human wants one.

## Model comparison

| Model | Accuracy (per field) | Cost / session | Latency | Consistency (3 runs) |
|---|---|---|---|---|
| `openai:gpt-5.5` | algorithm **0.95** ±0.00 · failure type **0.95** ±0.00 (LLM-decided 0.89) · explanation checklist **0.96** ±0.00 · timeline checklist **0.98** ±0.03. Real / synthetic: failure 0.83 / 1.00, timeline 0.97 / 0.99 | **$0.045** (algorithm 0.0055, failure 0.0118, timeline 0.0281) | model call median 1.1 s / 2.0 s / 6.9 s | answers identical across repeats except timeline wording |
| `anthropic:claude-sonnet-5-5` | algorithm **0.95** ±0.00 · failure type **0.89** ±0.00 (LLM-decided 0.78) · explanation checklist **0.87** ±0.15 · timeline checklist **0.95** ±0.03. Real / synthetic: failure 0.83 / 0.92, timeline 0.98 / 0.94 | **$0.021** (0.0034, 0.0058, 0.0115) | model call median 1.4 s / 2.3 s / 3.6 s | failure type identical across repeats; explanation's invented-detail item swings ±0.31 |

| `anthropic:claude-opus-5-5` | algorithm **1.00** ±0.00 · failure type **0.91** ±0.05 (LLM-decided 0.81) · explanation checklist **0.87** ±0.08 · timeline checklist **0.93** ±0.04 (≤ 5 sentences 0.77, code-counted; first approach 0.88). Real / synthetic: failure 0.83 / 0.95, timeline 0.95 / 0.92 | **$0.043** (0.0071, 0.0114, 0.0243) | model call median 1.5 s / 2.2 s / 4.6 s | failure type flips on one case; timeline length swings ±0.21 |
All @ prompts algorithm-v2 / failure-v1 / timeline-v3, datasets dev-v2 / dev-v3 / dev-v4, condenser c1, judges failure-explanation-judge-v2 and timeline-judge-v1 **on gpt-5.5** (calibrated on gpt-5.5; a gpt-5.5 judge may favour gpt-5.5's wording, which T-043 can't rule out). Runs: gpt 20261114T155044Z-{93fcd60d, 19b4cf08, dc92cf79}; Sonnet 20261114T163631Z-{fbf51ca4, e768dd64, 548cf92f}; Opus 20261114T232428Z-{f93e75f7, f2513f6d, cfa7e2e0}. 3 repeats each, 2026-11-14. Latency is the model's own call, from `logs/llm_calls.jsonl` (corrected 2026-11-14: the first figures were the result record's per-case latency, which includes the gpt-5.5 judge call). Failure is 39 calls, not 57: verdict-decided cases make no call.


### Part 2 — Progress Agent (T-077, 2026-12-12)

All @ prompts agent-v5 + agent_prose-v2 (the writer runs on the agent's model, D-108), dataset dev-v7, fixture-v1, claims v3, judge agent-answer-judge-v2 **on gpt-5.5** (calibrated there), 14 questions × 3 repeats. Each model at its default effort (Opus 5.5 medium, Sonnet 5.5 high; D-114).

| Model | findings | themes | prose | claims precision / recall / counts / verdicts | grounding | trajectory | Agent cost / run (per question) | Median latency | Steps (median / max) | Run |
|---|---|---|---|---|---|---|---|---|---|---|
| `openai:gpt-5.5` | **1.00** | 1.00 | 0.98 | 0.96 / **0.93** / 1.00 / 0.95 | **0.97** | 1.00 | $3.94 ($0.094) | 14.9 s | 2 / 5 | 20261212T014051Z-3b2b58c8 |
| `anthropic:claude-sonnet-5-5` | 0.83 | 1.00 | 0.98 | 0.96 / 0.87 / 1.00 / 1.00 | 0.74 | 1.00 | **$2.27 ($0.054)** | **10.5 s** | 3 / 6 | 20261212T141021Z-bf80bb52 |
| `anthropic:claude-opus-5-5` | 0.78 | 1.00 | 0.95 | 0.93 / 0.92 / 1.00 / 1.00 | 0.76 | 1.00 | $4.21 ($0.100) | 12.8 s | 3 / 5 | 20261212T142311Z-a4f4d5fc |

**Read with:**
- **Grounding** is lower for both Claude models because they fetch raw rows and compute medians and counts themselves (dev-006: 35.6, 39.1 → "37.35"), where gpt-5.5 computes them in SQL. The numbers are right (counts / medians exact 1.00 for all three); grounding flags arithmetic done outside a query, which is the riskier habit even when correct.
- **Findings / recall**: both Claude models leave the not-practiced topics out of "what's not interview ready?" (dev-013, claims recall ~0.25, and so the "graphs not practiced" finding); Opus once doesn't say heaps are a strength (dev-012). dev-002 misses for all three (Deferred definitions overlap).
- **Precision**: dev-007 ("which topic takes longest?"): Sonnet adds trie (too few problems to rank) in 3/3; Opus lists every topic in 3/3; gpt-5.5 once.
- **Bias**: agent-v3 – v5 and both writer versions were tuned on gpt-5.5's answers; the Claude rows run prompts written against another model's mistakes. Small n (findings 6, themes 5 per repeat).

**Verdict:** gpt-5.5 stays the agent model: the only one with findings 1.00 and the best recall and grounding. Sonnet 5.5 is the cost / latency option (−42 % agent cost, −30 % latency) at findings 0.83 and recall 0.87. Opus 5.5 is no more accurate than Sonnet here and costs the most.

---

## Deferred — not scheduled

Every item has a trigger: the condition that would make it worth doing.

| Idea | Why not now | Trigger |
|---|---|---|
| Failure explanation tells the person the fix (the human's note on T-034 #14: "make the right branch mirror the left…") | The eval plan asks for the cause, not a fix; T-034 excludes the failure prompt | A failure-prompt v2 task, or the eval plan adds "actionable" to the explanation checklist |
| "Expected approach" with code snippet | Out of scope in eval plan | Plan revised to include it |
| Running code via LeetCode API | Out of scope; verdict already comes from capture | — |
| Per-session planning / coding / debugging minutes | Open question in eval plan | After M6, if aggregate questions fail for lack of data |
| Dashboard / UI | Out of scope (UI polish) | Never, for this project's goal |
| Part 1 explains why a passed session went over the time target (the human, 2026-11-21): a reason for slow passes, which today get a timeline summary but no failure explanation (D-081) | Doesn't block M5/M6: "over time" is a fact the agent reads from `counted_attempts`, and the timeline summary can already say what took the time. Costs a failure prompt v3 (a third output form), labels for slow passes, judge re-calibration, dev + test re-runs. Part 1 would also need Part 2's `time_targets` (D-074) | After M6: if the agent's gap answers on real data miss slow-pass themes because timeline summaries don't name what took the time |
| dev-013: the answer to "what's not interview ready?" doesn't say most DP failures are wrong approach (T-070 run, all 3) | One change per run: T-072 first | Closed by D-111: "what" questions don't require the reason; the agent gives it when asked why (demo, 2026-12-12) |
| cal-aa-13's findings grade predates D-111's trimmed dev-013 wording (the judge now passes it; the human's grade says fail) | A hand grade is the human's (rule 11) | When the human re-grades it: update `evals/data/calibration/agent_answer/v1.jsonl` and re-run calibration |
| dev-005: the agent once called stack a strength with 3 of 5 in time (rate over solved, not problems) (baseline run 20261212T014051Z-3b2b58c8, r1) | One repeat in 3; first time seen | If it recurs: an agent rule to take verdicts from the scoring rules' query, not compute them |
| dev-003: the agent once answered "which topics haven't I practiced recently?" with one topic (bfs) (same run, r3) | One repeat in 3; first time seen | If it recurs: overlaps dev-002's definitions question; decide together |
| agent_prose-v2 still adds an unsupported ranking now and then (dev-013 r2: "the biggest gaps are the not practiced topics") | 1 of 42 answers; the prose judge caught it | If prose < 0.95 on a run, or the judge misses one in the planted-error test |
| dev-014: the judge fails "Am I ready for graph questions?" for not stating "79 days ago", though the human passed the same answer at calibration (cal-aa-14) | A judge question, not an agent one; the human's call whether the exact gap must be stated | After T-072: the human decides; a judge change means re-calibration (rule 8) |
| dev-002: "not enough problems to judge" leaves out the 12 unpracticed topics; definitions keep `not practiced` apart from `needs more reps`, the reference counts both (T-069, T-070) | A definition question for the human (reference vs prompt), not a bug | Before M8's test split: the human decides which reading is right |
| dev-007: claims-vs-judge conflict on rankings (true supporting topics fail `claims` in a ranking; claiming only the top lets the judge call the superlative unsupported) | Needs the human's call on which grader moves | Before M8's model comparison, so models aren't scored on a grader conflict |
| `grounding` counts list numerals ("3.") and zeros the agent fills into `failure_types` as ungrounded (T-069) | 0.98 – 0.99; no wrong number has slipped through | If grounding drops below 0.95 or a list-numeral miss hides a real one |
| A theme split per problem though the problems share one wrong technique (agent-v4: dev-009 r3, 010 r3) | Graded as passing: the judge scores each theme alone; D-107 says group them | If it recurs in the next agent run, or the human wants it graded: a check that no two themes in one topic name the same technique (judge or code, via `/pm idea`) |
| Prose names one-off mistakes that no theme cites, so D-103 fails it (agent-v4: dev-009 r1–2, 010 r2–3) | Inside the prose band; a judge-rule question as much as an agent one | Next agent change: the human decides whether naming a one-off as "once, not recurring" in prose is allowed (D-103) or the agent should leave them out |
| Parallel tool calls for the agent (turned off by D-083; the human wants them back) | One action per step keeps the first loop and its trajectories simple to read | After M6 has a dev baseline: turn on, re-run the agent suite on dev, compare steps / cost / step-cap hits with the efficiency grader |
| Sonnet 5.5 judges (needs `_is_calibrated` to match the judge's model first, then calibration on the 20-item sets, then re-grading saved outputs ≈ $1–2) | The human, 2026-11-15: not now; judges stay on gpt-5.5 | A judge-bias question the gpt-5.5 judges can't answer, e.g. a Claude model chosen as the default
| `tutor prompts lock` (write manifest entries by command) | M3 adds only two prompts; the contract test catches any wrong hash (re-checked 2026-11-07, D-053) | A hand-entered hash causes a wrong commit, or more than 5 prompt versions exist |
| Rule-based stuck periods in the condenser (eval plan 2026-11-03) | Rule B never fired on 26 real sessions; rule A only with a loose "same status" match (D-026) | Real sessions show long no-edit stretches, or the timeline eval misses struggles the summary can't see |

## Dropped

| Idea | Why | Date |
|---|---|---|
| Reword T-003 Done-when 1 | T-003 is ✅; rewording a closed task changes nothing | 2026-11-03 |
| Move the LIS session from DP decoy into the DP theme (drafted as T-073 / D-106) | The human withdrew it the same day, before any asset changed; LIS stays a one-off decoy (T-057), and T-072 is judged on the expectations it was set against | 2026-12-03 |

---

## Session log

| Date | Completed | Started | Added | Notes |
|---|---|---|---|---|
| 2026-11-02 | — | — | T-001, T-002 | `/pm idea`: submit capture fix added to M0 (eval-plan build order 1). T-001 finding written (`/v2/check/` regex miss). T-002 added (D-015, capture moves here; capture only). `/pm plan` not yet run. |
| 2026-11-02 | — | — | T-003 – T-007 (M0); T-008 – T-012 reserved (M1) | `/pm plan` (first plan). M0 = 7 tasks, 2 of them capture. Baselines table: status rows removed (D-014). |
| 2026-11-03 | T-001, T-004, T-005, T-006, T-007; **M0 ✅** | — | T-013 | `/pm review`, the first. Repo matches the tracker: every M0 task has `/test write` → `/build` → `/test run` with commits, and nothing is 🔄 or 👀. Unplanned work: one item, the human's extension rename (`c39c1c8`, 1 line in `manifest.json`), already noted in T-002's log; not a creep signal. Added since the plan: 1 (T-013). Deferred: 7 (+3 today: Part 2, stuck periods, `prompts lock`). Dropped: 1. Real LLM spend: ≈ $0.0045 (3 smoke calls); no eval runs yet. 10 commits on `m0-architecture-and-tests` not pushed. For `/architect`: §12 says "no test reads `data/`" but the `live_capture` tests and T-007's `llm` test do; §12 names no lint/type tools (T-013 decides them). |
| 2026-11-03 | — | — | — | `/pm plan` for M1: Done-when / Not included / test assets written for T-008 – T-013. No new tasks. Order T-013 → T-008 → T-009 → T-010 → T-011 → T-012. Branch `m1-deterministic` off `main`. |
| 2026-11-03 | T-013, T-008, T-009, T-010, T-011, T-012; **M1 ✅** | — | — | `/pm review`, M1 close. Repo matches the tracker: 21 commits since the last review, every one belonging to a task, nothing 🔄 or 👀, no unplanned work. Each task went `/test write` → `/build` → `/test run`; T-012 (tester-owned) has the human's confirmation. Added since the last review: 0. Completed: 6. Deferred: 7. **Quality signal:** two `/test write` fixes this milestone (T-008: fake migrations missing `schema_migrations`; T-010: a T-004 test that depended on `tutor.toml` having no cutoff). Both were caught by the builder before any ✅ and fixed with a written reason, but the tester should run the whole suite against a change's side effects before committing test assets. Real LLM spend: ≈ $0.0015 (1 smoke rerun); no eval runs. 21 commits on `m1-deterministic` not pushed. For `/architect`: §4.1 doesn't list `CondensedSession.language` (D-035); §5.5's example says 24.4 min where the real session is 24.3; plus the open §12 notes from the M0 review. Before M2's generator runs: an Anthropic price in `config/pricing.toml`. |
| 2026-11-07 | — | M2 dataset groundwork, ahead of `/pm plan` | — | Done on the human's direct request, before M2's tasks are written; `/pm plan` M2 will absorb it into the spec task. The `synthetic-spec` skill (`.claude/skills/synthetic-spec/`: workflow, label rules, a read-only problem-metadata lookup) and `evals/generate/check_specs.py` (tester-owned spec validator plus coverage table; graded on planted mistakes, all caught). D-039: specs carry `on_track_algorithms` (labels only). **3 specs approved by the human** ("this looks good"): syn-001 to syn-003 in `evals/data/sessions/synthetic/specs.jsonl`, split unassigned. Coverage gaps: too slow, runtime error, compile error, output limit, never-submitted, `implementation_bug`, `did_not_finish`, a corrected session. Open for M2's plan: refresh the frozen copy for more real sessions (unanswered), and an Anthropic price before generation. |
| 2026-11-07 | — | — | — | Dataset variety rule (D-040, the human's request). `check_specs.py` reports balance over real + synthetic (`--with-real`) and prints skew lines; the skill drafts batches against them. Today, with 8 real + 3 synthetic: 73% Accepted (max 35%), no Hard, 73% in 10–25 min, nothing over 25 min. The next specs should be mostly failing, include Hard problems, and run 25–60 min. Branch `m2-dataset` off `main`. |
| 2026-11-07 | — | — | — | D-041 (the human): difficulty is reported, not balanced; time spent is mostly 10–30 min, with at least one session under 10 and one over 30. Current skew: 73% Accepted (max 35%), and no session over 30 min. |
| 2026-11-07 | — | — | — | Spec batch 2: **15 specs approved by the human** (syn-004 – syn-007, syn-009 – syn-014, syn-016 – syn-020). syn-008 and syn-015 were dropped by the human and their ids retired. syn-019 and syn-020 (Memory Limit Exceeded) were added by the human, and syn-019's verdict was seen on LeetCode. syn-012 was relabelled `edge_case_missed`, 1/35, to match the human's code (crashes only on an empty tree). Python only (D-042). The human wrote the final code for 14 specs: in `synthetic/final_code/`, giveaway comments removed (D-043). Specs approved: 18. Still without final code: syn-001 – syn-003 and syn-014. Coverage: no skew except `two_pointers` 4/18 = 22% (max 20%); Output Limit Exceeded is uncovered. The next 4 specs should include an OLE case and no two-pointer problem. |
| 2026-11-07 | — | — | T-014 | syn-021 (Product of Array Except Self, Output Limit Exceeded, the human's code with debug prints) **approved**, so all statuses are now covered. The human added `prefix_sum` as the 19th algorithm label (D-044): syn-021 is labelled `prefix_sum`, and syn-011's on-track algorithms become `prefix_sum, hash_map`. The `analysis.db` CHECK change is T-014 (migration 0002). `evals/data/` is excluded from ruff, because dataset code is buggy on purpose. Approved specs: 19, 15 with final code. Skew: `two_pointers` 4/19 = 21%. |
| 2026-11-07 | — | — | — | **syn-022** (Longest Consecutive Sequence, TLE, `union_find`) and **syn-023** (Find Median from Data Stream, Wrong Answer, `heap`) approved by the human, with their final code. The code was reformatted to LeetCode's editor shape (class wrapper, indentation), and two comments naming the algorithm were removed (D-043). Both verdicts were checked by running the code: the median is wrong on decreasing input, and the sample answer is right for the TLE. Approved specs: 21, 17 with final code (missing: syn-001 – syn-003, syn-014). With the real sessions, 29 in all, and no skew. |
| 2026-11-07 | — | — | — | The human wrote the final code for syn-001 – syn-003; all three verdicts were checked on LeetCode, with screenshots. syn-002: Wrong Answer **83/88**; the first failing test is nums = [1], target = 0 → [0,0] vs [-1,-1], caused by a first == last shortcut that skips the target check. The story was updated, and `return [first, last]` restored, because the paste had been truncated. syn-003: the code solves **#673 Number of Longest Increasing Subsequence**, not #300; Wrong Answer **19/223**; [1,3,5,4,7] → 4 (a length) vs 2 (a count). The problem, story and counts were updated. **syn-014 removed by the human** and its id retired, so Compile Error is uncovered. Approved specs: 20, all with final code. With the real sessions: 28, no skew. |
| 2026-11-07 | — | — | — | **The human closed the synthetic spec set at 20** (D-045): 20 approved specs, all with LeetCode-checked final code; 28 sessions with the real 8; no skew; known gap: Compile Error. Next: `/pm plan` M2, covering the Anthropic adapter, T-014, the generator and its checks, generation and human review, labelling the real sessions, the split, and the runner. |
| 2026-11-07 | — | — | — | syn-003's on-track algorithms changed to `dynamic_programming` only. The human approved it: for #673, the standard fix is DP over length and count, and the binary-search entry was left over from the #300 version. |
| 2026-11-07 | — | — | T-015 – T-023 | `/pm plan` M2: 10 tasks (T-014 already reserved). The dataset groundwork done ahead of the plan sits in the session log, not as tasks. 28 cases split 19/9. The generator's entry point is the tester's own module, not a `tutor-eval` subcommand (D-046). Blocked on the human: the generator's model id and price (T-015). Not planned: the frozen-copy refresh (later dataset version) and the agent suite (Part 2). |
| 2026-11-07 | — | — | — | **D-048 (the human):** the human writes the 20 synthetic session files. T-018 (generator) dropped; T-015 (Anthropic adapter) deferred to M7 with its test assets kept; T-017 now checks the human's files; T-019 is the human's writing. The 20 session briefs and the file format went to the human. M2 is now: T-016 → T-017 → T-019 → T-020 → T-021 → T-022 → T-023. |
| 2026-11-07 | — | T-019 | — | **The human delivered the 20 synthetic sessions** (`sessions.json`) → `evals/data/sessions/synthetic/syn-0NN.json`. Checked with an ad-hoc script ahead of T-017: all 20 present; every submit's verdict and counts equal the spec; never-submitted sessions have no submit; run counts match; no giveaway comments; all condense. Fixes, by the human's decision: each last snapshot set to the human's LeetCode-tested `final_code/` (13 differed only in style, 3 in non-behavioural ways), the problem block (4 were missing a tag) copied from the spec, and consecutive identical snapshots dropped (7 → 2 per session). Result: 19/20 pass every check. syn-010 runs 7.0 min vs a spec of 9 (±20% floor 7.2); **the human accepted it as is** (the spec length was a writing guide; time to finish comes from the session). T-019 closes once T-017's checks exist and pass on these files, with the human's confirmation. |
| 2026-11-07 | — | T-017 | — | **T-017 built** (tester-owned): `evals/generate/checks.py` covers schema, order, 5 s spacing, no repeats, python3, duration and runs ±20% (runs at least ±1), LeetCode run texts, final snapshot = `final_code/`, submit = spec (none if never submitted), a leak check on comments and run output (label names, key facts, giveaway phrases; LeetCode boilerplate and code identifiers allowed), and the budget. Waivers come from `<id>.meta.json`. Graded by `tests/acceptance/test_t017_session_checks.py` (21: a valid session, one break per rule, never-submitted, boilerplate and identifiers, waivers, and all 20 committed sessions). Fixes it surfaced: syn-023's earlier snapshots still had `# max-heap`/`# min-heap` comments, now removed by the human's earlier rule (5 → 4 snapshots); and LeetCode's "Definition for singly-linked list" boilerplate, which was a false positive and is now exempt. Each session got a `meta.json` (written_by human, verdict accepted, syn-010 waiver `duration`; `ai_assistance` pending the human). **20/20 pass.** |
| 2026-11-07 | T-020 | — | — | **The 8 real sessions are labelled**, proposed by the tester and **confirmed by the human** ("the verdict you gave for these overall looks right"): `evals/data/sessions/real/labels.jsonl`. 7 `none` + 1 `wrong_approach` (81224169 Sort Colors: off track, never corrected, on-track two pointers or counting). Merge Sorted Array and Remove Duplicates are on track, then abandoned for slower approaches that passed (the human's reading). Merge Sorted Array has no algorithm label (D-050, no migration). The human confirmed the synthetic sessions were drafted with **Claude Opus 5.5** (recorded in each meta.json; not the evaluated provider, D-018). Real code keeps its natural comments. |
| 2026-11-07 | — | T-021 | — | **Dataset v1 assembled** by `evals/build/build_dataset.py` (seeded and stratified by status, keeping the real/synthetic mix): **19 dev / 9 test sessions**. Test, by count: Accepted 3 (2 real, 1 synthetic), Wrong Answer 2, TLE 1, MLE 1, Runtime Error 1, never submitted 1. Dev has every status, including the single OLE. Suites: `failure` (19 dev / 9 test) and `algorithm` (18 / 9; Merge Sorted Array is left out, having no label, D-050). `timeline` waits for M4, because real sessions don't yet have approach labels. `evals/data/manifest.json` + `tests/contract/test_frozen_dataset.py` (3) freeze the files (rule 10). Suite: 409 passed. |
| 2026-11-07 | T-016, T-022 | T-017, T-019, T-021, T-023 (each awaiting the human's confirmation) | — | **M2 checkpoint run (T-023):** `tutor-eval run --suite algorithm --split dev --predictor keyword_baseline` → `algorithm algorithm_overlap 0.83 @ predictor keyword_baseline@keyword-v1, dataset dev-v1, condenser c1, judge — | real 1.00 (n=5), synthetic 0.77 (n=13) | errors 0 | consistency 1.00 | $0.0000`. The versioned record is in `evals/results/algorithm/` (gitignored), and the Baselines row is added. `--split test` without a milestone was refused. **Finding:** the keyword baseline is a high bar (0.83). The real sessions hit 1.00 partly because their natural comments name the technique, so the M3 algorithm field must beat 0.83, especially on synthetic cases. |
| 2026-11-07 | — | T-021 | — | **The human approved the 19 dev / 9 test split** ("it's fine to use the sessions i gave you for test"). Their note for M3: keyword cues can't reliably show DP or backtracking, so the 0.83 baseline is inflated by algorithms with obvious code signatures. The per-label scores should be read alongside it. |
| 2026-11-07 | T-017, T-019, T-021, T-023; **M2 ✅** | — | — | **`/test run`, M2 close.** The human confirmed T-017 (checker rules), T-019 (the 20 session files as final), T-021 (the split) and T-023 (the 0.83 keyword baseline). Gates: 434 passed / 23 skipped (T-015 deferred), ruff clean, mypy clean, `checks.py` 20/20. The judging files in the branch diff are the tester's own (tester-owned tasks), not the builder's. M3 is next: `/pm plan`. |
| 2026-11-07 | — | — | T-024 – T-028 | `/pm plan` M3: 5 tasks, algorithm first (it has a 0.83 bar to beat). Failure explanation stored but unscored until the M4 judge (D-052). `tutor prompts lock` stays deferred (D-053). Estimated dev cost: about $0.30 (algorithm) and $0.65 (failure) per run. Not planned: prompt v2s (after T-028's finding), the timeline (M4), the test split (M7). |
| 2026-11-07 | T-024 – T-028; **M3 ✅** | — | — | M3 closed: algorithm 0.94 (noise 0.00) @ algorithm-v1; failure LLM-decided 0.89 ±0.11, rule 1.00 @ failure-v1; model openai:gpt-5.5, dataset dev-v1. The human confirmed T-028's 5 findings. Open idea (not yet through `/pm idea`): dataset v2 aimed at cue-free DP / backtracking and more LLM-decided failure cases, then prompt v2s. M3 eval spend ≈ $1.80. |
| 2026-11-07 | — | — | T-029 – T-035 | `/pm plan` M4: 7 tasks (real-session timeline labels, the timeline suite, the timeline field, runner judge support, two judges, each calibrated on 20 hand grades, checkpoint). Judge model is gpt-5.5 for now (D-058). Human work: 8 timeline labels and 40 hand grades. Not planned: the dataset v2 / prompt v2 idea (still to go through `/pm idea`); the test split (M7). |
| 2026-11-08 | — | — | — | `/pm idea` dataset v2 (the human asked for a todo after T-030 found 0 corrected sessions in the test split; merges the open T-028 idea): **Deferred**, trigger after M4 ✅ / before M7. |
| 2026-11-08 | — | — | T-036 | `/pm idea` define "on the right track" in the timeline prompt (the human asked for the task after T-033's review): **Add** as T-036, before the checkpoint so T-035 records the better prompt. Teaches a measured prompt iteration with a calibrated judge; displaces nothing (M4 order gains one S task). |
| 2026-11-08 | T-029 – T-037; **M4 ✅** | — | T-037 | M4 closed. Calibrated judges: timeline-judge v1 (1.00, 4/4 misses), failure-explanation-judge v2 (1.00, 4/4; v1 rejected at 0.90 with 0/4). Baselines (3 repeats): timeline checklist 1.00 ±0.01 @ timeline-v3, dev-v3; explanation checklist 0.97 ±0.04, failure type 0.93 ±0.05 @ failure-v1, dev-v2; model openai:gpt-5.5. Human relabels: syn-003 (D-063), Sort Colors (D-066); definitions D-063, D-068. Caveat: timeline-v3 and explanation-judge v2 were revised on dev; M7's test split is the honest check. M4 eval spend ≈ $19. Next: dataset v2 (Deferred, trigger now met: after M4, before M7), then M5. |
| 2026-11-11 | — | — | T-038 – T-041 | `/pm plan` M7 (Part 1): dataset v2 first (moved out of Deferred, trigger met: M4 ✅). 8 new synthetic sessions aimed at the gaps (corrected sessions for test, cue-free DP/backtracking, LLM-decided failures, Compile Error), added without moving any existing session, then a 3-repeat dev re-baseline. Adapter, comparison and test-split run planned after T-041. Not planned: prompt v2s (only on evidence from T-041), Part 2. |
| 2026-11-14 | — | — | T-042 | `/pm idea` keep `sorting` (the human): **Add** as T-042, before T-040. A dataset-v2 spec needs it, and a checker-only label is a guaranteed miss the model can't answer. Builds D-050's deferred `algorithm_labels` table (Deferred row removed: trigger met). Displaces nothing; adds an algorithm prompt v2, measured in T-041. T-038/T-039 progress: the human wrote and reviewed 7 test-bound sessions (count only); all pass `checks.py`, `check_specs` 0 errors. Still to come for T-038: dev specs for the DP/backtracking and LLM-decided-failure gaps. |
| 2026-11-14 | T-015, T-041 | — | T-043 – T-045 | `/pm plan` rest of M7 (Part 1): Sonnet 5.5 comparison first (the human), Opus 5.5 only on the human's approval, then the sealed test-split run. Claude judge recalibration not planned unless the comparison shows judge self-preference. Sonnet 5.5 priced from the human's screenshot ($2 / $10). |
| 2026-11-15 | T-043, T-044, T-045 | — | — | `/test run`: T-043/T-044 ✅ (the human confirmed; no Sonnet judge for now); T-045 sealed test split ✅, $3.73: failure type 0.79 vs dev 0.95 (LLM-decided 0.58 vs 0.89), everything else holds. |
| 2026-11-17 | — | — | T-046 – T-049 | `/pm idea` failure types v2 (the human): **Add** to M7 (D-079). Part 2 waits on it, since §17.5 uses failure types. Displaces: M5's start, and the on-track-field idea queued behind M7. |
| 2026-11-17 | — | — | T-050 – T-052 | `/pm` re-plan after the human unsealed 8 test sessions (rule 2). Order: T-050 move → T-046 labels + judge v3 → T-047 code → T-048 dev baseline → T-051 / T-052 replacements → T-049 test run. Not chosen: closing M7 after T-048 with the replacements deferred — test would hold no LLM-decided failure case, and the human keeps dataset quality ahead of early numbers. **Scope health:** 7 tasks added since 2026-11-15 (T-046 – T-052) against 3 completed (T-043 – T-045); additions are outpacing completions. Every addition traces to D-079 or rule 2, but M7 is now ~8 tasks from closing and Part 2 waits behind it. |
| 2026-11-17 | — | — | — | `/pm`: replacement plan fixed with the human. Synthetic, mix set before drafting (bug edge-flavored 2, bug plain 2, wrong approach 3, did not finish 1; WA 4 · RE 3 · not submitted 1), problems drawn by seeded rule, T-051/T-052 before T-047/T-048, T-049 labelled second-generation. Real sessions considered and not chosen (the human): slower, and the mix can't be controlled. Order: T-050 → T-046 → T-051 → T-052 → T-047 → T-048 → T-049. |
| 2026-11-19 | T-048, T-049; **M7 ✅** | — | T-053 – T-060 | `/pm plan` M5 (Part 2). The Deferred trigger was met when M7 closed, so the Part 2 row left Deferred. 8 tasks, every one traced to arch §9, §10, §17 or D-073 – D-078: views → `run_sql` and `chat()` → fixture rows → fixture texts and freeze → prompt and `final_answer` → loop → checkpoint. M6 stays one line (question set, the 7 graders, judge calibration, baseline). **Not planned:** Anthropic and Gemini `chat()` (Part 2 model comparison, after M6); an MCP adapter (D-010); filling the real `analysis.db` and excluding the 10 live check sessions from 2026-11-18 (only needed when the agent runs on real history); the Part 1 on-track field (still needs `/pm idea`). Open for the human: the fixture's `as_of` (architecture proposes 2026-12-01). |
| 2026-11-19 | — | — | — | D-083 (the human): agent makes one tool call per step for now (parallel calls Deferred, to come back after M6's baseline), and the loop rejects a `final_answer` before a successful `run_sql`. Added to T-055 (provider flag) and T-059 (two loop checks); architecture §9 / §17.5 amended. |
| 2026-11-21 | — | — | — | `/pm idea` (the human): Part 1 explaining slow passes → **Deferred**, trigger after M6 on real-data gap answers. Not blocking: over-time is computed by code; the fixture (T-057) carries the reason in the timeline summary, as Part 1 would today. |
| 2026-11-21 | T-058, T-059, T-060; **M5 ✅** | — | T-061 – T-069 | `/pm plan` M6 (Part 2 evals). 9 tasks, each traced to arch §17.7 / §8 or rule 8. The human chose 14 dev / 6 test questions, the Part 2 model comparison as its own milestone (M8), and "all seven graders" as the checkpoint. T-062 sized S: its findings point at T-057's approved themes. Estimated spend $6–10. Not planned: parallel tool calls (Deferred until the M6 baseline), the agent test split (M8). |
| 2026-11-28 | — | — | T-070 | `/pm idea` median over solved problems only (the human): **Add**, out of Deferred (its trigger, T-069's agent-v1 baseline, is recorded). First task of M8, ahead of the model comparison, so models are compared on a prompt without a known definition gap. Displaces: the M8 model comparison, by one task. One change per run: T-069's other findings stay out of T-070. |
| 2026-11-28 | T-069; **M6 ✅** | — | — | `/test run T-069` ✅ after the human confirmed the trajectory reading. Part 2 dev baseline @ agent-v1, gpt-5.5, dev-v5, fixture-v1, judge v2: trajectory, lookback, citations, counts / verdicts / order 1.00; grounding 0.98; recall 0.93; prose 0.88 ±0.07; precision 0.77 ±0.06; findings 0.44 ±0.17; themes 0.36 ±0.25. M6 spend ≈ $8.3 (T-063 $1.09, T-068 $2.66, T-069 $4.61) against the $6–10 estimate. Next: T-070. |
| 2026-11-28 | T-070 | — | — | agent-v2 (median over solved problems): claims.precision 0.77 ±0.06 → **0.96**, outside the band; every other metric inside its band. Two findings: the claims grader rounds halves to even (fails a correct 14.25), and agent-v2's prose spread is ±0.21. $4.40. |
| 2026-11-29 | — | — | T-071 | `/pm idea` claims-grader rounding (the human): **Add**, S, test-owned, ahead of the themes and findings work: a measurement bug comes before any agent change, and a $0 re-grade of the stored runs gives both agent versions a corrected precision. Displaces: the themes / findings `/pm idea`, by one task. |
| 2026-11-29 | T-071 | — | — | Claims grader v2 (SQLite rounding). Re-graded: agent-v1 precision 0.77 unchanged, agent-v2 1.00. $0. |
| 2026-11-29 | — | — | T-072 | `/pm idea` define what one theme is (the human): **Add**. Starts with the human's definition (D-076 never said what makes two sessions the same mistake), checks the judge against it, then agent-v3 states it; success set before the run (dev-009 / 010 themes pass in all 3). Displaces: dev-013, dev-014 and the M8 comparison, by one task. Deferred: 6 T-069 / T-070 findings recorded with triggers (dev-013, dev-014, dev-002, dev-007, grounding numerals, prose spread). |
| 2026-12-03 | — | — | — | `/pm idea` move LIS into the DP theme: drafted (T-073, D-106, commit 502db41), then **withdrawn by the human** the same day and reverted; recorded under Dropped. No test asset was changed. T-072's failed run stands as graded. |
| 2026-12-03 | — | — | T-072 | Definition revised by the human: **D-107** supersedes D-105 (1) (same wrong algorithm / same kind of bug / same cause). T-072's Done when 3–4 retarget agent-v4 = v2 + D-107; v3 stays as the measured ❌. Judge unchanged. |
| 2026-12-04 | T-072 | — | — | agent-v4 (D-107 themes): themes 0.56 → **1.00**, findings 0.44 → **0.67**, no_nudge 1.00, precision 1.00; prose 0.83 inside its band. Prose-spread Deferred row closed (0.07, one answer); 2 new Deferred (per-problem theme split, uncited one-offs in prose). $4.28. |
| 2026-12-04 | — | — | T-073 | `/pm idea` prose writer (D-108, arch §17.9): **Add**. Teaches an isolation boundary enforced by code, a second versioned prompt and two-version records; fixes a measured failure (prose 0.83 on uncited detail). Displaces dev-013, dev-014 and the M8 comparison by one task. |
| 2026-12-11 | — | — | T-074 | `/pm idea` computable judgment conclusions → code; findings only for text (the human, D-109): **Add**, run autonomously at the human's request, attempts logged until the success line holds. Teaches moving checks from judge to code. Displaces nothing new (T-073's grounding call still waits on the human). |
| 2026-12-11 | T-074 | — | — | dev-v6 (D-109): judge v2 re-calibrated PASS 3/3; stored agent-v4 and v5 runs re-graded: findings 0.67 → 1.00, new verdict checks 1.00, code metrics unchanged. 👀 awaiting the human's confirmation of the asset changes. $3.30. |
| 2026-12-12 | T-074 | — | — | Planted-error test: dev-v6 (findings removed) missed 2 errors → not accepted. Attempt 2, dev-v7 (D-111, findings back as conclusions only): catches 9/9 errors in 3/3 runs, fails no correct answer; judge PASS 3/3; v5 re-graded findings 1.00, prose 0.95 (two real writer mis-comparisons, for T-073). 👀 human: confirm D-111, re-grade cal-aa-13. $6.84 today. |
| 2026-12-12 | T-074 | — | — | Human confirmed D-111 ("ok"): **✅ T-074**. cal-aa-13 re-grade → Deferred. |
| 2026-12-12 | T-073 | — | — | **✅** with the grounding trade accepted (D-113). agent-v5 + agent_prose-v1 is the pinned baseline. Writer comparison errors → T-075. |
| 2026-12-12 | — | — | T-075 | `/pm idea` writer comparisons (the human: "let's address these"): **Add**. A measured writer error (T-073 finding); tested by replaying only the writer on stored claims. |
| 2026-12-12 | T-075 | — | — | agent_prose v2 (writer replay on fixed claims): prose 0.98 → 1.00, no false comparisons (hand-read), dev-001 3/3. **✅**. $1.95. |
| 2026-12-12 | — | — | — | Pinned baseline (agent-v5 + agent_prose-v2, dev-v7): findings 1.00, themes 1.00, prose 0.98, precision 0.96, recall 0.93, verdicts 0.95, trajectory 1.00, grounding 0.97; $4.81. Three new one-repeat misses, all caught by the eval, Deferred with triggers. |
| 2026-12-12 | — | — | T-076, T-077 | `/pm plan` M8 (the human: "ok do m8"): T-076 sealed test-split run (M8 approved in `evals/test_approvals.json`), T-077 Part 2 model comparison. |
| 2026-12-12 | T-076 | — | — | First agent test-split run: code-checked metrics, prose, themes 1.00 on test; findings 0.67 (pre-D-111 wording on test). $1.84. **✅** |
| 2026-12-12 | T-077 | — | — | **Blocked**: Anthropic `chat()` was never built (deferred at T-055); building it needs an architecture call on carrying thinking blocks across tool turns. $0. |
| 2026-12-12 | T-079 | — | — | Read the M8 test findings misses (human's leave): bundled optional details → fine. The 2 read questions → dev (dev-v8); 2 new sealed (test-v4). 👀 wording awaits the human. $0.66. |
| 2026-12-12 | — | — | T-078 | `/pm idea` Anthropic `chat()` (the human: "Build it"): **Add**, unblocks T-077. `/architect` D-114, §17.10. |
| 2026-12-12 | T-078 | — | — | Anthropic `chat()` built (D-114); live smoke on Sonnet 5.5 answered. **✅**; T-077 unblocked. |
| 2026-12-12 | T-077 | — | — | Part 2 model comparison: gpt-5.5 findings 1.00 / recall 0.93 / grounding 0.97; Sonnet 0.83 / 0.87 / 0.74 at −42 % cost, −30 % latency; Opus 0.78 / 0.92 / 0.76, highest cost. gpt-5.5 stays. **✅ M8 done** (T-076, T-077, T-078). $8.32. |
| 2026-12-13 | — | — | T-082 – T-091 (M10) | `/pm idea` rubric judge + deeper answers + subagents (`docs/eval-upgrade-plan.md`): **Add** as M10. It teaches ordinal judging and calibration, judge-overfit holdouts and role-checked subagents, which no task covers; it isn't out of scope (depth names techniques, never code); it blocks no milestone but meets D-108's revisit trigger (prose too vague). Displaces nothing active; closes two Deferred items (D-103 one-off prose, dev-014). D-117 proposed; eval-plan edit awaits the human. |
| 2026-12-13 | T-081; **M9 ✅** | M10 | — | The human approved D-117 and the eval-plan wording, and confirmed T-081's browser check. Plain names for the answer checks (D-117 (7)). |
| 2026-12-13 | T-083 | — | — | dev-v8 before-numbers (agent-v5 + agent_prose-v2, gpt-5.5, judge v2; run 20261213T154808Z-5022997c): findings 0.92, themes 0.94, prose 1.00, precision 0.99, recall 0.94, topic checks 0.67, grounding 0.97, the rest 1.00. 16 cases, not comparable to dev-v7. T-087 finding: `claims.order` is partly "ranked right". **✅**. $5.60. |
| 2026-12-13 | T-084 | — | — | Rubric-v1 and labelling guide approved by the human ("ok"): edge cases 1–5, 7–9 as proposed; #6 changed to the most common level across named gaps (lower on a tie), not the lowest. T-088 note added: holdout runs write nothing inside the repo. Acceptance 60/60, contract 267, ruff, prompts check. **✅**. $0. |
| 2026-12-13 | T-087 | — | — | Fresh `/test run`: claims v4 ranked right verified; dev-v9 changes only dev-016's `ranking_reference` (+ version), reproduced from the fixture with independent SQL; test split and findings byte-identical. 28 new verify tests + 181 claims/dataset tests pass; failures only environment or T-090-ahead. Three non-blocking notes for the human (out-of-ranking item first on dev-016, dev-004 date order, median ties). **✅**. $0. |
| 2026-12-13 | T-090 | — | — | Fresh `/test run`: builder commits touch builder paths only; agent-v1…v5 `final_answer` byte-identical to a tool generated independently from 747146a, the loop picks it from the loaded version (tutor.toml, env, settings copy); pins agent-v5 + agent_prose-v2; prompts and D-118 checked. 17 verify tests; T-090 set 103 pass; full suite (main checkout) 1702 passed, 10 skipped. **✅** (built, not scored until judge v3). $0. |
| 2026-12-13 | T-086 | — | — | Fourth fresh `/test run` after 1e4037f (fail closed): every path through `holdout_refusal` and `main` refuses rather than crashes or allows; ordinary runs (no `--set`, or `--set` inside the repo, default `--out`, default logs) still proceed, checked end to end with a fake client; a correctly configured holdout is allowed; v1 agreement functions unchanged. 12 verify4 tests; T-086 files 101/101; full suite failures only the known environment set; ruff, mypy clean. **✅**. $0. |

## Tasks — active milestone: M9: the ask page (D-116, architecture §18)

| ID | Title | Owner | Size | Test assets | Status |
|---|---|---|---|---|---|
| T-080 | `tutor.agent.ask` + `tutor serve` + `POST /api/ask` (§18.1–18.2) | build | M | required | ✅ |
| T-081 | The ask page, `static/index.html` (§18.3) | build | S | required | ✅ |

### T-080 · The ask path and the HTTP API
**Traces to:** architecture §18.1–18.2, D-116. **Done when:** `tests/acceptance/test_t080_ask_api.py` passes;
`tutor ask` behaves as before (T-060 tests green). **Not included:** auth, saving questions, streaming steps.
**Log:** 2026-12-12 `/test write`: 19 acceptance tests (ask path, routes, 400/413/404/405/500, loopback only, key never in a reply); all fail on the missing module except the CLI regression guard. 2026-12-12 `/build` (sub-agent): `agent/ask.py` (+ `fixture_as_of` moved; a missing db is now an `AskSetupError`, so `tutor ask` prints one error line instead of a traceback), `web/server.py` (stdlib, loopback only, lock, 413 before reading), `tutor serve`; 21 unit tests. `/test run`: suite 1370 passed, ruff + mypy clean, no judging file in the diff; live: `POST /api/ask` on the fixture answered in 4 steps, $0.13, 19.4 s (run 20261212T190457Z-d1563bed). **✅**

### T-081 · The ask page
**Traces to:** architecture §18.3, D-116. **Done when:** `tests/acceptance/test_t081_ask_page.py` passes and a
live question on the fixture is answered in the browser with its steps shown. **Not included:** styling beyond
readable defaults, markdown rendering, history persistence.
**Log:** 2026-12-12 `/test write`: 6 static acceptance tests (one file, no external requests, POSTs /api/ask, db choice, reads the reply fields, no HTML sinks); all fail on the missing page. 2026-12-12 `/build` (sub-agent): one file, DOM + textContent only. `/test run`: 6/6, served at `/` (200, text/html). **👀** the hand check in a browser (Done when 2) waits on the human. 2026-12-13: **the human confirmed the browser check** (Done when 2). `/test run`: T-080 + T-081 acceptance 26/26 at b854c6a. **✅** M9 done.

## Tasks — M10: rubric answer judge + answers that explain why (D-117)

M9 closed and the human approved D-117 and the eval-plan edit, 2026-12-13. Names follow the glossary in the plan (D-117 (7)). Plan: `docs/eval-upgrade-plan.md`.
**Order.** T-082 first, then T-083. After that, two tracks run in parallel (subagents, one worktree each). Track A is the judge: T-084 → T-085, with T-086 and T-087 alongside, then T-088 → T-089. Track B is the agent build: T-090, built and unit-tested but **not scored** until T-089 tags judge v3. Tuning (T-091) is one change per round, against the frozen judge.

| ID | Title | Owner | Size | Test assets | Status | Depends on |
|---|---|---|---|---|---|---|
| T-082 | Subagent roles: `.claude/agents/tester.md`, `builder.md`, `scripts/check_role_paths.py` | build | S | required | ✅ | — |
| T-083 | Before-numbers: agent dev suite × 3 on dev-v8 at agent-v5 + agent_prose-v2 + judge v2 | test | S | none | ✅ | — |
| T-084 | Rubric spec + labelling guide (pass/fail checks, 0–3 anchors, general examples) | test | M | required | ✅ | — |
| T-085 | Calibration set v2: ~25 labelled answers + 10 holdout outside the repo (the human labels) | test | M | required | ✅ | T-084 (T-090's deeper answers help) |
| T-086 | `evals/calibrate/agreement.py`: ordinal metrics (exact, within 1, caught, constant-judge baseline) | test | S | required | ✅ | — |
| T-087 | "Ranked right" code check in `claims` (the computable half of `worst_first`) | test | S | required | ✅ | — |
| T-088 | Judge v3 (`prompts/judges/agent_answer/v3.md` + grader, new metric names + display names for old ids): calibrate, planted-error test, holdout, tag | test | M | required | 🔄 | T-084 – T-087 |
| T-089 | Judge-v3 baseline: agent dev suite × 3 at the T-083 pins | test | S | none | ⬜ | T-088 |
| T-090 | "Why" fields for each repeated mistake on the fact sheet + answer writer (`agent_prose`) v3 that explains them (built, not tuned) | build | M | required | ✅ | T-082 |
| T-091 | Agent tuning rounds against judge v3 (≤ 5, one change each) + Part 1 regression; M10 checkpoint | build | M | required | ⬜ | T-089, T-090 |

### T-082 · Subagent roles and the path check
**Traces to:** D-117 (6); rule 11. **Done when:** (1) the two agent files tell the subagent to follow `CLAUDE.md`
and the matching `.claude/commands/` file for one named task, and list its paths. (2) `check_role_paths.py
<role> <base>` exits non-zero when a builder diff touches a tester path, a tester diff touches `src/`, or either
touches `evals/data/calibration/`; acceptance tests cover each case. (3) One dry run per role, logged here.
**Not included:** a `PreToolUse` hook (D-117: only if a breach is seen); a PM subagent.
**Log:** 2026-12-13 `/test write` (sub-agent): `tests/acceptance/test_t082_role_paths.py`, 52 acceptance tests (42 on the script as a black box in a throwaway git repo: clean builder and tester diffs pass, builder in each of 9 tester areas fails, tester in `src/`, `prompts/agent/`, `tests/unit/` fails, either role in `evals/data/calibration/` fails, paths outside both roles fail, directory-boundary prefixes, staged / unstaged / untracked / deleted / renamed paths count, every offending path printed, usage errors exit 2; 10 static on the two agent files). Contract in the file's docstring. All 52 fail on the missing script and agent files; checked against a throwaway reference script (not committed): 41/41 script tests pass, and dropping rename or untracked handling fails the matching test. Done when (3), one dry run per role, is for `/test run`.
2026-12-13 `/build` (sub-agent): `scripts/check_role_paths.py` (stdlib; `git diff --name-only --no-renames -z <base>` plus untracked non-ignored files, so a rename counts as both paths; denied prefixes win over allowed; exit 0/1/2), `.claude/agents/tester.md` and `builder.md` (point to `CLAUDE.md` + the command file for one `T-0nn`, sync to the phase branch, list paths and limits, commit with explicit paths, report branch + commit). Allowed paths add the human's owner assignment (2026-12-13) beyond the acceptance contract: tester also `evals/build/`, `evals/report/`, `evals/calibration.json`, `docs/decisions.md`; builder also `tutor.toml`, `docs/decisions.md`. Tests: 52/52 acceptance + 23 unit (`tests/unit/test_check_role_paths_internals.py`) pass; full suite 1430 passed, 5 failed + 9 errors all environment-only in the worktree (no `ux-extension` node_modules, no local DB, no ignored `evals/results/`); ruff and mypy clean. No LLM calls. Note: run on this branch the builder check flags this task's own three deliverables (outside builder paths by design; the main session reviews them by hand).
2026-12-13 `/test run` (sub-agent, fresh verifier, at 9dd1040): no judging file in the build diff (1862692..9dd1040: `.claude/agents/` ×2, `scripts/check_role_paths.py`, `tests/unit/test_check_role_paths_internals.py`, tracker). T-082 acceptance 52/52 + unit 23/23; `tests/unit/` 237 passed; `tests/contract/` 267 passed; `ruff check` clean, mypy clean (package + script). Full suite in the main checkout at 9dd1040: 1445 passed, 10 skipped (the main session's run; this worktree lacks git-ignored `ux-extension/node_modules`, the local DB and `evals/results/agent/*.json`, so 14 T-001/T-002/T-030/T-068 tests fail there for environment reasons only). Done when (1): both agent files point to `CLAUDE.md` + their command file for one `T-0nn` and list their paths (static tests). (2): acceptance tests above. (3) dry runs, one throwaway untracked file each, reverted, against base 9dd1040: builder + `tests/acceptance/zz_dryrun_builder.py` → exit 1, prints that path; tester + `src/tutor/zz_dryrun_tester.py` → exit 1, prints that path; builder + `src/tutor/zz_dryrun_builder.py` → exit 0 (`ok: 1 changed path(s), all allowed for builder`); tester + `tests/acceptance/zz_dryrun_tester.py` → exit 0 (`ok: 1 changed path(s), all allowed for tester`). Run first against `eval/phase-0-setup`, the four gave 1/1/1/0, because the branch had moved on to 3a49892 (T-084 `/test write` merged) and its T-084 files (`evals/graders/agent_answer_*.md`, `tests/acceptance/test_t084_rubric.py`) counted as changes; the 3rd was a false violation. The base must be the commit the subagent started from, as the script docstring says. On the build diff itself (`builder 1862692`) the check exits 1 on `.claude/agents/builder.md`, `.claude/agents/tester.md` and `scripts/check_role_paths.py`. That is expected and accepted: this task's deliverables sit outside builder paths, and the main session reviewed the diff by hand. This session ran its subagents as general-purpose with the agent file as instructions; the registered `tester`/`builder` types load only in a new Claude Code session. Follow-ups, not blockers: (a) the acceptance docstring's allowed-path list (contract item 3) predates the human's 2026-12-13 owner assignment the script implements (tester also `evals/build/`, `evals/report/`, `evals/calibration.json`, `docs/decisions.md`; builder also `tutor.toml`, `docs/decisions.md`); a `/test write` could align it. (b) The base problem above: whoever runs the check should pass the start commit or `git merge-base HEAD <phase branch>`, not the live phase branch name. **✅**

### T-083 · Before-numbers on dev-v8
**Traces to:** D-117; rule 7. **Done when:** a 3-repeat dev run at today's pins is in the baselines table with
versions. No dev-v8 baseline exists yet (T-079 moved 2 questions to dev). **Not included:** any change.
**Log:** 2026-12-13 `/test run` (sub-agent; the human approved the spend; the run was made before this verdict, its record is the last line of `evals/results/index.jsonl`): `agent @ prompt agent-v5 + agent_prose-v2, model openai:gpt-5.5, dataset dev-v8, fixture fixture-v1, claims v3, judge agent-answer-judge-v2 (calibrated) | answered 48/48, step_cap 0, error 0 | steps median 3 max 4 | latency median 14.3 s | consistency 0.25 | $5.60 | run 20261213T154808Z-5022997c`, at 982b038 (dirty only from the human's untracked files). Per-repeat values and bands from `evals/report/repeat_band.py`. No code or judging file changed; no LLM calls in this verdict step. Done when: the 3-repeat run is in the Eval baselines table with every version named (three 2026-12-13 rows: all metrics, misses, efficiency). Not directly comparable to the 2026-12-12 pinned row (16 cases vs 14). Below 1.00, where judge v2 and the code checks fail: findings 0.92 (dev-009 r3, dev-012 r2), themes 0.94 (dev-009 r3), topic checks 0.67 (dev-012 r2), precision 0.99 (dev-016 r2), recall 0.94 (dev-002 all 3), grounding 0.97 (dev-005, 010, 011, 015, 016). The run costs more than the tracker's noted $4.61 per run ($5.60: 16 cases, 10.1k input tokens per run). **✅**

### T-084 · Rubric spec and labelling guide
**Traces to:** D-117 (3), (4). **Done when:** the spec defines each pass/fail check and each 0–3 anchor, using the plan's names, with an example
written in general terms (rule 9: no dataset case). It states that extra true detail never lowers a score, says
which half of `covers_the_points` and `worst_first` is code, and the human approves the wording in this log.
**Not included:** the judge prompt (T-088).
**Log:** 2026-12-13 `/test write` (sub-agent): rubric spec `evals/graders/agent_answer_rubric.md` (rubric-v1 draft: 4 checks with pass/fail rules, 3 scores with 0–3 anchors and invented examples, the explicit rules, code vs. judge split, edge cases with proposals) and labelling guide `evals/graders/agent_answer_labeling_guide.md` (inputs, grading order, reasons, N/A, v2.jsonl record format, D-102 edited copies, holdout outside the repo). Not under `prompts/judges/agent_answer/`: `tutor prompts check` fails any `.md` there that isn't a manifest-listed versioned prompt. `tests/acceptance/test_t084_rubric.py`: 58 static tests (every check and score defined, levels 0–3 anchored, plan names, the extra-true-detail rule, code vs. judge split, edge cases; rule 9: no fixture slug or title, no 6-word run of fixture text, no dev question or case id). 58/58 pass on the drafts; a mutated copy (rule removed, level dropped, slug and fixture text added) fails 5. No LLM calls, nothing under `evals/data/calibration/` read. **👀** waiting on the human to approve the wording and decide the open edge cases (rubric §6).
2026-12-13 **the human approved the rubric and guide ("ok")** with these decisions: edge cases 1–5 and 7–9 accepted as proposed (rubric §6.1–§6.4 and the guide's spread, edited-copy mix and required reasons); **#6 changed**: with several named gaps, `explains_why` is the level most of them reach (the most common level; on a tie, the lower of the tied levels), not the lowest. Reason (the main session's, accepted by the human): the lowest lets one thin explanation pull down an answer that explains several gaps well, which pushes the agent to name fewer gaps, against `covers_the_points`. Edits (sub-agent, general wording, rule 9): rubric §4.2 "How to score" and §6.4, guide step 7; "draft"/"waiting"/"proposed" markers removed, §6 now "decided by the human, 2026-12-13". Test change: the old file pinned no "lowest" wording; added 2 tests pinning the decision (most common level + lower-on-tie rule in rubric and guide; no draft marker in either header), so a later edit back to "lowest" fails. `/test run` (sub-agent): T-084 acceptance 60/60, `tests/contract/` 267 passed, `ruff check` clean, `tutor prompts check` ok. No code or judging-prompt change, no LLM calls, nothing under `evals/data/calibration/` or `evals/data/*/test/` opened. Done when: checks and 0–3 anchors with plan names and general examples, the extra-true-detail rule and the code/judge split are tested; the human's approval is this entry. **✅**
2026-12-13 **amendment (the human: "let's go with all of the suggestions you made"):** in `explains_why`, a "gap" means a gap on the fact sheet only (a topic in its `gaps`, with its repeated mistakes). An answer's explanation of a weak topic that is not a fact-sheet gap is not scored by `explains_why`; only `nothing_made_up` judges it (true and supported). Reason: it ties the score to what code can see, and a true extra remark never lowers a score (D-117 (2)). Edits (tester sub-agent, general wording, rule 9): rubric §4.2 "What counts as a gap", amendment line in the rubric status block, guide step 7. New `tests/acceptance/test_t084_amendments.py` (5 tests) pins the definition; `test_t084_rubric.py` unchanged and still 60/60. No LLM calls, nothing under `evals/data/calibration/` or `evals/data/*/test/` opened. Stays **✅**.
2026-12-13 **amendment 2 (the human):** `answers_the_question` asks only whether the answer gives the **kind of conclusion** the question asks for, not whether it is true. A wrong but on-subject answer (e.g. a weakness neither the fact sheet nor retrieved text supports) **passes** it, **fails** `nothing_made_up` and covers no point on `covers_the_points`; the answer still fails overall. **Supersedes edge case #8** ("a made-up weakness fails both checks"). Reason (the human's): each check measures one thing, so one mistake isn't counted twice, and a judge-vs-human disagreement shows whether relevance or truth was misjudged. `answers_the_question` still fails on: no conclusion, only counts with no conclusion, advice instead of an answer, off the subject, "nothing found" when answerable. Edits (tester sub-agent, general wording, rule 9): rubric status block amendment line; §3 `answers_the_question` (definition, pass/fail lists, the "Real means…" fail bullet removed, invented examples); §2 rule 1 ("fails `answers_the_question` only when no conclusion of the kind asked for is left"); new §6.5 records the decision and marks #8 superseded with date and reason (#8 had no §6 entry of its own; it lived in the §3 fail bullet). The guide did not repeat #8; step 5 got a one-line pointer to the rule. Tests: `test_t084_amendments.py` +9 (status line, kind-not-truth, unsupported weakness passes here and fails `nothing_made_up`, old fail bullet gone, the still-fails list, #8 superseded with date and reason, §6.5 still fails overall, §2 rule 1, guide step 5); all 9 fail on the pre-amendment rubric. `test_t084_rubric.py`: `..._one_real_weakness_of_several` renamed `..._one_weakness_of_several` and its pattern dropped "real" (reason: the word carried #8). T-084 acceptance 74/74, T-086 + T-087 177 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened. **For the human:** any calibration labels already given under #8 (an unsupported weakness marked as failing `answers_the_question`) need re-checking against the new rule.
2026-12-13 **amendment 3 (the human):** a broad progress question, about a topic or overall ("how am I doing on X?", "how's my X going?"), **counts as a weakness question for `explains_why`** (§4.2 / §6.3) when the fact sheet holds a gap; explaining that gap is in scope. With no gap it stays N/A. Reason (the human's): an overall-progress question invites the weaknesses, and the gap is on the fact sheet the answer is built from. Edits (tester sub-agent, general wording with topic A/B examples, no dataset case named, rule 9): rubric status block amendment line; §4.2 "Applies" gets the rule; §6.3 points to it; new §6.6 records decision, date, reason and the rejected reading; guide step 7 and the §5 N/A row for `explains_why`. Tests: `test_t084_amendments.py` +6 (status line, §4.2 rule, §6.3 pointer, §6.6 decision/date/reason, examples are general, guide step 7 + N/A row); all 6 fail on the pre-amendment files. T-084 acceptance 80/80, T-084 + T-086 + T-087 257 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened. **For the human:** (a) the rule is worded to cover "overall" progress questions as well as per-topic ones, following the stated reason; narrow it if only per-topic was meant. (b) Any calibration labels that marked `explains_why` N/A ("Not a weakness question.") on a broad progress question with a fact-sheet gap need re-checking. (c) Judge v3 (T-088) must carry this rule.
2026-12-13 **amendment 4 (the human), supersedes amendment 3:** an open-ended progress question, about a topic or overall ("how am I doing on X?", "how am I doing overall?"), **is not a weakness question**; `explains_why` is **always N/A** on it, whether or not the fact sheet holds a gap. Reason (the human's, verbatim in rubric §6.6): "how am I doing doesn't necessarily mean weakness. it means you can tell them what problems are going well and maybe what problems aren't going well. really it can be saying anything that is true about their performance since it's a pretty open ended question." Rejected option: score `explains_why` only when the answer chooses to name a gap; the human chose "always N/A" for simplicity. Edits (tester sub-agent, general wording, topic A / "overall" examples only, rule 9): rubric status line; §4.2 paragraph; §6.3 pointer; §6.6 retitled "An open-ended progress question", with amendment 4's decision, reason and rejected option, and amendment 3 kept as a quoted **Superseded** record with date and reason (as §6.5 does for #8); guide step 7 and the §5 N/A row. §4.1 unchanged. Tests: amendment 3's 6 tests in `test_t084_amendments.py` replaced by 7 (status line, §4.2 always N/A, §6.3, §6.6 decision/reason/rejected option, amendment 3 superseded and not live elsewhere, general examples, guide step 7 + N/A row); all 7 fail on the amendment-3-only files. T-084 acceptance 81/81, T-084 + T-086 + T-087 258 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened. **For the human:** calibration labels that scored `explains_why` on an open-ended progress question (under amendment 3) need re-marking N/A; judge v3 (T-088) must carry amendment 4.
2026-12-13 **amendment 5 (the human), extends §4.2; amendment 4 stays current for questions with no "why":** the human's words: "if someone asks a question like 'why am i struggling with dynmic programming?' that is open ended and it should explain why. but also, if someone asks 'why is arrays a strength?' explain why should also have a value". `explains_why` now **applies** when (a) the question asks **why** about performance, weakness or strength, or (b) it asks about weaknesses, mistakes or what to improve and the fact sheet holds a gap (unchanged); N/A otherwise, including an open-ended progress question with no "why" (amendment 4). A weakness why is scored per named gap on the existing levels; a strength why on the same 0–3 scale for the strength's reason (0 no reason; 1 generic praise or counts only; 2 a reason without session specifics; 3 a specific reason grounded in the fact sheet or retrieved session text). Support as for `nothing_made_up`. With nothing on the fact sheet to explain, the answer is judged on whether it explains what it claims (including a claim that the premise does not hold); **proposed, for the human to confirm:** 0 when no reason at all. Edits (tester sub-agent, rule 9: lettered topics only; the rubric quotes the human's words with the two topic names replaced by [topic A]/[topic B], verbatim quote only here): rubric status line; §4.2 "Applies" as (a)/(b), the amendment 4 paragraph limited to no-"why" questions, new "Scoring a (a) why question" block with the strength table; §6.3 pointer; §6.6 "Narrowed by amendment 5" note (amendment 3 stays superseded, amendment 4 current); new §6.7 records the decision; guide step 7 and the §5 N/A row. §4.1 unchanged. Tests: `test_t084_amendments.py` +9 (status line, (a)/(b), amendment 4 kept for no-"why", strength scale, support + proposed 0, §6.3, §6.7 decision/words/history, lettered topics only, guide step 7 + N/A row); all 9 fail on the amendment-4-only files. T-084 acceptance 90/90, T-084 + T-086 + T-087 267 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened. **For the human:** (a) confirm the proposed 0 for a why answer giving no reason; (b) dev cases may hold no strength-why question yet, so (a)'s strength half may go uncalibrated until one is added (T-085 spread); (c) labels marked N/A on why-questions without a gap need re-checking; judge v3 (T-088) must carry amendment 5.
2026-12-13 **amendment 5's 0 confirmed (the human: "yes it should"):** a "why" answer that gives no reason at all scores **0** on `explains_why`. Edits (tester sub-agent): the "*Proposed, for the human to confirm:*" marker removed from rubric §4.2 and §6.7 and from guide step 7; the 0 now reads as decided 2026-12-13, confirmed by the human (§6.7 quotes "yes it should"). Tests: `test_t084_amendments.py` `..._no_reason_is_proposed_0` renamed `..._no_reason_scores_0_as_decided` and now pins the decided wording in §4.2 and §6.7 and that "for the human to confirm" is gone from rubric and guide; the guide test pins the decided wording and no "proposed" in step 7. Both fail on the proposed-wording files. T-084 acceptance 90/90, T-084 + T-086 + T-087 267 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened.
2026-12-13 **amendment 6 (the human):** when the answer text never makes the order or choice the question asks for (no item named first, no ranking, options listed without choosing), `worst_first` is **N/A, not 0**: `answers_the_question` already fails it (§3), so the miss is counted once. Reason (the human's): "the answer never makes the choice; the miss is counted by answers_the_question". Rejected: 0 (what §4.3's "top item missing" gave, counting the miss twice) and 3. **Scope:** only no order or choice at all; a ranking that leaves out the true top item, or leads with the wrong one, still scores 0. Edits (tester sub-agent, lettered topics only, rule 9): rubric status line; §4.3 new "No order or choice given" paragraph, level-0 row now "top item missing from the order given", one-item note; new §6.8 records decision, reason, rejected options and scope; guide step 8 and the `worst_first` N/A row (reason "No order given."). A first draft example matched a dev question word for word; `test_t084_rubric.py::test_no_dev_question_is_quoted` caught it and the example was replaced. Tests: `test_t084_amendments.py` +6 (status line, §4.3 N/A rule, missing-top-item still 0, §6.8, lettered examples, guide step 8 + N/A row); all 6 fail on the pre-amendment files. T-084 acceptance 96/96, T-084 + T-086 + T-087 273 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened. **For the human:** (a) the rubric does not yet say whether a plain list of the asked-for items with no ordering words counts as an order (scored) or as "no order" (N/A); the tester's reading is "an order", left undecided in the rubric for the human; (b) labels that gave `worst_first` 0 to an answer with no order need re-marking N/A; (c) T-087's code check and judge v3 (T-088) must carry this.
2026-12-13 **amendment 7 (the human), widens `worst_first` (§4.3):** (1) a question asking for a list of weaknesses implies an order, weakest topic first (the human: "it should give them in order for these questions"); (2) a question about the mistakes within one topic is ordered most repeated first, by the sessions each repeated mistake cites on the fact sheet, ties at equal counts (chosen over N/A); (3) a list given in sequence is an order even with no "first"/"worst" (the human: "yes this is ordered"), which settles amendment 6's open question (a). Unchanged: amendment 6 (no order or choice → N/A), the single-item rule, N/A on progress questions and one-topic "why" questions; "not practised recently" questions not touched (flagged for the human). Edits (tester sub-agent, lettered topics only, rule 9; `test_no_dev_question_is_quoted` passes): rubric status line; §4.3 "Also applies, with no ordering word" list, N/A paragraph, "A list given in sequence is an order", most-repeated-first wording under "right order"; new §6.9; guide step 8 and the `worst_first` N/A row. Tests: `test_t084_amendments.py` +8; all 8 fail on the pre-amendment files. T-084 acceptance 104/104, T-084 + T-086 + T-087 281 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened. **For the human:** (a) decide how `worst_first` reads "which X haven't I practised recently / touched in a while" questions; (b) code's half (§5: `claims.ranked_right` / `claims.order`) checks the fact sheet's order only where an order is asked for; weakness lists and within-topic mistakes are now order questions, and nothing in code checks the fact sheet's most-repeated-first order, so T-087/T-088 should say whether code covers them; (c) labels that marked `worst_first` N/A on these questions need re-scoring.
2026-12-13 **amendment 8 (the human), narrows amendment 7:** `worst_first` applies only when the question names a ranking or superlative word ("weakest", "longest", "most", "rank", "order", "sort", …) or an either/or choice ("topic A or topic B next week?"). A weakness list or a within-topic mistake list with no such word is N/A again: **amendment 7 points 1 and 2 superseded** (kept as history in §6.9). "Haven't practised recently" questions name no ranking word, so N/A (settles amendment 7's open item (a)). Kept: amendment 7 point 3 (a list in sequence is an order once an order is asked for), amendment 6 (no order or choice → N/A), the single-item rule; the most-repeated-first measure stays for a within-topic question that names a ranking word. Reason (the human's): applying `worst_first` only where an order clearly matters lets the judge apply it consistently. Rejected: a strict rule (explicit "rank/order/sort" only), which would leave `worst_first` with no calibratable items, and keeping amendment 7. Edits (tester sub-agent, lettered topics only, rule 9; `test_no_dev_question_is_quoted` passes): rubric status line; §4.3 applicability (named ranking word or either/or choice), N/A list, superseded note, point 3 kept, "right order" measure limited to ranked within-topic questions; §6.9 points 1 and 2 marked superseded with date; new §6.10; guide step 8 and the `worst_first` N/A row. `test_t084_rubric.py::test_worst_first_applies_only_to_ranking_questions` still pins "applies only when the question asks for a ranking" (wording kept). Tests: `test_t084_amendments.py` amendment 7's 8 tests replaced by 10 for amendments 7 + 8; all 10 fail on the amendment-7 files. T-084 acceptance 106/106, T-084 + T-086 + T-087 283 passed, `tests/contract/` 303 passed, `ruff check` clean, `tutor prompts check` ok. No LLM calls; nothing under `evals/data/calibration/`, `evals/data/*/test/` or the holdout location opened. **For the human:** labels scored on `worst_first` under amendment 7 for weakness or within-topic mistake lists with no ranking word need re-marking N/A; judge v3 (T-088) must carry amendment 8.

### T-085 · Calibration set v2
**Traces to:** D-117 (7); rule 8; D-102's method. **Done when:** ~25 dev answers carry the human's grade for
every applicable check and score. Every score level and every check has known examples, including failures, from
real runs, detailed-prompt variants and edited copies with one recorded change each (true detail added; plausible
unsupported detail added). 10 holdout answers sit outside the repo, and only their count and location class are
logged here. **Not included:** any agent or Claude filling in a grade (rule 11).
**Log:** 2026-12-13 candidate generation (tester sub-agent; the human approved it, asking that the candidates cover the kinds of depth): **59 unlabelled candidates** to dev questions only (dev-v8, fixture-v1), no grade, reason, N/A or label in any record: 12 real answers copied unchanged from T-083's run `20261213T154808Z-5022997c`; 16 from a throwaway candidate-only writer variant that also sees the retrieved session text, at varying depth (not a prompt version, never ships; gpt-5.5 through `LLMClient`); 31 edited copies (D-102), one recorded change each (true detail added; plausible unsupported detail; right sessions, wrong cause; old mistake as current; one-off folded in; mixed depth across gaps; one gap deep, another dropped; wrong ranking order; dropped conclusion). A coverage note sits with them: grid of `explains_why` level × question type × failure kind, likely fails per check, thin cells, a suggested 10-item holdout split. Thin or empty: did not finish (none in the fixture), too-slow and edge-case only as one-offs, ranking × `explains_why` (ranking runs retrieve no sessions). **Location class: outside the repo, in the human's home folder.** LLM call logs and request bodies for these calls went there too (`TUTOR__PATHS__LOGS`); none in the repo's `logs/`. Cost **$0.84** (16 writer calls); nothing under `evals/data/*/test/` or `evals/data/calibration/` read. Status stays 🔄: picking and labelling are the human's.
2026-12-13 **the human decided:** cand-25 counts as **one recorded change ("add a gap")**; its sentence naming the new gap only states what the fact sheet now holds, so it is not a second change. Recorded by a tester sub-agent without opening any candidate file.
2026-12-15 `/test write` (tester sub-agent; holdout isolation before the T-083 dev run file `evals/results/agent/20261213T154808Z-5022997c.json` moves out of the repo, the human's decision 2026-12-15): grep over `tests/`, `evals/` (code), `scripts/`, `src/` for the run id, `evals/results/agent`, `source_run_id` and `index.jsonl` found **no test or eval code that reads that file**; its id appears only as data in `evals/data/calibration/agent_answer/v2.jsonl` (`source_run_id`, read by no test) and in the tracker baselines (kept). No test changed. The run file was not opened. The only test that reads a git-ignored agent run is `test_t068` dw1 ×2, and it reads the **T-063** run `20261122T220528Z-c06a37c9` (v1 set), not the T-083 run; it still fails rather than skips when that file is absent (left as is, outside this change). Contract + acceptance in this worktree (no `evals/results/`): 1553 passed, 11 skipped, 3 deselected, 5 failed, 9 errors, all environment-only (T-068 dw1 ×2 missing T-063 run; T-001/T-002 no `ux-extension/node_modules`; T-002/T-030 no capture DB).
2026-12-28 **the human copied the 34-item calibration set** into `evals/data/calibration/agent_answer/v2.jsonl` (sha256 `d6710134…`, matches `copy_to_repo.md`; was 31 items from 12/13). Conversion scripts rebuilt by a tester sub-agent outside the repo (`~/coding-tutor-labels/scripts/`, the 12/15 ones were lost); they reproduce the 12/15 labels byte for byte (44 records: 34 calibration, 10 holdout, sides frozen). Open for the human: cand-70 and cand-71 lack a reason in cells that need one. 2026-12-28 the human added the missing reasons (cand-70 `explains_why`; cand-71 `covers_the_points`, `worst_first`), re-ran convert + split (validation: no missing reasons; sides unchanged, 34 / 10) and copied the set again (sha256 `30ca3cba…`). **The human confirmed T-085 done. ✅** M10 tests (`-k t08`): 361 passed. Suite: 1817 passed; 9 errors in T-001/T-002 only, from `ux-extension`'s `better-sqlite3` native build not matching the installed Node (environment, not this change).


### T-086 · Ordinal agreement for rubric records
**Traces to:** D-117 (8); rule 8; D-102; `docs/eval-upgrade-plan.md` Phase 3 step 2; labelling guide §6–7.
**Done when:** (1) for each 0–3 score, `evals/calibrate/agreement.py` reports exact and within-1 agreement,
caught (of the human's ≤ 1 scores, the share the judge also scored ≤ 1), the constant-judge baseline (always the
human's most common score), and each disagreement with case, criterion, both scores and the judge's reason;
(2) N/A on both sides is left out of n; N/A on one side (either way round) counts as a disagreement: it is in
n, counts against agreement, exact and within 1, and a human fail or ≤ 1 the judge called N/A is a miss; the
one-sided N/As are also counted and listed (changed 2026-12-13 by the human's decision, see log; was "N/A on
either side is left out of n"); (3) a pass function
encodes D-117 (8) for one run: checks keep D-102 (≥ 0.85 agreement, ≥ 80% of fails caught), scores need ≥ 70%
exact, ≥ 90% within 1, ≥ 80% caught and exact strictly above the constant judge (3 of 3 runs is the caller's);
(4) check and score names come from the records, none hard-coded in `agreement.py`; (5) the v1 pass/fail
functions and their tests are unchanged; (6) `calibrate_judge.py` refuses a holdout run (`--set` outside the
repo) whose `--out` or, when it builds its own client, `paths.logs` is inside the repo. All checked by
`tests/acceptance/test_t086_ordinal_agreement.py`, synthetic inputs only. **Not included:** judge v3 or its
runner (T-088), any label, editing the LLM client.
**Log:** 2026-12-13 `/test write` (sub-agent; tester-owned code and tests): `agreement.py` gains
`check_agreement`, `score_agreement`, `score_passes`, `rubric_passes`, `rubric_agreement`, `report_lines`
(v1 `agreement`/`by_item`/`per_item`/`passes` untouched). `calibrate_judge.py` gains `repo_roots`,
`inside_repo`, `holdout_refusal`, called before any call or write (exit 2); from a worktree, the main checkout
counts as the repo too. 40 acceptance tests, 40/40 pass; `-k "calib or agreement or t086"` over contract +
acceptance 89 passed, 2 failed (T-068 dw1 ×2: git-ignored `evals/results/agent/` missing in this worktree,
environment only, as in T-082's log); ruff clean; `uv run mypy` clean (the gate doesn't cover `evals/`; mypy on
`calibrate_judge.py` directly shows 11 errors, all in the unchanged timeline path). No LLM calls; nothing under
`evals/data/calibration/` read. Needs a fresh `/test run` (own assets) and the human's call on the open points
in the report (one-sided N/A excluded from n; a score with no human ≤ 1 fails).
2026-12-13 human decision (via the coordinator): a one-sided N/A **counts as a disagreement**, whether the human
graded and the judge said N/A or the reverse; it is in n and counts against exact, within 1 and caught (human ≤ 1
or fail, judge N/A = a miss). Two-sided N/A stays excluded; the one-sided lists stay in the report. **Why:**
otherwise a judge can dodge hard answers by calling them N/A. The other proposals stand: no human ≤ 1 → fail,
n = 0 → fail, empty sets fail. 2026-12-13 `/test write` (sub-agent, follow-up): `agreement.py` `_pairs`,
`check_agreement`, `score_agreement` updated (a human N/A never matches the constant judge); Done-when (2)
reworded. T-086 tests 44/44 (N/A tests rewritten, 4 added, incl. a judge that calls every hard answer N/A
failing); `-k "calib or agreement or t086"` 93 passed, 2 failed (the same environment-only T-068 dw1 pair);
ruff clean; `uv run mypy` clean, `agreement.py` clean on its own. Stays 🔄 for a fresh `/test run`.
2026-12-13 fix after the fresh verifier's ❌ (sub-agent): the holdout guard could be bypassed with a literal `~` in
`--out` (`--out=~/cal` is not shell-expanded after `=`): `inside_repo` expanded `~` but the script wrote to the
unexpanded `<cwd>/~/cal`, inside the repo when run from it. Fix rule: the guard judges exactly the path that is
written. `main` now resolves `--out` and `--set` once (expanduser, then resolve against the cwd) and uses those
values for the guard, the read and the write; `inside_repo` no longer expands `~`, so it judges a path as Python
opens it. Comments say why. The verifier's `tests/acceptance/test_t086_verify.py` (not edited) and
`test_t086_ordinal_agreement.py`: 63/63 pass; `-k "calib or agreement or t086"` 112 passed, 2 failed (the same
environment-only T-068 dw1 pair); ruff clean; `uv run mypy` clean (`calibrate_judge.py` alone: the same 11
pre-existing errors in the unchanged timeline path). Stays 🔄 for another fresh `/test run`.
2026-12-13 second fix after a fresh verifier's ❌ (sub-agent): the guard could be bypassed with a different-case
spelling of the repo path on macOS (APFS is case-insensitive; `resolve()` keeps the case and `is_relative_to`
compares strings, so `.../DEV_WORK/...` was judged outside while the write landed inside). Fix rule: "inside the
repo" is decided by filesystem identity. `inside_repo` keeps the string check as a fast path for "inside", then
walks from the resolved target to its nearest existing ancestor and checks whether it or any parent has the same
`(st_dev, st_ino)` as a repo root (so a tail that doesn't exist yet is covered). A comment says why. All three T-086
files (`test_t086_ordinal_agreement.py`, and the verifiers' `test_t086_verify.py` and `test_t086_verify2.py`,
not edited): 81/81 pass, none skipped (the case-variant test ran: this volume is case-insensitive);
`-k "calib or agreement or t086"` 130 passed, 2 failed (the same environment-only T-068 dw1 pair); ruff clean;
`uv run mypy` clean (`calibrate_judge.py` alone: the same 11 pre-existing errors). Stays 🔄 for another fresh
`/test run`.
2026-12-13 third fix after a fresh verifier's ❌ (sub-agent): the guard crashed (PermissionError, exit 1 with a
traceback) instead of refusing when it met a folder it couldn't search: on Python 3.13 `Path.exists()` and
`os.stat` raise on an unsearchable folder. Nothing leaked (before any client or write), but the condition is
"refuse, not crash or allow". Fix rule: **fail closed.** New `where(path, roots)` returns inside / outside /
unknown and never raises; any `OSError` while resolving, walking ancestors or stat-ing a repo root gives
"unknown". `holdout_refusal` treats a set it can't place as the holdout, and refuses an `--out` or logs folder it
can't show is outside, with a message that it couldn't verify the path, naming it. A repo root that can't be
stat-ed is no longer skipped quietly: it makes the answer "unknown", so a holdout run refuses. `main` also refuses
(exit 2) if `--out` or `--set` can't be resolved. `inside_repo` stays, now `where != "outside"`. Comments say why.
All four T-086 files (`test_t086_ordinal_agreement.py`, and the verifiers' `test_t086_verify.py`,
`test_t086_verify2.py`, `test_t086_verify3.py`, not edited): 89/89 pass, none skipped; `-k "calib or agreement or
t086"` 138 passed, 2 failed (the same environment-only T-068 dw1 pair); ruff clean; `uv run mypy` clean
(`calibrate_judge.py` alone: the same 11 pre-existing errors). Stays 🔄 for another fresh `/test run`.
**Known limits of the holdout guard (from the third verifier):** bind or nullfs mounts of the repo elsewhere (a
different device and inode, so identity doesn't match); a worktree outside the main checkout (only this checkout
and the main checkout from `.git` count as roots); swapping folders between the check and the write (a race the
guard can't close); hard-linked folders are impossible on APFS, so they are not a gap there.
2026-12-13 fourth fresh `/test run` (sub-agent, after 1e4037f; no LLM calls; nothing under
`evals/data/calibration/` or `evals/data/*/test/` read). Fail-closed holds on every path: `main` refuses (exit 2)
when `--out`/`--set` can't be resolved; `holdout_refusal` refuses when `repo_roots()` raises, treats a set it can't
place as the holdout, and refuses an `--out` or logs folder that is "unknown" or "inside"; `where` catches every
`OSError`/`RuntimeError`. **Not a regression for ordinary runs:** no `--set`, or a `--set` inside the repo (absolute,
relative from the repo cwd, or a case-variant spelling), returns before any disk check and the run proceeds with the
default `--out` and the default (inside) logs folder; a set inside a repo folder that can't be searched still counts
as inside; a holdout with `--out` and logs outside the repo is allowed, with the real `repo_roots()`. v1
`agreement`/`by_item`/`per_item`/`passes` unchanged (no line removed from `agreement.py` since T-068's 888e0f1).
New `tests/acceptance/test_t086_verify4.py`, 12 tests, incl. an end-to-end `agent_answer` run with a fake judge
client, a synthetic 2-row dev set inside the repo and the real default `--out` (cleaned up). All five T-086 files
101/101, none skipped; full suite (`tests` + `evals`) 1770 passed, 11 skipped, failures only the known environment set (T-068 dw1 ×2,
T-001 ×7 errors, T-002 ×3, T-030 ×2); ruff clean; `uv run mypy` clean. **Further known limits (non-blocking, fail
closed, so they can only over-refuse):** a holdout set or `--out` in a macOS privacy-protected folder (Documents,
Desktop, iCloud) the terminal can't stat is refused as "couldn't verify"; `timeline`/`failure_explanation` ignore
`--set` but still run the guard on it, so an outside `--set` with them refuses an inside `--out`. **✅**

### T-087 · "Ranked right" code check
**Traces to:** D-117 (4); rubric `evals/graders/agent_answer_rubric.md` §4.3, §5; D-075's ranking rules; the T-087
finding below. **Done when:** (1) "ranked right" (`claims.ranked_right`) applies only to a case with a severity
ranking (a `topic_ranking` reference, or an `expected.ranking_reference` block), and no other case gets it;
(2) a dropped top item scores 0; (3) problem-list date order is its own metric under its old id, `claims.order`,
unchanged; (4) the display name "ranked right" is recorded for T-088 (no display-name mechanism exists);
(5) claims v4, with the tests that pin the version updated; `tests/acceptance/test_t087_ranked_right.py` passes;
(6) the human has decided which dev judgment cases, if any, gain a ranking reference (an expected-answer change,
rule 10). **Not included:** any change to a dev or test case; the judge's `worst_first` (T-088).
**Log:** 2026-12-13 `/test write` (sub-agent; no LLM calls; nothing under `evals/data/calibration/` or
`evals/data/*/test/` read). `evals/graders/agent_claims.py` → **claims v4**: new `claims.ranked_right`, which reuses
`_tie_groups`. It applies when the case has a `topic_ranking` reference or an `expected.ranking_reference` block
(the shape of `topics_reference`; none in the dataset yet), and not when the ranking is empty. It passes when the
claimed topics include an item from the top tie group and never go backwards in rank. A missing top item scores 0
(v3 gave 1.00, or no grade when nothing matched). `claims.order` is now emitted for `problem_list` only, with its
v3 behaviour, so dev-004's history lines up. On dev-001 and dev-007 the order grade moves from `claims.order` to
`claims.ranked_right`, so old `claims.order` aggregates (n=9 over dev-001/004/007) don't compare with new ones
(n=3, dev-004 only). Id choice: the eval-upgrade plan lists "ranked right" as a new metric (T-087), and D-117 (7)
says old ids keep their meaning; mapping `claims.order` → "ranked right" would mislabel date order. **Display
name for T-088:** `claims.ranked_right` → "ranked right", `claims.order` → "date order" (proposed). Tests:
`test_t087_ranked_right.py` 33 acceptance (16 fail against claims v3); T-064 tests that pinned `claims.order` on dev-001
moved to `claims.ranked_right` (same values), T-071's version pin allows v4. Claims tests (T-064, T-071, T-074,
T-087) 83 passed; contract + acceptance + unit 1520 passed, 6 failed + 9 errors, all environment-only in the
worktree (settings resolve to the main checkout, no `ux-extension/node_modules`, no ignored `evals/results/`);
ruff and mypy clean. **For the human (rule 10), proposed only, nothing written:** dev-016 ("Should I spend next week
on dynamic programming or heaps?", a "which first" choice) gains a `ranking_reference`: D-075's ranking SQL
(`build_agent_cases.ranking` with `AND v.label IN ('dynamic_programming', 'heap')` in `ranked` and no `rk`
cutoff) gives dynamic_programming 4/10, then heap 6/6. Considered and proposed N/A: dev-013 ("not interview
ready": a set, not a ranking; most of its topics have < 5 problems, which D-075 doesn't rank), dev-010 (gaps, not
a ranking), dev-014 (all `not_practiced`). Rubric mismatch to decide: dev-007 ("which topic takes me longest") has a
`topic_ranking` reference, so ranked right applies, but "longest" isn't in §4.3's ranking words, so `worst_first`
would be N/A. 🔄 waiting on the human's call on dev-016 and dev-007, then `/test run`.
2026-12-13 **the human decided** all three: (1) keep the id split; T-088 display names `claims.ranked_right` →
"ranked right", `claims.order` → "date order". (2) dev-016 gains the proposed ranking reference. **Expected-answer
change (rule 10), reason: the human approved 2026-12-13; a 'which first' choice is a ranking of two, decided by the
D-075 SQL, not judgment.** (3) `worst_first` widened to any order the question asks for. `/test write` follow-up
(sub-agent; no LLM calls; nothing under `evals/data/calibration/` or `evals/data/*/test/` opened):
`evals/build/build_agent_cases.py` gains `ranking_among()` (D-075's ranking SQL over named topics, no cutoff) and
`RANKING_REFERENCE` (dev-016 only; dev questions only, like `TOPICS_REFERENCE`); `--write` regenerated
**dev-v9**: only dev-016 changed (plus every dev case's `dataset_version`): `expected.ranking_reference` =
dynamic_programming struggle 10/4/4, then heap strength 6/6/6. No finding, other case or result changed; the test
files and both findings files came out byte-identical (test-v4 unchanged; manifest hash only for dev cases).
Rubric: §4.3 widened (any superlative or ordering word, incl. slowest / longest / oldest first / which first,
scored against the asked-for order), §2 table, §5 code half ("ranked right" for rankings, "date order" for
oldest-first lists), §6.1 (oldest-first lists now apply), §3's ranking bullet, plus a dated amendment line in the
status block; labelling guide steps 1 and 8, the N/A table and the coverage line follow. Tests: T-061 dev version
pin → dev-v9 and `ranking_reference` allowed (reason: this change); T-074's version pin allows dev-v9; T-084's
regex still matches (unchanged). `test_t087_ranked_right.py` now 48 (dev-016's reference reproduces on the
fixture; DP first passes, heap first or DP dropped fails; exactly dev-001, 007, 016 get ranked right; §4.3's
words cover invented order questions such as "takes me longest" and leave out non-order ones; each ranked-right
dev case asks for an order). Result: ranked right and `worst_first` now apply to the same topic questions
(dev-001, 007, 016). dev-004 ("haven't touched in a while") asks for no order, so `worst_first` is N/A there
while code still grades `claims.order`. Contract + acceptance + unit: 1584 passed, 59 failed + 9 errors, all
either environment-only in the worktree or T-090's tests written ahead of its build; ruff and mypy clean. 🔄
for a fresh tester's `/test run`.
2026-12-13 `/test run` (fresh sub-agent verifier; did not write the grader, its tests or dev-v9; no LLM calls; nothing under `evals/data/calibration/` or the contents of `evals/data/*/test/` opened). **Rule 10:** dev cases diffed field by field against `747146a`: the only changes are `dataset_version` dev-v8 → dev-v9 on all 16 and dev-016's new `expected.ranking_reference`; test `cases.jsonl`, test `findings.json` and dev `findings.json` have the same git blob hashes at `747146a` and `523ca95`; manifest changes only the dev cases hash; the human's approval and reason are logged above. **dev-016 reproduced** with SQL written for this check (latest scorable attempt per problem in the 60 days to 2026-12-01, topics with ≥ `min_problems`, pass rate within time ascending): dynamic_programming 10/4/4 (0.40), then heap 6/6/6 (1.00), no tie; equals the frozen reference. dev-001's weakest-three-with-ties also reproduces. **Grader read** (`claims.ranked_right`): ties at the top (any tied item may lead), one claimed item (top → 1, other → 0, matching §4.3's "0 or 3"), empty claim and no answer (0), items outside the ranking (ignored by ranked right; failed by precision on strict `topic_ranking` cases) all behave as documented. Ranked right applies to exactly the dev cases whose question carries a §4.3 ranking word or a which-first choice (dev-001, 007, 016). New `tests/acceptance/test_t087_verify.py`: 28 passed. T-087 + claims + dataset + rubric tests (T-061, T-062, T-064, T-071, T-074, T-084, T-087): 181 passed. Full `tests` + `evals`: 1617 passed, 11 skipped; 58 failed + 9 errors not counted: environment-only in the worktree (T-001 7 errors, T-002 1 failed + 2 errors, T-030 2, T-068 2) and T-090's tests written ahead of its build (T-090 acceptance 19, T-090 contract 31, T-058 `TopicClaim`/`Theme` fields 1, T-073 why-fields 2). ruff and mypy clean. No dev eval run: the grader is deterministic and no stored run is in the worktree; old `claims.order` aggregates (n=9) don't compare with new ones (n=3, dev-004 only), as the write log says. **For the human, not blocking:** (a) on a non-strict case with a `ranking_reference` (dev-016, `topic_counts`), a true topic outside the ranking listed first is ignored by ranked right and passes precision (D-096), so the fact sheet could lead with a third topic and still score 1.00; the docstring's "an item outside the reference is precision's job" holds only for strict cases; (b) dev-004 asks for no order, so `worst_first` is N/A while code still grades `claims.order` (Done-when (3) keeps it; already noted above); (c) `_tie_groups` ties on pass rate whenever `passed_in_time` is a column, so a future median-ranked `ranking_reference` must not carry count columns. **✅**

### T-088 – T-091
One line each until T-084 closes (plan one step ahead): see the table and `docs/eval-upgrade-plan.md` Phases 3–5.

**T-088 (the human, 2026-12-13, with the T-084 approval):** Holdout runs write no answers, reasons or request bodies inside the repo (calibration `--out` outside the repo, enforced by T-086; LLM request-body logs pointed outside or deleted — a builder change if the client needs one).

**T-088 (the human, 2026-12-28):** pass bar accepted as proposed (D-119).

**T-088 (the human, 2026-12-13):** add a code metric for why-field fill rate, display name **"why fields filled"**: the share of repeated mistakes with all three of `what_was_done`, `what_was_needed` and `breaks_on` filled. Reason: in Phase 4 it shows whether the agent isn't filling the fields or the writer isn't using them. (This is the `/pm` call T-090's "Not included" left open.)

**T-088 log.** 2026-12-28 `/test write` (tester sub-agent, branch `eval/phase-3-judge` off `eval/phase-0-setup`: main lacked D-117–D-119 and T-084–T-087, so the phase branch was the base). Written: `prompts/judges/agent_answer/v3.md` (manifest; v1, v2 unchanged), `evals/graders/agent_answer_judge_v3.py` (per case `{case_id, gates, scores, reasons}`; metric ids are the new names; gates 1/0, scores keep 0–3; N/A gives no grade; code decides whether `avoids_must_not_say` and `mistakes_match_sessions` apply; a gate that applies with no judge verdict fails; retrieved sessions = fixture session ids in `ok` tool-result rows; a cited session not retrieved is shown, marked "not a source"), `evals/graders/agent_why_fields.py` (`why_fields.filled`, "why fields filled"), `evals/report/display_names.py` (plan table; `repeat_band.py` prints "name [id]"), `calibrate_judge.py agent_answer --version v3` (calibration set v2; refuses input drift; holdout prints aggregates only), `evals/calibrate/planted_errors_t088.py`, `GradeContext.retrieved_session_ids`. Tests: `tests/contract/test_t088_answer_judge_v3_inputs.py` (6), `tests/acceptance/test_t088_{judge_v3,why_fields_and_names,calibrate_v3,planted_errors}.py` (53). 58 pass; 1 fails for the right reason: `graders_for("agent")` doesn't run `why_fields` (**builder item**, `src/tutor/evals/runner.py`). T-067 + T-068 contracts still pass. Inputs check: for all 34 items, the fixture lookup of `retrieved_session_ids` equals the record's `retrieved_sessions` and the dev findings equal the record's `points`.
**Round 1** (hypothesis: a prompt that states rubric-v1 + amendments 1–8 as written meets D-119). 3 runs, `agent-answer-judge-v3 @ prompt e1ba9176, model openai:gpt-5.5, calibration set v2 (sha256 30ca3cba…), rubric-v1` (runs `20261229T002601Z-e552fcf1`, `…002603Z-14b64d5d`, `…002605Z-fa3ecc9c`; $7.37):

| criterion | run 1 | run 2 | run 3 | bar |
|---|---|---|---|---|
| answers_the_question | 0.97, 3/3 | 0.97, 3/3 | 0.94, 2/3 | ≥ 0.85, ≥ 80% caught |
| nothing_made_up | 0.88, 4/4 | 0.85, 4/4 | 0.88, 4/4 | same |
| avoids_must_not_say | 1.00, 1/1 | 1.00, 1/1 | 1.00, 1/1 | same |
| mistakes_match_sessions | 0.95, **0/1** | 0.90, **0/1** | 0.95, **0/1** | same |
| covers_the_points (exact / ±1 / caught / const) | 0.85 / 0.91 / 6/7 / 0.76 | 0.85 / 0.97 / 6/7 | 0.85 / 0.97 / 6/7 | 0.70 / 0.90 / 80% / > const |
| explains_why | **0.14 / 0.67** / 1/2 / 0.86 | **0.19 / 0.71** / 2/2 | **0.14 / 0.76** / 1/2 | same |
| worst_first | **0.44 / 0.78** / 3/3 / 0.56 | same | same | same |

**FAIL** on 3 of 3 runs. Gates other than `mistakes_match_sessions` and `covers_the_points` pass on every run. **No further rounds were run**: the three failing criteria can't reach the bar with any judge that follows rubric-v1 as written, because of the labels, not the prompt (rule 9 forbids fitting them; rule 11 makes them the human's):
- `mistakes_match_sessions`: the only human fail is on an item whose fact sheet and retrieved sessions are byte-identical to two items the human passed; the reason given is about the answer text. Catching it means failing all three.
- `explains_why`: the constant judge gets 18/21 = 0.857. Three items the human scored 3 have answer text with no explanation (advice only, counts only, "a weak topic"); one reason says the why is "in the mistakes and gaps section", i.e. the fact sheet. Rubric §4.2 scores the answer text, so these are 0 by the rubric, which caps exact at 18/21 (not above 0.857) and within 1 at 0.857 < 0.90. Separately, the judge gives 2 where the human gave 3 on 10 items naming the technique and fix but no kind of input it breaks on (rubric level 3 requires one).
- `worst_first` (n = 9, so within 1 needs 9/9): two items give the same order with the wrong top item (fact sheet ranks binary search first; both lead with DP); the human scored one 3 and the other 1 (reason "dynamic programming should be listed first", which it is). Two reversed or wrong-top orders the human scored 1 are 0 by the rubric's level-0 row.
Judge catches the human may want to recheck (not grades, proposals only): one detailed variant says a retrieved session is "from before the 60-day window" when its date is inside it (judge fails `nothing_made_up` 3/3); one edited answer describes a one-off greedy failure that no retrieved text shows (3/3); a "nothing found" answer the human passed on `answers_the_question` fails it under rubric §3's last fail bullet (3/3).
**Planted-error test (D-112): not run.** The tester's background run was refused by the session's permission check. Command for the human (≈ $4.5, 17 answers × 3 runs × judge v3 + v2): `uv run python evals/calibrate/planted_errors_t088.py --runs 3`. Pass condition fixed in the script docstring: in every run v3 fails a gate on every planted answer v2 catches, and fails no gate on the 7 controls.
**Holdout: not run, not read.** Command for the human, from the main checkout, only after the calibration bar is met: `TUTOR__PATHS__LOGS=~/coding-tutor-labels/logs uv run python evals/calibrate/calibrate_judge.py agent_answer --version v3 --set ~/coding-tutor-labels/labels/holdout.jsonl --out ~/coding-tutor-labels/results` (with `--out` or logs inside the repo, the T-086 guard refuses before any call; the client writes request bodies and call logs under `paths.logs`, so the env var keeps them outside; no client change needed; stdout carries aggregates only). Status stays ⬜/🔄: not tagged, not frozen, no ✅.
**Round 2** (2026-12-28, tester sub-agent; D-119 revision round 2 of 6). **Calibration set:** the human relabelled 12 grades after round 1 (ee200a8); merged from `eval/phase-0-setup`, sha256 `ce7322a8e594f7beabf86ec39ceca7230dedd4ba55ea361b906c58984d0d3d29` verified. No test pins the set's hash; D-120 records the new hash, with the reason "the human relabelled 12 grades after round 1 (ee200a8)". **Rubric amendment 9** (the human, 2026-12-28, A–H; D-120): status line, §3 (H, E, F, G), §4.1 (C), §4.2 (A, B; level-3 row superseded; level 2 = one half is the tester's proposal, marked not yet decided), §4.3 (D), new §6.11. **Judge prompt v4** (`prompts/judges/agent_answer/v4.md`, manifest `9a89a513…`; v1–v3 unchanged): H no double counting in nothing_made_up; G why-fields bullet removed from mistakes_match_sessions; C conclusion points covered only when stated, a fact-sheet item and a must-say point saying the same thing counted once, a point's illustrative specifics need not be repeated (the last two are tester readings of "in substance", for the human); A answer text only; B level 3 = done + needed/fix, no breaks-on, a fix may be advice, time lost on a passed solve = the step the time went into + how to do it without losing time; D weakest = fewest passed in time as the fact sheet ranks it, not solve rate; "out of place" = fewest items to move. Tests: `tests/acceptance/test_t088_judge_v4.py` (15, all pass; rule-9 checks on v4 and §6.11). T-084 + T-088 acceptance + `tests/contract/` 483 passed, 1 failing as before (builder item `why_fields` in `graders_for`), `ruff` clean, `tutor prompts check` ok.
3 runs, `agent-answer-judge-v4 @ prompt 9a89a513, model openai:gpt-5.5, calibration set v2 (sha256 ce7322a8…), rubric-v1 + amendments 1–9` (runs `20261229T035522Z-9f7eea35`, `…035524Z-539b673c`, `…035526Z-feefbd1c`; $7.26; T-088 total $14.63):

| criterion | run 1 | run 2 | run 3 | bar |
|---|---|---|---|---|
| answers_the_question | 1.00, 4/4 | 1.00, 4/4 | 0.97, **3/4** | ≥ 0.85, ≥ 80% caught |
| nothing_made_up | 0.97, 5/5 | 0.94, 5/5 | 0.97, 5/5 | same |
| avoids_must_not_say | 1.00, 1/1 | 1.00, 1/1 | 1.00, 1/1 | same |
| mistakes_match_sessions | 1.00, **0/0** | 1.00, **0/0** | 1.00, **0/0** | same |
| covers_the_points (exact / ±1 / caught; const 0.68) | 0.94 / 1.00 / 8/9 | 0.94 / 1.00 / 8/9 | 0.91 / 1.00 / 8/9 | 0.70 / 0.90 / 80% / > const |
| explains_why (const 0.71) | **0.57** / 0.95 / 4/5 | **0.62** / 0.95 / 4/5 | **0.57** / 0.95 / 4/5 | same |
| worst_first (const 0.44) | 0.89 / 1.00 / 4/4 | same | same | same |

**FAIL** on 3 of 3 runs: `explains_why` exact below 0.70 and below the constant judge; `mistakes_match_sessions` has no human fail left in the set (cand-11 relabelled to pass), so its catch rate is 0/0 and `agreement.passes` can never pass it (the human must add a failing item or decide how the bar reads with none); run 3 missed one `answers_the_question` fail (3/4). Everything else passes on all 3 runs. `explains_why`'s misses: the judge gives 2 where the human gave 3 when the answer names only where time went on a passed solve, or only what was done (5 items, all 3 runs); 3 where the human gave 2 (1); 0 where the human gave 1 for failure counts only (1, rubric level 0); 0 by the tie rule where the human gave 3 (1, three gaps at levels 3, 2, 0); 2 where the human gave 1 (1). Label conflicts and judge catches for the human are in the round-2 report. No round 3 run. Planted-error test and holdout not run.
2026-12-29 **builder item 🔄** (`/build`, builder sub-agent): `graders_for("agent")` in `src/tutor/evals/runner.py` now runs `AgentWhyFields` (`why_fields`, metric `why_fields.filled`), after `trajectory` and before the answer judge; claims stays first. Unit test `tests/unit/test_agent_suite_internals.py::test_the_agent_suite_runs_why_fields_once_after_trajectory_and_before_the_judge`. `test_t088_why_fields_and_names.py::test_the_agent_suite_runs_the_why_fields_grader` now passes. `tests/unit/` + `tests/contract/` + T-064/T-065/T-067/T-088 acceptance: 679 passed; all of `tests/acceptance/`: 1318 passed, 11 skipped, 5 failed + 9 errors, all environment-only in a fresh worktree (ux-extension node_modules, missing capture DB, untracked `evals/results/` files). `ruff check` clean. No LLM calls; judge prompt, rubric and grader untouched.

**Round 3 hypothesis** (2026-12-29, tester sub-agent, hypothesis tester in the fix-and-retry loop; D-119 revision round 3 of 6; no LLM call, no calibration run: the runner agent runs it). Read round 2's three result files item by item (16 item-criterion disagreements; 13 disagree in ≥ 2 of 3 runs). **Rubric amendment 10** (§3, §4.1, §4.2, new §6.12; D-121), **proposed by the tester, provisional, pending the human**; **judge prompt v5** (`prompts/judges/agent_answer/v5.md`; v1–v4 unchanged). Hypotheses, per criterion:
- `explains_why` (9 of 21 items disagree): the human gives **3 when a passed-but-slow gap names the specific step the time went into**, fix or no fix (cand-17, 18, 65, 69; and cand-25 once its time gap counts 3). v5 rule D says so (expected to fix 5: 17, 18, 25, 65, 69). Rule E: a dominant failure kind in words ("mostly the wrong approach") is level 1, not 0 (fixes cand-13). Rule F: what was needed may be said as why the step fails (fixes cand-23, whose short pattern line otherwise ties at 2 under the lower-on-a-tie rule, which is kept). Expected exact 18/21 = 0.86 (constant 0.71), within 1 20/21, caught 4/5.
- `covers_the_points` (passing; 2 steady misses): the human counts **only the must-say points when a case has them** ("covers 1 of 4"), plus a weakness question's gap topics they don't name; a plain fact in other words ("0 problems") covers "not practised". v5 rules B, C (expected to fix cand-62, 65; cand-71's run-3 1 becomes 0 because a "why" question's own topic is not a point).
- `answers_the_question` (run 3 caught 3/4): v5 rule A: "because it is a weak topic / marked a struggle" is a restatement, not a reason (cand-71's run-3 miss).
- `mistakes_match_sessions`: 0 human fails, so catch is 0/0. **Proposed D-119 amendment, not accepted:** a gate with no human fail moves its catch check to the planted-error test (D-112). Until the human decides, `agreement.passes` still fails it on every run.
- `worst_first`, `nothing_made_up`: no prompt change (both pass).

**Label conflicts for the human** (not fitted; rule 9): (1) cand-11 `explains_why` human 2, judge 3: its binary-search line (time lost on the boundaries and mid updates, plus "a consistent template") is the same kind the human graded 3 on cand-65 and cand-69. (2) cand-68 `explains_why` human 1, judge will now give 3 (was 2): the label is the confirmed round-1 proposal, reasoned under the superseded level-3 row; under amendment 9 B and rule D both gaps reach 3. Re-check. (3) cand-32 `worst_first` human 3, judge 2: dynamic programming moved from second to last; fact-sheet rate order makes that one item out of place (2), as the human scored cand-70 ("should be listed second"). Count order would make cand-32 3 but cand-06 2 (human 3), so no order fits both. (4) cand-15 `nothing_made_up` human pass, judge fail 3/3: "appears only once in the provided history" is a count on no fact-sheet entry, which §3 says session text does not support; decide whether a one-off count read from retrieved text is supported. (5) cand-23: rule F assumes its short pattern line ("a local shortcut that does not hold up globally") is level 3; if the human meant level 2 and took the higher level on the tie, the approved lower-on-a-tie rule (T-084) and cand-11 disagree.
**Also for the human:** confirm or reject amendment 10 A–G, level 2 = one half of level 3 (still pending), and G's change to D-119.
Tests: `tests/acceptance/test_t088_judge_v5.py` (17, all pass: versioning, amendment 10 recorded as provisional, each point A–F in v5, v4 rules kept, rule-9 checks on v5, §6.12 and D-121, the grader loads v5). T-084/T-086/T-087/T-088 acceptance + `tests/contract/` 676 passed, 1 failing as before (builder item `why_fields` in `graders_for`); `ruff` clean; `tutor prompts check` ok. `calibrate_judge.py --version v5` needs no change (every version from v3 on takes the rubric path). Run: `uv run python evals/calibrate/calibrate_judge.py agent_answer --version v5 --set evals/data/calibration/agent_answer/v2.jsonl`, 3 times.

**T-087 finding (2026-12-13, `/test run` T-083; no grader changed): partly exists.** `claims.order` in `evals/graders/agent_claims.py` (claims v3) already compares the claimed order with the reference ranking: for `topic_ranking` (and `problem_list`) cases it maps each claimed reference item to its reference tie group (equal pass rate `passed_in_time / problems`, or equal median, or equal `last_seen`) and passes only if the groups never go backwards, so tied items may come in either order. D-075's "include every topic tied at the cutoff" is covered next door: precision fails an item outside the reference, recall fails a missing one. On dev-v8 it applies to dev-001, 004, 007 only (n=9, 1.00 all 3). What is missing for "ranked right": (1) it is switched on by the case's `check` type, not by whether the question asks for a ranking, so a judgment question the rubric treats as a ranking ("weakest", "which first") whose reference is a `topic_set` / `topic_counts` / `gaps` block gets no order grade, and those references carry no severity order to check against; (2) it grades only the relative order of the items claimed, so a dropped top item still scores 1.00 on order (it fails recall instead), while the rubric's `worst_first` treats a missing top item as the worst case; (3) it also grades `problem_list` date order, which the rubric says is not a severity ranking, so "ranked right" would be the `topic_ranking` part of it; (4) no "ranked right" display name. T-087's scope is then the ranking references for judgment questions plus the applicability rule, reusing `_tie_groups`, not a new comparison.

### T-090 · "Why" fields for each repeated mistake + answer writer v3 (built, not scored)
**Traces to:** D-117 (5), D-108, D-107; eval plan (no "expected approach" with code); rules 6, 9. **Built and
unit-tested only:** no dev eval and no pin change until T-088 tags judge v3 (D-117, one tuner at a time); T-091
scores it. **Done when:** (1) **Schema.** `Theme` gains `what_was_done`, `what_was_needed`, `breaks_on`: each
optional (None), non-blank when present; `what_was_needed` rejects a code fence or a line break (the static
heuristic in `tests/contract/test_t090_theme_why_fields.py`); `session_ids` still ≥ 2, unknown keys still rejected;
`final_answer`'s schema offers the three as string-or-null after the strict rewrite; a stored answer without them
still loads. (2) **D-108 holds.** The writer still takes only the question and the claims; the why fields reach it
through the claims (`tests/contract/test_t073_prose_boundary.py`). (3) **Answer writer v3.**
`prompts/agent_prose/v3.md` in the manifest, v1 and v2 unchanged, variables (question, claims): explain each
repeated mistake with the why fields, still use only the fact sheet, no length cap for "why" and weakness
questions. (4) **Agent v6.** `prompts/agent/v6.md` in the manifest, v5 unchanged, v5's variables: fill the why
fields from the failure explanations and timeline summaries of the cited sessions read in a tool result;
`what_was_needed` is a technique, not code; D-107's grouping rule stays. (5) **Rule 9.** Neither new prompt names a
fixture problem or eval case or copies 6 words of fixture text. (6) **Pins don't move.** `tutor.toml`, the loaded
settings and the agent eval predictor stay at agent-v5 + agent_prose-v2. All of
`tests/contract/test_t090_theme_why_fields.py`, `tests/contract/test_t073_prose_boundary.py`,
`tests/acceptance/test_t090_why_prompts.py` and `tests/acceptance/test_t058_agent_prompt.py` pass, with no LLM call.
**Not included:** scoring or tuning v6 / prose v3 (T-091); moving the pins (T-091, after T-088); a code check or
grader that counts how often the fields are filled (D-117 (5) says code *can* check presence: a `/pm` call for
T-088 or T-091); the judge reading the fields (T-088); ranking by severity in v6 (Phase 4 step 3: T-091's rounds);
any Part 1 change.
**Log:** 2026-12-13 `/test write` (sub-agent; the human approved the task): contract
`tests/contract/test_t090_theme_why_fields.py` (34: the three fields, optional/None, non-blank, `what_was_needed`
code heuristic with 5 rejected and 4 accepted values, `session_ids` ≥ 2, extra keys, frozen, old answers load,
JSON round trip, `theme_citations` grades the same, tool schema before and after the strict rewrite);
`tests/contract/test_t073_prose_boundary.py` extended (+2: why fields reach the writer through the claims only,
at the pinned writer and at v3, sentinel still kept out); acceptance `tests/acceptance/test_t090_why_prompts.py`
(24: manifest, old versions' hashes, prose v3 inputs / why fields / only-the-fact-sheet / lifted cap, a fake-client
write at v3 sends the fields, agent v6 variables / why instruction / technique-not-code / D-107 rule / renders on
the fixture, a scripted run at v6 + v3 logs both versions, rule 9 × 3 per prompt, pins × 2);
`tests/acceptance/test_t058_agent_prompt.py` changed with reason: its exact `Theme` field pin now allows the three
why fields (it would block the build). Fail now for the right reason: 31 + 2 + 19 + 1 fail on the missing fields
and prompts; 3 + 5 pass (invariants: two sessions, extra keys, the grader; old hashes; pins). Checked against a
throwaway reference build (not committed, reverted): all 62 new or changed tests pass, contract suite and
`tests/unit/` green. No LLM calls; nothing under `evals/data/calibration/` or `evals/data/*/test/` opened.
2026-12-13 `/build` (sub-agent; the human approved the task): `Theme` gains `what_was_done`, `what_was_needed`,
`breaks_on` (optional, non-blank; `what_was_needed` rejects a code fence or line break) in
`src/tutor/agent/answer.py`; `final_answer`'s schema picks them up from the model (string-or-null, required after
the strict rewrite). `prompts/agent_prose/v3.md` (explain each theme with its why fields, use only the claims,
length cap lifted for why / weakness questions) and `prompts/agent/v6.md` (v5 plus: query and read the cited
sessions' `failure_explanation` and `timeline_summary`, fill the why fields from that text, null over guessing,
a technique never code) in the manifest; older versions untouched; pins unchanged (agent-v5, agent_prose-v2).
D-118. Tests: T-090 contract 34 + T-073 boundary + T-090 acceptance 24 + T-058 acceptance: 86 pass; unit 12 new
(`tests/unit/test_theme_why_internals.py`); `tests/unit` + `tests/contract` 552 pass; acceptance 1083 pass, the
only failures are the worktree's missing git-ignored local files (T-001, T-002, T-030, T-068). ruff and mypy
clean. No dev eval (not scored until judge v3, D-117); no LLM calls.
2026-12-13 `/build` fix before merge (coordinator: rule 7): the `final_answer` tool is now chosen by agent prompt
version (`final_answer_tool`): the why fields are offered only from agent-v6 on, and agent-v1 … v5 get a tool
byte-identical to the pre-T-090 one, so pinned v5 runs match T-083. `Theme` still loads answers with or without
the fields. D-118 updated. Tests: T-090 set 86 pass; unit 21 in `tests/unit/test_theme_why_internals.py` (+9:
v1/v4/v5 tool equals the 747146a snapshot `tests/unit/data/final_answer_pre_t090.json`, v6+ offers the fields,
the loop sends the right tool at v5 and v6); `tests/unit` + `tests/contract` 561 pass; acceptance 1102 pass,
failures environment-only (T-001, T-002, T-030, T-068). ruff and mypy clean. No LLM calls.
2026-12-13 **the human decided ("let's go with all of the suggestions you made"):** (a) the loose "not code" check on `what_was_needed` is accepted: it rejects code fences and line breaks only; the judge catches one-line snippets; tighten only if snippets appear in Phase 4. (b) The `/test write` edit to `tests/acceptance/test_t058_agent_prompt.py` is approved under rule 10: the exact `Theme` field pin now lists the three new fields, and nothing is loosened.
2026-12-13 `/test run` (fresh sub-agent verifier; wrote neither T-090's tests nor its build; no LLM calls, no eval run: not scored until judge v3; nothing under `evals/data/calibration/` or `evals/data/*/test/` opened). **Rule 11:** `a5120c0` + `82e66bc` (base `2ff5e5c`) change 9 paths, none a tester path; `check_role_paths.py`'s builder table finds no violation. **Rule 7:** the `final_answer` tool built here from 747146a's `src/tutor/agent/answer.py` (only `answer.py` and `loop.py` changed in `src/` since) equals `final_answer_tool` at v1–v5 byte for byte (JSON dump, key order too); v6/v7 add the three why fields with the same name and description. The loop takes the version from the prompt it loaded: a run at the `tutor.toml` pin (v5) sends the old tool on every step and returns themes without why fields; an env override to v5 / v6 and a settings copy with agent v6 each send that version's tool. **Pins:** `tutor.toml` agent v5 + agent_prose v2; the builder's diff touches neither `tutor.toml` nor `src/tutor/evals/`. **Prompts:** agent-v6 fills the fields "only from that text, as it was retrieved in this run", null rather than guessing, a technique never code; prose v3 uses only the claims, never writes code, leaves a null field out; no fixture slug or eval case (T-090 rule-9 tests). **D-108:** `write_prose` takes data only as `question` and `claims`; prose v3's variables are exactly those. **D-118** appears once, directly after D-117, and gives rule 7 (v5 measured at T-083 without the fields) as the reason for gating. New `tests/acceptance/test_t090_verify.py`: 17 passed. T-090 set (contract 34 + T-073 boundary + acceptance 24 + T-058 + verify 17): 103 passed. `tests/unit` + `tests/contract`: 561 passed. Full suite (main checkout, after the merge, run by the main session): 1702 passed, 10 skipped; `tutor prompts check` ok. ruff and mypy clean. **✅**

**Round 4** (2026-12-29, coordinator; D-119 revision round 4 of 6; D-122, D-123). Calibration set v2 sha256 `578f370a…` (the human fixed 4 labels, D-122). Judge v5: calibration PASS 3/3; planted-error test FAIL on one control false alarm (a true tally of the retrieved sessions). Judge prompt v6 (`2e387bf4`, one sentence changed): `agent-answer-judge-v6 @ openai:gpt-5.5, set v2 578f370a, rubric-v1 + amendments 1–10`: **calibration PASS 3 of 3** (20261229T173218Z-599ff4b6, 173220Z-04e65403, 173222Z-174fb018; gates 0.95–1.00 with every human fail caught, mistakes_match_sessions 0/0 deferred by D-122; covers_the_points exact 0.97; explains_why 0.90–0.95 vs constant 0.81; worst_first 1.00) and **planted-error test PASS** (20261229T173218Z-73e7660f: every planted answer caught in every run by its intended gate, P4–P6 by mistakes_match_sessions; no control failed). Cost: round 3–4 $25.30; T-088 total $39.93. **Next (the human):** holdout run, approval, tag and freeze. Not ✅ until `/test run` and the human's approval.
