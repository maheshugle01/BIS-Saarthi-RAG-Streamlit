"""
End-to-end pipeline test.
Tests: validate → retrieve → rerank → graph → grounded answer.
"""
from src.pipeline import answer_query

# ── TEST 1: Primary query ──────────────────────────────────
print("=" * 70)
print("TEST 1: maximum aggregate abrasion value for concrete")
print("=" * 70)
result = answer_query("maximum aggregate abrasion value for concrete")

assert result["valid"] is True, "Query must be valid"
assert result["sources"],       "Must have sources"
assert result["answer"],        "Must have answer"

top = result["sources"][0]
assert top["standard"] == "IS 383: 1970", f"Top standard must be IS 383: 1970, got {top['standard']}"

print(f"Valid         : {result['valid']}")
print(f"Top Standard  : {top['standard']}")
print(f"Top Title     : {top['title'][:70]}")
print(f"Rerank Score  : {top.get('rerank_score', 0.0):.4f}")
print(f"Hybrid Score  : {top.get('hybrid_score', 0.0):.4f}")
print()
print("ANSWER:")
print("-" * 70)
print(result["answer"])
print()
print("ALL SOURCES:")
for i, s in enumerate(result["sources"], 1):
    print(f"  #{i}  {s['standard']:<28} rerank:{s.get('rerank_score',0.0):.4f}")
print()
print("RELATED STANDARDS (Neo4j):")
for r in result["related_standards"]:
    rid = r.get("standard_id") or r.get("standard", "?")
    print(f"  {rid:<28} {r.get('title','')[:50]}")

# ── TEST 2: Invalid query rejection ───────────────────────
print()
print("=" * 70)
print("TEST 2: what is the capital of France (should be rejected)")
print("=" * 70)
r2 = answer_query("what is the capital of France")
assert r2["valid"] is False, "Off-topic query must be rejected"
print(f"Valid : {r2['valid']}   (PASS — correctly rejected)")
print(f"Msg   : {r2['validation']['message']}")

# ── TEST 3: Empty query ────────────────────────────────────
print()
print("=" * 70)
print("TEST 3: empty query (should be rejected)")
print("=" * 70)
r3 = answer_query("")
assert r3["valid"] is False
print(f"Valid : {r3['valid']}   (PASS — correctly rejected)")

print()
print("ALL PIPELINE TESTS: PASSED")
