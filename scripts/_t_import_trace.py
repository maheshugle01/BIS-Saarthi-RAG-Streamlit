import os, sys, gc, json, re
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.write("start\n"); sys.stdout.flush()
from dotenv import load_dotenv; load_dotenv()

from rank_bm25 import BM25Okapi
with open(os.path.join(ROOT, "data", "processed_data.json"), encoding="utf-8") as f:
    docs = json.load(f)
tok = lambda t: re.findall(r"\b[a-zA-Z0-9]+(?:[-:.][a-zA-Z0-9]+)*\b", str(t).lower())
corpus = [tok(f"{d.get('standard','')} {d.get('title','')} {str(d.get('text',''))[:400]}") for d in docs]
bm25 = BM25Okapi(corpus); del corpus; gc.collect()
sys.stdout.write("BM25 ready\n"); sys.stdout.flush()

from qdrant_client import QdrantClient
# HTTP-only mode — no gRPC native DLL loaded
client = QdrantClient(url="http://localhost:6333", prefer_grpc=False, timeout=5)
cols = [c.name for c in client.get_collections().collections]
sys.stdout.write(f"Qdrant connected: {cols}\n"); sys.stdout.flush()

import torch
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")
try: model.half()
except: pass
gc.collect()
sys.stdout.write("BGE model loaded\n"); sys.stdout.flush()

with torch.no_grad():
    v = model.encode("aggregate abrasion concrete", normalize_embeddings=True, convert_to_numpy=True)
sys.stdout.write(f"encode ok: shape={v.shape}\n"); sys.stdout.flush()

pts = client.query_points(collection_name="bis_documents",
    query=v.tolist(), limit=3, with_payload=True).points
for p in pts:
    sys.stdout.write(f"  {p.payload.get('standard','')} score={p.score:.4f}\n")
sys.stdout.flush()

sys.stdout.write("ALL COMPLETE\n"); sys.stdout.flush()
