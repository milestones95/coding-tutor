# Eval upgrade plan: deeper answers, a judge that rewards them

**Status:** draft for Miles to review. Not yet in scope: it goes through `/pm idea` first (rule 12). It changes
the eval plan's answer-judge row, so it needs a decision that supersedes parts of D-101, D-103 and D-109.

Work through it **one phase at a time**, and stop at the end of each phase so Miles can review it.

---

## What changed from the first draft, and why

The first draft assumed a judge that compares answers to a reference answer. The repo's judge works
differently, and that changes the fix.

| First draft | This plan | Why |
|---|---|---|
| "The judge compares to a reference, so extra correct info fails" | The penalty comes from the **prose rule** (D-103), plus a pipeline that can't carry detail | See *Diagnosis* below |
| Fix only the judge, then tune the agent prompt | Fix the judge **and** the fact sheet and answer writer. Prompt tuning alone can't add depth | The prose writer only sees the claims, and a theme is "one short phrase" |
| New `evals/judge/` folder; move judge files there | Keep `evals/graders/` and `prompts/judges/` | Rule 11 already names these paths, and moving them breaks the manifest and contract tests for nothing |
| Build `compare_to_labels` | Extend `evals/calibrate/` (`calibrate_judge.py`, `agreement.py`) to handle ordinal scores | It already exists and already applies D-102's bar: agreement plus catching misses |
| `EVAL_MAP.md`, `BASELINE.md`, `evals/results/baseline-*.json` | Baselines go in `docs/tracker.md`; runs stay in `evals/results/index.jsonl` | "Where things live": the tracker holds all baselines |
| judge-tuner and agent-prompt-tuner subagents, guard hook | `tester` and `builder` subagents that run the existing `/test` and `/build` commands, plus a path check after each one instead of a hook | Rule 11 already splits these roles. A subagent that runs the command keeps its tracker rules, while a new role would duplicate them |
| ±1 agreement on a 1–5 scale | A 0–3 anchored scale, exact agreement plus a "catches low scores" bar | On a 5-point scale, a judge that always says 3 lands within ±1 most of the time |
| "Accuracy: any drop is rejected" | A correctness **gate**, plus the planted-error test (D-112) | A single noisy run can "drop", and a lenient judge can hold accuracy steady while letting falsehoods through |
| Holdout outside the repo | Keep it, and keep it separate from the sealed agent test split | They guard different things: the holdout catches judge overfit, the test split catches agent overfit |

---

## Names used in this plan

The old names come from the code and the decisions so far. They stay in historical records and file
paths, so old results still line up. Everything new in M10 uses the new names, and the eval report prints
the new names for the old metrics too (T-088).

**Things in an answer**

| New name | Old name | What it is |
|---|---|---|
| **answer text** | prose | The paragraph the person reads |
| **answer writer** | prose writer, `agent_prose` | The model call that turns the fact sheet into the answer text (D-108) |
| **fact sheet** | claims, claims block | The structured facts the agent hands in: topics, counts, verdicts, repeated mistakes, time window |
| **repeated mistake** | theme | One specific mistake that shows up in 2 or more failed sessions, with those sessions cited |
| **must-say points** | expected findings | Conclusions a good answer to this question has to reach |
| **must-not-say points** | forbidden findings | Wrong conclusions the answer must not reach, such as calling a one-off mistake recurring |

**Pass/fail checks (the judge; any fail fails the answer)**

| New name | Replaces | Passes when |
|---|---|---|
| `answers_the_question` | — (new) | The answer gives the conclusion asked for |
| `nothing_made_up` | `answer_judge.prose` | Every statement is backed by the fact sheet or by session text the agent retrieved |
| `avoids_must_not_say` | forbidden half of `answer_judge.findings` | No must-not-say point is said or implied |
| `mistakes_match_sessions` | `answer_judge.themes` | Every cited session really shows the repeated mistake it's cited under |

**Scores, 0–3 (the judge)**

| New name | Old draft name | Measures |
|---|---|---|
| `covers_the_points` | coverage | How many must-say points and claimed weaknesses the answer text passes on |
| `explains_why` | depth | How specifically it says what went wrong and why |
| `worst_first` | priority | Whether weaknesses come in order of severity (ranking questions only) |

**Code checks (no model)**

| Display name | Metric id (unchanged) | Checks |
|---|---|---|
| facts correct | `claims.precision` | Every fact on the fact sheet is true in the database |
| weaknesses found | `claims.recall`, `claims.topic_recall` | The fact sheet includes every weakness the reference query finds |
| ranked right | (new, T-087) | The fact sheet's order matches the reference ranking |
| numbers traced | `grounding` | Every number in the answer text appears in a query result |
| time window right | `lookback` | The answer used the window the question asked for |
| mistakes cite enough sessions | `theme_citations` | Each repeated mistake cites at least 2 real failed sessions |
| tool use sound | `trajectory` | Queried before answering, recovered from errors, no repeated queries |

---

## Diagnosis: why answers come out shallow

These come from reading the current code and prompts, not from guesses:

1. **There's nowhere to put a "why".** `Theme` in `src/tutor/agent/answer.py` is a short phrase plus
   `session_ids`. `prompts/agent/v5.md` says "A theme is one short phrase". The claims block has no field for
   what the code did, what it should have done, or which input broke it.
2. **The prose writer can't see the detail.** Since D-108, `prompts/agent_prose/v2.md` writes the prose from
   the claims alone: "Use only the claims", "Keep it short: a few sentences". Even when the agent has read a
   rich failure explanation, it can't pass it on.
3. **The judge penalises detail it isn't shown.** `prompts/judges/agent_answer/v2.md`, prose rule: "detail
   about a session that no theme cites" is unsupported, "even if it may well be true". The judge only sees
   the cited sessions' texts. So a true detail from a session the agent queried but didn't cite fails. The
   tracker records this exact failure on dev-009 and dev-010 ("uncited one-off detail in prose").
4. **The data can carry depth.** The fixture's failure explanations average about 20 words and are specific.
   For example, coin-change#1: "always took the largest coin that fit, so amounts that need a mix of smaller
   coins came out wrong". The depth is lost in steps 1–3, not missing from the source.
5. **Findings are all-or-nothing** (D-101). Each check is binary, so nothing rewards a deeper answer over an
   answer that's just correct.

**Things to keep.** D-109 and D-111 were Miles's calls: "if it leaves out details that do not make the answer
incorrect, it should still pass" and "i don't want to make the evals too lenient". The new design keeps
strictness about **truth**: every statement must be supported. It changes only what counts as *support* and
adds *graded credit* for depth. It doesn't loosen the falsehood checks.

---

## Ground rules (every phase)

1. **Miles owns ground truth** (rule 11). Agents never create or change labels, hand grades, expected
   findings, or the rubric's anchor examples. They propose them in a report, and Miles decides. This
   includes `evals/data/calibration/` and the holdout.
2. **Judge and agent are tuned by different roles.** The judge is changed only through `/test write`, and the
   agent, claims schema and prose writer only through `/build`. The builder never reads the judge prompt's
   calibration labels or the sealed splits (rule 2).
3. **One tuner at a time.** *Building* can overlap. *Tuning against a score* cannot. Agent code can be
   written while the judge is being calibrated (track B below), but no agent change is accepted on an eval
   score until judge v3 is tagged. The judge doesn't change during Phase 4. If it has to, Phase 4 stops and
   restarts from a new baseline.
4. **Every number names its versions** (rule 7): agent, prose, judge, model, dataset, fixture.
5. **LLM judges are noisy.** Every comparison uses 3 or more runs per configuration and reports the mean and
   spread. A "change" counts only when it's larger than the spread.
6. **Fix rules, not cases** (rule 9). Rubric anchors and prompt fixes are general. They never quote a dev or
   calibration case.
7. **Branch per phase** (`eval/phase-N-…`). Commit per task as usual, and merge to main only with Miles's
   approval. Stage explicit paths, never a directory.

---

## Running with subagents

The goal is to go faster without breaking rule 11: no agent writes the tests that judge it or marks its own
work done. The main session orchestrates. Subagents do the work in the role they're given.

### The agents

| File | Runs | Writes only | Never |
|---|---|---|---|
| `.claude/agents/tester.md` | `/test write T-0nn` or `/test run` for the one task it's given | Rule 11's tester paths: `tests/contract/`, `tests/acceptance/`, `evals/data/` (not labels), `evals/graders/`, `evals/fixtures/`, `evals/generate/`, `evals/calibrate/`, `prompts/judges/`, `prompts/generators/`, plus its tracker entry | Application code, inference prompts, hand labels, `/test run milestone` without Miles's OK in this session |
| `.claude/agents/builder.md` | `/build` for the one task it's given | `src/`, `tests/unit/`, `prompts/` except `judges/` and `generators/`, plus its tracker entry | Tester paths, `evals/data/calibration/`, `evals/data/*/test/`, setting ✅ |

Each agent file has two jobs: say "read `CLAUDE.md` and `.claude/commands/<role>.md`, and follow them for
task T-0nn", and state the path limits above. The commands stay the single source of the workflow.
Subagents don't get the PM role: scope decisions stay in the main session with Miles.

### Keeping the roles honest (instead of a hook)

The rules live in the prompts, so the main session checks each subagent's output before accepting it:

1. **Path check.** A small script, `scripts/check_role_paths.py <role> <base-ref>`, compares
   `git diff --name-only` with the role's allowed paths and fails on anything outside them. This includes
   any change under `evals/data/calibration/` by either role, since labels are Miles's. The main session runs
   it after every subagent. A failure means the work is discarded, not fixed by hand.
2. **Different instances.** The tester that runs `/test run` on a task is never the builder instance that
   built it. It's a fresh subagent that never saw the build.
3. **Sealed data.** No subagent prompt includes the holdout location, and the builder's prompt forbids
   `evals/data/*/test/`. Today that's prompt-level only. If a path check ever shows a breach, add the hook
   then.
4. **Human gates don't move.** A subagent stops at the same points the phases stop. It proposes labels,
   grades or rubric wording in its report, and Miles decides. The main session relays the report and
   doesn't pass a phase gate on Miles's behalf.

### Isolation

Each subagent that writes files runs with `isolation: "worktree"`, on its own branch off the phase branch. The
main session runs the path check, then merges into the phase branch. Two subagents never edit the same file
at the same time. The tracker is the one shared file, so each subagent writes only its own task's entry, and
the main session resolves tracker merges.

### What runs in parallel

```
Phase 0  main: /pm idea + decision ──────────────► Miles approves
         background: before-baseline (3 runs)
Phase 1  tester A: rubric spec + labelling guide ─► Miles approves
Phase 2  Miles labels ─────────────────────────────────────────┐
         tester B: agreement.py ordinal metrics (no labels needed)  │
         builder C (track B): fact-sheet why fields + answer writer v3 + unit tests  │  ← built, not tuned
Phase 3  tester D: judge v3 vs. labels ◄─────────────────────────────┘
         calibration runs ×3 in parallel → Miles runs holdout → tag judge v3
Phase 4  builder E: one change per round; each round's 3 dev runs + Part 1 regression run in parallel
         tester F (fresh): /test run per task
```

- **Track B** (builder C) is the main speed-up. The fact-sheet and answer-writer changes in Phase 4 steps 1–2
  don't need the judge to *build*. They only need it to *score*. Built early, they also supply deeper
  candidate answers for Miles to label, which fills in the top of the `explains_why` scale.
- **Tuning stays sequential.** Phase 4 is one change per round, judged against the frozen judge. Parallel
  runs make each round faster. They don't let two changes be judged at once.
- **Eval runs fan out.** The 3 repeats of any measurement, and the Part 1 regression check, run as
  concurrent background jobs. Watch cost: a calibration run was about $0.65–0.80 at judge v2 (T-068), and the
  agent dev suite costs more.

---

## Phase 0 — Scope it (PM + main session)

Goal: the change is in scope and written down before anything gets built.

1. `/pm idea "rubric answer judge + deeper answers"`. The result is a scope decision and tasks in the tracker.
2. A decision in `docs/decisions.md` (Miles's call) that covers four things:
   - **What counts as support (supersedes D-103's sources).** A statement is supported if it follows from
     the claims, **or** from any session text the agent actually retrieved in a tool result during the run.
     The cited sessions are no longer the only source. Unsupported statements still fail the answer.
   - **Extra correct detail never lowers a score.** This means adding detail, not swapping a required
     conclusion for a different one.
   - **Graded criteria** (see Phase 1) on top of the pass/fail gates.
   - **Which eval-plan rows change.** In `docs/eval-plan.md`: the answer-judge row, and "Theme" in
     definitions.
3. **Set up the subagents** (see *Running with subagents*). Add `.claude/agents/tester.md` and
   `.claude/agents/builder.md`, plus the path check. Do a dry run of each: one task-free invocation that
   tries a write outside the role's paths. Confirm the path check flags it, and record the result in the
   tracker.
4. **Record the before numbers.** Run the agent dev suite 3 times at the current versions (agent-v5,
   agent_prose-v2, agent-answer-judge-v2) and put them in the tracker's baseline table. These are the
   numbers the new judge's numbers will *not* be directly comparable to. Record them anyway so the change of
   scale is visible.

**Stop.** Miles approves the decision before Phase 1.

---

## Phase 1 — Write the rubric (`/test write`, Miles approves)

Goal: `docs/` or `prompts/judges/agent_answer/` gets a rubric spec that Miles signs off.

**Gates (pass/fail; a failed gate fails the answer, whatever the scores):**

| Gate | Passes when | Replaces |
|---|---|---|
| `answers_the_question` | The answer gives the conclusion the question asks for. Naming **one** real weakness out of several passes. Missing the others costs coverage, not the gate | — (new; D-109 (1)) |
| `nothing_made_up` | Every statement about the data is backed by the fact sheet or by session text the agent retrieved | `answer_judge.prose` (D-103) |
| `avoids_must_not_say` | No must-not-say point is said or implied, including through a repeated mistake | forbidden half of `answer_judge.findings` |
| `mistakes_match_sessions` | Each repeated mistake is one specific mistake that every cited session shows | `answer_judge.themes` (same rule) |

Code checks stay as they are: claims, grounding, lookback, theme citations and trajectory.

**Scored criteria (0–3, anchored):**

| Criterion | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| **`covers_the_points`** — must-say points present | none | some | most | all |
| **`explains_why`** — why, for each weakness | label only ("wrong approach", "too slow") | names the topic-level pattern | names the concrete technique used and what it should have been | technique, plus the kind of input it breaks on, tied to the sessions |
| **`worst_first`** — order by severity *(N/A unless the question asks for a ranking or "weakest")* | wrong order or a top item missing | top item right, rest wrong | mostly right | right, ties included |

`explains_why` counts only for statements that pass `nothing_made_up`, so invented "why"s score 0 and fail the gate. Each
anchor gets a short example written in general terms, not taken from a dataset case. Miles approves the
wording.

`covers_the_points` is graded 0–3 (Miles, 2026-12-13). This supersedes D-101's all-or-nothing for must-say points.

**Code where the data decides, the judge only where it can't (rule 1, D-109 (2)).** `covers_the_points` and `worst_first`
each have a computable half, so the work is split:

| Question | Checked by | Status |
|---|---|---|
| Did the fact sheet name every weak topic? (DP, BFS and linked list are all struggles) | `claims.recall` / `claims.topic_recall` against reference SQL | Exists |
| Is the fact sheet in the right severity order? | Code: claimed order against the reference ranking (D-075's ranking rules) | New code check, only where the question asks for a ranking |
| Does the **answer text** tell the person what the fact sheet holds, in that order? | Judge: `covers_the_points` and `worst_first` | New |
| Does the answer text explain **why**? Are the must-say points there? | Judge: `explains_why`, `covers_the_points` | New |

This way the judge never decides which topics are weakest. It only checks whether the answer text passes on what
code already verified. It also gives a clean read on failures: low `claims.recall` means the agent missed a
weakness, while full recall with low `covers_the_points` means the answer writer dropped it.

**Where today's extra-detail failures actually come from.** The "graphs, not practised in 60 days" kind of
failure came from must-say points that *required* an optional detail ("the last one was 79 days ago"). D-111 already
trimmed those to the conclusion only. The extra-detail failures still in the tracker are true details from
sessions that no repeated mistake cites (dev-009, dev-010). The widened `nothing_made_up` gate fixes those. Calibration should
include both kinds as edited answers, scored to show extra true detail costs nothing.

**Stop.** Miles approves the rubric.

---

## Phase 2 — Labelling (Miles, by hand)

Following a short `evals/data/calibration/agent_answer/LABELING_GUIDE.md` (written in Phase 1, approved by
Miles):

- **About 25 calibration answers** in `evals/data/calibration/agent_answer/v2.jsonl`. The judge's author
  (`/test`) sees these.
- **About 10 holdout answers outside the repo.** No agent sees them. Miles runs them.
- **Spread across the scale.** Real runs bunch at `explains_why` 0–1, because today's agent is terse. Follow D-102's
  approach: include deeper answer variants (a detailed-prompt run of the current agent) and **edited copies**
  with one recorded change each. Some edits add true detail (this should never lower a score) and some add
  plausible but unsupported detail (this must fail `nothing_made_up`). Every scored level and every gate should
  have known examples, including failures.

Claude's only job here: if Miles asks, generate candidate answers (current agent, plus terse and detailed
prompt variants) into an `unlabelled/` file. It **never fills in scores.**

---

## Phase 3 — Judge v3 (`/test write`), then freeze

Branch `eval/phase-3-judge`.

1. Write `prompts/judges/agent_answer/v3.md` and the grader changes:
   - Per-criterion output with a reason for each.
   - The judge is shown the session texts the agent **retrieved** (from the run's tool log), not only the
     cited ones. It never sees labels, reference SQL, notes or where a must-say point came from (D-014; T-067's contract test
     stays).
   - Runner output per case: `{case_id, gates: {...}, scores: {covers_the_points, explains_why, worst_first}, reasons: {...}}`.
2. Extend `evals/calibrate/agreement.py` for ordinal criteria. For each criterion, report:
   - exact agreement, and agreement within 1
   - **catches:** of the answers Miles scored ≤ 1, the share the judge also scored ≤ 1
   - the agreement a constant judge would get by always giving the most common score (so a lazy judge is
     visible)
   - each disagreement: case, criterion, Miles's score, the judge's score and its reason

   Gates keep D-102's bar.
3. **Pass bar (proposed; Miles decides):** each gate ≥ 85% agreement and ≥ 80% catches (as D-102). Each
   scored criterion ≥ 70% exact, ≥ 90% within 1, ≥ 80% catches, and clearly above the constant-judge
   baseline. All of this on 3 of 3 runs. At most 6 rounds of revision, each a general rule.
4. **Planted-error test (D-112).** The new judge must still fail the planted bad answers that v2 fails:
   invented detail, a one-off folded into a theme, a missing conclusion. If it lets any through, it's too
   lenient, whatever its agreement score.
5. Miles runs the holdout. If holdout agreement is clearly below calibration, the judge overfit. It goes
   back for another round, and the holdout labels stay unseen.
6. Miles approves. Record the result in `evals/calibration.json` and `docs/decisions.md` (rule 8), then tag
   `agent-answer-judge-v3`. **The judge is now frozen.**
7. Re-run the agent dev suite 3 times at the current agent with judge v3. This is the **new baseline** in the
   tracker. Expect `explains_why` near 0–1: today's agent can't express more.

---

## Phase 4 — Let the agent explain why (`/build`)

Branch `eval/phase-4-agent`. Scoring starts only once judge v3 is tagged. Steps 1–2 may already be built on
track B. If so, round 1 measures them against the judge v3 baseline instead of building them. One change per
round, at most 5 rounds, each run 3 times on dev.

The work, in the order to try it:

1. **Fact sheet.** Each repeated mistake (`Theme` in code) gets a structured why: for example `what_was_done`, `what_was_needed`, and
   `breaks_on` (the kind of input), each grounded in a cited session's text. Code can check that each field
   is present. The judge checks that it's supported.
2. **Answer writer** (`agent_prose` v3). Explain each repeated mistake using those fields, and lift the "keep it short"
   cap for "why" and "what am I weak at" questions. Facts still come only from the fact sheet.
3. **Agent prompt** (`agent` v6). Read the failure explanations and timeline summaries of the sessions
   behind each theme before writing it. Rank weaknesses by severity when the question asks.

**Acceptance bar** (all must hold, means compared against the Phase 3 baseline):

- `explains_why` and `covers_the_points` go up by more than the run-to-run spread.
- Every gate stays at or above its baseline mean minus spread, and **no run adds a new unsupported
  statement**.
- The code checks (facts correct, weaknesses found, ranked right, numbers traced, time window, citations, tool use) stay inside their bands.
- The Part 1 suite doesn't regress. It shouldn't move, since nothing in Part 1 changes, but run it to confirm.
- Miles's holdout moves in the same direction as dev.
- At a milestone Miles approves: `/test run milestone` on the sealed test split, aggregates only.

---

## Phase 5 — Lock the baseline

1. Run both suites 3 times on main and record them in the tracker's baselines.
2. Tag `pre-multiturn`.
3. Hand off: multi-turn gets planned in a new session, in its own worktree, with its own multi-turn eval
   suite (follow-ups, corrections, stale context), and goes through `/pm idea`. The single-turn suites stay
   as regression tests.

---

## Out of scope for this plan

- Multi-turn and persistent thread context (after Phase 5).
- Deeper **Part 1** failure explanations for real sessions. If real answers turn out shallow because Part 1's
  1–2 sentences are thin, raise it as a separate `/pm idea` with its own judge recalibration.

## Answered questions (Miles, 2026-12-13)

1. **Support rule: widen.** Any session text the agent retrieved in a tool result counts as support, not only
   the cited sessions. *(Confirmed 2026-12-13.)*
2. **`covers_the_points`: graded 0–3.** This supersedes D-101's all-or-nothing for must-say points. Must-not-say points
   stay a gate.
3. **No guard hook.** The role commands and contract tests are enough, provided they hold when work runs in
   subagents. See *Running with subagents*, which adds a path check after each subagent instead of a hook.
4. **Holdout: start with 10.** Choose them so every score, `worst_first` included, gets a fair share of
   cases. Grow it if the holdout comparison turns out too noisy to read.
