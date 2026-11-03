"""Diagnóstico del laboratorio: revisa cada recurso, permiso y configuración.

Ejecutar desde la raíz del repo, con las variables ya cargadas
(source variables.sh  o  . .\\variables.ps1):

    python3 scripts/verificar.py            # todo lo que exista hasta ahora
    python3 scripts/verificar.py --hasta 10 # solo hasta el paso 10

Cada línea dice OK o FALTA, el paso de la guía donde se configura y cómo
arreglarlo. No modifica nada: solo lee.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

GCLOUD = shutil.which("gcloud") or "gcloud"
E = os.environ.get

PROJECT_ID = E("PROJECT_ID", "")
PROJECT_NUMBER = E("PROJECT_NUMBER", "")
REGION = E("REGION", "us-central1")
BUCKET = E("BUCKET", "")
TOPIC = E("TOPIC", "documents-ingest")
SUBSCRIPTION = E("SUBSCRIPTION", "documents-ingest-sub")
DLQ_TOPIC = E("DLQ_TOPIC", "documents-ingest-dlq")
RUN_SA = E("RUN_SA") or f"{PROJECT_NUMBER}-compute@developer.gserviceaccount.com"
PUBSUB_SA = E("PUBSUB_SA") or f"service-{PROJECT_NUMBER}@gcp-sa-pubsub.iam.gserviceaccount.com"
INVOKER_SA = E("INVOKER_SA") or f"pubsub-invoker@{PROJECT_ID}.iam.gserviceaccount.com"
DLQ_TRIGGER_SA = E("DLQ_TRIGGER_SA") or f"dlq-eventarc-invoker@{PROJECT_ID}.iam.gserviceaccount.com"

APIS = [
    "storage.googleapis.com", "pubsub.googleapis.com", "run.googleapis.com",
    "cloudfunctions.googleapis.com", "cloudbuild.googleapis.com",
    "artifactregistry.googleapis.com", "eventarc.googleapis.com",
    "documentai.googleapis.com", "dlp.googleapis.com",
]

results = {"ok": 0, "falta": 0}


def gcloud_json(*args):
    """Ejecuta gcloud y devuelve el JSON, o None si el recurso no existe / falla."""
    cmd = [GCLOUD, *args, "--format=json", f"--project={PROJECT_ID}"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        return None
    try:
        return json.loads(p.stdout or "null")
    except json.JSONDecodeError:
        return None


def has_binding(policy, role, member):
    for b in (policy or {}).get("bindings", []):
        if b.get("role") == role and member in b.get("members", []):
            return True
    return False


def check(paso, ok, texto, arreglo=""):
    mark = "OK   " if ok else "FALTA"
    results["ok" if ok else "falta"] += 1
    print(f"  [{mark}] paso {paso:>4} · {texto}")
    if not ok and arreglo:
        print(f"                    -> {arreglo}")


def section(t):
    print(f"\n{t}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hasta", type=int, default=99, help="revisar solo hasta este paso")
    hasta = ap.parse_args().hasta

    if not PROJECT_ID or not PROJECT_NUMBER:
        print("ERROR: faltan PROJECT_ID / PROJECT_NUMBER. Ejecuta primero: source variables.sh")
        sys.exit(1)
    print(f"Proyecto {PROJECT_ID} ({PROJECT_NUMBER}) · región {REGION}")

    # --- Paso 2 · APIs -------------------------------------------------------
    section("APIs")
    enabled = {s["config"]["name"] for s in (gcloud_json("services", "list", "--enabled") or [])}
    for api in APIS:
        check("2", api in enabled, api, "gcloud services enable " + api)

    # --- Pasos 4-5 · Bucket, topics y notificación --------------------------
    if hasta >= 4:
        section("Ingesta (bucket y Pub/Sub)")
        check("4.1", gcloud_json("storage", "buckets", "describe", f"gs://{BUCKET}") is not None,
              f"bucket gs://{BUCKET}", "repite el 4.1 (y revisa que BUCKET no esté vacío)")
        check("4.2", gcloud_json("pubsub", "topics", "describe", TOPIC) is not None,
              f"topic {TOPIC}", "repite el 4.2")
        check("4.2", gcloud_json("pubsub", "topics", "describe", DLQ_TOPIC) is not None,
              f"topic {DLQ_TOPIC}", "repite el 4.2")
    if hasta >= 5:
        sa = subprocess.run([GCLOUD, "storage", "service-agent", f"--project={PROJECT_ID}"],
                            capture_output=True, text=True).stdout.strip()
        pol = gcloud_json("pubsub", "topics", "get-iam-policy", TOPIC)
        check("5.1", bool(sa) and has_binding(pol, "roles/pubsub.publisher", f"serviceAccount:{sa}"),
              "service agent de Storage es publisher del topic", "repite el 5.1")
        notifs = gcloud_json("storage", "buckets", "notifications", "list", f"gs://{BUCKET}") or []
        topics = json.dumps(notifs)
        check("5.2", f"/topics/{TOPIC}" in topics,
              "el bucket notifica al topic", "repite el 5.2")

    # --- Pasos 7-9 · Worker ---------------------------------------------------
    if hasta >= 7:
        section("Worker doc-processor")
        check("7.2", bool(E("PROCESSOR_ID")), f"PROCESSOR_ID={E('PROCESSOR_ID') or '(vacío)'}",
              "crea el procesador (7.1) y vuelve a ejecutar source variables.sh")
    if hasta >= 8:
        proj_pol = gcloud_json("projects", "get-iam-policy", PROJECT_ID)
        check("8.1", has_binding(proj_pol, "roles/cloudbuild.builds.builder", f"serviceAccount:{RUN_SA}"),
              "service account de Compute puede compilar (cloudbuild.builds.builder)", "repite el 8.1")
        fn = gcloud_json("functions", "describe", "doc-processor", f"--region={REGION}")
        check("8.2", fn is not None and fn.get("state") == "ACTIVE",
              f"function doc-processor ACTIVE ({(fn or {}).get('state', 'no existe')})", "repite el 8.2")
        env = ((fn or {}).get("serviceConfig") or {}).get("environmentVariables") or {}
        for k in ("PROJECT_ID", "LOCATION", "PROCESSOR_ID", "QDRANT_URL", "QDRANT_APIKEY", "OPENAI_API_KEY"):
            check("8.2", bool(env.get(k)), f"variable {k} configurada en la function",
                  "redespliega con el 8.2 después de source variables.sh")
        if env.get("OPENAI_API_KEY", "").startswith("sk-invalida"):
            print("                    (OPENAI_API_KEY tiene la key inválida del paso 16: restáurala con el 16.5)")
    if hasta >= 9:
        bpol = gcloud_json("storage", "buckets", "get-iam-policy", f"gs://{BUCKET}")
        check("9.1", has_binding(bpol, "roles/storage.objectViewer", f"serviceAccount:{RUN_SA}"),
              "worker puede leer el bucket (storage.objectViewer)", "repite el 9.1")
        check("9.1", has_binding(proj_pol, "roles/documentai.apiUser", f"serviceAccount:{RUN_SA}"),
              "worker puede usar Document AI (documentai.apiUser)", "repite el 9.1")
        check("9.1", has_binding(proj_pol, "roles/dlp.user", f"serviceAccount:{RUN_SA}"),
              "worker puede usar DLP (dlp.user)", "repite el 9.1")

    # --- Paso 10 · Push subscription ---------------------------------------
    if hasta >= 10:
        section("Pub/Sub -> doc-processor")
        check("10.1", gcloud_json("iam", "service-accounts", "describe", INVOKER_SA) is not None,
              f"service account {INVOKER_SA.split('@')[0]}", "repite el 10.1")
        rpol = gcloud_json("run", "services", "get-iam-policy", "doc-processor", f"--region={REGION}")
        check("10.1", has_binding(rpol, "roles/run.invoker", f"serviceAccount:{INVOKER_SA}"),
              "pubsub-invoker puede invocar doc-processor (run.invoker)", "repite el 10.1")
        sub = gcloud_json("pubsub", "subscriptions", "describe", SUBSCRIPTION)
        check("10.2", sub is not None, f"subscription {SUBSCRIPTION}", "repite el 10.2")
        if sub:
            push = sub.get("pushConfig") or {}
            run_url = E("RUN_URL") or ((fn or {}).get("serviceConfig") or {}).get("uri", "")
            check("10.2", bool(run_url) and push.get("pushEndpoint", "").rstrip("/") == run_url.rstrip("/"),
                  "push endpoint apunta a la URL de doc-processor",
                  "borra la subscription y créala de nuevo con el RUN_URL correcto (8.3 y 10.2)")
            check("10.2", (push.get("oidcToken") or {}).get("serviceAccountEmail") == INVOKER_SA,
                  "push autenticado con pubsub-invoker",
                  "borra la subscription y créala de nuevo con --push-auth-service-account")
            check("10.2", int(sub.get("ackDeadlineSeconds", 0)) >= 300,
                  f"ack deadline {sub.get('ackDeadlineSeconds')}s (>= timeout de la function)",
                  f"gcloud pubsub subscriptions update {SUBSCRIPTION} --ack-deadline=600")

    # --- Paso 14 · Retry policy y DLQ -----------------------------------------
    if hasta >= 14:
        section("Reintentos y DLQ")
        dlp = (sub or {}).get("deadLetterPolicy") or {}
        check("14.2", dlp.get("deadLetterTopic", "").endswith(f"/topics/{DLQ_TOPIC}"),
              f"dead letter topic = {DLQ_TOPIC} ({dlp.get('maxDeliveryAttempts', '-')} intentos)",
              "repite el 14.2")
        tpol = gcloud_json("pubsub", "topics", "get-iam-policy", DLQ_TOPIC)
        check("14.1", has_binding(tpol, "roles/pubsub.publisher", f"serviceAccount:{PUBSUB_SA}"),
              "service agent de Pub/Sub puede publicar en la DLQ", "repite el 14.1")
        spol = gcloud_json("pubsub", "subscriptions", "get-iam-policy", SUBSCRIPTION)
        check("14.1", has_binding(spol, "roles/pubsub.subscriber", f"serviceAccount:{PUBSUB_SA}"),
              "service agent de Pub/Sub puede consumir la subscription", "repite el 14.1")

    # --- Paso 15 · dlq-handler -----------------------------------------------
    if hasta >= 15:
        section("Handler de la DLQ")
        fn2 = gcloud_json("functions", "describe", "dlq-handler", f"--region={REGION}")
        check("15.2", fn2 is not None and fn2.get("state") == "ACTIVE",
              f"function dlq-handler ACTIVE ({(fn2 or {}).get('state', 'no existe')})",
              "repite el 15.2 (si dice 'Eventarc Service Agent', espera 5 min y reintenta)")
        trig = (fn2 or {}).get("eventTrigger") or {}
        check("15.2", trig.get("serviceAccountEmail") == DLQ_TRIGGER_SA,
              "trigger usa dlq-eventarc-invoker", "redespliega con --trigger-service-account (15.2)")
        check("15.2", trig.get("pubsubTopic", "").endswith(f"/topics/{DLQ_TOPIC}"),
              f"trigger escucha {DLQ_TOPIC}", "redespliega con --trigger-topic (15.2)")
        env2 = ((fn2 or {}).get("serviceConfig") or {}).get("environmentVariables") or {}
        check("15.2", env2.get("DATABASE_URL", "").startswith("postgres"),
              "DATABASE_URL configurada en dlq-handler", "redespliega el 15.2 tras source variables.sh")
        rpol2 = gcloud_json("run", "services", "get-iam-policy", "dlq-handler", f"--region={REGION}")
        check("15.3", has_binding(rpol2, "roles/run.invoker", f"serviceAccount:{DLQ_TRIGGER_SA}"),
              "dlq-eventarc-invoker puede invocar dlq-handler (run.invoker)", "repite el 15.3")

    print(f"\nResultado: {results['ok']} OK, {results['falta']} por revisar.")
    sys.exit(1 if results["falta"] else 0)


if __name__ == "__main__":
    main()
