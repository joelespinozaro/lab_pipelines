#!/bin/bash
# Variables del laboratorio. Edita SOLO el bloque "1) Tus valores" y luego:
#     source variables.sh
# Puedes volver a ejecutarlo cuantas veces quieras (por ejemplo, si Cloud Shell
# se desconecta): recupera solo PROCESSOR_ID y RUN_URL si ya existen.

# ---------------------------------------------------------------------------
# 1) Tus valores (NO los commitees)
# ---------------------------------------------------------------------------
export QDRANT_URL=TU_QDRANT_URL                 # ej. https://xxxx.us-east4-0.gcp.cloud.qdrant.io:6333
export QDRANT_APIKEY=TU_QDRANT_API_KEY
export OPENAI_API_KEY=TU_OPENAI_API_KEY
export DATABASE_URL='postgresql://...sslmode=require'

export REGION=us-central1                       # región de Functions y del bucket
export LOCATION=us                              # multirregión de Document AI: us o eu

# ---------------------------------------------------------------------------
# 2) Proyecto (se toma de gcloud: cada alumno trabaja en su propio proyecto)
# ---------------------------------------------------------------------------
export PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT_ID" ]; then
  echo "ERROR: no hay proyecto activo. Ejecuta: gcloud config set project TU_PROJECT_ID"
  return 1 2>/dev/null || exit 1
fi
export PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')

# ---------------------------------------------------------------------------
# 3) Nombres derivados (no los edites)
# ---------------------------------------------------------------------------
# El project ID ya es único en todo GCP, así que el bucket también lo es.
export BUCKET=docs-raw-${PROJECT_ID}
export TOPIC=documents-ingest
export SUBSCRIPTION=documents-ingest-sub
export DLQ_TOPIC=documents-ingest-dlq
export DLQ_SUBSCRIPTION=documents-ingest-dlq-sub
export QDRANT_COLLECTION=documents
export EMBEDDING_MODEL=text-embedding-3-small
export DOC_PROCESSOR_DISPLAY_NAME=ocr-form-parser

# Identidades que usa el laboratorio
export RUN_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"        # corre las functions y compila
export PUBSUB_SA="service-${PROJECT_NUMBER}@gcp-sa-pubsub.iam.gserviceaccount.com"   # service agent de Pub/Sub
export INVOKER_SA="pubsub-invoker@${PROJECT_ID}.iam.gserviceaccount.com"        # firma el push a doc-processor
export DLQ_TRIGGER_SA="dlq-eventarc-invoker@${PROJECT_ID}.iam.gserviceaccount.com"  # invoca dlq-handler

# ---------------------------------------------------------------------------
# 4) Valores que se crean durante el lab: se recuperan si ya existen
# ---------------------------------------------------------------------------
if [ -z "$PROCESSOR_ID" ]; then
  export PROCESSOR_ID=$(curl -s \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "x-goog-user-project: ${PROJECT_ID}" \
    "https://${LOCATION}-documentai.googleapis.com/v1/projects/${PROJECT_ID}/locations/${LOCATION}/processors" \
    | python3 -c "import sys, json
try:
    ps = json.load(sys.stdin).get('processors', [])
    print(next(p['name'].split('/')[-1] for p in ps if p.get('displayName') == '${DOC_PROCESSOR_DISPLAY_NAME}'))
except Exception:
    pass" 2>/dev/null)
fi
if [ -z "$RUN_URL" ]; then
  export RUN_URL=$(gcloud functions describe doc-processor --region="$REGION" \
    --format='value(serviceConfig.uri)' 2>/dev/null)
fi

# ---------------------------------------------------------------------------
# 5) Resumen y validación
# ---------------------------------------------------------------------------
echo "PROJECT_ID=$PROJECT_ID   PROJECT_NUMBER=$PROJECT_NUMBER"
echo "BUCKET=$BUCKET"
echo "PROCESSOR_ID=${PROCESSOR_ID:-(se crea en el paso 7)}"
echo "RUN_URL=${RUN_URL:-(se crea en el paso 8)}"
for v in QDRANT_URL QDRANT_APIKEY OPENAI_API_KEY DATABASE_URL; do
  eval "val=\${$v}"   # compatible con bash y zsh (macOS)
  case "$val" in
    TU_*|*'...'*|"") echo "AVISO: $v todavía tiene el valor de ejemplo. Edítalo arriba." ;;
  esac
done
case "$QDRANT_URL" in
  */) echo "AVISO: QDRANT_URL no debe terminar en '/'." ;;
esac
