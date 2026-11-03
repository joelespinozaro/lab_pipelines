# Variables del laboratorio para Windows PowerShell.
# Edita SOLO el bloque "1) Tus valores" y luego ejecútalo con:
#     . .\variables.ps1
# Puedes volver a ejecutarlo: recupera PROCESSOR_ID y RUN_URL si ya existen.

# 1) Tus valores (NO los commitees)
$env:QDRANT_URL     = "TU_QDRANT_URL"        # ej. https://xxxx.us-east4-0.gcp.cloud.qdrant.io:6333
$env:QDRANT_APIKEY  = "TU_QDRANT_API_KEY"
$env:OPENAI_API_KEY = "TU_OPENAI_API_KEY"
$env:DATABASE_URL   = "postgresql://...sslmode=require"

$env:REGION   = "us-central1"
$env:LOCATION = "us"

# 2) Proyecto (cada alumno trabaja en su propio proyecto)
$env:PROJECT_ID = (gcloud config get-value project 2>$null)
if (-not $env:PROJECT_ID) {
  Write-Host "ERROR: no hay proyecto activo. Ejecuta: gcloud config set project TU_PROJECT_ID"
  return
}
$env:PROJECT_NUMBER = (gcloud projects describe $env:PROJECT_ID --format='value(projectNumber)')

# 3) Nombres derivados (no los edites)
$env:BUCKET            = "docs-raw-$($env:PROJECT_ID)"
$env:TOPIC             = "documents-ingest"
$env:SUBSCRIPTION      = "documents-ingest-sub"
$env:DLQ_TOPIC         = "documents-ingest-dlq"
$env:DLQ_SUBSCRIPTION  = "documents-ingest-dlq-sub"
$env:QDRANT_COLLECTION = "documents"
$env:EMBEDDING_MODEL   = "text-embedding-3-small"
$env:DOC_PROCESSOR_DISPLAY_NAME = "ocr-form-parser"

$env:RUN_SA         = "$($env:PROJECT_NUMBER)-compute@developer.gserviceaccount.com"
$env:PUBSUB_SA      = "service-$($env:PROJECT_NUMBER)@gcp-sa-pubsub.iam.gserviceaccount.com"
$env:INVOKER_SA     = "pubsub-invoker@$($env:PROJECT_ID).iam.gserviceaccount.com"
$env:DLQ_TRIGGER_SA = "dlq-eventarc-invoker@$($env:PROJECT_ID).iam.gserviceaccount.com"

# 4) Valores que se crean durante el lab: se recuperan si ya existen
if (-not $env:PROCESSOR_ID) {
  try {
    $token = gcloud auth print-access-token
    $list  = Invoke-RestMethod -Uri "https://$($env:LOCATION)-documentai.googleapis.com/v1/projects/$($env:PROJECT_ID)/locations/$($env:LOCATION)/processors" `
             -Headers @{ Authorization = "Bearer $token"; "x-goog-user-project" = $env:PROJECT_ID }
    $p = $list.processors | Where-Object { $_.displayName -eq $env:DOC_PROCESSOR_DISPLAY_NAME } | Select-Object -First 1
    if ($p) { $env:PROCESSOR_ID = $p.name.Split('/')[-1] }
  } catch { }
}
if (-not $env:RUN_URL) {
  $env:RUN_URL = (gcloud functions describe doc-processor --region=$env:REGION --format='value(serviceConfig.uri)' 2>$null)
}

# 5) Resumen
Write-Host "PROJECT_ID=$($env:PROJECT_ID)   PROJECT_NUMBER=$($env:PROJECT_NUMBER)"
Write-Host "BUCKET=$($env:BUCKET)"
Write-Host "PROCESSOR_ID=$(if ($env:PROCESSOR_ID) { $env:PROCESSOR_ID } else { '(se crea en el paso 7)' })"
Write-Host "RUN_URL=$(if ($env:RUN_URL) { $env:RUN_URL } else { '(se crea en el paso 8)' })"
foreach ($v in "QDRANT_URL","QDRANT_APIKEY","OPENAI_API_KEY","DATABASE_URL") {
  $val = [Environment]::GetEnvironmentVariable($v)
  if (-not $val -or $val -like "TU_*" -or $val -like "*...*") { Write-Host "AVISO: $v todavía tiene el valor de ejemplo. Edítalo arriba." }
}
