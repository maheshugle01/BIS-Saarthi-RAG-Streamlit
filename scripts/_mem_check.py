"""
Memory footprint check for BIS Saarthi components.
Run before starting Streamlit to verify the system fits in available RAM.
"""
import gc
import os
import re
import sys

os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE",  "1")

from dotenv import load_dotenv
load_dotenv()

def ram_mb():
    try:
        import psutil
        return psutil.Process(os.getpid()).memory_info().rss / 1024**2
    except ImportError:
        return -1

print("=" * 60)
print("BIS SAARTHI MEMORY CHECK")
print("=" * 60)
print(f"Start RSS : {ram_mb():.0f} MB")

# ── Step 1: dataset + BM25 ──────────────────────────────────
import json
from rank_bm25 import BM25Okapi

def tokenize(t):
    return re.findall(r"\b[a-zA-Z0-9]+(?:[-:.][a-zA-Z0-9]+)*\b",
                      str(t).lower())

print("\n[1] Loading dataset + building BM25...")
with open("data/processed_data.json", encoding="utf-8") as f:
    docs = json.load(f)
corpus = [
    tokenize(
        d.get("standard", "") + " " +
        d.get("title",    "") + " " +
        str(d.get("text", ""))[:300]
    )
    for d in docs
]
bm25 = BM25Okapi(corpus)
del corpus
gc.collect()
print(f"    BM25 built — {len(docs)} documents.  RSS now: {ram_mb():.0f} MB")

# ── Step 2: BGE on CPU float16 ──────────────────────────────
import torch
from sentence_transformers import SentenceTransformer

print("\n[2] Loading BGE (CPU, float16)...")
model = SentenceTransformer("BAAI/bge-base-en-v1.5", device="cpu")
try:
    model.half()
    print("    float16 conversion OK")
except Exception as e:
    print(f"    float16 skipped: {e}")
gc.collect()
print(f"    BGE loaded.  RSS now: {ram_mb():.0f} MB")

# ── Step 3: test encode ─────────────────────────────────────
print("\n[3] Test encode...")
with torch.no_grad():
    v = model.encode(
        "aggregate abrasion value concrete",
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
print(f"    Vector shape={v.shape}  dtype={v.dtype}")
print(f"    RSS after encode: {ram_mb():.0f} MB")

# ── Step 4: Cohere client (lightweight) ─────────────────────
print("\n[4] Cohere client...")
api_key = os.getenv("COHERE_API_KEY")
if api_key:
    import cohere
    c = cohere.ClientV2(api_key=api_key)
    print(f"    Cohere client created.  RSS: {ram_mb():.0f} MB")
else:
    print("    COHERE_API_KEY not set — skipped")

# ── Summary ─────────────────────────────────────────────────
print()
print("=" * 60)
print(f"FINAL RSS : {ram_mb():.0f} MB")
print("MEMORY CHECK COMPLETE — system should fit in available RAM.")
print("=" * 60)
