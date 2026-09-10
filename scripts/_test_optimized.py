"""
Test optimized pipeline - measure latency improvement
"""
import sys
import os
import time
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_DATASETS_OFFLINE'] = '1'
sys.path.insert(0, '.')

print("Pre-loading retriever (one-time cost)...")
t_load = time.perf_counter()
from src.pipeline import run_pipeline
t_load_done = time.perf_counter() - t_load
print(f"Retriever loaded in {t_load_done:.2f}s\n")

# Test query
query = "maximum aggregate abrasion value for concrete"

print(f"Running query: {query}\n")

# Run 3 times to measure consistent performance
times = []
for i in range(3):
    print(f"Run #{i+1}...")
    t0 = time.perf_counter()
    result = run_pipeline(query, top_k=5, validate=True, generate_answer_flag=True)
    elapsed = time.perf_counter() - t0
    times.append(elapsed)
    
    if i == 0:
        # Check results on first run
        print(f"  Valid: {result.get('is_valid')}")
        print(f"  Top standard: {result.get('primary_standard', {}).get('standard_id', 'N/A')}")
        print(f"  Answer preview: {result.get('answer', '')[:100]}...")
        r = result.get('retrieval', {})
        print(f"  BM25: {'Yes' if r.get('bm25') else 'No'}")
        print(f"  Semantic: {'Yes' if r.get('semantic') else 'No'}")
        print(f"  Reranker: {'Yes' if r.get('reranker') else 'No'}")
        print(f"  Neo4j: {'Yes' if r.get('graph') else 'No'}")
    
    print(f"  Time: {elapsed:.3f}s\n")

print(f"{'='*70}")
print(f"LATENCY RESULTS (after warm-up)")
print(f"{'='*70}")
print(f"  Run 1: {times[0]:.3f}s")
print(f"  Run 2: {times[1]:.3f}s")
print(f"  Run 3: {times[2]:.3f}s")
print(f"  Average: {sum(times)/len(times):.3f}s")
print(f"  Min: {min(times):.3f}s")
print(f"  Max: {max(times):.3f}s")
print(f"{'='*70}")
print(f"\nTarget: <5s after warm-up")
print(f"Status: {'PASS' if sum(times)/len(times) < 5 else 'NEEDS OPTIMIZATION'}")
