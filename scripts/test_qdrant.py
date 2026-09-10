from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer


COLLECTION_NAME = "bis_documents"

print("Connecting to Qdrant...")

client = QdrantClient(
    host="localhost",
    port=6333,
)

print("Qdrant connected.")

print("Loading BGE model...")

model = SentenceTransformer(
    "BAAI/bge-base-en-v1.5"
)

print("BGE loaded.")

query = input("\nEnter BIS query: ").strip()

if not query:
    raise ValueError("Query cannot be empty.")


print("\nGenerating query embedding...")

query_vector = model.encode(
    query,
    normalize_embeddings=True,
).tolist()


print("Searching Qdrant...\n")


results = client.query_points(
    collection_name=COLLECTION_NAME,
    query=query_vector,
    limit=5,
).points


print("=" * 70)
print("TOP 5 SEMANTIC RESULTS")
print("=" * 70)


for i, result in enumerate(results, start=1):

    payload = result.payload

    print(f"\nRESULT #{i}")
    print("-" * 70)

    print(f"Score    : {result.score:.4f}")

    print(
        f"Standard : {payload.get('standard', 'N/A')}"
    )

    print(
        f"Title    : {payload.get('title', 'N/A')}"
    )

    print(
        f"Chunk    : {payload.get('chunk_index', 'N/A')}"
    )

    text = payload.get("text", "")

    print(
        f"Text     : {text[:500]}..."
    )


print("\n" + "=" * 70)
print("SEARCH COMPLETE")
print("=" * 70)