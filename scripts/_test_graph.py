"""Test Neo4j knowledge graph: get_standard + get_related_standards."""
from src.knowledge_graph import KnowledgeGraph

with KnowledgeGraph() as g:
    # Test 1: exact standard lookup
    std = g.get_standard("IS 383: 1970")
    assert std is not None, "IS 383: 1970 must exist in graph"
    assert std["standard_id"] == "IS 383: 1970"
    assert "aggregate" in std["text"].lower() or "concrete" in std["text"].lower()
    print("get_standard('IS 383: 1970') — PASS")
    print(f"  title: {std['title'][:70]}")
    print(f"  text snippet: {std['text'][:120]}...")
    print()

    # Test 2: related standards
    related = g.get_related_standards("IS 383: 1970", limit=5)
    assert isinstance(related, list)
    ids = [r["standard_id"] for r in related]
    print(f"get_related_standards('IS 383: 1970') — {len(related)} results")
    for r in related:
        print(f"  {r['standard_id']} | {r['title'][:50]}")
    assert "SP 21: 2005" in ids, f"SP 21: 2005 must be related — got: {ids}"
    print("  SP 21: 2005 present — PASS")
    print()

    # Test 3: reference-only node safety (SP 21 has no text)
    sp21 = g.get_standard("SP 21: 2005")
    if sp21:
        assert sp21["title"]  is not None
        assert sp21["text"]   is not None
        print(f"get_standard('SP 21: 2005') — safe, title='{sp21['title']}' PASS")
    else:
        print("SP 21: 2005 not a standalone node (lookup via REFERENCES only) — OK")

    # Test 4: nonexistent standard — must return None not crash
    missing = g.get_standard("IS 99999: 9999")
    assert missing is None
    print("get_standard(nonexistent) → None — PASS")

    # Test 5: related for nonexistent standard — must return [] not crash
    empty = g.get_related_standards("IS 99999: 9999", limit=5)
    assert empty == []
    print("get_related_standards(nonexistent) → [] — PASS")

print()
print("KNOWLEDGE GRAPH TESTS: ALL PASSED")
