-- 0004_failure_types_v2.sql — failure types v2 (D-079, D-081): the `failure_type` CHECK loses
-- 'edge_case_missed' and gains 'unknown'.
--
-- Existing rows in session_analysis are copied into the rebuilt table, remapped by the session's status
-- (read from `sessions`, a fact):
--   edge_case_missed                    -> implementation_bug (same source; the two merged, D-079)
--   any type on a not_submitted session -> did_not_finish, source 'rule' (the verdict decides it now)
--   any type on an unknown session      -> unknown, source 'rule' (no verdict was captured)
--   everything else                     -> unchanged
-- A NULL failure_type ("not analyzed yet") stays NULL. failure_explanation, timeline_summary,
-- condenser_version and updated_at are kept as they are; no row is dropped. session_algorithms and
-- field_provenance are not touched (their rows point at session_id, which does not change).
--
-- SQLite can't change a CHECK in place, so the table is rebuilt: create, copy, drop, rename, recreate the
-- index (as 0003 did). migrate.py runs the file in one transaction with foreign keys off, so a failure
-- leaves the database at version 3. Re-running `tutor analyze --llm` afterwards writes v2 answers; this
-- migration makes no LLM calls.
CREATE TABLE session_analysis_new (
  session_id           TEXT PRIMARY KEY REFERENCES sessions(session_id),
  failure_type         TEXT CHECK (failure_type IN ('wrong_approach','implementation_bug',
                         'too_slow','did_not_finish','unknown','none')),
  failure_type_source  TEXT CHECK (failure_type_source IN ('rule','llm')),
  failure_explanation  TEXT,
  timeline_summary     TEXT,
  condenser_version    TEXT NOT NULL,
  updated_at           TEXT NOT NULL
);

INSERT INTO session_analysis_new (session_id, failure_type, failure_type_source, failure_explanation,
                                  timeline_summary, condenser_version, updated_at)
SELECT a.session_id,
       CASE
         WHEN a.failure_type IS NULL THEN NULL
         WHEN s.status = 'not_submitted' THEN 'did_not_finish'
         WHEN s.status = 'unknown' THEN 'unknown'
         WHEN a.failure_type = 'edge_case_missed' THEN 'implementation_bug'
         ELSE a.failure_type
       END,
       CASE
         WHEN a.failure_type IS NOT NULL AND s.status IN ('not_submitted', 'unknown') THEN 'rule'
         ELSE a.failure_type_source
       END,
       a.failure_explanation, a.timeline_summary, a.condenser_version, a.updated_at
FROM session_analysis a
LEFT JOIN sessions s ON s.session_id = a.session_id;

DROP TABLE session_analysis;
ALTER TABLE session_analysis_new RENAME TO session_analysis;
CREATE INDEX analysis_failure ON session_analysis(failure_type);
