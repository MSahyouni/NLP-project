-- P0-3: Event Intelligence Schema (additive)
-- هدف: إضافة حقول facts vs assessment داخل جدول events بدون كسر المسارات الحالية.
-- ملاحظة: هذا الملف موجّه لـ PostgreSQL. استخدمه كـ migration script.

BEGIN;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS what_happened TEXT;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS where_text TEXT;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS when_ts TIMESTAMP;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS actor_canonical_entity_ids JSONB DEFAULT '[]'::jsonb;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS assessment_text TEXT;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS intel_confidence INTEGER;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS sources_document_ids JSONB DEFAULT '[]'::jsonb;

ALTER TABLE events
  ADD COLUMN IF NOT EXISTS competing_hypotheses JSONB DEFAULT '[]'::jsonb;

-- Optional indexes for common queries
CREATE INDEX IF NOT EXISTS idx_events_when_ts ON events(when_ts);

COMMIT;

