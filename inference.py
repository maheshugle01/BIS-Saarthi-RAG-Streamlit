"""
BIS Saarthi — Batch Inference
==============================
Reads a JSON array of queries and writes eval-compatible results.

Input  (public_test_set.json format):
  [{"id": "PUB-01", "query": "...", "expected_standards": ["IS 269: 1989"]}, ...]

Output (eval_script.py format):
  [{"id": "...", "query": "...", "retrieved_standards": [...], "latency_seconds": 1.2}, ...]

Usage:
    .venv\\Scripts\\python.exe inference.py \\
        --input  public_test_set.json \\
        --output results.json \\
        [--validate] \\
        [--top-k 5]
"""

import argparse
import json
import logging
import time

from src.pipeline import run_pipeline, get_query_validation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


def get_standards(query: str, validate: bool, top_k: int) -> list[str]:
    """Run pipeline and return list of standard IDs."""
    res = run_pipeline(
        query,
        top_k=top_k,
        include_graph=False,       # skip Neo4j for speed during eval
        validate=validate,
        generate_answer_flag=False, # skip generation for speed
    )
    if not res.get("is_valid", res.get("valid", True)):
        return []
    # evidence list (canonical) or legacy results list
    items = res.get("evidence") or res.get("results") or []
    return [
        (item.get("standard_id") or item.get("standard", "")).strip()
        for item in items
        if (item.get("standard_id") or item.get("standard", "")).strip()
    ]


def main() -> None:
    ap = argparse.ArgumentParser(
        description="BIS Saarthi batch inference (eval-compatible output).")
    ap.add_argument("--input",    required=True,
                    help="Path to input JSON (query array).")
    ap.add_argument("--output",   required=True,
                    help="Path to write results JSON.")
    ap.add_argument("--validate", action="store_true", default=False,
                    help="Enable query validation (rejects off-topic queries).")
    ap.add_argument("--top-k",    type=int, default=5, dest="top_k",
                    help="Standards to retrieve per query.")
    args = ap.parse_args()

    with open(args.input, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    logger.info("Loaded %d queries from %s", len(data), args.input)

    out = []
    for item in data:
        qid   = item.get("id",    "")
        query = item.get("query", "")
        t0    = time.perf_counter()
        stds  = get_standards(query, validate=args.validate, top_k=args.top_k)
        lat   = time.perf_counter() - t0

        entry: dict = {
            "id":                  qid,
            "query":               query,
            "retrieved_standards": stds[:5],
            "latency_seconds":     round(lat, 4),
        }
        if "expected_standards" in item:
            entry["expected_standards"] = item["expected_standards"]
        if args.validate and not stds:
            entry["validation_message"] = get_query_validation(query).get("message","")

        out.append(entry)
        logger.info("[%s] top=%-28s  %.3fs", qid,
                    stds[0] if stds else "NONE", lat)

    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    logger.info("Results written to %s", args.output)


if __name__ == "__main__":
    main()
