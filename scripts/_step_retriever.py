# Test retriever init in isolation — check if it can load BGE without dying.
import os, sys, gc
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"]  = "1"
os.environ["OMP_NUM_THREADS"]      = "1"
os.environ["MKL_NUM_THREADS"]      = "1"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

print("Step 1: importing dotenv")
from dotenv import load_dotenv
load_dotenv()

print("Step 2: importing rank_bm25")
from rank_bm25 import BM25Okapi

print("Step 3: loading dataset")
import json, re
with open(os.path.join(ROOT, "data", "processed_data.json"), encoding="utf-8") as f:
    docs = json.load(f)
print(f"  Loaded {len(docs)} docs")

print("Step 4: building BM25")
def tok(t):
    return re.findall(r"\b[a-zA-Z0-9]+(?:[-:.][a-zA-Z0-9]+)*\b", str(t).lower())
corpus = [tok(f"{d.get('standard','')} {d.get('title','')} {str(d.get('text',''))[:400]}") for d in docs]
bm25 = BM25Okapi(corpus)
del corpus
gc.collect()
print("  BM25 ready")

print("Step 5: probing Qdrant")
from qdrant_client import QdrantClient
try:
    client = QdrantClient(host="localhost", port=6333, timeout=5)
    cols = [c.name for c in client.get_collections().collections]
    print(f"  Qdrant OK — collections: {cols}")
    qdrant_ok = "bis_documents" in cols
except Exception as e:
    print(f"  Qdrant FAILED: {e}")
    qdrant_ok = False

if qdrant_ok:
    print("Step 6: loading bge-small-en-v1.5")
    import torch
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")
    try:
        model.half()
        print("  float16 ok")
    except Exception as e:
        print(f"  float16 skipped: {e}")
    gc.collect()

    print("Step 7: test encode")
    with torch.no_grad():
        v = model.encode("aggregate abrasion value concrete",
                         normalize_embeddings=True, convert_to_numpy=True)
    print(f"  vector shape={v.shape}  dtype={v.dtype}")

    print("Step 8: Qdrant query")
    pts = client.query_points(
        collection_name="bis_documents",
        query=v.tolist(), limit=3, with_payload=True
    ).points
    for p in pts:
        print(f"  #{p.payload.get('standard','')} score={p.score:.4f}")
else:
    print("Step 6-8: SKIPPED (Qdrant unavailable)")

print("Step 9: Cohere client")
import cohere
key = os.getenv("COHERE_API_KEY")
if key:
    c = cohere.ClientV2(api_key=key)
    print("  Cohere client ready")
else:
    print("  No COHERE_API_KEY")

print("\nALL STEPS COMPLETE")
