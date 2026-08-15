#!/bin/bash

export PROJECT_ID=$(gcloud config get-value project)
export PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
export REGION=us-central1
export LOCATION=us
export ALUMNO=$USER

export BUCKET=docs-raw-${ALUMNO}-${PROJECT_ID}
export TOPIC=documents-ingest
export SUBSCRIPTION=documents-ingest-sub
export DLQ_TOPIC=documents-ingest-dlq
export DLQ_SUBSCRIPTION=documents-ingest-dlq-sub

export QDRANT_COLLECTION=documents
export QDRANT_URL=TU_QDRANT_URL
export QDRANT_APIKEY=TU_QDRANT_API_KEY

export DOC_PROCESSOR_DISPLAY_NAME=ocr-form-parser

# Secretos (NO los commitees):
export OPENAI_API_KEY=TU_OPENAI_API_KEY
export DATABASE_URL='postgresql://...sslmode=require'
