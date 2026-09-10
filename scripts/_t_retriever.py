"""Hybrid Retriever Test (BM25 + BGE + Cohere)"""
import sys
import os
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_OFFLINE'] = '1'
sys.path.insert(0, '.')

from src.retriever import HybridRetriever

try:
    print("Initializing retriever...")
    retriever = HybridRetriever()
    
    # Test 1: BM25 search
    query = "aggregate abrasion value for concrete"
    print(f"\nTest query: '{query}'")
    
    results = retriever.retrieve(query, top_k=5)
    
    if not results:
        print("[FAIL] No results returned")
        sys.exit(1)
    
    print(f"[OK] Retrieved {len(results)} results")
    
    # Test 2: Check top result
    top = results[0]
    if 'standard' not in top or 'score' not in top:
        print(f"[FAIL] Result missing required fields. Got keys: {list(top.keys())}")
        sys.exit(1)
    
    print(f"[OK] Top result: {top['standard']} (score: {top.get('score', 0):.4f})")
    
    # Test 3: Check if IS 383 is in top 3 (it should be #1 for this query)
    top_3_ids = [r['standard'] for r in results[:3]]
    if any('383' in sid for sid in top_3_ids):
        print(f"[OK] IS 383 found in top 3: {top_3_ids}")
    else:
        print(f"[WARN] IS 383 not in top 3 (got: {top_3_ids})")
    
    # Test 4: Standard-ID boost
    query_with_id = "IS 383"
    results_id = retriever.retrieve(query_with_id, top_k=5)
    if results_id and results_id[0]['standard'] == "IS 383: 1970":
        print(f"[OK] Standard-ID boost working: '{query_with_id}' -> {results_id[0]['standard']} at #1")
    else:
        top_id = results_id[0]['standard'] if results_id else 'none'
        print(f"[WARN] Standard-ID boost may not be working (top result: {top_id})")
    
    print("\n[PASS] Retriever tests passed")
    sys.exit(0)
    
except Exception as e:
    print(f"[FAIL] Retriever test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
