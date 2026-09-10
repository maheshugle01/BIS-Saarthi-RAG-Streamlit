"""Full Pipeline Test (Structured Output)"""
import sys
import os
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_OFFLINE'] = '1'
sys.path.insert(0, '.')

from src.pipeline import run_pipeline

try:
    # Test 1: Valid query
    query = "maximum aggregate abrasion value for concrete"
    print(f"Test query: '{query}'")
    
    result = run_pipeline(query)
    
    # Check structure
    required_fields = ['query', 'is_valid', 'answer', 'primary_standard', 'evidence', 'related_standards', 'retrieval']
    missing = [f for f in required_fields if f not in result]
    if missing:
        print(f"[FAIL] Missing required fields: {missing}")
        sys.exit(1)
    
    print("[OK] All required fields present")
    
    # Check validity
    if not result['is_valid']:
        print("[FAIL] Query marked as invalid (should be valid)")
        sys.exit(1)
    
    print("[OK] Query validated as valid")
    
    # Check primary_standard
    if not result['primary_standard'] or 'standard_id' not in result['primary_standard']:
        print("[FAIL] primary_standard missing or invalid")
        sys.exit(1)
    
    print(f"[OK] Primary standard: {result['primary_standard']['standard_id']}")
    
    # Check evidence
    if not result['evidence'] or len(result['evidence']) == 0:
        print("[FAIL] Evidence list empty")
        sys.exit(1)
    
    print(f"[OK] Evidence: {len(result['evidence'])} standards")
    
    # Check answer
    if not result['answer'] or len(result['answer']) < 20:
        print("[FAIL] Answer too short or empty")
        sys.exit(1)
    
    print(f"[OK] Answer generated: {result['answer'][:100]}...")
    
    # Check retrieval metadata
    retrieval = result['retrieval']
    if not isinstance(retrieval, dict):
        print("[FAIL] Retrieval metadata invalid")
        sys.exit(1)
    
    print(f"[OK] Retrieval metadata: BM25={retrieval.get('bm25')}, Semantic={retrieval.get('semantic')}, Reranker={retrieval.get('reranker')}, Graph={retrieval.get('graph')}")
    
    # Test 2: Invalid query
    print("\n--- Test invalid query ---")
    invalid_result = run_pipeline("what is the capital of France")
    
    if invalid_result['is_valid']:
        print("[FAIL] Invalid query marked as valid")
        sys.exit(1)
    
    print("[OK] Invalid query correctly rejected")
    
    # Test 3: Empty query
    print("\n--- Test empty query ---")
    empty_result = run_pipeline("")
    
    if empty_result['is_valid']:
        print("[FAIL] Empty query marked as valid")
        sys.exit(1)
    
    print("[OK] Empty query correctly rejected")
    
    print("\n[PASS] Pipeline tests passed")
    sys.exit(0)
    
except Exception as e:
    print(f"[FAIL] Pipeline test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
