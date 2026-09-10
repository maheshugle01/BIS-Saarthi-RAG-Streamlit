"""
Test the full HybridRetriever pipeline:
  BM25 + Qdrant semantic + hybrid scoring + Cohere reranking.
"""
from src.retriever import HybridRetriever

r = HybridRetriever()

queries = [
    ("maximum aggregate abrasion value for concrete",  "IS 383: 1970"),
    ("aggregate crushing value for concrete",          "IS 383: 1970"),
    ("requirements for fine aggregates",               "IS 383: 1970"),
    ("Portland cement 33 grade",                       "IS 269: 1989"),
    ("bitumen mastic requirements",                    "IS 5317: 2002"),
]

print("HYBRID RETRIEVER TEST RESULTS")
print("=" * 70)
passed = 0
for query, expected_top in queries:
    results = r.retrieve(query, top_k=5)
    top = results[0] if results else {}
    top_std    = top.get("standard", "NONE")
    rerank_sc  = top.get("rerank_score", top.get("score", 0.0))
    hybrid_sc  = top.get("hybrid_score", 0.0)
    ok = top_std == expected_top
    if ok:
        passed += 1
    status = "PASS" if ok else "NOTE"
    print(f"[{status}]  Top: {top_std:<25}  rerank:{rerank_sc:.4f}  hybrid:{hybrid_sc:.4f}")
    print(f"       Q: {query}")
    if not ok:
        print(f"       Expected: {expected_top}  — all results: {[x.get('standard') for x in results]}")
    print()

print(f"Result: {passed}/{len(queries)} had expected standard at rank #1")
print()

# Detailed dump of first query
print("DETAILED RESULTS — 'maximum aggregate abrasion value for concrete'")
print("-" * 70)
detail = r.retrieve("maximum aggregate abrasion value for concrete", top_k=5)
for i, item in enumerate(detail, 1):
    print(f"#{i}  {item.get('standard'):<28}  "
          f"rerank:{item.get('rerank_score',0.0):.4f}  "
          f"hybrid:{item.get('hybrid_score',0.0):.4f}")
    print(f"    {item.get('title','')[:70]}")
    print(f"    {item.get('text','')[:130]}...")
    print()
