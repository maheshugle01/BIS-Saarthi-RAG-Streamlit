import os, sys, gc, json, re
os.environ["TRANSFORMERS_OFFLINE"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.write("step1: bm25\n"); sys.stdout.flush()

from rank_bm25 import BM25Okapi
with open(os.path.join(ROOT, "data", "processed_data.json"), encoding="utf-8") as f:
    docs = json.load(f)
tok = lambda t: re.findall(r"\b[a-zA-Z0-9]+\b", str(t).lower())
corpus = [tok(str(d.get("standard",""))+" "+str(d.get("title",""))) for d in docs]
bm25 = BM25Okapi(corpus); del corpus; gc.collect()
sys.stdout.write("step2: bm25 done\n"); sys.stdout.flush()

# Try direct HTTP request to Qdrant instead of QdrantClient
import urllib.request
req = urllib.request.urlopen("http://localhost:6333/collections", timeout=5)
data = req.read()
sys.stdout.write(f"step3: direct HTTP OK: {data[:80]}\n"); sys.stdout.flush()

# Try QdrantClient with http transport explicitly
sys.stdout.write("step4: import QdrantClient...\n"); sys.stdout.flush()
from qdrant_client import QdrantClient
sys.stdout.write("step5: imported\n"); sys.stdout.flush()
client = QdrantClient(url="http://localhost:6333", prefer_grpc=False, timeout=5, https=False)
sys.stdout.write("step6: connected\n"); sys.stdout.flush()
sys.stdout.flush()
