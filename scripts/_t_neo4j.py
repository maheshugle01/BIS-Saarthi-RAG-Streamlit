"""Neo4j Connection & Graph Operations Test"""
import sys
import os
os.environ['TRANSFORMERS_OFFLINE'] = '1'
sys.path.insert(0, '.')

from src.knowledge_graph import BISKnowledgeGraph

try:
    graph = BISKnowledgeGraph()
    
    # Test 1: Connection
    print("[OK] Neo4j connected")
    
    # Test 2: Get Standard
    std = graph.get_standard("IS 383: 1970")
    if std and 'title' in std and 'text' in std:
        print(f"[OK] get_standard('IS 383: 1970'): {std['title'][:50]}...")
    else:
        print("[FAIL] get_standard failed")
        sys.exit(1)
    
    # Test 3: Get Related Standards
    related = graph.get_related_standards("IS 383: 1970", limit=5)
    if related and len(related) > 0:
        print(f"[OK] get_related_standards('IS 383: 1970'): {len(related)} related standards")
        print(f"  Example: {related[0]}")
    else:
        print("[FAIL] get_related_standards failed")
        sys.exit(1)
    
    # Test 4: Context manager cleanup
    graph.close()
    print("[OK] Connection closed cleanly")
    
    print("\n[PASS] Neo4j tests passed")
    sys.exit(0)
    
except Exception as e:
    print(f"[FAIL] Neo4j test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
