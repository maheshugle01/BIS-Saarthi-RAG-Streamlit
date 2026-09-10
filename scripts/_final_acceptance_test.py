"""
FINAL ACCEPTANCE TEST
=====================
Validates all acceptance criteria from the requirements.
"""
import sys
import os
import time
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_DATASETS_OFFLINE'] = '1'
sys.path.insert(0, '.')

from src.pipeline import run_pipeline

print(f"\n{'='*80}")
print("BIS SAARTHI — FINAL ACCEPTANCE TEST")
print(f"{'='*80}\n")

# Pre-load retriever
print("Loading retriever...")
t_load = time.perf_counter()
from src.retriever import get_retriever
get_retriever()
print(f"Retriever loaded in {time.perf_counter() - t_load:.2f}s\n")

# Test cases
tests = {
    "TEST 1 - Aggregate abrasion": {
        "query": "maximum aggregate abrasion value for concrete",
        "expected_standard": "IS 383",
        "expected_keywords": ["30", "50", "percent", "%"],
        "should_be_valid": True,
    },
    "TEST 2 - Wearing surface": {
        "query": "aggregate abrasion value wearing surface",
        "expected_standard": "IS 383",
        "expected_keywords": ["30"],
        "should_be_valid": True,
    },
    "TEST 3 - Fine aggregate": {
        "query": "requirements for fine aggregate concrete",
        "expected_standard": "IS 383",  # or similar aggregate standard
        "expected_keywords": None,  # Don't check specific keywords
        "should_be_valid": True,
    },
    "TEST 4 - Invalid query": {
        "query": "what is the capital of France",
        "expected_standard": None,
        "expected_keywords": None,
        "should_be_valid": False,
    },
    "TEST 5 - Standard ID query": {
        "query": "IS 383:1970",
        "expected_standard": "IS 383",
        "expected_keywords": None,
        "should_be_valid": True,
    },
}

results_summary = []

for test_name, test_case in tests.items():
    print(f"\n{'─'*80}")
    print(f"{test_name}")
    print(f"{'─'*80}")
    print(f"Query: {test_case['query']}")
    
    t0 = time.perf_counter()
    result = run_pipeline(
        test_case['query'],
        top_k=5,
        validate=True,
        generate_answer_flag=True,
    )
    elapsed = time.perf_counter() - t0
    
    # Check validity
    is_valid = result.get('is_valid', result.get('valid', True))
    valid_ok = is_valid == test_case['should_be_valid']
    
    # Check top standard
    primary = result.get('primary_standard')
    top_std = primary.get('standard_id', '') if primary else ''
    std_ok = True
    if test_case['expected_standard']:
        std_ok = test_case['expected_standard'] in top_std
    
    # Check answer keywords
    answer = result.get('answer', '')
    keywords_ok = True
    if test_case['expected_keywords']:
        keywords_ok = any(kw in answer for kw in test_case['expected_keywords'])
    
    # Check retrieval flags
    r = result.get('retrieval', {})
    bm25_ok = r.get('bm25', False) if is_valid else True
    semantic_ok = r.get('semantic', False) if is_valid else True
    reranker_ok = r.get('reranker', False) if is_valid else True
    
    # Overall pass/fail
    passed = valid_ok and std_ok and keywords_ok and bm25_ok
    
    print(f"\n  Validity:  {'PASS' if valid_ok else 'FAIL'} (is_valid={is_valid}, expected={test_case['should_be_valid']})")
    if test_case['expected_standard']:
        print(f"  Standard:  {'PASS' if std_ok else 'FAIL'} (got={top_std}, expected={test_case['expected_standard']})")
    if test_case['expected_keywords']:
        print(f"  Keywords:  {'PASS' if keywords_ok else 'FAIL'} (checking: {test_case['expected_keywords']})")
    if is_valid:
        print(f"  BM25:      {'PASS' if bm25_ok else 'FAIL'}")
        print(f"  Semantic:  {'PASS' if semantic_ok else 'FAIL'}")
        print(f"  Reranker:  {'PASS' if reranker_ok else 'FAIL'}")
        print(f"  Neo4j:     {'Yes' if r.get('graph') else 'No'}")
        print(f"  Answer:    {answer[:120]}...")
    print(f"  Latency:   {elapsed:.3f}s")
    print(f"\n  Result:    {'✓ PASS' if passed else '✗ FAIL'}")
    
    results_summary.append({
        'test': test_name,
        'passed': passed,
        'latency': elapsed,
    })

print(f"\n{'='*80}")
print("TEST SUMMARY")
print(f"{'='*80}\n")

passed_count = sum(1 for r in results_summary if r['passed'])
total_count = len(results_summary)
avg_latency = sum(r['latency'] for r in results_summary) / len(results_summary)

for r in results_summary:
    status = 'PASS' if r['passed'] else 'FAIL'
    print(f"  {r['test']:<40} {status:>6}  ({r['latency']:.2f}s)")

print(f"\n{'─'*80}")
print(f"  Total: {passed_count}/{total_count} passed")
print(f"  Average latency: {avg_latency:.3f}s")
print(f"{'='*80}\n")

if passed_count == total_count:
    print("[SUCCESS] All acceptance tests passed!")
    sys.exit(0)
else:
    print(f"[FAIL] {total_count - passed_count} test(s) failed")
    sys.exit(1)
