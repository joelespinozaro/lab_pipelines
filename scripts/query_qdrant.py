"""Consulta de similitud contra Qdrant usando embeddings de OpenAI.

Ejecutar desde tu máquina local (con gcloud autenticado) para validar que los
documentos quedaron indexados:

    export QDRANT_URL=https://xxxx.us-east4-0.gcp.cloud.qdrant.io
    export QDRANT_APIKEY=tu-api-key-de-qdrant-cloud
    export OPENAI_API_KEY=sk-...
    python3 scripts/query_qdrant.py "Cuál es el monto total facturado?"

Si no pasás query, se recorren varios ejemplos relacionados con facturas.

Requisitos locales:
    pip install openai qdrant-client
"""

import os
import sys

from openai import OpenAI
from qdrant_client import QdrantClient

QDRANT_URL = os.environ["QDRANT_URL"]
QDRANT_APIKEY = os.environ["QDRANT_APIKEY"]
QDRANT_COLLECTION = os.environ.get("QDRANT_COLLECTION", "documents")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")

openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

# Queries de ejemplo orientadas al contenido de las facturas (INV-2024-*)
SAMPLE_QUERIES = [
    "Cuál es el monto total facturado?",
    "Cuáles son los proveedores y fechas de las facturas?",
    "Qué productos o servicios se facturaron?",
    "Cuál es el número de factura y la fecha de emisión?",
    "Cuáles son los impuestos o taxes aplicados?",
]


def get_qdrant_client():
    return QdrantClient(url=QDRANT_URL, api_key=QDRANT_APIKEY)


def search(client, query, limit=3):
    resp = openai_client.embeddings.create(model=EMBEDDING_MODEL, input=[query])
    query_vec = resp.data[0].embedding
    
    results = client.query_points(
        collection_name=QDRANT_COLLECTION,
        query=query_vec,
        limit=limit,
    )
    return results.points


def print_results(query, results):
    print(f"\n{'─'*60}")
    print(f"Query: {query}")
    print(f"{'─'*60}")
    if not results:
        print("  (sin resultados)")
        return
    for r in results:
        print(f"  score={r.score:.3f} | {r.payload['source']}")
        print(f"  {r.payload['text'][:200].strip()}...")
        print()


def main():
    client = get_qdrant_client()

    if len(sys.argv) > 1:
        # Query pasada como argumento
        query = " ".join(sys.argv[1:])
        results = search(client, query)
        print_results(query, results)
    else:
        # Sin argumento: recorrer los ejemplos de facturas
        print(f"Consultando colección '{QDRANT_COLLECTION}' con queries de ejemplo...\n")
        for query in SAMPLE_QUERIES:
            results = search(client, query)
            print_results(query, results)


if __name__ == "__main__":
    main()