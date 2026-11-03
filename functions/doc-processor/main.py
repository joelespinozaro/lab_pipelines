"""Cloud Function (gen2, HTTP) — worker del pipeline de ingesta de documentos.

Flujo por cada documento subido a Cloud Storage:
  1. Recibe la notificación de GCS reenviada por Pub/Sub (push subscription).
  2. Descarga el documento del bucket.
  3. Document AI (FORM_PARSER): OCR + extracción de tablas y form fields.
  4. Cloud DLP: tokeniza/deidentifica PII (emails, teléfonos, tarjetas, etc.).
  5. OpenAI: genera embeddings del texto (chunked).
  6. Qdrant: upsert de los vectores + metadata.

Contrato de errores: si algo falla, la función devuelve HTTP 500. Pub/Sub
reintenta la entrega; al agotar `max-delivery-attempts` el mensaje cae a la DLQ,
donde la function `dlq-handler` lo persiste en NeonDB.
"""

import json
import logging
import os
import uuid

import functions_framework
from google.api_core import exceptions as gapi_exceptions
from google.cloud import documentai_v1 as documentai
from google.cloud import dlp_v2
from google.cloud import storage
import openai
from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logging.basicConfig(level=logging.INFO)

# --- Configuración (env vars) ---------------------------------------------
PROJECT_ID = os.environ["PROJECT_ID"]
LOCATION = os.environ["LOCATION"]                 # location de Document AI (ej. "us")
PROCESSOR_ID = os.environ["PROCESSOR_ID"]
QDRANT_URL = os.environ["QDRANT_URL"]
QDRANT_APIKEY = os.environ["QDRANT_APIKEY"]
QDRANT_COLLECTION = os.environ.get("QDRANT_COLLECTION", "documents")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")
# Dimensión del vector según el modelo (la colección se crea con este tamaño).
EMBEDDING_DIMS = {"text-embedding-3-small": 1536, "text-embedding-3-large": 3072}
EMBEDDING_DIM = EMBEDDING_DIMS.get(EMBEDDING_MODEL, 1536)

# Extensión -> MIME type que Document AI espera.
MIME_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}
DOCUMENT_EXTENSIONS = tuple(MIME_TYPES)

# Cloud DLP acepta hasta ~0,5 MB por request: enviamos el texto en tramos.
DLP_SEGMENT_CHARS = 50_000

# --- Clientes (se crean una vez por instancia) ----------------------------
docai_client = documentai.DocumentProcessorServiceClient(
    client_options={"api_endpoint": f"{LOCATION}-documentai.googleapis.com"}
)
PROCESSOR_NAME = f"projects/{PROJECT_ID}/locations/{LOCATION}/processors/{PROCESSOR_ID}"

gcs_client = storage.Client()

dlp_client = dlp_v2.DlpServiceClient()
DLP_PARENT = f"projects/{PROJECT_ID}/locations/global"

openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

INFO_TYPES = [
    {"name": "EMAIL_ADDRESS"},
    {"name": "PHONE_NUMBER"},
    {"name": "CREDIT_CARD_NUMBER"},
    {"name": "PERSON_NAME"},
    {"name": "IBAN_CODE"},
    {"name": "IP_ADDRESS"},
]

DEIDENTIFY_CONFIG = {
    "info_type_transformations": {
        "transformations": [
            {"primitive_transformation": {"replace_with_info_type_config": {}}}
        ]
    }
}


# ==========================================================================
# Entry point
# ==========================================================================
@functions_framework.http
def handle_event(request):
    """Punto de entrada HTTP invocado por la push subscription de Pub/Sub."""
    try:
        envelope = request.get_json(silent=True)
        if not envelope or "message" not in envelope:
            logging.warning("Request sin envelope Pub/Sub válido")
            return ("bad request", 400)

        msg = envelope["message"]
        attributes = msg.get("attributes", {})
        bucket = attributes.get("bucketId")
        object_name = attributes.get("objectId")
        event_type = attributes.get("eventType")
        message_id = msg.get("messageId") or msg.get("message_id")

        logging.info(
            json.dumps(
                {
                    "event": "event_received",
                    "message_id": message_id,
                    "event_type": event_type,
                    "bucket": bucket,
                    "object": object_name,
                }
            )
        )

        if event_type != "OBJECT_FINALIZE":
            logging.info(f"Ignorando evento {event_type}")
            return ("", 204)

        if not object_name or not object_name.lower().endswith(DOCUMENT_EXTENSIONS):
            logging.info(f"Ignorando archivo no documental: {object_name}")
            return ("", 204)

        source = f"gs://{bucket}/{object_name}"
        logging.info(f"Procesando {source}")

        # 1) Descargar
        logging.info(json.dumps({"event": "gcs_download_start", "source": source}))
        blob = gcs_client.bucket(bucket).blob(object_name)
        content = blob.download_as_bytes()
        logging.info(
            json.dumps(
                {"event": "gcs_download_done", "source": source, "size_bytes": len(content)}
            )
        )
        mime_type = MIME_TYPES[os.path.splitext(object_name.lower())[1]]

        # 2) Document AI (OCR + estructura)
        document = _process_with_docai(content, mime_type).document
        extracted = {
            "source": source,
            "pages": len(document.pages),
            "tables": _extract_tables(document),
            "form_fields": _extract_form_fields(document),
        }
        logging.info(
            json.dumps(
                {
                    "event": "extracted",
                    "source": source,
                    "pages": extracted["pages"],
                    "n_tables": len(extracted["tables"]),
                    "n_form_fields": len(extracted["form_fields"]),
                }
            )
        )

        # 3) DLP (tokenización de PII)
        logging.info(
            json.dumps(
                {"event": "dlp_start", "source": source, "text_length": len(document.text)}
            )
        )
        clean_text = deidentify_text(document.text)
        extracted["pii_redacted"] = True
        logging.info(
            json.dumps(
                {
                    "event": "dlp_done",
                    "source": source,
                    "original_length": len(document.text),
                    "clean_length": len(clean_text),
                }
            )
        )

        # 4) + 5) Embeddings (OpenAI) + upsert a Qdrant
        n_chunks = embed_and_upsert(clean_text, source)
        extracted["chunks_indexed"] = n_chunks
        logging.info(
            json.dumps({"event": "indexed", "source": source, "chunks": n_chunks})
        )

        return ("", 204)

    except Exception as e:  # noqa: BLE001 — queremos 500 para que Pub/Sub reintente
        logging.exception(f"Falló el procesamiento del evento: {e}")
        return (f"error: {e}", 500)


# ==========================================================================
# Document AI
# ==========================================================================
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    retry=retry_if_exception_type(
        (
            gapi_exceptions.ServiceUnavailable,
            gapi_exceptions.DeadlineExceeded,
            gapi_exceptions.InternalServerError,
        )
    ),
    reraise=True,
)
def _process_with_docai(content, mime_type):
    """Llama a Document AI con reintentos sobre errores transitorios."""
    raw_document = documentai.RawDocument(content=content, mime_type=mime_type)
    req = documentai.ProcessRequest(name=PROCESSOR_NAME, raw_document=raw_document)
    return docai_client.process_document(request=req)


def _extract_tables(document):
    tables = []
    for page in document.pages:
        for table in page.tables:
            rows = []
            for row in list(table.header_rows) + list(table.body_rows):
                cells = [
                    _text_from_layout(cell.layout, document.text)
                    for cell in row.cells
                ]
                rows.append(cells)
            tables.append(rows)
    return tables


def _extract_form_fields(document):
    fields = {}
    for page in document.pages:
        for ff in page.form_fields:
            key = _text_from_layout(ff.field_name, document.text).strip().rstrip(":")
            val = _text_from_layout(ff.field_value, document.text).strip()
            if key:
                fields[key] = val
    return fields


def _text_from_layout(layout, full_text):
    chunks = []
    for segment in layout.text_anchor.text_segments:
        start = int(segment.start_index) if segment.start_index else 0
        end = int(segment.end_index)
        chunks.append(full_text[start:end])
    return "".join(chunks)


# ==========================================================================
# Cloud DLP
# ==========================================================================
def deidentify_text(text):
    """Tokeniza la PII. Documentos largos se envían en tramos para no
    superar el límite por request de DLP (antes se truncaba en silencio)."""
    if not text:
        return text
    parts = []
    for start in range(0, len(text), DLP_SEGMENT_CHARS):
        request = {
            "parent": DLP_PARENT,
            "deidentify_config": DEIDENTIFY_CONFIG,
            "inspect_config": {"info_types": INFO_TYPES},
            "item": {"value": text[start:start + DLP_SEGMENT_CHARS]},
        }
        parts.append(dlp_client.deidentify_content(request=request).item.value)
    return "".join(parts)


# ==========================================================================
# Embeddings (OpenAI) + Qdrant
# ==========================================================================
def chunk_text(text, chunk_size=800, overlap=100):
    """Chunking simple por caracteres con overlap. En producción: semantic chunking."""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


# Solo errores transitorios: red, timeout, 429 y 5xx. Un 401 (key inválida)
# es permanente y NO se reintenta aquí: sube de inmediato a handle_event.
OPENAI_TRANSIENT_ERRORS = (
    openai.APIConnectionError,  # incluye APITimeoutError
    openai.RateLimitError,
    openai.InternalServerError,
)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=20),
    retry=retry_if_exception_type(OPENAI_TRANSIENT_ERRORS),
    reraise=True,
)
def embed(texts):
    """Genera embeddings con OpenAI. Una API key inválida produce un 401
    (no transitorio): no se reintenta, el error sube a handle_event ->
    HTTP 500 -> reintentos de Pub/Sub -> DLQ."""
    resp = openai_client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [d.embedding for d in resp.data]


def embed_and_upsert(text, source):
    chunks = chunk_text(text)
    if not chunks:
        logging.warning(json.dumps({"event": "embed_skip", "source": source, "reason": "no_chunks"}))
        return 0
    logging.info(
        json.dumps({"event": "embed_start", "source": source, "n_chunks": len(chunks)})
    )
    vectors = embed(chunks)
    # ID determinístico (source + índice de chunk): reprocesar el mismo
    # documento sobrescribe sus puntos en vez de duplicarlos. Pub/Sub entrega
    # "al menos una vez", así que el upsert tiene que ser idempotente.
    points = [
        PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source}#{i}")),
            vector=vec,
            payload={"text": chunk, "source": source, "chunk_idx": i},
        )
        for i, (chunk, vec) in enumerate(zip(chunks, vectors))
    ]
    client = _get_qdrant_client()
    _ensure_collection(client)
    client.upsert(collection_name=QDRANT_COLLECTION, points=points)
    return len(points)


def _get_qdrant_client():
    """Qdrant Cloud: autenticación con API key."""
    return QdrantClient(url=QDRANT_URL, api_key=QDRANT_APIKEY)


def _ensure_collection(client):
    if client.collection_exists(QDRANT_COLLECTION):
        logging.info(
            json.dumps({"event": "qdrant_collection_exists", "collection": QDRANT_COLLECTION})
        )
        return
    logging.info(
        json.dumps({"event": "qdrant_collection_create", "collection": QDRANT_COLLECTION})
    )
    try:
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )
    except Exception:  # noqa: BLE001
        # Carga masiva: otra instancia pudo crearla en paralelo. Si ya existe, seguimos.
        if not client.collection_exists(QDRANT_COLLECTION):
            raise