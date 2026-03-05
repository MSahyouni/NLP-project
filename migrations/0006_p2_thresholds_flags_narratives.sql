-- P2: Early-warning thresholds + content flags + narrative rules/hits (additive)

BEGIN;

-- Early warning thresholds
CREATE TABLE IF NOT EXISTS early_warning_thresholds (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL DEFAULT 'global',
  scope_value TEXT,
  metric TEXT NOT NULL,
  value DOUBLE PRECISION NOT NULL,
  is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ew_thresholds_metric ON early_warning_thresholds(metric);
CREATE INDEX IF NOT EXISTS idx_ew_thresholds_scope ON early_warning_thresholds(scope, scope_value);
CREATE INDEX IF NOT EXISTS idx_ew_thresholds_enabled ON early_warning_thresholds(is_enabled);

-- Content flags
CREATE TABLE IF NOT EXISTS content_flags (
  id TEXT PRIMARY KEY,
  object_type TEXT NOT NULL,
  object_id TEXT NOT NULL,
  flag_type TEXT NOT NULL,
  severity INTEGER NOT NULL DEFAULT 3,
  status TEXT NOT NULL DEFAULT 'open',
  rationale_text TEXT,
  evidence_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_by TEXT,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_content_flags_object ON content_flags(object_type, object_id);
CREATE INDEX IF NOT EXISTS idx_content_flags_type ON content_flags(flag_type);
CREATE INDEX IF NOT EXISTS idx_content_flags_status ON content_flags(status);
CREATE INDEX IF NOT EXISTS idx_content_flags_created ON content_flags(created_at);

-- Narrative rules + hits
CREATE TABLE IF NOT EXISTS narrative_rules (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT,
  rule_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  time_window_hours INTEGER NOT NULL DEFAULT 24,
  is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_narrative_rules_enabled ON narrative_rules(is_enabled);
CREATE INDEX IF NOT EXISTS idx_narrative_rules_created ON narrative_rules(created_at);

CREATE TABLE IF NOT EXISTS narrative_hits (
  id TEXT PRIMARY KEY,
  rule_id TEXT NOT NULL REFERENCES narrative_rules(id) ON DELETE CASCADE,
  document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  hit_time TIMESTAMP NOT NULL,
  score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
  evidence_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_narrative_hits_rule ON narrative_hits(rule_id);
CREATE INDEX IF NOT EXISTS idx_narrative_hits_doc ON narrative_hits(document_id);
CREATE INDEX IF NOT EXISTS idx_narrative_hits_hit_time ON narrative_hits(hit_time);
CREATE INDEX IF NOT EXISTS idx_narrative_hits_created ON narrative_hits(created_at);

COMMIT;

