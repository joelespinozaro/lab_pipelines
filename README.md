# Laboratorio de Data Pipelines, Document Processing & Enterprise Integration

Pipeline event-driven en Google Cloud: subes una factura en PDF a un bucket y,
sin intervención, se lee con OCR (Document AI), se tokeniza la PII (Cloud DLP),
se convierte en embeddings (OpenAI) y queda indexada en Qdrant. Si algo falla,
Pub/Sub reintenta y, al agotar los intentos, el mensaje termina en una Dead
Letter Queue que se registra en PostgreSQL (Neon).

```
Cloud Storage ─▶ Pub/Sub ─push─▶ doc-processor ─▶ Document AI ─▶ DLP ─▶ OpenAI ─▶ Qdrant
                   │
                   └─ (5 intentos fallidos) ─▶ DLQ topic ─Eventarc─▶ dlq-handler ─▶ Neon
```

La guía paso a paso del laboratorio es el HTML que entrega el instructor.
Cada alumno trabaja en **su propio proyecto de GCP**.

## Estructura

```
variables.sh / variables.ps1   # el único archivo que editas (bash / PowerShell)
functions/doc-processor/       # worker: GCS → Document AI → DLP → OpenAI → Qdrant
functions/dlq-handler/         # sink de la DLQ → NeonDB
scripts/query_qdrant.py        # búsqueda semántica de validación
scripts/verificar.py           # diagnóstico: revisa recursos y permisos paso a paso
scripts/generar_facturas.py    # regenera las facturas de prueba
sql/schema.sql                 # tabla dead_letter_documents
document_samples/              # INV-2024-001.pdf … INV-2024-010.pdf (ficticias)
```

## Inicio rápido

```bash
git clone https://github.com/joelespinozaro/lab_pipelines.git
cd lab_pipelines
# edita el bloque "1) Tus valores" de variables.sh
source variables.sh
```

## Si algo no funciona

Con las variables cargadas:

```bash
python3 scripts/verificar.py
```

Revisa APIs, bucket, notificación, permisos de cada service account, la push
subscription, la DLQ y el trigger de Eventarc, e indica el paso de la guía que
hay que repetir. No modifica nada.

## Requisitos

- Proyecto de Google Cloud con facturación activa (rol Owner).
- API key de OpenAI, cluster gratuito de Qdrant Cloud y proyecto gratuito de Neon.
- Cloud Shell (recomendado) o una terminal con `gcloud` y `python3`.
