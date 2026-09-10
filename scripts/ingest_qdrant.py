"""
BIS Qdrant Ingestion
====================
Chunks processed_data.json and ingests into Qdrant with BGE embeddings.

Memory-optimised: uses bge-small-en-v1.5 (384-dim, ~90 MB) by default.
Override via EMBEDDING_MODEL env var (e.g. BAAI/bge-base-en-v1.5 for 768-dim).

Usage:
    .venv\\Scripts\\python.exe scripts\\ingest_qdrant.py [--recreate]
"""
import argparse
import json
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer

load_dotenv()

# ============================================================
# CONFIG
# ============================================================

DATA_FILE  = Path("data/processed_data.json")
QDRANT_HOST      = os.getenv("QDRANT_HOST",      "localhost")
QDRANT_PORT      = int(os.getenv("QDRANT_PORT",  "6333"))
COLLECTION_NAME  = os.getenv("QDRANT_COLLECTION","bis_documents")
EMBEDDING_MODEL  = os.getenv("EMBEDDING_MODEL",  "BAAI/bge-small-en-v1.5")
CHUNK_SIZE       = 800
CHUNK_OVERLAP    = 100
BATCH_SIZE       = 16   # small batch to keep peak RAM low


# ============================================================
# CHUNKING
# ============================================================

def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks, start = [], 0
    while start < len(words):
        end   = min(start + size, len(words))
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        if end >= len(words):
            break
        start = end - overlap
    return chunks


# ============================================================
# MAIN
# ============================================================

def ingest(recreate: bool = False) -> None:
    print(f"\nConnecting to Qdrant at {QDRANT_HOST}:{QDRANT_PORT}...")
    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    print("Connected.")

    print(f"\nLoading embedding model: {EMBEDDING_MODEL}")
    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    dim   = model.get_sentence_embedding_dimension()
    print(f"Embedding dimension: {dim}")

    print(f"\nLoading dataset: {DATA_FILE}")
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        documents = json.load(f)
    print(f"Loaded {len(documents)} BIS standards.")

    # ── Collection ──────────────────────────────────────────
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION_NAME in existing:
        if recreate:
            client.delete_collection(COLLECTION_NAME)
            print(f"Deleted existing collection '{COLLECTION_NAME}'.")
        else:
            info = client.get_collection(COLLECTION_NAME)
            print(
                f"\nCollection '{COLLECTION_NAME}' already exists "
                f"({info.points_count} vectors, dim={info.config.params.vectors.size})."
            )
            if info.config.params.vectors.size != dim:
                print(
                    f"WARNING: existing dim={info.config.params.vectors.size} "
                    f"!= model dim={dim}. Use --recreate to rebuild."
                )
                return
            print("Skipping ingestion (use --recreate to rebuild).")
            return

    print(f"\nCreating collection '{COLLECTION_NAME}' (dim={dim}, Cosine)...")
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    print("Collection created.")

    # ── Chunk + embed + upload ───────────────────────────────
    all_chunks = []
    for doc_idx, doc in enumerate(documents):
        text = doc.get("text", "")
        if not text:
            continue
        for chunk_idx, chunk in enumerate(chunk_text(text)):
            all_chunks.append({
                "id":             str(uuid.uuid4()),
                "standard":       doc.get("standard", ""),
                "title":          doc.get("title", ""),
                "text":           chunk,
                "document_index": doc_idx,
                "chunk_index":    chunk_idx,
            })

    total = len(all_chunks)
    print(f"\nIngesting {total} chunks in batches of {BATCH_SIZE}...")

    for start in range(0, total, BATCH_SIZE):
        batch = all_chunks[start : start + BATCH_SIZE]
        texts = [c["text"] for c in batch]
        vecs  = model.encode(
            texts,
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        points = [
            PointStruct(
                id=c["id"],
                vector=v.tolist(),
                payload={
                    "standard":       c["standard"],
                    "title":          c["title"],
                    "text":           c["text"],
                    "document_index": c["document_index"],
                    "chunk_index":    c["chunk_index"],
                },
            )
            for c, v in zip(batch, vecs)
        ]
        client.upsert(collection_name=COLLECTION_NAME, points=points)
        done = min(start + BATCH_SIZE, total)
        print(f"  Indexed {done}/{total}", end="\r")

    info = client.get_collection(COLLECTION_NAME)
    print(f"\n\n{'='*50}")
    print("QDRANT INGESTION COMPLETE")
    print(f"{'='*50}")
    print(f"Collection : {COLLECTION_NAME}")
    print(f"Vectors    : {info.points_count}")
    print(f"Dimension  : {dim}")
    print(f"Model      : {EMBEDDING_MODEL}")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--recreate", action="store_true",
        help="Delete and recreate the collection before ingesting."
    )
    args = parser.parse_args()
    ingest(recreate=args.recreate)
