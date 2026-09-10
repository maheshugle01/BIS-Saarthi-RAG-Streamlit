"""Non-interactive Qdrant semantic search test."""
from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer

client = QdrantClient(host="localhost", port=6333)
model  = SentenceTransformer("BAAI/bge-base-en-v1.5")

query = "maximum aggregate abrasion value for concrete"
vec   = model.encode(query, normalize_embeddings=True).tolist()
pts   = client.query_points(
    collection_name="bis_documents",
    query=vec,
    limit=5,
    with_payload=True,
).points

print("TOP 5 QDRANT SEMANTIC RESULTS")
print("=" * 60)
for i, p in enumerate(pts, 1):
    pay = p.payload
    std   = pay.get("standard", "?")
    title = pay.get("title", "")[:65]
    chunk = pay.get("chunk_index", "?")
    print(f"#{i}  Score:{p.score:.4f}  Standard:{std}")
    print(f"    Title  : {title}")
    print(f"    Chunk  : {chunk}")
    print()
print("QDRANT TEST PASSED")
