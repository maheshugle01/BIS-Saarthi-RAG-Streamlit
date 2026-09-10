import json
import re
from pathlib import Path

from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi


# ============================================================
# CONFIG
# ============================================================

DATA_FILE = Path("data/processed_data.json")

QDRANT_HOST = "localhost"
QDRANT_PORT = 6333

COLLECTION_NAME = "bis_documents"

MODEL_NAME = "BAAI/bge-base-en-v1.5"

QDRANT_TOP_K = 10
BM25_TOP_K = 10

FINAL_TOP_K = 5


# ============================================================
# TEXT TOKENIZER
# ============================================================

def tokenize(text):

    text = text.lower()

    return re.findall(
        r"\b\w+(?:\.\w+)*\b",
        text
    )


# ============================================================
# LOAD DATA
# ============================================================

def load_documents():

    with open(
        DATA_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)


# ============================================================
# BUILD BM25
# ============================================================

def build_bm25(documents):

    corpus = []

    for doc in documents:

        searchable_text = (
            doc.get("standard", "")
            + " "
            + doc.get("title", "")
            + " "
            + doc.get("text", "")
        )

        corpus.append(
            tokenize(searchable_text)
        )

    return BM25Okapi(corpus)


# ============================================================
# NORMALIZE SCORES
# ============================================================

def normalize_scores(scores):

    if not scores:
        return {}

    max_score = max(scores.values())

    min_score = min(scores.values())

    if max_score == min_score:

        return {
            key: 1.0
            for key in scores
        }

    return {
        key: (
            (value - min_score)
            / (max_score - min_score)
        )
        for key, value in scores.items()
    }


# ============================================================
# HYBRID SEARCH
# ============================================================

def hybrid_search(
    query,
    documents,
    bm25,
    qdrant,
    model,
):

    # --------------------------------------------------------
    # BM25
    # --------------------------------------------------------

    query_tokens = tokenize(query)

    bm25_scores = bm25.get_scores(
        query_tokens
    )

    bm25_results = {}

    for index, score in enumerate(
        bm25_scores
    ):

        if score > 0:

            bm25_results[index] = float(
                score
            )

    # --------------------------------------------------------
    # QDRANT / BGE
    # --------------------------------------------------------

    query_vector = model.encode(
        query,
        normalize_embeddings=True,
    ).tolist()

    qdrant_results = qdrant.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        limit=QDRANT_TOP_K,
    ).points

    qdrant_scores = {}

    for result in qdrant_results:

        payload = result.payload

        document_index = payload.get(
            "document_index"
        )

        if document_index is not None:

            qdrant_scores[
                document_index
            ] = max(
                qdrant_scores.get(
                    document_index,
                    0.0
                ),
                float(result.score),
            )

    # --------------------------------------------------------
    # NORMALIZE
    # --------------------------------------------------------

    bm25_normalized = normalize_scores(
        bm25_results
    )

    qdrant_normalized = normalize_scores(
        qdrant_scores
    )

    # --------------------------------------------------------
    # FUSION
    # --------------------------------------------------------

    candidates = set(
        bm25_normalized
    ).union(
        qdrant_normalized
    )

    fused = []

    for index in candidates:

        bm25_score = bm25_normalized.get(
            index,
            0.0
        )

        qdrant_score = qdrant_normalized.get(
            index,
            0.0
        )

        # Weighted fusion
        final_score = (
            0.4 * bm25_score
            +
            0.6 * qdrant_score
        )

        fused.append(
            (
                index,
                final_score,
                bm25_score,
                qdrant_score,
            )
        )

    fused.sort(
        key=lambda x: x[1],
        reverse=True
    )

    # --------------------------------------------------------
    # RESULTS
    # --------------------------------------------------------

    results = []

    seen_standards = set()

    for (
        index,
        final_score,
        bm25_score,
        qdrant_score,
    ) in fused:

        document = documents[index]

        standard = document.get(
            "standard",
            ""
        )

        # Remove duplicate standards
        if standard in seen_standards:
            continue

        seen_standards.add(standard)

        results.append(
            {
                "standard": standard,
                "title": document.get(
                    "title",
                    ""
                ),
                "text": document.get(
                    "text",
                    ""
                ),
                "hybrid_score": final_score,
                "bm25_score": bm25_score,
                "qdrant_score": qdrant_score,
            }
        )

        if len(results) >= FINAL_TOP_K:
            break

    return results


# ============================================================
# MAIN
# ============================================================

def main():

    print("Loading BIS dataset...")

    documents = load_documents()

    print(
        f"Loaded {len(documents)} standards."
    )

    print("\nBuilding BM25 index...")

    bm25 = build_bm25(
        documents
    )

    print("BM25 ready.")

    print("\nConnecting to Qdrant...")

    qdrant = QdrantClient(
        host=QDRANT_HOST,
        port=QDRANT_PORT,
    )

    print("Qdrant connected.")

    print("\nLoading BGE...")

    model = SentenceTransformer(
        MODEL_NAME
    )

    print("BGE ready.")

    query = input(
        "\nEnter BIS query: "
    ).strip()

    if not query:

        print("Query cannot be empty.")

        return

    results = hybrid_search(
        query,
        documents,
        bm25,
        qdrant,
        model,
    )

    print("\n")
    print("=" * 75)
    print("HYBRID SEARCH RESULTS")
    print("=" * 75)

    for i, result in enumerate(
        results,
        start=1
    ):

        print(
            f"\nRESULT #{i}"
        )

        print("-" * 75)

        print(
            f"Standard      : "
            f"{result['standard']}"
        )

        print(
            f"Title         : "
            f"{result['title']}"
        )

        print(
            f"Hybrid Score  : "
            f"{result['hybrid_score']:.4f}"
        )

        print(
            f"BM25 Score    : "
            f"{result['bm25_score']:.4f}"
        )

        print(
            f"Qdrant Score  : "
            f"{result['qdrant_score']:.4f}"
        )

        print(
            f"Text          : "
            f"{result['text'][:500]}..."
        )

    print("\n")
    print("=" * 75)
    print("HYBRID SEARCH COMPLETE")
    print("=" * 75)


if __name__ == "__main__":
    main()