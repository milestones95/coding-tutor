-- 0005_part2_scoring.sql — Part 2 scoring: two rule tables and two views (architecture §17.4;
-- D-073, D-074, D-075; numbered 0005 by D-081).
--
-- Existing rows: untouched. This migration only adds tables and views; no row in any existing table is
-- read for writing, changed or dropped, and nothing is rebuilt. Re-running costs nothing (no LLM calls).
--
-- scoring_rules / time_targets hold every number the Part 2 rules use (retry window 14 days, 5 problems,
-- 80%, 60-day lookback and not-seen, 2 sessions for a recurring theme; 15 / 25 / 40 min targets). The
-- views read them, so a number lives in one place. Changing one is a new migration, a prompt version
-- bump (the agent's $definitions are rendered from these tables) and a dev eval run.
--
-- problem_topics: a problem's topics are the labels of its passed sessions, or of all its sessions if it
-- never passed (D-073). counted_attempts: one row per 14-day retry window, scored by its first (cold)
-- session; a window is anchored at its own first session, so retries never extend it (D-074). The views
-- hold no date filter: the lookback is the agent's WHERE.
CREATE TABLE scoring_rules (
  key    TEXT PRIMARY KEY,
  value  REAL NOT NULL
);
INSERT INTO scoring_rules (key, value) VALUES
  ('retry_window_days',      14),
  ('min_problems',            5),
  ('strength_pass_rate',      0.8),
  ('default_lookback_days',  60),
  ('not_seen_days',          60),
  ('recurring_min_sessions',  2);

CREATE TABLE time_targets (
  difficulty  TEXT PRIMARY KEY CHECK (difficulty IN ('Easy','Medium','Hard')),
  target_min  REAL NOT NULL
);
INSERT INTO time_targets (difficulty, target_min) VALUES
  ('Easy', 15), ('Medium', 25), ('Hard', 40);

CREATE VIEW problem_topics AS
WITH passed AS (
  SELECT DISTINCT s.slug, a.label
  FROM sessions s JOIN session_algorithms a ON a.session_id = s.session_id
  WHERE s.status = 'passed'),
any_label AS (
  SELECT DISTINCT s.slug, a.label
  FROM sessions s JOIN session_algorithms a ON a.session_id = s.session_id)
SELECT slug, label, 'passed' AS topic_source FROM passed
UNION ALL
SELECT slug, label, 'unpassed' FROM any_label
WHERE slug NOT IN (SELECT slug FROM passed);

CREATE VIEW counted_attempts AS
WITH RECURSIVE
ordered AS (
  SELECT session_id, slug, attempted_at_utc,
         ROW_NUMBER() OVER (PARTITION BY slug ORDER BY attempted_at_utc, session_id) AS rn
  FROM sessions),
rule AS (SELECT value AS days FROM scoring_rules WHERE key = 'retry_window_days'),
win (slug, session_id, rn, window_no, window_start, is_cold) AS (
  SELECT slug, session_id, rn, 1, attempted_at_utc, 1 FROM ordered WHERE rn = 1
  UNION ALL
  SELECT o.slug, o.session_id, o.rn,
         w.window_no + (julianday(o.attempted_at_utc) - julianday(w.window_start) >= r.days),
         CASE WHEN julianday(o.attempted_at_utc) - julianday(w.window_start) >= r.days
              THEN o.attempted_at_utc ELSE w.window_start END,
         (julianday(o.attempted_at_utc) - julianday(w.window_start) >= r.days)
  FROM win w
  JOIN ordered o ON o.slug = w.slug AND o.rn = w.rn + 1
  CROSS JOIN rule r)
SELECT w.slug,
       w.window_no,
       w.session_id                                         AS cold_session_id,
       s.attempted_at_utc,
       s.attempted_date_local,
       p.difficulty,
       s.status,
       s.time_to_finish_min,
       t.target_min,
       (s.status <> 'unknown')                              AS scorable,
       (s.status = 'passed')                                AS solved,
       (s.status = 'passed' AND s.time_to_finish_min <= t.target_min) AS passed_in_time,
       (SELECT COUNT(*) FROM win x
         WHERE x.slug = w.slug AND x.window_no = w.window_no) AS sessions_in_window,
       (w.window_no = (SELECT MAX(y.window_no) FROM win y WHERE y.slug = w.slug)) AS is_latest
FROM win w
JOIN sessions s     ON s.session_id = w.session_id
JOIN problems p     ON p.slug = w.slug
JOIN time_targets t ON t.difficulty = p.difficulty
WHERE w.is_cold = 1;