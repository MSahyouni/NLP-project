-- P0-1 Entity Intelligence Layer (Canonical)
-- Target DB: PostgreSQL
--
-- Important:
-- - This migration is SAFE/ADDITIVE.
-- - It does NOT alter the legacy `entities` table (mention-level).

BEGIN;

-- 1) canonical_entities
CREATE TABLE IF NOT EXISTS canonical_entities (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL CHECK (type IN ('person', 'org', 'location')),
  canonical_name TEXT NOT NULL,
  aliases JSONB NOT NULL DEFAULT '[]'::jsonb,
  confidence DOUBLE PRECISION NOT NULL DEFAULT 0.5,
  meta_data JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_canonical_entities_type_name
  ON canonical_entities (type, canonical_name);

-- 2) entity_mentions (links canonical_entities <-> documents)
CREATE TABLE IF NOT EXISTS entity_mentions (
  id TEXT PRIMARY KEY,
  canonical_entity_id TEXT NOT NULL REFERENCES canonical_entities(id) ON DELETE CASCADE,
  document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  span_text TEXT NOT NULL,
  start_offset INTEGER NOT NULL,
  end_offset INTEGER NOT NULL,
  confidence DOUBLE PRECISION NOT NULL DEFAULT 0.5,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_entity_mentions_canonical_entity
  ON entity_mentions (canonical_entity_id);
CREATE INDEX IF NOT EXISTS idx_entity_mentions_document
  ON entity_mentions (document_id);
CREATE INDEX IF NOT EXISTS idx_entity_mentions_created
  ON entity_mentions (created_at);

-- 3) entity_relations (between canonical entities)
CREATE TABLE IF NOT EXISTS entity_relations (
  id TEXT PRIMARY KEY,
  source_canonical_entity_id TEXT NOT NULL REFERENCES canonical_entities(id) ON DELETE CASCADE,
  target_canonical_entity_id TEXT NOT NULL REFERENCES canonical_entities(id) ON DELETE CASCADE,
  relation_type TEXT NOT NULL,
  confidence DOUBLE PRECISION NOT NULL DEFAULT 0.5,
  evidence_document_id TEXT NULL REFERENCES documents(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_entity_relations_src
  ON entity_relations (source_canonical_entity_id);
CREATE INDEX IF NOT EXISTS idx_entity_relations_tgt
  ON entity_relations (target_canonical_entity_id);
CREATE INDEX IF NOT EXISTS idx_entity_relations_type
  ON entity_relations (relation_type);
CREATE INDEX IF NOT EXISTS idx_entity_relations_created
  ON entity_relations (created_at);

COMMIT;

