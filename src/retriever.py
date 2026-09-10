"""
BIS Hybrid Retriever
====================
Pipeline:
  BM25 lexical search
  + BGE semantic search via Qdrant   (skipped when Qdrant is unreachable)
  + hybrid score fusion (60 % semantic / 40 % BM25)
  + Cohere reranking                 (skipped when key not set)

Memory strategy
---------------
* torch and SentenceTransformer are imported ONLY when Qdrant is reachable.
  If Qdrant is down the process never allocates GPU/embedding memory.
* BM25 corpus is built from standard-id + title + first 400 chars of text.
* gc.collect() is called after heavyweight allocations.
* TRANSFORMERS_OFFLINE=1 prevents HuggingFace network calls on every run.

Graceful degradation ladder
----------------------------
  Qdrant UP  + Cohere key  →  BM25 + semantic + hybrid + Cohere rerank   (best)
  Qdrant UP  + no Cohere   →  BM25 + semantic + hybrid score
  Qdrant DOWN + Cohere key →  BM25 + Cohere rerank                       (OK)
  Qdrant DOWN + no Cohere  →  BM25 score only                            (minimal)
"""

import gc
import json
import logging
import os
import re
from functools import lru_cache
from typing import Optional

import cohere
from dotenv import load_dotenv
from rank_bm25 import BM25Okapi

load_dotenv()

logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURATION  (all from .env)
# ============================================================

QDRANT_HOST         = os.getenv("QDRANT_HOST",         "localhost")
QDRANT_PORT         = int(os.getenv("QDRANT_PORT",     "6333"))
QDRANT_COLLECTION   = os.getenv("QDRANT_COLLECTION",   "bis_documents")
EMBEDDING_MODEL     = os.getenv("EMBEDDING_MODEL",     "BAAI/bge-small-en-v1.5")
COHERE_API_KEY      = os.getenv("COHERE_API_KEY")
COHERE_RERANK_MODEL = os.getenv("COHERE_RERANK_MODEL", "rerank-v3.5")

DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data", "processed_data.json",
)

QDRANT_TOP_K = 20
BM25_TOP_K   = 20
RERANK_TOP_K = 5

SEMANTIC_WEIGHT = 0.6
BM25_WEIGHT     = 0.4


# ============================================================
# TOKENISER
# ============================================================

def tokenize(text: str) -> list[str]:
    """Lower-case tokeniser that preserves IS-standard IDs (IS:383, IS 383)."""
    return re.findall(r"\b[a-zA-Z0-9]+(?:[-:.][a-zA-Z0-9]+)*\b",
                      str(text or "").lower())


# ============================================================
# STANDARD-ID DETECTION
# ============================================================

_STD_RE = re.compile(
    r"\b(IS\s*:?\s*\d+(?:\s*\([Pp]art\s*[\dIVXivx]+\))?"
    r"(?:\s*:\s*\d{4})?|SP\s*\d+(?:\s*:\s*\d{4})?)\b",
    re.IGNORECASE,
)

def detect_standard_ids(query: str) -> list[str]:
    """Return any BIS standard IDs explicitly mentioned in the query."""
    return [m.strip() for m in _STD_RE.findall(query)]


# ============================================================
# HYBRID RETRIEVER
# ============================================================

class HybridRetriever:
    """
    Initialise once and reuse.  Heavy objects (BM25, BGE, Qdrant) are built
    in __init__; BGE/Qdrant are skipped entirely if Qdrant is unreachable.
    """

    def __init__(self) -> None:
        logger.info("Initialising BIS Hybrid Retriever …")

        # ── 1. Load dataset ───────────────────────────────────
        with open(DATA_PATH, "r", encoding="utf-8") as fh:
            self.documents: list[dict] = json.load(fh)
        logger.info("Loaded %d BIS documents.", len(self.documents))

        # ── 2. BM25 index (compact corpus) ───────────────────
        corpus = [
            tokenize(
                f"{d.get('standard','')} "
                f"{d.get('title','')} "
                f"{str(d.get('text',''))[:400]}"
            )
            for d in self.documents
        ]
        self.bm25 = BM25Okapi(corpus)
        del corpus
        gc.collect()
        logger.info("BM25 index ready.")

        # ── 3. Qdrant probe (no BGE yet) ─────────────────────
        self.qdrant   = None
        self._encoder = None          # loaded only if Qdrant is up

        try:
            from qdrant_client import QdrantClient
            # prefer_grpc=False avoids loading grpcio native libraries,
            # saving ~100 MB of virtual address space on Windows.
            client = QdrantClient(
                url=f"http://{QDRANT_HOST}:{QDRANT_PORT}",
                prefer_grpc=False,
                timeout=5,
            )
            collections = [c.name for c in client.get_collections().collections]
            if QDRANT_COLLECTION not in collections:
                raise RuntimeError(
                    f"Collection '{QDRANT_COLLECTION}' not found in Qdrant.")
            self.qdrant = client
            logger.info("Qdrant connected — collection '%s'.", QDRANT_COLLECTION)

            # ── 4. BGE model (only when Qdrant is alive) ──────
            logger.info("Loading embedding model: %s", EMBEDDING_MODEL)
            os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
            os.environ.setdefault("HF_DATASETS_OFFLINE",  "1")

            import torch
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
            try:
                model.half()          # float16 halves RAM (~90 MB → ~45 MB)
            except Exception:
                pass                  # older models may not support half()
            gc.collect()

            self._encoder = model
            self._torch    = torch
            logger.info("BGE model ready (%s, float16, CPU).", EMBEDDING_MODEL)

        except Exception as exc:
            logger.warning(
                "Qdrant/BGE unavailable — semantic search disabled. "
                "Running BM25 + Cohere only.  Reason: %s", exc
            )
            print(f"[WARN] Qdrant unavailable — BM25+Cohere mode. ({exc})")

        # ── 5. Cohere reranker ────────────────────────────────
        self._cohere: Optional[cohere.ClientV2] = None
        if COHERE_API_KEY:
            self._cohere = cohere.ClientV2(api_key=COHERE_API_KEY)
            logger.info("Cohere reranker ready.")
        else:
            logger.warning("COHERE_API_KEY not set — reranking disabled.")

        logger.info("HybridRetriever ready.")

    # ========================================================
    # BM25
    # ========================================================

    def _bm25_search(self, query: str, top_k: int = BM25_TOP_K) -> list[dict]:
        scores = self.bm25.get_scores(tokenize(query))
        top    = sorted(range(len(scores)), key=lambda i: scores[i],
                        reverse=True)[:top_k]
        out = []
        for idx in top:
            d = self.documents[idx]
            out.append({
                "standard":    d.get("standard", "Unknown"),
                "title":       d.get("title", ""),
                "text":        d.get("text",  ""),
                "chunk_index": 0,
                "bm25_score":  float(scores[idx]),
            })
        return out

    # ========================================================
    # SEMANTIC (Qdrant + BGE)
    # ========================================================

    def _semantic_search(self, query: str,
                         top_k: int = QDRANT_TOP_K) -> list[dict]:
        if self.qdrant is None or self._encoder is None:
            return []
        try:
            with self._torch.no_grad():
                vec = self._encoder.encode(
                    query, normalize_embeddings=True,
                    convert_to_numpy=True).tolist()
            pts = self.qdrant.query_points(
                collection_name=QDRANT_COLLECTION,
                query=vec, limit=top_k, with_payload=True,
            ).points
        except Exception as exc:
            logger.warning("Qdrant query failed: %s", exc)
            return []

        out = []
        for p in pts:
            pl = p.payload or {}
            out.append({
                "standard":    pl.get("standard",    "Unknown"),
                "title":       pl.get("title",       ""),
                "text":        pl.get("text",        ""),
                "chunk_index": pl.get("chunk_index", pl.get("chunk", 0)),
                "qdrant_score": float(p.score),
            })
        return out

    # ========================================================
    # SCORE NORMALISATION
    # ========================================================

    @staticmethod
    def _norm(results: list[dict], key: str) -> dict[tuple, float]:
        if not results:
            return {}
        vals = [r.get(key, 0.0) for r in results]
        lo, hi = min(vals), max(vals)
        if hi == lo:
            return {(r["standard"], r.get("chunk_index", 0)): 1.0
                    for r in results}
        return {
            (r["standard"], r.get("chunk_index", 0)):
                (r.get(key, 0.0) - lo) / (hi - lo)
            for r in results
        }

    # ========================================================
    # COHERE RERANK
    # ========================================================

    def _rerank(self, query: str, candidates: list[dict],
                top_k: int = RERANK_TOP_K) -> list[dict]:
        if not candidates:
            return []
        if self._cohere is None:
            return candidates[:top_k]

        docs = [
            f"Standard: {c.get('standard','')}\n"
            f"Title: {c.get('title','')}\n"
            f"Content: {c.get('text','')}"
            for c in candidates
        ]
        try:
            resp = self._cohere.rerank(
                model=COHERE_RERANK_MODEL, query=query,
                documents=docs, top_n=min(top_k, len(docs)),
            )
            out = []
            for item in resp.results:
                c = candidates[item.index].copy()
                c["rerank_score"] = float(item.relevance_score)
                out.append(c)
            logger.info("Cohere rerank top score: %.4f",
                        out[0]["rerank_score"] if out else 0.0)
            return out
        except Exception as exc:
            logger.warning("Cohere rerank failed (%s) — hybrid fallback.", exc)
            return candidates[:top_k]

    # ========================================================
    # STANDARD-ID BOOST
    # ========================================================

    def _apply_id_boost(self, candidates: list[dict],
                        query: str) -> list[dict]:
        """
        Bump the hybrid_score of any candidate whose standard ID appears
        literally in the query.  This makes explicit standard-ID queries
        (e.g. 'IS 383') surface the right standard at rank #1.
        """
        ids_in_query = detect_standard_ids(query)
        if not ids_in_query:
            return candidates

        query_norm = re.sub(r"\s+", "", query).lower()
        for c in candidates:
            std_norm = re.sub(r"\s+", "", c.get("standard", "")).lower()
            if any(re.sub(r"\s+", "", sid).lower() in query_norm
                   for sid in ids_in_query) and std_norm in query_norm:
                c["hybrid_score"] = min(1.0, c.get("hybrid_score", 0.0) + 0.35)
        return candidates

    # ========================================================
    # PUBLIC RETRIEVE
    # ========================================================

    def retrieve(self, query: str,
                 top_k: int = RERANK_TOP_K) -> list[dict]:
        """
        Full pipeline: BM25 → [Semantic] → hybrid merge → [Cohere] → top_k.
        All heavy steps are guarded; the method never raises.
        """
        if not query or not query.strip():
            return []

        logger.info("Retrieve: %r", query[:80])

        # 1. BM25
        bm25_res  = self._bm25_search(query, BM25_TOP_K)

        # 2. Semantic (may be empty if Qdrant is down)
        sem_res   = self._semantic_search(query, QDRANT_TOP_K)

        # 3. Normalise
        sem_norm  = self._norm(sem_res,  "qdrant_score")
        bm25_norm = self._norm(bm25_res, "bm25_score")

        # 4. Merge candidates keyed by (standard, chunk_index)
        pool: dict[tuple, dict] = {}
        for r in sem_res:
            k = (r["standard"], r.get("chunk_index", 0))
            pool.setdefault(k, {"standard": r["standard"], "title": r["title"],
                                "text": r["text"],
                                "chunk_index": r.get("chunk_index", 0)})
        for r in bm25_res:
            k = (r["standard"], r.get("chunk_index", 0))
            pool.setdefault(k, {"standard": r["standard"], "title": r["title"],
                                "text": r["text"],
                                "chunk_index": r.get("chunk_index", 0)})

        # 5. Hybrid score
        ranked: list[dict] = []
        for k, c in pool.items():
            s = sem_norm.get(k,  0.0)
            b = bm25_norm.get(k, 0.0)
            c["hybrid_score"]  = SEMANTIC_WEIGHT * s + BM25_WEIGHT * b
            c["qdrant_score"]  = s
            c["bm25_score"]    = b
            ranked.append(c)

        ranked.sort(key=lambda x: x["hybrid_score"], reverse=True)

        # 6. Standard-ID boost (for explicit IS-xxx queries)
        ranked = self._apply_id_boost(ranked, query)
        ranked.sort(key=lambda x: x["hybrid_score"], reverse=True)

        # 7. Cohere rerank on top candidates
        reranked = self._rerank(query, ranked, top_k)

        # 8. Normalise final score field
        for r in reranked:
            r["score"] = r.get("rerank_score", r.get("hybrid_score", 0.0))

        logger.info("Retrieve done: %d results (semantic=%s, rerank=%s).",
                    len(reranked),
                    "yes" if sem_res else "no",
                    "yes" if any("rerank_score" in r for r in reranked) else "no")
        return reranked


# ============================================================
# SINGLETON
# ============================================================

@lru_cache(maxsize=1)
def get_retriever() -> HybridRetriever:
    """Process-level singleton — model loaded exactly once."""
    return HybridRetriever()
