"""Cloud Function (gen2, Pub/Sub) — sink de Dead Letter Queue a NeonDB.

Se dispara con cada mensaje que cae a la DLQ (es decir, los documentos cuyos
reintentos en `doc-processor` se agotaron). Persiste el dead letter en una
tabla PostgreSQL en NeonDB para tener un registro auditable y poder
reprocesar más tarde.

El mensaje que llega aquí es el mensaje ORIGINAL de Pub/Sub (la notificación
de GCS). El detalle exacto de la excepción del worker vive en Cloud Logging;
acá registramos el qué (objeto), cuándo y cuántos intentos se agotaron.
"""

import base64
import json
import logging
import os

import functions_framework
import psycopg2
from psycopg2.extras import Json

logging.basicConfig(level=logging.INFO)

DATABASE_URL = os.environ["DATABASE_URL"]  # connection string de Neon (sslmode=require)

# Pub/Sub agrega este atributo a los mensajes reenviados a una DLQ.
DELIVERY_COUNT_ATTR = "CloudPubSubDeadLetterSourceDeliveryCount"

INSERT_SQL = """
    INSERT INTO dead_letter_documents
        (message_id, source_uri, bucket, object_name, event_type,
         delivery_count, error_reason, attributes)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""


@functions_framework.cloud_event
def on_dead_letter(cloud_event):
    """Entry point: recibe el CloudEvent de Pub/Sub con el dead letter."""
    message = cloud_event.data.get("message", {})
    attributes = message.get("attributes", {}) or {}

    message_id = message.get("messageId") or message.get("message_id")
    bucket = attributes.get("bucketId")
    object_name = attributes.get("objectId")
    event_type = attributes.get("eventType")
    source_uri = f"gs://{bucket}/{object_name}" if bucket and object_name else "unknown"

    if not bucket or not object_name:
        logging.warning(
            json.dumps(
                {
                    "event": "dead_letter_missing_fields",
                    "message_id": message_id,
                    "bucket": bucket,
                    "object": object_name,
                }
            )
        )

    delivery_count = attributes.get(DELIVERY_COUNT_ATTR)
    delivery_count = int(delivery_count) if delivery_count else None

    # (opcional) el payload original de la notificación de GCS, por si se quiere
    # inspeccionar más adelante.
    raw_payload = _decode_data(message.get("data"))

    logging.info(
        json.dumps(
            {
                "event": "dead_letter_received",
                "source": source_uri,
                "delivery_count": delivery_count,
                "message_id": message_id,
            }
        )
    )

    record_attributes = dict(attributes)
    if raw_payload is not None:
        record_attributes["_gcs_payload"] = raw_payload

    logging.info(json.dumps({"event": "db_connect_start", "source": source_uri}))
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                INSERT_SQL,
                (
                    message_id,
                    source_uri,
                    bucket,
                    object_name,
                    event_type,
                    delivery_count,
                    "retries_exhausted",
                    Json(record_attributes),
                ),
            )
        logging.info(
            json.dumps({"event": "dead_letter_persisted", "source": source_uri})
        )
    finally:
        conn.close()


def _decode_data(data):
    """El campo `data` viene en base64; intentamos decodificarlo a JSON/texto."""
    if not data:
        return None
    try:
        decoded = base64.b64decode(data).decode("utf-8")
    except Exception:  # noqa: BLE001
        logging.warning("dead_letter: fallo al decodificar base64 del payload")
        return None
    try:
        return json.loads(decoded)
    except json.JSONDecodeError:
        logging.info("dead_letter: payload decodificado como texto plano (no JSON)")
        return decoded