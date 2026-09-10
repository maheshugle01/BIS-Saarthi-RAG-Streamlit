"""
Diagnostic test: Verify Cohere reranking and score separation
"""
import sys
import os
import time
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_DATASETS_OFFLINE'] = '1'
sys.path.insert(0, '.')

from src.pipeline import run_pipeline

# Test query
query = "maximum aggregate abrasion value for concrete"

print(f"\n{'='*70}")
print(f"DIAGNOSTIC TEST: {query}")
print(f"{'='*70}\n")

t0 = time.perf_counter()
result = run_pipeline(query, top_k=5, validate=True, generate_answer_flag=True)
elapsed = time.perf_counter() - t0

print(f"\n{'='*70}")
print("RESULTS")
print(f"{'='*70}\n")

print(f"Query valid: {result.get('is_valid')}")
print(f"Answer: {result.get('answer', '')[:200]}...")
print(f"\nTotal latency: {elapsed:.3f}s")

print(f"\n{'='*70}")
print("RETRIEVAL STATUS")
print(f"{'='*70}")
r = result.get('retrieval', {})
print(f"BM25:     {'✓' if r.get('bm25') else '✗'}")
print(f"Semantic: {'✓' if r.get('semantic') else '✗'}")
print(f"Reranker: {'✓' if r.get('reranker') else '✗'}")
print(f"Neo4j:    {'✓' if r.get('graph') else '✗'}")

print(f"\n{'='*70}")
print("TOP 5 STANDARDS WITH SCORES")
print(f"{'='*70}\n")

evidence = result.get('evidence', [])
for i, std in enumerate(evidence[:5], 1):
    std_id = std.get('standard_id', 'N/A')
    title = std.get('title', '')[:50]
    
    # Extract all scores
    bm25_score = std.get('bm25_score')
    hybrid_score = std.get('hybrid_score')
    rerank_score = std.get('rerank_score')
    final_score = std.get('score', 0.0)
    
    print(f"#{i} {std_id}")
    print(f"   Title: {title}")
    bm25_str = f"{bm25_score:.4f}" if bm25_score is not None else 'N/A'
    hybrid_str = f"{hybrid_score:.4f}" if hybrid_score is not None else 'N/A'
    rerank_str = f"{rerank_score:.4f}" if rerank_score is not None else 'N/A'
    print(f"   BM25 score:    {bm25_str}")
    print(f"   Hybrid score:  {hybrid_str}")
    print(f"   Rerank score:  {rerank_str}")
    print(f"   Final score:   {final_score:.4f}")
    
    # Check if scores are suspiciously identical
    if rerank_score is not None and hybrid_score is not None:
        if abs(rerank_score - hybrid_score) < 0.0001:
            print(f"   ⚠️  WARNING: Rerank score == Hybrid score (possible overwrite bug)")
        else:
            print(f"   ✓ Scores are different (reranking worked)")
    print()

print(f"{'='*70}")
print("PRIMARY STANDARD")
print(f"{'='*70}")
primary = result.get('primary_standard')
if primary:
    print(f"Standard: {primary.get('standard_id')}")
    print(f"Title: {primary.get('title', '')[:70]}")
    print(f"Score: {primary.get('relevance_score', 0.0):.4f}")
else:
    print("No primary standard found")

print(f"\n{'='*70}")
print("RELATED STANDARDS (Neo4j)")
print(f"{'='*70}")
related = result.get('related_standards', [])
if related:
    for rel in related[:5]:
        print(f"  - {rel.get('standard_id', 'N/A')}: {rel.get('title', 'Reference-only')[:50]}")
else:
    print("  (none)")

print(f"\n{'='*70}")
print("EXPECTED RESULT")
print(f"{'='*70}")
print("Top standard should be: IS 383: 1970")
print("Answer should contain: 30% and 50%")
print("All 4 scores (BM25, Hybrid, Rerank, Final) should be DIFFERENT")
print(f"{'='*70}\n")
