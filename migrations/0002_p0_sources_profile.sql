-- P0-2 Source Reliability Scoring (Source Profile)
-- Target DB: PostgreSQL
--
-- SAFE/ADDITIVE migration:
-- - Adds new profile columns to `sources`
-- - Does NOT modify existing semantics of source_type/source_tag/trust_score

BEGIN;

ALTER TABLE sources
  ADD COLUMN IF NOT EXISTS profile_type TEXT NULL,
  ADD COLUMN IF NOT EXISTS reliability_grade TEXT NULL,
  ADD COLUMN IF NOT EXISTS bias_vector JSONB NULL,
  ADD COLUMN IF NOT EXISTS historical_accuracy INTEGER NULL,
  ADD COLUMN IF NOT EXISTS notes TEXT NULL;

CREATE INDEX IF NOT EXISTS idx_sources_reliability_grade
  ON sources (reliability_grade);

CREATE INDEX IF NOT EXISTS idx_sources_profile_type
  ON sources (profile_type);

COMMIT;

