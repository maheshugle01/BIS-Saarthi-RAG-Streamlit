import os, sys
os.environ["TRANSFORMERS_OFFLINE"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.write("importing QdrantClient\n"); sys.stdout.flush()

from qdrant_client import QdrantClient
sys.stdout.write("imported\n"); sys.stdout.flush()

# Try HTTP-only (no gRPC thread pool)
client = QdrantClient(url="http://localhost:6333", prefer_grpc=False, timeout=5)
sys.stdout.write("constructor done (HTTP only)\n"); sys.stdout.flush()

cols = [c.name for c in client.get_collections().collections]
sys.stdout.write(f"collections: {cols}\n"); sys.stdout.flush()
