"""The Progress Agent's system prompt (architecture §7, §17.5, §17.6; D-088).

`prompts/agent/v<N>.md` is a logic-free template with four variables, each filled from where the
fact actually lives, so the prompt can't drift from what is stored or enforced:

- `$schema`: the DDL of the objects the agent may query, verbatim from `sqlite_master`.
- `$definitions`: sentences whose numbers come from the `scoring_rules` and `time_targets` rows.
- `$limits`: the guardrails, with the numbers `run_sql` enforces (`sql.max_rows`, `sql.timeout_s`).
- `$today`: `agent.today`, else today's date in `time.timezone`.

Only schema and rule rows are read, never session data, so no session, explanation or verdict
can reach the prompt (rule 1). The guardrails are stated for the model's benefit; the connection
and `run_sql` enforce them whatever the prompt says (rule 4).
"""

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from tutor.config import Settings
from tutor.prompts import LoadedPrompt, load_prompt

# Shown to the agent. Bookkeeping (schema_migrations, field_provenance) and condensed_timelines are
# not: the summaries carry what the agent needs (D-088; revisit on real data).
SCHEMA_OBJECTS = ("sessions", "problems", "session_analysis", "session_algorithms", "algorithm_labels",
                  "scoring_rules", "time_targets", "problem_topics", "counted_attempts")
RULE_KEYS = ("retry_window_days", "min_problems", "strength_pass_rate", "default_lookback_days",
             "not_seen_days", "recurring_min_sessions")
DIFFICULTIES = ("Easy", "Medium", "Hard")


@dataclass(frozen=True)
class SystemPrompt:
    prompt: LoadedPrompt     # agent/<pinned version>
    text: str                # what the model receives
    today: date
    schema_sha256: str       # of the rendered $schema text, logged beside the prompt's own hash (§7)


def agent_today(settings: Settings) -> date:
    """The agent's "today": fixed by config (the eval runner sets the fixture's as_of), else local."""
    if settings.agent.today is not None:
        return settings.agent.today
    return datetime.now(ZoneInfo(settings.time.timezone)).date()


def _num(value: float) -> str:
    """14.0 → '14', 2.5 → '2.5': stored as REAL, read as the number a person would write."""
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def _pct(rate: float) -> str:
    """0.8 → '80%'."""
    return f"{_num(round(rate * 100, 4))}%"


def render_schema(conn: sqlite3.Connection) -> str:
    ddl = dict(conn.execute("SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL"))
    missing = [n for n in SCHEMA_OBJECTS if n not in ddl]
    if missing:
        raise ValueError(f"the database has no {', '.join(missing)}: is it migrated to the current version?")
    return "\n\n".join(f"{ddl[n]};" for n in SCHEMA_OBJECTS)


def render_definitions(conn: sqlite3.Connection) -> str:
    rules = dict(conn.execute("SELECT key, value FROM scoring_rules"))
    targets = dict(conn.execute("SELECT difficulty, target_min FROM time_targets"))
    missing = [k for k in RULE_KEYS if k not in rules] + [d for d in DIFFICULTIES if d not in targets]
    if missing:
        raise ValueError(f"missing scoring rule or time target rows: {', '.join(missing)}")
    window, min_p = _num(rules["retry_window_days"]), _num(rules["min_problems"])
    rate, lookback = _pct(rules["strength_pass_rate"]), _num(rules["default_lookback_days"])
    not_seen, recurring = _num(rules["not_seen_days"]), _num(rules["recurring_min_sessions"])
    times = ", ".join(f"{d} {_num(targets[d])} min" for d in DIFFICULTIES)
    return "\n".join([
        "- Topic: an algorithm label. Topics belong to the problem: the labels of its passed sessions, or of "
        "all its sessions if it never passed. `problem_topics` lists them; a problem with two labels counts "
        "in both.",
        f"- Retry window: a problem's sessions within {window} days of the window's first session. The first "
        "session is the cold attempt; the rest are retries. A window is scored by its cold attempt only, and "
        "a problem by its latest window (`counted_attempts`: `is_latest = 1`, `scorable = 1`).",
        f"- Passed in time: the cold attempt passed within its difficulty's target: {times}. Solved means "
        "passed at any time.",
        f"- Lookback: {lookback} days unless the question says otherwise. A problem counts when its latest "
        "cold attempt is inside the lookback.",
        f"- Topic verdicts, over the problems in the lookback: none → not_practiced; fewer than {min_p} → "
        f"needs_more_reps; {min_p} or more with a passed-in-time rate of {rate} or more → strength; under "
        f"{rate} → struggle.",
        f"- Ranking (worst or best N): only topics with {min_p} or more problems, by passed-in-time rate. "
        "Include every topic tied at the cutoff; if fewer topics qualify than asked, say so.",
        f"- Not seen in a while: no session in the last {not_seen} days, oldest first.",
        "- Gaps (\"what do I keep missing\"): over all of a topic's sessions in the lookback that failed "
        "(retries included) or passed over the time target (`over_time`). A theme is kept missing when it "
        f"appears in {recurring} or more such sessions. Read causes from `session_analysis.failure_explanation` "
        "and `timeline_summary`. A theme that appears only before the lookback is not a current gap; you may "
        "mention it as dated history.",
    ])


def render_limits(settings: Settings) -> str:
    return (f"Your access is read-only. Each `run_sql` call runs one SELECT statement. A result shows at most "
            f"{settings.sql.max_rows} rows, and a query is stopped after {settings.sql.timeout_s} seconds.")


def build_system_prompt(conn: sqlite3.Connection, *, settings: Settings) -> SystemPrompt:
    """Render the pinned agent prompt for the database behind `conn` (the read-only one in real use)."""
    prompt = load_prompt("agent", settings.prompts.get("agent", "v1"))
    schema = render_schema(conn)
    today = agent_today(settings)
    text = prompt.substitute({"today": today.isoformat(), "schema": schema,
                              "definitions": render_definitions(conn), "limits": render_limits(settings)})
    return SystemPrompt(prompt=prompt, text=text, today=today,
                        schema_sha256=hashlib.sha256(schema.encode()).hexdigest())
