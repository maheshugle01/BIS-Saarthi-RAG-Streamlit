"""
Verify the updated BIS Saarthi system prompt and user_role routing.
Tests three roles on two queries.
"""
from src.pipeline import answer_query

# ── Test 1: MSME asking about aggregate abrasion ──────────
print("=" * 70)
print("ROLE: msme  |  Q: aggregate abrasion value for concrete")
print("=" * 70)
r1 = answer_query(
    "What is the maximum aggregate abrasion value allowed for concrete?",
    user_role="msme",
)
print(f"Valid : {r1['valid']}")
print(f"Top   : {r1['sources'][0]['standard'] if r1['sources'] else 'NONE'}")
print()
print("ANSWER:")
print(r1["answer"])
print()

# ── Test 2: Consumer asking in plain language ─────────────
print("=" * 70)
print("ROLE: consumer  |  Q: what is BM25 and how does it work")
print("(off-topic — should be rejected before expensive retrieval)")
print("=" * 70)
r2 = answer_query("what is BM25 and how does it work", user_role="consumer")
print(f"Valid : {r2['valid']}  (expected: False)")
print(f"Msg   : {r2.get('validation', {}).get('message', '')[:80]}")
print()

# ── Test 3: Professional asking about cement grade ────────
print("=" * 70)
print("ROLE: professional  |  Q: IS 269 chemical requirements for OPC 33")
print("=" * 70)
r3 = answer_query(
    "What are the chemical and physical requirements for 33 grade OPC per IS 269?",
    user_role="professional",
)
print(f"Valid : {r3['valid']}")
print(f"Top   : {r3['sources'][0]['standard'] if r3['sources'] else 'NONE'}")
print()
print("ANSWER:")
print(r3["answer"])
print()

print("ALL SAARTHI PROMPT TESTS COMPLETE")
