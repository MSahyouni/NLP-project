-- P0-7 Document Embeddings (للبحث الدلالي)
-- تخزين متجهات التضمين للمستندات (اختياري عند تفعيل AI_SEARCH_SEMANTIC)
-- Target DB: PostgreSQL

BEGIN;

CREATE TABLE IF NOT EXISTS document_embeddings (
    document_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    embedding_json JSONB NOT NULL,
    model_version TEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_document_embeddings_updated
ON document_embeddings(updated_at);

COMMIT;
