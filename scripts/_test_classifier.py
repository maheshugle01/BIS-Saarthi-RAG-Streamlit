"""Test the query classifier across valid and invalid queries."""
from src.llm_classifier import validate_query

test_cases = [
    ("maximum aggregate abrasion value for concrete",  True),
    ("what is the capital of France",                  False),
    ("Portland cement 33 grade requirements",          True),
    ("who won the cricket world cup",                  False),
    ("coarse aggregate grading requirements",          True),
    ("requirements for fine aggregates in concrete",   True),
    ("recipe for chocolate cake",                      False),
]

passed = 0
print("CLASSIFIER TEST RESULTS")
print("=" * 60)
for query, expected in test_cases:
    result = validate_query(query)
    ok = result["is_valid"] == expected
    status = "PASS" if ok else "FAIL"
    if ok:
        passed += 1
    print(f"[{status}] valid={result['is_valid']} ({result['confidence'][:18]})")
    print(f"       Q: {query[:65]}")
    print()

print(f"Result: {passed}/{len(test_cases)} passed")
