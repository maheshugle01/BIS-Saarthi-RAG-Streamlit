# Test: BM25 built first, THEN qdrant probe + BGE
import os, sys, gc, json, re
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv; load_dotenv()

print("A: loading docs + BM25 ...")
from rank_bm25 import BM25Okapi
with open(os.path.join(ROOT, "data", "processed_data.json"), encoding="utf-8") as f:
    docs = json.load(f)
tok = lambda t: re.findall(r"\b[a-zA-Z0-9]+(?:[-:.][a-zA-Z0-9]+)*\b", str(t).lower())
corpus = [tok(f"{d.get('standard','')} {d.get('title','')} {str(d.get('text',''))[:400]}") for d in docs]
bm25 = BM25Okapi(corpus); del corpus; gc.collect()
print(f"  BM25 ready over {len(docs)} docs")

print("B: qdrant probe ...")
from qdrant_client import QdrantClient
try:
    client = QdrantClient(host="localhost", port=6333, timeout=5)
    ok = [c.name for c in client.get_collections().collections]
    print(f"  Qdrant OK: {ok}")
    qdrant_up = "bis_documents" in ok
except Exception as e:
    print(f"  Qdrant FAILED: {e}")
    qdrant_up = False

if qdrant_up:
    print("C: loading bge-small ...")
    import torch
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")
    try: m.half()
    except: pass
    gc.collect()
    print("  model loaded")

    print("D: encode ...")
    with torch.no_grad():
        v = m.encode("aggregate abrasion concrete", normalize_embeddings=True, convert_to_numpy=True)
    print(f"  vec shape={v.shape}")

    print("E: Qdrant query ...")
    pts = client.query_points(collection_name="bis_documents", query=v.tolist(), limit=3, with_payload=True).points
    for p in pts:
        print(f"  {p.payload.get('standard','')}  score={p.score:.4f}")

print("ALL OK")
