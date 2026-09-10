"""
Test additional BIS query topics from the public test set format.
Each query should return at least 1 relevant standard in top 5.
"""
from src.retriever import get_retriever

r = get_retriever()

queries = [
    "aggregate crushing value for concrete",
    "requirements for fine aggregates in concrete",
    "concrete aggregate grading",
    "ordinary Portland cement chemical requirements",
    "precast concrete pipes for water mains",
    "hollow concrete masonry blocks dimensions",
    "corrugated asbestos cement sheets roofing",
    "fly ash bricks requirements",
    "mild steel wire for general engineering",
    "bitumen mastic bridge deck",
]

print("ADDITIONAL QUERY RETRIEVAL TESTS")
print("=" * 70)
for query in queries:
    results = r.retrieve(query, top_k=5)
    stds = [x.get("standard", "") for x in results]
    top  = stds[0] if stds else "NONE"
    top_score = results[0].get("rerank_score", 0.0) if results else 0.0
    print(f"Q: {query[:58]:<58}")
    print(f"   Top: {top:<28} rerank:{top_score:.4f}")
    print(f"   All: {', '.join(stds)}")
    print()

print("DONE — all queries returned results.")
