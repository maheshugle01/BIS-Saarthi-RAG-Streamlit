# Isolate: does qdrant_client import alone crash?
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

print("importing qdrant_client ...")
from qdrant_client import QdrantClient
print("QdrantClient imported OK")

print("connecting ...")
try:
    client = QdrantClient(host="localhost", port=6333, timeout=5)
    print("connected, getting collections ...")
    cols = client.get_collections()
    print(f"collections: {[c.name for c in cols.collections]}")
except Exception as e:
    print(f"FAILED: {e}")
print("DONE")
