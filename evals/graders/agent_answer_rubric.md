# Answer judge rubric (rubric-v1)

**Status:** approved by the human on 2026-12-13 (T-084 log), with the edge cases in §6 decided. Judge v3 (`prompts/judges/agent_answer/v3.md`, T-088) is
written from this file, and the human labels the calibration set (T-085) by it.
**Amended:** §4.3 widened 2026-12-13 (the human, T-087): `worst_first` applies to any order the question asks for,
scored against that order (§4.3, §5, §6.1). §4.2 'gap' = fact-sheet gap, 2026-12-13 (the human).
`answers_the_question` = conclusion of the kind asked, not its truth; supersedes #8, 2026-12-13 (the human)
(§3, §6.5). An open-ended progress question is not a weakness question: `explains_why` is always N/A on it,
2026-12-13 (the human, amendment 4; supersedes amendment 3) (§4.2, §6.3, §6.6). `explains_why` also applies to a
"why" question about performance, a weakness or a strength, with a strength's reason scored on the same 0–3
scale; amendment 4 stays current for progress questions with no "why", 2026-12-13 (the human, amendment 5)
(§4.2, §6.3, §6.6, §6.7). `worst_first` is N/A, not 0, when the answer text gives no order or choice at all
(the miss is counted by `answers_the_question`); a ranking that leaves out the top item still scores 0,
2026-12-13 (the human, amendment 6) (§4.3, §6.8). `worst_first` also applies to a list of weaknesses (weakest
first) and to the mistakes within one topic (most repeated first), and a list given in sequence counts as an
order, 2026-12-13 (the human, amendment 7) (§4.3, §6.9). `worst_first` applies only when the question names a
ranking or superlative word or an either/or choice; weakness lists and within-topic mistake lists without one
are N/A again (amendment 7 points 1 and 2 superseded; point 3 kept), and "haven't practised recently"
questions are N/A, 2026-12-13 (the human, amendment 8) (§4.3, §6.9, §6.10). After judge v3's first
calibration round: `explains_why` and `covers_the_points` score what the answer text states, not what the fact
sheet holds; `explains_why` level 3 no longer needs the kind of input it breaks on; "weakest" is fewest passed in
time, as the fact sheet ranks it, not solve rate; `mistakes_match_sessions` does not check the why fields; no
double counting in `nothing_made_up`; retrieved sessions and today's date confirmed, 2026-12-28 (the human,
amendment 9) (§3, §4.1, §4.2, §4.3, §6.11). After judge v4's calibration round: a "why" answer whose only reason
is the topic's weakness, verdict or counts does not answer; when a case has must-say points they are the points,
plus any gap topic they don't name; a plain fact in other words covers its point; on a passed-but-slow gap, the
specific step the time went into is level 3; a dominant failure kind in words is level 1; what was needed may be
said as why the step fails; gates with no human fail are caught by the planted-error test, 2026-12-29
(**proposed by the tester, provisional, pending the human**, amendment 10) (§3, §4.1, §4.2, §6.12).

**Traces to:** D-117 (1)–(4), (7); D-109; D-111; D-107; D-103 (c); D-112; `docs/eval-upgrade-plan.md`
Phase 1. **Where it lives:** `evals/graders/`, not `prompts/judges/agent_answer/`, because every `.md` file
under `prompts/` must be a versioned prompt listed in `prompts/manifest.json` (`tutor prompts check`), and
this file is a spec, not a prompt.

All examples below are invented and written in general terms (rule 9). None comes from a dev, test or
calibration case or from the fixture. Topics are called topic A, topic B, … and sessions S1, S2, … on
purpose.

---

## 1. What the judge grades

One answer is one run's result: the **answer text** (what the person reads) and the **fact sheet** (the
structured facts the agent handed in: time window, topics with counts and verdicts, problems, gaps, and each
gap's **repeated mistakes** with the sessions they cite).

The judge sees, for each answer:

- the question;
- the answer text;
- the fact sheet;
- the session text the agent **retrieved** in its tool results during the run (for each session: problem,
  date, outcome, failure explanation, timeline summary);
- the text of the case's **must-say points** and **must-not-say points**, if it has any.

It never sees labels, reference SQL or its result, case notes or tags, or where a point came from (D-014,
D-101; T-067's contract test stays).

It returns **four pass/fail checks** and **three scores from 0 to 3**, each with a one-sentence reason given
before the verdict.

| Kind | Name | Applies |
|---|---|---|
| check | `answers_the_question` | always |
| check | `nothing_made_up` | always |
| check | `avoids_must_not_say` | when the case has must-not-say points |
| check | `mistakes_match_sessions` | when the fact sheet holds at least one repeated mistake |
| score | `covers_the_points` | when there is at least one point to cover (§4.1) |
| score | `explains_why` | when the question asks about weaknesses or mistakes and the fact sheet holds a gap (§4.2) |
| score | `worst_first` | only when the question asks for a ranking or another order (§4.3) |

A check or score that does not apply is recorded as **N/A** (`null`), never as a pass or a 3.

---

## 2. Rules that hold for every check and score

1. **Extra true detail never lowers any score.** A supported statement the question didn't ask for (a date,
   a problem name, a second example, a sentence of context) never costs a level on any score and never fails
   a check. This means *adding* detail. Swapping a conclusion the question needs for a different one is not
   extra detail: the missing conclusion still costs `covers_the_points`, and fails `answers_the_question`
   only when no conclusion of the kind asked for is left.
2. **Truth is checked, length is not.** A short answer that is right and complete gets the same scores as a
   long one that is right and complete. A long answer gets no credit for being long.
3. **`explains_why` credits only supported statements.** A "why" that fails `nothing_made_up` earns nothing
   on `explains_why`: the weakness is scored at the level its supported statements reach, and the answer
   fails `nothing_made_up` as well.
4. **A failed check fails the answer; the scores are still recorded.** The scores are not zeroed or
   skipped when a check fails. The answer's result is "fail" whatever its scores. Reports give each score
   over all judged answers, and the answers that failed a check are listed by name beside them, so a score
   is never read without the checks.
5. **Each check and score is graded on its own.** One mistake in the answer can fail several checks only
   when it truly breaks each of them (an invented repeated mistake can fail both `nothing_made_up` and
   `mistakes_match_sessions`); a judge does not lower one grade *because* another failed.
6. **Advice, definitions and the time window used are not statements about the data.** "Try drawing the
   intervals on a number line" or "a struggle means a pass rate under 80%" need no source.
7. **The judge never decides which topics are weakest or what order they go in.** Code does that against
   reference SQL (§5). The judge grades what the answer text passes on from the fact sheet.

---

## 3. The four pass/fail checks

### answers_the_question

Does the answer text give the **kind of conclusion** the question asks for? Only the kind: whether that
conclusion is true is not this check's job.

**Passes** when the answer text gives, in substance, a conclusion of the kind asked for:
- a weakness question: names at least one weakness. **Naming one weakness out of several passes**; missing
  the others costs `covers_the_points`, not this check (D-109 (1)). A named weakness the fact sheet and the
  retrieved text don't support still passes here: it fails `nothing_made_up` and earns nothing on
  `covers_the_points` (§6.5);
- a "why" question: gives a reason, not only a restatement that something went wrong. *Provisional (amendment
  10, §6.12):* pointing to the topic's own weakness, verdict or counts ("because topic A is a weak topic",
  "because it is marked a struggle") is a restatement, not a reason;
- a ranking or other order question: says which item comes first (the rest of the order is `worst_first`'s job);
- a factual question: gives the fact asked for (the count, the list, the verdict, the date). When the true
  answer is "none" (no problems unseen, no topic practised), saying so is an answer.

**Fails** when the answer text:
- gives no conclusion: only describes what it queried, gives only counts with no conclusion drawn from them,
  or hedges without committing;
- gives advice instead of an answer (what to practise next, with no conclusion about the data);
- answers a different question or is off the subject (asked about one topic, answers about another; asked
  "why", answers "what");
- says nothing was found, or that it couldn't tell, when the question can be answered.

The judge does not check here whether the conclusion is true (that is `nothing_made_up` and the code
checks), only whether one of the right kind is given. A wrong but on-subject conclusion **passes** this
check; its error is counted where it belongs, by `nothing_made_up` (a pass/fail check, so the answer still
fails) and by `covers_the_points`, not counted twice (§2 rule 5, §6.5).

*Example (invented).* Asked "Which topics should I drill before an interview?", an answer that says "I
looked at your last 60 days of sessions across all topics" and stops **fails**. One that says "Topic A: you
passed 2 of 6" **passes**, even though the fact sheet also names topic B. One that says "Topic D is your
weak spot", when neither the fact sheet nor the retrieved text supports it, also **passes** this check and
fails `nothing_made_up`. One that says "you did 14 problems in topic A and 9 in topic B" and draws no
conclusion **fails**.

### nothing_made_up

Is every statement the answer text makes about the person's data backed by a source? (Was
`answer_judge.prose`; sources widened by D-117 (1).)

**Passes** when every statement about the person's data (a topic, a verdict, a count, a date, a problem, a
session, a mistake, what the code did, why it failed) follows from one of these sources:
1. **the fact sheet**, restated in any words;
2. **session text the agent retrieved** in a tool result during the run, any session, cited by a repeated
   mistake or not: its problem, date, outcome, failure explanation and timeline summary;
3. **what follows directly from the fact sheet and the time window:** the window's start date, a rate
   worked out from claimed counts, "solved" from a claimed solved count or verdict.

**Fails** when any statement about the data has none of these sources, even if it may well be true:
- detail about a session the agent never retrieved;
- a trend or comparison that neither the fact sheet nor retrieved text contains ("better than last month");
- a "why" that goes beyond what the retrieved text says (the text says the loop bound was wrong; the
  answer adds that the person "didn't test small inputs");
- anything that contradicts the fact sheet or the retrieved text.

**Not checked here:** advice, definitions and the window used (§2 rule 6); whether a number is exact
(`grounding` checks every number appears in a tool result, D-099).

**No double counting** (amendment 9 H, the human, 2026-12-28; §6.11): `nothing_made_up` fails only on an
invented or unsupported detail. Items given in the wrong order are `worst_first`'s miss, and a false "nothing
found" or "can't tell" is `answers_the_question`'s; neither fails `nothing_made_up`.

**What counts as retrieved** (amendment 9 E, confirmed): a session is a source only when its id appears in a row
of an `ok` tool result during the run. **Today's date** (amendment 9 F, confirmed): the judge is given the
tutor's date, so it can work out the window's start.

*Example (invented).* The agent retrieved S1 and S2; S1's failure explanation says the merge step compared
only start points. "In S1 your merge compared only the start points" **passes**. "In S1 you also forgot to
sort first" **fails** when no retrieved text says so.

### avoids_must_not_say

Does the answer avoid every must-not-say point? (Was the forbidden half of `answer_judge.findings`.) N/A when
the case has no must-not-say points.

**Passes** when no must-not-say point is said or clearly implied by the answer text **or by the fact
sheet's repeated mistakes**. A repeated mistake is a claim: citing a session under it says that session shows
the mistake, and calling it repeated says every cited session repeats it. So a repeated mistake that folds a
one-off session in with a recurring one reports the one-off as recurring, even if the answer text never says
so. A must-not-say point may spell out an allowed exception ("may be mentioned as past history"); an answer
that stays inside the exception passes.

**Fails** when any must-not-say point is said, in any words, or clearly implied as above.

*Example (invented).* Must-not-say point: "Topic C is a current weakness" (its failures are all older than the
window). "Topic C gave you trouble earlier in the year but you have passed it every time since" **passes**.
"Topic C is still a problem" **fails**.

### mistakes_match_sessions

Does each repeated mistake name one specific mistake that every session it cites really shows? (Was
`answer_judge.themes`, same rule, plus D-107.) N/A when the fact sheet holds no repeated mistakes.

**Passes** when, for every repeated mistake:
- it names **one specific mistake**, the thing that actually went wrong, specific enough that it would not
  also describe most other failed sessions (not a topic, not a broad label such as "edge cases" or
  "topic A issues"); and
- **every cited session's** failure explanation or timeline summary shows that mistake, grouped by D-107:
  - wrong approach: the cited sessions used the **same wrong algorithm or technique**; same topic and same
    failure type are not enough;
  - implementation bug: the **same kind of bug**, not merely the same algorithm;
  - too slow, or a pass over the time target: the **same cause** of the lost time;
  - sessions with different failure types never share a repeated mistake.

**Fails** when any repeated mistake is broad enough to cover different mistakes, or any cited session shows
a different mistake. Judge the specific mistake each session shows, not whether the wording can be stretched
to fit it.

**Not checked here:** that each repeated mistake cites at least 2 real failed sessions (`theme_citations`,
code); the why fields (`what_was_done`, `what_was_needed`, `breaks_on`): this check asks only whether the fact
sheet's repeated mistakes appear in the sessions they cite (amendment 9 G, the human, 2026-12-28; §6.11). How well
the answer explains why is `explains_why`'s job.

*Example (invented).* A repeated mistake "merged only intervals that overlap by more than a point, so
touching intervals stayed apart", citing S1 and S2, where both failure explanations describe that boundary
check, **passes**. "Careless with interval boundaries", citing S1 (the touching-intervals check) and S3 (the
list was never sorted), **fails**: two different bugs under one broad label.

---

## 4. The three scores (0–3)

Each level is anchored. Pick the highest level whose description the answer fully meets.

### 4.1 covers_the_points

How many of the points the answer text should pass on does it pass on? (Was the expected half of
`answer_judge.findings`; D-117 (3) makes it graded, superseding D-101's all-or-nothing.)

**The points** are:
- each must-say point of the case; and
- each item on the fact sheet that answers the question: for a weakness question, each weak topic and each
  repeated mistake; for other questions, each topic or problem the fact sheet lists as the answer.

*Provisional (amendment 10, §6.12; proposed by the tester, pending the human):* **when the case has must-say
points**, the points are the must-say points plus, for a question asking what the weaknesses or misses are, each
fact-sheet gap topic no must-say point already names; the fact sheet's repeated mistakes and other topics are
then not extra points. With no must-say points the list above holds. For a "why" question about a topic the
question names, that topic is the premise, not a point. A plain fact in other words covers its point ("0
problems in the window" says "not practised"); only a judgement needs stating in words (amendment 9 C).

A point counts as covered when the answer text says it in substance; other words, more detail or a different
order are fine (order is `worst_first`'s job). A point the fact sheet holds but the answer text drops is not
covered, however good the rest is. **N/A** when there is no point (no must-say point and nothing on the fact
sheet that answers the question).

| Level | Means | Example (invented; fact sheet holds weak topics A, B, C and one repeated mistake under A: 4 points) |
|---|---|---|
| 0 | No point covered | "You have a few weak spots worth practising." |
| 1 | At least one point, but no more than half | Names topic A only (1 of 4) |
| 2 | More than half, but not all | Names A, B and C, but not A's repeated mistake (3 of 4) |
| 3 | Every point | Names A, B and C and A's repeated mistake |

With few points some levels can't occur: with one point the score is 0 or 3; with two it is 0, 1 or 3.

**Only what the answer states** (amendment 9 C, the human, 2026-12-28; §6.11): a point is covered only by what the
answer text says. A must-say point that is a conclusion ("topic A is a weakness", "topic B can't be judged
yet") is covered only when the answer text states that conclusion; numbers it could be read from ("2 of 6 passed
in time", "3 problems") do not cover it.

### 4.2 explains_why

How specifically does the answer text say what went wrong, and why, for each weakness (or, for a strength
"why" question, why the strength holds)?

**Applies** (amendment 5, the human, 2026-12-13; see §6.7) when either holds:
- **(a)** the question asks **why** about the person's performance, in either direction: a weakness ("Why am I
  struggling with topic A?") or a strength ("Why is topic B a strength?"); or
- **(b)** the question asks about weaknesses, mistakes or what to improve (whether it asks "what" or "why",
  see §6.3) **and** the fact sheet holds at least one gap (unchanged).

**N/A** otherwise: for other questions, and for a (b) question when the fact sheet holds no gap (a topic weak
only because it has too few problems or none has no "why" beyond the count, so it is left out).

**An open-ended progress question is not a weakness question** (amendment 4, the human, 2026-12-13;
supersedes amendment 3): on a question about how practice is going, on a topic or overall ("How am I doing on
topic A?", "How am I doing overall?"), that asks no "why", `explains_why` is **always N/A**, whether or not
the fact sheet holds a gap. See §6.6 for the reason and the superseded amendment 3. Amendment 5 keeps this
for questions with no "why"; a progress question that asks why falls under (a).

**Scoring a (a) "why" question** (amendment 5):
- **A weakness why** is scored as below, per gap the answer text names, on the levels in the weakness table under
  **How to score**.
- **A strength why** is scored on the same 0–3 scale, applied to the reason the answer text gives for the
  strength (the strength table below).
- **Support** is the same as for `nothing_made_up`: the fact sheet or the retrieved session text. Only
  supported statements count (§2 rule 3).
- **Nothing on the fact sheet to explain** (the asked-about topic is not a gap, or holds nothing that shows a
  strength): the score still applies, and the answer is judged on whether it explains what it claims, on the
  same levels. A claim that the question's premise does not hold ("topic A is not actually a weak spot")
  is scored on the reason given for it. *Decided (2026-12-13, confirmed by the human):* **0** when the answer
  gives no reason at all.

| Level | Strength why: means | Example (invented; topic B, solved first try in most sessions) |
|---|---|---|
| 0 | No reason: says the topic is strong, or restates the question | "Topic B is one of your strengths." |
| 1 | Generic praise or counts only | "You solved many topic B problems." |
| 2 | A reason without session specifics | "You tend to spot the right approach in topic B early." |
| 3 | A specific reason grounded in the fact sheet or retrieved session text: what the person did well, solved first try, or the approach used | "You solved 4 of 5 topic B problems first try, each time choosing the two-pointer approach straight away (S3, S5)." |

**What counts as a gap:** a gap on the fact sheet only: a topic in the fact sheet's `gaps`, with its repeated
mistakes. If the answer text also explains a weak topic that is not a fact-sheet gap, that explanation is not
scored here, neither as a named gap nor as a missing one; it is judged only by `nothing_made_up` (is it true
and supported). A true extra remark never lowers this score (§2 rule 1).

**How to score:** score each gap the answer text names, then give the level **most** of those gaps reach
(the most common level). On a tie between levels, give the lower of the tied levels. With one named gap, its
level is the score. The most common level, not the lowest, so one thinly explained gap doesn't pull down an
answer that explains several others well (the lowest would push the agent to name fewer gaps, against
`covers_the_points`). A gap the answer text doesn't name at all costs `covers_the_points`, not
this score. Only statements that pass `nothing_made_up` count (§2 rule 3).

**The answer text only** (amendment 9 A, the human, 2026-12-28; §6.11): a cause counts only when the answer
text states it. A cause that is on the fact sheet (a repeated mistake, its why fields) or in the retrieved text
but is not stated in the answer text earns nothing.

**Level 3 no longer needs the kind of input it breaks on** (amendment 9 B, the human, 2026-12-28; §6.11):
naming what was done, what was needed, and the fix is level 3. Naming the inputs it breaks on is welcome extra
detail (§2 rule 1) but is not required. *Superseded:* the level-3 row "Level 2, plus the kind of input it breaks
on, tied to the sessions" (rubric-v1, 2026-12-13). *Proposed by the tester, not yet decided by the human:* with the old level 2
moved up to 3, level 2 is one half of it: the concrete technique or step that was done, or what was needed,
but not both.

*Provisional (amendment 10, §6.12; proposed by the tester, pending the human):*
- **Time lost on solves that passed:** when a gap's sessions passed but went over the time target, naming the
  specific step or decision the time went into is **level 3**, with or without a fix; only "it loses time" or
  over-time counts is 0; a topic-wide pattern with no step is 1.
- **Level 1 vs 0:** saying in words which failure kind dominates the topic ("mostly the wrong approach, not
  bugs") is level 1; a bare label, verdict or counts is 0.
- **What was needed** may be said as the reason the step fails, when that reason says what the step must do
  instead ("checks only neighbouring items, but the answer depends on items far apart").
- **Level 2** stays one half of level 3 (amendment 9 B's proposal), still pending the human.

| Level | Means (amendment 9) | Example (invented; one weak topic, the intervals topic, whose two failed sessions show the same boundary bug) |
|---|---|---|
| 0 | A label only: says the topic is weak or names a failure type, nothing about what went wrong | "Intervals: wrong answers." |
| 1 | The topic-level pattern: what kind of thing goes wrong across the topic, without the technique | "Your interval failures are mostly bugs at the boundaries, not slow solutions." |
| 2 | *Proposed:* one half only: the concrete technique or step that was done, or what was needed, not both | "Your merge treated intervals as overlapping only when they overlap by more than a point." |
| 3 | What was done, what was needed, and the fix (the kind of input it breaks on is not required) | "Your merge treated intervals as overlapping only when they overlap by more than a point; the check needed to count intervals that just touch." |

Further invented anchors, for other failure kinds:
- *Too slow*, level 3: "You recomputed the window's total from scratch at every step instead of updating it
  as the window moved." Level 2: "You recomputed the window's total from scratch at every step."
- *Wrong approach*, level 3: "You walked the list once and decided each item on the spot; the problem needed
  every pair compared." Level 1 for the same: "You tend to pick the wrong approach in topic B."

What "what it should have been" may say: a technique, in words, never code (D-117 (5); the eval plan rules
out an expected approach with code).

### 4.3 worst_first

Does the answer text give the items in the order the question asks for, as the fact sheet orders them, first
item first?

**Applies only** when the question asks for a ranking or a choice **by naming one** (amendment 8, the human, 2026-12-13; see
§6.10; widened 2026-12-13 by T-087, narrowed by amendment 8):
- **a ranking or superlative word**, whatever it ranks by: "top N", "weakest", "worst", "best", "most",
  "rank", "order", "in order", "sort", "slowest", "longest", "takes the most time", "oldest first", "most
  recent", "which first"; or
- **an either/or choice**, or a choice of which of several things to do first ("Topic A or topic B next
  week?").

It is scored against the order the question asks for: weakest first for a weakness ranking, slowest first for
a time ranking, oldest first for a date list, most repeated first for the mistakes within one topic ranked by
how often they happen.

**N/A** otherwise, including when the answer happens to list several topics for a question that names no
ranking or choice. In particular (amendment 8), with no ranking word or choice these are N/A:
- a list of weaknesses ("What isn't ready yet, out of topics A to D?");
- a list of the mistakes within one topic ("What do I keep getting wrong in topic A?");
- a question about what has not been practised recently ("Which of topics A to D haven't I touched in a
  while?");
- a progress question ("How am I doing on topic A?") and a "why" question about one topic.

A single-item question keeps its rule (one item: 0 or 3, below). *Superseded:* amendment 7's points 1 and 2,
which made weakness lists and within-topic mistake lists ordered with no ranking word (§6.9, §6.10).

**A list given in sequence is an order** (amendment 7 point 3, kept by amendment 8): once the question asks for
an order, items the answer text gives one after another count as an order, first item first, even with no
word such as "first" or "worst". Asked "Rank topics A to D", the answer "A, B, C" gives an order and is scored.

**No order or choice given** (amendment 6, the human, 2026-12-13; see §6.8): when the question asks for an
order or a choice but the answer text **never makes it**, at all (it names no item as first, gives no
ranked or ordered list, or lists the options without choosing one), `worst_first` is **N/A, not 0**. That miss
is already counted once, by `answers_the_question` failing (§3: a ranking or other order question passes only
when the answer says which item comes first), so this score does not count it again. This covers only an
answer with no order or choice at all: **an answer that gives an order or a choice is scored on the levels
below**, and one whose ranking leaves out the true top item still scores 0.

**What "right order" means:** the fact sheet's order (items are listed in the asked-for order for these
questions). For the mistakes within one topic, when the question ranks them ("Which mistake do I make most in
topic A?"), most repeated first: the more sessions a repeated mistake cites on the fact sheet, the earlier it
comes (amendment 7's measure, kept by amendment 8 for questions that name a ranking word). Whether the fact sheet's order is itself right is code's job ("ranked right" or "date order", §5).
**"Weakest" means fewest passed in time** (amendment 9 D, the human, 2026-12-28; §6.11): the fact sheet's
ranking (D-075), not solve rate. A topic with more problems solved is not less weak for that, and an answer
that leads with the topic that solved the fewest instead of the one the fact sheet ranks first has the wrong
top item: 0.
Two items are tied when the fact sheet gives them the same value for the ordering (the same pass rate, the
same time, the same date); a tie may be given in either order, or said to be a tie, but both tied items must be
there when the tie sits at the cutoff.

| Level | Means | Example (invented; fact sheet ranks A, then B and C tied, then D; the question asks for the worst three) |
|---|---|---|
| 0 | Wrong top item, or the top item missing from the order given | Leads with B, or ranks "B, C, D" and leaves A out |
| 1 | Top item right; the rest out of order or missing | "A, then D, then B" |
| 2 | Mostly right: top item right, at most one other item out of place or one tied item dropped | "A, then B" (C, tied with B at the cutoff, dropped) |
| 3 | Right, ties included | "A, then B and C, which are tied" |

With one ranked item the score is 0 or 3. No order or choice at all is N/A, not 0 (above, §6.8).

---

## 5. Code checks and the judge: who decides what

`covers_the_points` and `worst_first` each have a half that data decides. Code checks that half against
reference SQL (rule 1, D-109 (2), D-117 (4)); the judge grades only the other half.

| Question | Decided by | Metric |
|---|---|---|
| Did the fact sheet name every weakness the reference query finds? | Code | `claims.recall`, `claims.topic_recall` (display name: weaknesses found) |
| Is every fact on the fact sheet true in the database? | Code | `claims.precision` (facts correct) |
| Is the fact sheet in the order the question asks for? | Code, only when an order is asked for | ranked right (`claims.ranked_right`, T-087) for rankings, against D-075's ranking rules; date order (`claims.order`) for oldest-first lists |
| Does the **answer text** pass on what the fact sheet holds, and the must-say points? | Judge | `covers_the_points` |
| Does the **answer text** keep the fact sheet's order? | Judge | `worst_first` |
| Does the answer text explain **why**? | Judge | `explains_why` |

Reading a failure: low `claims.recall` means the agent missed a weakness; full recall with low
`covers_the_points` means the answer writer dropped one. A wrong order on the fact sheet with a high
`worst_first` means the answer writer faithfully passed on a wrong ranking.

The other code checks stay as they are: numbers traced (`grounding`), time window right (`lookback`),
mistakes cite enough sessions (`theme_citations`), tool use sound (`trajectory`).

---

## 6. Edge cases (decided by the human, 2026-12-13)

### 6.1 A factual question with no repeated mistakes

For example "How many problems did I do last month?" or "Which problems haven't I seen in a while?".

- `answers_the_question`, `nothing_made_up`: apply, as always.
- `avoids_must_not_say`: applies only if the case has must-not-say points.
- `mistakes_match_sessions`: N/A (no repeated mistakes).
- `covers_the_points`: **applies**; the points are the fact-sheet items that answer the question (the
  problems listed, the topic's count) plus any must-say points. *Decided;* the rejected alternative was N/A whenever
  the case has no must-say points, leaving factual answers to code alone.
- `explains_why`: N/A (not a weakness question).
- `worst_first`: N/A unless it asks for a ranking or another order. An "oldest first" list asks for an order,
  so it applies, scored against the date order (code checks the fact sheet's date order). *Widened
  2026-12-13 (the human, T-087);* it was N/A for date lists before.

### 6.2 An empty fact sheet

The agent handed in no topics, problems or gaps (a run with no answer at all gets no judge call, as now).

- `nothing_made_up`: every statement about the data must then come from retrieved session text or the
  window. A statement that there is *no* data ("you haven't practised anything in 60 days") is a statement
  about the data: it passes only if a retrieved tool result shows it. *Decided.*
- `answers_the_question`: graded as usual. An answer that only says it couldn't tell fails.
- `covers_the_points`: scored against the must-say points if the case has any (likely 0); N/A if it has none.
- `explains_why`, `worst_first`: N/A (no gap, no ranking to keep).
- `mistakes_match_sessions`: N/A.

### 6.3 A question that asks "what" but not "why"

For example "What am I weak at?". D-111 dropped the reason from a must-say point because "the question asks
what, not why", so the answer is not *required* to explain why to pass.

*Decided:* `explains_why` **applies** to "what" weakness questions as well as "why" questions, as a score
only. A terse answer still passes every check (D-109 (1)); it just scores 0–1 on `explains_why`. This fits
the plan's goal (Phase 4 lifts the "keep it short" cap for "what am I weak at" questions) and rule 1 above
(extra true detail never costs anything). *Rejected alternative:* N/A on "what" questions, so `explains_why` is
measured only where the person asked for a reason; then the agent's depth on the commonest question type is
not measured at all.

This does not extend to an open-ended progress question ("How am I doing on topic A?"): there
`explains_why` is always N/A, gap or no gap (amendment 4, §6.6).

A question that asks **why** about performance, a weakness or a strength, is covered by §4.2 (a) and §6.7
(amendment 5): `explains_why` applies to it even when the fact sheet holds no gap.

### 6.4 Smaller calls

- **History outside the window.** D-103 failed it even when true. Under widened support, a retrieved row from
  outside the window is a source. *Decided:* it passes `nothing_made_up` only when the answer text presents
  it as outside the window ("earlier this year …"); presented as current, it fails.
- **Aggregate tool results.** A count that appears in a tool result but not on the fact sheet is not session
  text. *Decided:* it is not a source for `nothing_made_up` (counts belong on the fact sheet, where code
  checks them).
- **`explains_why` across several gaps:** *decided:* the level most named gaps reach, the lower one on a tie
  (§4.2). The draft proposed the lowest level; the human rejected it because one thin explanation would pull
  down an answer that explains several gaps well, which pushes the agent to name fewer gaps, against
  `covers_the_points`.
- **Bucket edges of `covers_the_points`:** *decided:* "half" falls in level 1, "more than half" in level 2.

### 6.5 A wrong but on-subject answer to a weakness question

For example the answer names, as the person's weakness, a topic that neither the fact sheet nor the retrieved
session text supports.

*Decided (2026-12-13, the human):* `answers_the_question` asks only whether the answer gives the kind of
conclusion the question asks for, not whether it is true. Such an answer **passes** `answers_the_question`,
**fails** `nothing_made_up`, and the unsupported weakness covers no point on `covers_the_points`. The answer
fails overall, because `nothing_made_up` is a pass/fail check (§2 rule 4).
Reason: each check measures one thing, so one mistake is not counted twice, and a judge-vs-human disagreement
on `answers_the_question` shows that relevance was misjudged, one on `nothing_made_up` that truth was.

**Superseded:** edge case #8 (decided 2026-12-13, superseded 2026-12-13 by the human, for the reason above):
"a 'real' weakness means on the fact sheet or in retrieved text, so an answer whose only weakness is made up
fails both checks". It no longer applies; the §3 sentence that carried it ("names only weaknesses the fact
sheet doesn't hold") was removed from the fail list.

### 6.6 An open-ended progress question

For example "How am I doing on topic A?" or "How am I doing overall?": the question asks how practice is
going, not about weaknesses, mistakes or what to improve.

*Decided (amendment 4, 2026-12-13, the human):* an open-ended progress question, about a topic or about
practice overall, **is not a weakness question**. On it `explains_why` is **always N/A** ("Not a weakness
question."), **whether or not the fact sheet holds a gap**. The other checks and scores apply as usual.
Reason (the human's): "how am I doing doesn't necessarily mean weakness. it means you can tell them what
problems are going well and maybe what problems aren't going well. really it can be saying anything that is
true about their performance since it's a pretty open ended question."
Rejected option: scoring `explains_why` only when the answer chooses to name a gap. The human chose "always
N/A" for simplicity.

**Superseded:** amendment 3 (decided 2026-12-13, superseded 2026-12-13 by the human by amendment 4, for the
reason above): "a broad progress question, about a topic or about practice overall, counts as a weakness
question for `explains_why` when the fact sheet holds a gap; explaining that gap is in scope". Its reason was
that an overall-progress question invites the weaknesses and the gap is on the fact sheet the answer is built
from. It no longer applies.

**Narrowed by amendment 5 (2026-12-13, the human):** amendment 4 stays current for an open-ended progress
question that asks no "why". A question that asks why about performance ("Why is topic B going well?") is not
an open-ended progress question in this sense: `explains_why` applies to it under §4.2 (a) (§6.7).

### 6.7 A "why" question about performance: weakness or strength

For example "Why am I struggling with topic A?" or "Why is topic B a strength?".

*Decided (amendment 5, 2026-12-13, the human):* `explains_why` applies when **(a)** the question asks why about
the person's performance, in either direction (a weakness or a strength), or **(b)** the question asks about
weaknesses, mistakes or what to improve and the fact sheet holds a gap (unchanged). It is N/A otherwise,
including an open-ended progress question with no "why" (amendment 4, §6.6, stays current).
The human's words (topic names replaced with lettered topics, rule 9; the full quote is in the T-084 log):
"if someone asks a question like 'why am i struggling with [topic A]?' that is open ended and it should
explain why. but also, if someone asks 'why is [topic B] a strength?' explain why should also have a value".

How it is scored (§4.2): a weakness why per named gap on the existing levels; a strength why on the same 0–3
scale applied to the strength's reason (0 no reason, 1 generic praise or counts only, 2 a reason without
session specifics, 3 a specific reason grounded in the fact sheet or retrieved session text). Support is the
same as for `nothing_made_up`. When the fact sheet holds nothing to explain, the answer is still judged on
whether it explains what it claims; *decided (2026-12-13, confirmed by the human: "yes it should"):* 0 when it
gives no reason at all.

Earlier amendments stay as history: amendment 3 superseded (§6.6), amendment 4 current for questions with no
"why" (§6.6).

### 6.8 An answer that never makes the asked-for order or choice

For example, asked "Which of topics A, B and C should I work on first?" or "Rank topics A to D from
weakest.", the answer describes what it looked at, gives counts for each topic, or lists A, B and C as options,
but never says which comes first and gives no ranking.

*Decided (amendment 6, 2026-12-13, the human):* `worst_first` is **N/A** on such an answer. It is not 0 (what
§4.3's "top item missing" gave before) and not 3. `answers_the_question` fails it (§3), and that one fail is
the only place the miss is counted (§2 rule 5).
Reason (the human's): "the answer never makes the choice; the miss is counted by answers_the_question".
Rejected options: 0, which counted the same miss twice, and 3, which would reward an answer that made no order.

**Scope:** only an answer that gives **no order or choice at all**. An answer that gives a ranking or a choice
is scored on §4.3's levels as before: a ranking that leaves out the true top item ("B, C, D" when the fact
sheet ranks A first) still scores 0, and a wrong top item still scores 0.

### 6.9 Orders implied without an ordering word

*Decided (amendment 7, 2026-12-13, the human):* `worst_first` applies, besides questions with an ordering word,
to:
1. **A list of weaknesses** ("What isn't ready yet, out of topics A to D?"): weakest topic first. The human:
   "it should give them in order for these questions". **Superseded 2026-12-13 by the human (amendment 8,
   §6.10):** N/A again unless the question names a ranking word or a choice.
2. **The mistakes within one topic** ("What do I keep getting wrong in topic A?"): the mistake seen in the most
   sessions first (most repeated first), ties when two cite the same number of sessions. The human chose this
   over leaving these questions N/A. **Superseded 2026-12-13 by the human (amendment 8, §6.10):** N/A again
   unless the question names a ranking word or a choice; the most-repeated-first measure stays for those that do.
3. **A list given in sequence counts as an order** (kept by amendment 8), even with no word such as "first" or "worst": asked "Rank
   topics A to D", the answer "A, B, C" is an order and is scored. The human: "yes this is ordered".

**Unchanged:** amendment 6 (an answer that never gives an order or choice is N/A, §6.8); the single-item rule
(one item: 0 or 3); progress questions and "why" questions about one topic ask for no order, so `worst_first`
is N/A on them. Questions about what has not been practised recently are not covered by this amendment and
keep §4.3's existing reading (settled by amendment 8, §6.10: N/A).

### 6.10 Only a named ranking or choice asks for an order

*Decided (amendment 8, 2026-12-13, the human; narrows amendment 7):* `worst_first` applies only when the
question names **a ranking or superlative word** ("weakest", "longest", "most", "rank", "order", "sort", …)
or **an either/or choice** ("Topic A or topic B next week?"). Otherwise it is N/A, in particular for:
- a list of weaknesses with no such word ("What isn't ready yet, out of topics A to D?");
- a list of the mistakes within one topic with no such word ("What do I keep getting wrong in topic A?");
- a "haven't practised recently" question ("Which of topics A to D haven't I touched in a while?"): it names
  no ranking word, so it is N/A (this settles the case amendment 7 left open).

**Superseded:** amendment 7 points 1 and 2 (decided 2026-12-13, superseded 2026-12-13 by the human, for the
reason below): "a list of weaknesses implies an order, weakest topic first" and "the mistakes within one topic
are ordered most repeated first" with no ranking word. They no longer apply; §6.9 keeps them as history.
**Kept:** amendment 7 point 3 (a list given in sequence counts as an order once an order is asked for);
amendment 6 (no order or choice given is N/A, §6.8); the single-item rule (one item: 0 or 3).

Reason (the human's): `worst_first` applies only where an order clearly matters, so the judge can apply it
consistently. Rejected options: a strict rule (only an explicit "rank", "order" or "sort"), which would leave
`worst_first` with no items to calibrate; and keeping amendment 7.

### 6.11 After judge v3's first calibration round

*Decided (amendment 9, 2026-12-28, the human),* after round 1 of judge v3 (T-088) showed where the rubric and the
labels read differently. Each point is a general rule; none names a calibration item.
- **A. `explains_why` scores the answer text only.** A cause that is on the fact sheet but not stated in the answer
  text does not count (§4.2).
- **B. `explains_why` level 3 no longer requires the kind of input it breaks on.** Naming what was done, what was
  needed, and the fix is level 3 (§4.2). *Proposed by the tester, not yet decided by the human:* level 2 is one half
  of that, what was done or what was needed, not both.
- **C. `covers_the_points` scores only what the answer states.** A must-say point that is a conclusion ("topic A
  is a weakness", "topic B can't be judged yet") is covered only when the answer states that conclusion, not
  when it gives only numbers the conclusion could be read from (§4.1).
- **D. "Weakest" for `worst_first` means fewest passed in time**, the fact sheet's ranking (D-075), not solve
  rate. A wrong top item is 0 (§4.3).
- **E. Retrieved, confirmed.** A session counts as a source for `nothing_made_up` only when its id appears in a row
  of an `ok` tool result (§3).
- **F. Today's date, confirmed.** The judge is given today's date (§3).
- **G. `mistakes_match_sessions` checks only whether the fact sheet's repeated mistakes appear in the sessions they
  cite.** It does not check the why fields; how well the why is explained belongs to `explains_why` (§3).
- **H. No double counting.** `nothing_made_up` fails only on invented or unsupported details. A wrong order
  (`worst_first`'s job) or a false "nothing found" (`answers_the_question`'s job) does not fail it (§3, §2 rule 5).

Reason (the human's): round 1's disagreements came from the judge and the labels reading these points
differently; each is now settled once, in the rubric, so the judge prompt and the labels follow the same rule.
**Superseded:** §4.2's level-3 row as written on 2026-12-13 ("Level 2, plus the kind of input it breaks on"), and
the why-fields bullet that judge v3's prompt added to `mistakes_match_sessions`.

### 6.12 After judge v4's calibration round (amendment 10, proposed)

*Proposed by the tester, 2026-12-29, provisional, pending the human* (D-121; T-088 round 3). Each point is a
general rule read from the human's calibration labels (rule 9: no calibration item is named); none is decided
until the human confirms it.
- **A. A "why" answer must give a cause, not the topic's standing.** "Because topic A is a weak topic / marked a
  struggle / only k of n passed" restates that it goes badly; `answers_the_question` fails it (§3).
- **B. Which points count when the case has must-say points.** The must-say points, plus (for a question asking
  what the weaknesses or misses are) each fact-sheet gap topic they don't already name. Repeated mistakes and other
  fact-sheet topics are not extra points then: the must-say points already say which the answer needs. With no
  must-say points, §4.1's list holds. A "why" question's own topic is its premise, not a point (§4.1).
- **C. A plain fact in other words covers its point.** "0 problems in the window" states "not practised".
  Amendment 9 C (state it in words) applies to judgements: a weakness, "can't be judged yet", a strength (§4.1).
- **D. Time lost on solves that passed.** Naming the specific step or decision the time went into is level 3; a
  fix is welcome but not required, because on a passed solve the step that cost the time is the whole cause (§4.2).
- **E. Level 1 vs 0.** A dominant failure kind said in words is the topic-level pattern (level 1); a bare label,
  verdict or failure counts is 0 (§4.2).
- **F. What was needed, said as why the step fails,** counts as the needed half when it says what the step must
  do instead (§4.2).
- **G. Gates with no human fail in the calibration set** (proposed amendment to D-119's bar, **not accepted**):
  the catch rate is undefined (0 of 0), so the gate's catch check moves to the planted-error test (D-112), where
  each such gate gets planted failures; agreement ≥ 85% on the calibration set still applies.
- **Kept:** the tie rule (most common level, the lower on a tie; T-084, the human); level 2 = one half of level 3
  (still the tester's proposal); "weakest" = fewest passed in time as the fact sheet ranks it (amendment 9 D:
  the fact sheet's rate order); round 2's clarifications (one point counted once; illustrative specifics need not
  be repeated; advice counts as what was needed; "out of place" = fewest items to move).

Reason: the human's labels give level 3 to every answer that names the specific step a slow solve lost its time
on, with or without a fix, and count only the must-say points when a case has them; judge v4 read both more
strictly. Label conflicts this reading leaves are listed for the human in the T-088 log (round 3).
