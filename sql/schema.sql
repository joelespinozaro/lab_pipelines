-- Tabla en NeonDB donde la function `dlq-handler` registra los documentos
-- cuyos reintentos se agotaron (mensajes que cayeron a la Dead Letter Queue).
--
-- Ejecutar este script desde el SQL Editor de Neon (o con psql) una sola vez,
-- al inicio del Lab 4.

CREATE TABLE IF NOT EXISTS dead_letter_documents (
    id              BIGSERIAL PRIMARY KEY,
    message_id      TEXT,                      -- ID del mensaje de Pub/Sub
    source_uri      TEXT NOT NULL,             -- gs://bucket/objeto
    bucket          TEXT,
    object_name     TEXT,
    event_type      TEXT,                      -- p.ej. OBJECT_FINALIZE
    delivery_count  INT,                       -- intentos de entrega agotados
    error_reason    TEXT DEFAULT 'retries_exhausted',
    attributes      JSONB,                     -- atributos completos del mensaje
    failed_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_dlq_source    ON dead_letter_documents (source_uri);
CREATE INDEX IF NOT EXISTS idx_dlq_failed_at ON dead_letter_documents (failed_at DESC);

-- Consulta para verificar el escenario de fallo:
--   SELECT source_uri, delivery_count, error_reason, failed_at
--   FROM dead_letter_documents
--   ORDER BY failed_at DESC;