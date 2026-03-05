-- P1-1: Hypothesis tracking (additive)

BEGIN;

-- Event judgment fields (AI vs Analyst) added additively
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS ai_assessment_text TEXT;
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS ai_confidence INTEGER;
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS ai_generated_at TIMESTAMP;
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS analyst_judgment_text TEXT;
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS analyst_confidence_override INTEGER;
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS analyst_overridden_at TIMESTAMP;
ALTER TABLE events
  ADD COLUMN IF NOT EXISTS analyst_overridden_by TEXT;

CREATE TABLE IF NOT EXISTS hypotheses (
  id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT,
  status TEXT NOT NULL DEFAULT 'open',
  confidence INTEGER,
  created_by TEXT,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
  meta_data JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_hypotheses_event ON hypotheses(event_id);
CREATE INDEX IF NOT EXISTS idx_hypotheses_status ON hypotheses(status);
CREATE INDEX IF NOT EXISTS idx_hypotheses_created ON hypotheses(created_at);

CREATE TABLE IF NOT EXISTS hypothesis_evidence (
  id TEXT PRIMARY KEY,
  hypothesis_id TEXT NOT NULL REFERENCES hypotheses(id) ON DELETE CASCADE,
  document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
  stance TEXT NOT NULL DEFAULT 'support',
  note TEXT,
  created_by TEXT,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  meta_data JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_hypothesis_evidence_hyp ON hypothesis_evidence(hypothesis_id);
CREATE INDEX IF NOT EXISTS idx_hypothesis_evidence_doc ON hypothesis_evidence(document_id);
CREATE INDEX IF NOT EXISTS idx_hypothesis_evidence_created ON hypothesis_evidence(created_at);

COMMIT;

