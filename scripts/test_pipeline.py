"""
BIS Saarthi — Full System Test Suite
Tests all components with subprocess isolation to avoid OOM
"""
import sys
import os
import subprocess
import json

# Force offline mode before any imports
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_OFFLINE'] = '1'

def run_isolated_test(script_name, description):
    """Run a test script in isolated subprocess"""
    print(f"\n{'='*70}")
    print(f"TEST: {description}")
    print(f"{'='*70}")
    
    script_path = os.path.join('scripts', script_name)
    if not os.path.exists(script_path):
        print(f"❌ Test script not found: {script_path}")
        return False
    
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=os.getcwd()
        )
        
        print(result.stdout)
        if result.stderr:
            print(f"STDERR: {result.stderr}")
        
        if result.returncode == 0:
            print(f"✅ PASS — {description}")
            return True
        else:
            print(f"❌ FAIL — {description} (exit code {result.returncode})")
            return False
            
    except subprocess.TimeoutExpired:
        print(f"⏱️ TIMEOUT — {description}")
        return False
    except Exception as e:
        print(f"❌ ERROR — {description}: {e}")
        return False

def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║          BIS SAARTHI — FULL SYSTEM TEST SUITE               ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    results = []
    
    # Test 1: Neo4j Connection
    results.append(run_isolated_test('_t_neo4j.py', 'Neo4j Connection & Graph Operations'))
    
    # Test 2: Qdrant Collection
    print(f"\n{'='*70}")
    print("TEST: Qdrant Collection Status")
    print(f"{'='*70}")
    try:
        import requests
        resp = requests.get('http://localhost:6333/collections/bis_documents', timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            vec_count = data['result'].get('points_count', data['result'].get('vectors_count', 0))
            dim = data['result']['config']['params']['vectors']['size']
            status = data['result']['status']
            print(f"[OK] Qdrant collection 'bis_documents': {vec_count} vectors, {dim}-dim, status={status}")
            results.append(True)
        else:
            print(f"[FAIL] Qdrant error: HTTP {resp.status_code}")
            results.append(False)
    except Exception as e:
        print(f"[FAIL] Qdrant connection failed: {e}")
        results.append(False)
    
    # Test 3: Classifier (lightweight, can run in-process)
    print(f"\n{'='*70}")
    print("TEST: Query Classifier")
    print(f"{'='*70}")
    try:
        sys.path.insert(0, '.')
        from src.llm_classifier import validate_query
        
        test_cases = [
            ("maximum aggregate abrasion value for concrete", True),
            ("what is the capital of France", False),
            ("", False),
        ]
        
        all_pass = True
        for query, expected in test_cases:
            result_dict = validate_query(query)
            result = result_dict['is_valid']
            status = "[OK]" if result == expected else "[FAIL]"
            print(f"{status} '{query}' -> {'valid' if result else 'invalid'} (expected: {'valid' if expected else 'invalid'})")
            if result != expected:
                all_pass = False
        
        results.append(all_pass)
        if all_pass:
            print("[PASS] Query Classifier")
        else:
            print("[FAIL] Query Classifier")
            
    except Exception as e:
        print(f"[FAIL] Classifier error: {e}")
        results.append(False)
    
    # Test 4: Retriever (subprocess isolation — memory-heavy)
    results.append(run_isolated_test('_t_retriever.py', 'Hybrid Retriever (BM25 + BGE + Cohere)'))
    
    # Test 5: Full Pipeline (subprocess isolation — memory-heavy)
    results.append(run_isolated_test('_t_pipeline.py', 'Full Pipeline (Structured Output)'))
    
    # Summary
    print(f"\n{'='*70}")
    print("TEST SUMMARY")
    print(f"{'='*70}")
    
    test_names = [
        "Neo4j Connection & Graph",
        "Qdrant Collection",
        "Query Classifier",
        "Hybrid Retriever",
        "Full Pipeline"
    ]
    
    for i, (name, passed) in enumerate(zip(test_names, results)):
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{i+1}. {name}: {status}")
    
    total = len(results)
    passed = sum(results)
    
    print(f"\n{'='*70}")
    print(f"TOTAL: {passed}/{total} tests passed")
    print(f"{'='*70}")
    
    if passed == total:
        print("\n[SUCCESS] ALL TESTS PASSED — BIS Saarthi MVP is fully functional!")
        return 0
    else:
        print(f"\n[WARNING] {total - passed} test(s) failed — see logs above for details.")
        return 1

if __name__ == '__main__':
    sys.exit(main())
