-- P0-4: Indicators & Warnings (I&W) Engine
-- Additive tables: indicators, indicator_hits

BEGIN;

CREATE TABLE IF NOT EXISTS indicators (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT,
  severity INTEGER NOT NULL DEFAULT 3,
  rule_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  time_window_hours INTEGER NOT NULL DEFAULT 24,
  is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_indicators_enabled ON indicators(is_enabled);
CREATE INDEX IF NOT EXISTS idx_indicators_severity ON indicators(severity);
CREATE INDEX IF NOT EXISTS idx_indicators_created ON indicators(created_at);

CREATE TABLE IF NOT EXISTS indicator_hits (
  id TEXT PRIMARY KEY,
  indicator_id TEXT NOT NULL REFERENCES indicators(id) ON DELETE CASCADE,
  event_id TEXT REFERENCES events(id) ON DELETE SET NULL,
  document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
  hit_time TIMESTAMP NOT NULL,
  evidence_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_indicator_hits_indicator ON indicator_hits(indicator_id);
CREATE INDEX IF NOT EXISTS idx_indicator_hits_hit_time ON indicator_hits(hit_time);
CREATE INDEX IF NOT EXISTS idx_indicator_hits_created ON indicator_hits(created_at);
CREATE INDEX IF NOT EXISTS idx_indicator_hits_event ON indicator_hits(event_id);
CREATE INDEX IF NOT EXISTS idx_indicator_hits_document ON indicator_hits(document_id);

COMMIT;

