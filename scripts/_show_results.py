"""Print a summary of results.json vs expected standards."""
import json

with open("results.json") as f:
    data = json.load(f)

print("RESULTS.JSON vs EXPECTED STANDARDS")
print("=" * 70)
for item in data:
    top = item["retrieved_standards"][0] if item["retrieved_standards"] else "NONE"
    exp = item.get("expected_standards", ["?"])[0]
    # Hit if expected is in top 3 (case-insensitive, no spaces)
    hit = any(
        s.replace(" ", "").lower() == exp.replace(" ", "").lower()
        for s in item["retrieved_standards"][:3]
    )
    status = "PASS" if hit else "MISS"
    lat = item["latency_seconds"]
    print(f"[{status}] {item['id']:<8}  top={top:<30} exp={exp:<22} {lat:.3f}s")

print()
print("ALL DONE")
