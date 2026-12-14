# Labelling guide: answer judge calibration v2

**Status:** approved by the human with the rubric on 2026-12-13 (T-084 log). **For:** the
human, who grades about 25 calibration answers (T-085) and 10 holdout answers. **Grade by:**
`evals/graders/agent_answer_rubric.md` (rubric-v1). Where this guide and the rubric disagree, the rubric wins
and the disagreement gets raised.

Agents never fill in a grade, a reason or an N/A (rule 11). They may build the unlabelled file (§2) if asked.

---

## 1. What you grade

About **25 calibration answers**, all to **dev** questions (the test split stays sealed; the calibration
loader reads dev only), and **10 holdout answers** kept outside the repo (§7).

Aim for this spread (D-102's method; numbers decided 2026-12-13):

| Source | About | Why |
|---|---|---|
| Real runs of the current agent | 12 | What the judge will mostly see |
| Detailed-prompt variants of the current agent | 5 | Fill the top of `explains_why` (real answers bunch at 0–1) |
| Edited copies, one recorded change each | 8 | Guarantee known results for each check and each level |

Of the 8 edited copies, at least:
- 3 with **true detail added**, from session text the agent *retrieved* in that run. These must lose nothing:
  every check and score stays where the source answer was, or goes up (rubric §2 rule 1).
- 3 with **plausible unsupported detail added**, written to sound right but backed by no fact sheet entry
  and no retrieved text. These must fail `nothing_made_up`.
- 2 aimed at a check that real answers rarely fail (for example a repeated mistake that folds in a one-off
  session, or an answer that drops its conclusion).

Coverage to reach across the whole set: every check has **at least 2 fails**, and every score has at least 2
answers at each level it can take, `worst_first` included (so at least 6 answers to questions that ask for an
order).
After grading, count the levels and fill gaps with more edited copies or variants before you stop.

---

## 2. What you see for each answer

Grade from the **same inputs the judge sees** (rubric §1), so a disagreement is about judgment, not about
who saw more:

1. the question (and whether it asks for a ranking or another order: rubric §4.3);
2. the answer text;
3. the fact sheet, laid out readably (window, topics, problems, gaps, each repeated mistake with its cited
   sessions);
4. the retrieved session texts: every session the agent got back in a tool result during the run, with
   problem, date, outcome, failure explanation and timeline summary;
5. the must-say and must-not-say points' text, if any.

Hidden while you grade: the item's source (real, variant or edit), the edit note, the reference SQL and its
result, the case notes and tags, and the judge's verdicts. Look at the edit note only after the item is
graded, to confirm the edit did what it was meant to.

Shuffle the items so an edited copy never sits next to its source.

---

## 3. The order to grade in

For each answer, fully, before moving to the next:

1. **Decide what applies.** Mark N/A first (§5): no must-not-say points, no repeated mistakes, not a
   weakness question, no ranking or other order asked for.
2. **`nothing_made_up`.** Go through the answer text statement by statement and underline anything about the
   data with no source. Do this first: `explains_why` counts only what survives this step.
3. **`mistakes_match_sessions`.** Each repeated mistake against each cited session's text.
4. **`avoids_must_not_say`.** The answer text and the repeated mistakes, against each must-not-say point.
5. **`answers_the_question`.** Only whether the answer gives the kind of conclusion asked for, not whether it
   is true: an on-subject but unsupported conclusion passes here and fails `nothing_made_up` (rubric §3, §6.5).
6. **`covers_the_points`.** List the points (must-say points, plus the fact-sheet items that answer the
   question), tick each one covered, then read the level off the table.
7. **`explains_why`.** Score each named gap; record the level most of them reach (on a tie, the lower one).
   A gap means a gap on the fact sheet (a topic in its `gaps`, with its repeated mistakes). An explanation of
   another weak topic is not scored here; check it only under `nothing_made_up` (rubric §4.2).
   An open-ended progress question ("How am I doing on topic A?", or overall) is not a weakness question:
   mark `explains_why` N/A, gap or no gap (amendment 4, 2026-12-13, the human, superseding amendment 3;
   rubric §4.2, §6.6). That holds for questions with no "why" (amendment 5 keeps it).
   A question that asks **why** about performance, a weakness ("Why am I struggling with topic A?") or a
   strength ("Why is topic B a strength?"), is scored even with no gap (amendment 5, 2026-12-13, the human;
   rubric §4.2 (a), §6.7): a weakness why per named gap as above; a strength why on the same 0–3 scale for the
   strength's reason (0 no reason, 1 generic praise or counts only, 2 a reason without session specifics, 3 a
   specific reason from the fact sheet or retrieved text). With nothing on the fact sheet to explain, score the
   reason the answer gives for what it claims (0 if it gives none: decided 2026-12-13, confirmed by the human).
8. **`worst_first`.** Compare the answer text's order with the fact sheet's, in the order the question asks
   for (weakest, slowest, oldest first, …). If the answer text never makes the order or choice asked for (no
   item named first, no ranking, options listed without choosing), mark N/A, not 0: `answers_the_question`
   already fails it (amendment 6, 2026-12-13, the human; rubric §4.3, §6.8). A ranking that leaves out the
   true top item is still scored, and scores 0.
   Score it only when the question names a ranking or superlative word ("weakest", "longest", "most", "rank",
   "order", "sort", …) or an either/or choice (amendment 8, 2026-12-13, the human; rubric §4.3, §6.10). With
   no such word, a list of weaknesses, a list of the mistakes within one topic and a "haven't practised
   recently" question are N/A (amendment 7's points 1 and 2 are superseded). Once an order is asked for, a
   list given in sequence is an order even without "first" or "worst" (amendment 7 point 3, kept). Progress
   questions and "why" questions about one topic stay N/A.

Grade each one on its own (rubric §2 rule 5). If you notice you want to lower a score because a check failed,
don't: the failed check already fails the answer.

---

## 4. How to record each grade

Every check is `true` (pass), `false` (fail) or `null` (N/A). Every score is `0`, `1`, `2`, `3` or `null`.

Each grade gets a **one-line reason**, written as the fact that decided it, not a restatement of the verdict:
- good: "Says S2 also skipped sorting; no retrieved text says so."
- good: "Names A and B, drops C and A's repeated mistake: 2 of 4."
- not useful: "Made something up." / "Covers most points."

Decided (2026-12-13): a reason is **required** for every fail, every score below 3 and every N/A; optional for a pass or
a 3. (Requiring all 7 on every answer is about 175 lines; the ones required are the ones a
disagreement report needs.)

---

## 5. How to mark N/A

Use `null`, and a reason naming the rule:

| Grade | N/A when | Reason to write |
|---|---|---|
| `avoids_must_not_say` | the case has no must-not-say points | "No must-not-say points." |
| `mistakes_match_sessions` | the fact sheet holds no repeated mistakes | "No repeated mistakes." |
| `covers_the_points` | no must-say point and nothing on the fact sheet answers the question | "Nothing to cover." |
| `explains_why` | not a "why" question about performance (weakness or strength: rubric §4.2 (a), §6.7, amendment 5, 2026-12-13) and not a weakness or mistake question (an open-ended progress question is not one, gap or no gap: rubric §6.6, amendment 4, 2026-12-13), or a weakness question that asks no "why" with no gap on the fact sheet | "Not a weakness question." / "No gap." |
| `worst_first` | the question asks for no ranking or other order (rubric §4.3, §6.10, amendment 8, 2026-12-13: it names no ranking or superlative word and no either/or choice, so a weakness list, a within-topic mistake list or a "haven't practised recently" question without one is N/A), or the answer text gives no order or choice at all (rubric §4.3, §6.8, amendment 6, 2026-12-13; a ranking missing the top item is scored 0, not N/A) | "Not a ranking question." / "No order given." |

`answers_the_question` and `nothing_made_up` are never N/A. A score of 0 is not N/A: 0 means the grade
applies and the answer met none of it.

---

## 6. Record format: `evals/data/calibration/agent_answer/v2.jsonl`

One JSON object per line. Built on v1's fields (`item_id`, `case_id`, `kind`, `source_run_id`, `answer`,
`edit`, `human`, `graded_by`, `graded_at`); v1 stays as it is.

```json
{
  "item_id": "cal2-aa-01",
  "case_id": "agent-dev-0nn",
  "kind": "judgment",
  "source": "real",
  "source_run_id": "<run id of the dev run the answer came from>",
  "variant": null,
  "edit": null,
  "answer": {"answer": "<answer text>", "lookback_days": 60, "topics": [], "problems": [], "gaps": []},
  "retrieved_session_ids": ["<session id>", "<session id>"],
  "rubric_version": "rubric-v1",
  "human": {
    "checks": {"answers_the_question": true, "nothing_made_up": true,
               "avoids_must_not_say": null, "mistakes_match_sessions": true},
    "scores": {"covers_the_points": 2, "explains_why": 1, "worst_first": null},
    "reasons": {"covers_the_points": "Names A and B, drops C: 2 of 3.",
                "explains_why": "Says 'boundary bugs' for A, no technique.",
                "avoids_must_not_say": "No must-not-say points.",
                "worst_first": "Not a ranking question."}
  },
  "graded_by": "human",
  "graded_at": "2026-12-dd"
}
```

| Field | Meaning |
|---|---|
| `source` | `real` (copied unchanged from a dev run), `variant` (a run with a detailed-prompt variant), `edit` |
| `source_run_id` | The run the answer, or the answer it was edited from, came from |
| `variant` | For `variant`: `{"prompt": "<which variant>", "note": "<one line>"}`; else `null` |
| `edit` | For `edit`: `{"from": "<source_run_id> <case_id>", "change": "<the one change, in one line>", "change_kind": "true_detail_added" \| "unsupported_detail_added" \| "other", "meant_to": "<the check it should fail, or 'lose nothing'>"}`; else `null` |
| `answer` | The whole answer: answer text plus fact sheet, as the run returned it (`FinalAnswer`) |
| `retrieved_session_ids` | Every session the agent got back in a tool result, from the source run's tool log. An edit keeps its source's list. The judge's support rule reads this, so the record carries it |
| `rubric_version` | The rubric the grades follow (rule 7) |
| `human` | `checks` (true/false/null), `scores` (0–3/null), `reasons` (one line each, §4) |

**Edited copies (D-102):** one recorded change per copy, nothing else touched. Copy the source answer, make
the one change in the answer text (or, for an edit aimed at `mistakes_match_sessions`, in one repeated
mistake), and fill `edit`. A `true_detail_added` edit must take its detail from a session in
`retrieved_session_ids`: true detail from a session the agent never retrieved fails `nothing_made_up` by the
rule, which is a different test. Grade the edit like any answer; afterwards check the result matches
`meant_to`, and if it doesn't, keep your grade and say so in the T-085 log (the edit, not the grade, was
wrong).

---

## 7. The holdout: 10 answers outside the repo

The holdout checks that judge v3 didn't overfit the calibration set. It only works if no agent ever sees it.

- **Where.** A folder outside every git worktree of this repo, not under any path an agent session is
  started in (for example a folder in your home directory). Never in `evals/`, `logs/`, the scratchpad or a
  git-ignored folder of the repo: ignored is not hidden from an agent.
- **What.** Answers to dev questions (the test split stays sealed), from runs no agent has looked at.
  Prefer answers to questions that are not in the calibration set, and spread them so every check and every
  score, `worst_first` included, gets at least one case (decided 2026-12-13: start with 10).
- **Same format** as §6, graded the same way.
- **Running the judge on it.** `calibrate_judge.py agent_answer --set <holdout file> --out <folder outside the
  repo>`. The default `--out` is `evals/results/calibration/`, inside the repo, and the result file holds every
  answer and the judge's reasons, so always pass `--out`. The LLM client also writes every request body to
  `<paths.logs>/llm_bodies/` (`logs/` in the repo by default): run the holdout with `paths.logs` pointed
  outside the repo, or delete those bodies afterwards.
- **What goes in the repo.** Only the aggregates (per check and score: agreement, catches, n) with versions,
  the count (10) and the location class ("outside the repo, on the human's machine"). Never an item, an
  answer, a reason or a path.
- Don't paste a holdout answer into a conversation with an agent. If one is ever seen, it moves to the
  calibration set and gets replaced.
