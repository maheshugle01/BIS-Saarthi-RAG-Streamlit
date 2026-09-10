"""
BIS Saarthi — Main Pipeline
============================
run_pipeline(query) → structured result dict

Flow
----
  1. validate query           (classifier)
  2. detect explicit std-ID   (regex)
  3. hybrid retrieve          (BM25 + Qdrant/BGE + Cohere rerank)
  4. Neo4j graph enrichment   (REFERENCES traversal)
  5. answer generation        (Cohere chat → extractive fallback)
  6. return structured dict

Structured output
-----------------
{
  "query":            str,
  "is_valid":         bool,
  "answer":           str,
  "primary_standard": {standard_id, title, relevance_score},
  "evidence":         [{standard_id, title, text, score, rerank_score}],
  "related_standards":[{standard_id, title}],
  "retrieval":        {bm25, semantic, reranker, graph},
  # legacy aliases kept for backward compat with inference.py / interface.py
  "valid":            bool,
  "sources":          [...],   # same list as evidence
  "results":          [...],   # same list as evidence
  "related":          [...],   # same list as related_standards
  "graph":            dict,
  "validation":       dict | None,
  "user_role":        str,
}
"""

import logging
import os
import re
from typing import Optional

import cohere
from dotenv import load_dotenv

from src.retriever import get_retriever, detect_standard_ids
from src.llm_classifier import validate_query
from src.knowledge_graph import BISKnowledgeGraph

load_dotenv()
logger = logging.getLogger(__name__)

# ============================================================
# COHERE ANSWER GENERATION CLIENT
# ============================================================

COHERE_API_KEY = os.getenv("COHERE_API_KEY")
COHERE_MODEL   = os.getenv("COHERE_MODEL", "command-r-08-2024")

_cohere_client: Optional[cohere.ClientV2] = None
if COHERE_API_KEY:
    _cohere_client = cohere.ClientV2(api_key=COHERE_API_KEY)
    logger.info("Pipeline Cohere client ready (model=%s).", COHERE_MODEL)
else:
    logger.warning("COHERE_API_KEY not set — answer generation uses extractive fallback.")


# ============================================================
# SYSTEM PROMPT
# ============================================================

_SYSTEM_PROMPT = """\
You are BIS Saarthi, an AI assistant for the Bureau of Indian Standards (BIS).
You help consumers, MSMEs, engineers, and BIS officials understand Indian Standards
for building materials and construction products.

NON-NEGOTIABLE RULES:
1. Answer ONLY from the retrieved BIS context supplied below.
2. Do NOT invent standard numbers, clause numbers, numerical limits, \
percentages, test methods, dates, or requirements.
3. Cite the standard ID (e.g. IS 383:1970) for every factual claim.
4. If the context is insufficient, say: \
"I could not find sufficient information in the retrieved BIS standards."
5. Be concise. One short paragraph is ideal.
6. Respond in the same language as the user query.\
"""


# ============================================================
# EXTRACTIVE FALLBACK
# ============================================================

# Requirement-signal words used to identify the most relevant sentences
_REQ_WORDS = re.compile(
    r"\b(shall|should|must|maximum|minimum|not exceed|at least|"
    r"percent|percentage|%|mm|MPa|N/mm|kg|grade|class|type|"
    r"abrasion|crushing|soundness|fineness|strength|limit|"
    r"value|requirement|specification)\b",
    re.IGNORECASE,
)


def _extractive_answer(query: str, results: list[dict]) -> str:
    """
    Deterministic fallback: find the sentence(s) in the top result that
    best match the query tokens and contain requirement-signal words.
    Never invents anything — only returns text that is literally in results.
    """
    if not results:
        return (
            "I could not find sufficient information in the retrieved "
            "BIS standards to answer this reliably."
        )

    top   = results[0]
    std   = top.get("standard", "Unknown")
    title = top.get("title",    "")
    text  = top.get("text",     "")

    # Split into sentences
    sentences = re.split(r"(?<=[.!?])\s+", text)

    # Score each sentence by query-token overlap + requirement signal words
    q_tokens = set(tokenize_simple(query))
    scored   = []
    for sent in sentences:
        if len(sent.split()) < 4:
            continue
        s_tokens = set(tokenize_simple(sent))
        overlap  = len(q_tokens & s_tokens)
        req_hits = len(_REQ_WORDS.findall(sent))
        scored.append((overlap + req_hits, sent))

# Removed malformed best computation – not needed

    # Simpler: just take the top 3 scored sentences
    top_sentences = [s for _, s in scored[:3]]

    if not top_sentences:
        # Last resort: first 300 chars of text
        top_sentences = [text[:300]]

    excerpt = " ".join(top_sentences)
    return (
        f"According to **{std}** — {title}:\n\n"
        f"{excerpt}\n\n"
        f"*(Answer extracted directly from retrieved BIS source text.)*"
    )


def tokenize_simple(text: str) -> list[str]:
    return re.findall(r"\b[a-z0-9]+\b", text.lower())


# ============================================================
# CONTEXT FORMATTER
# ============================================================

def _format_context(results: list[dict]) -> str:
    parts = []
    for i, r in enumerate(results, 1):
        score_str = ""
        if r.get("rerank_score") is not None:
            score_str = f"Relevance: {r['rerank_score']:.4f}"
        elif r.get("hybrid_score") is not None:
            score_str = f"Hybrid score: {r['hybrid_score']:.4f}"
        parts.append(
            f"--- Document [{i}] ---\n"
            f"Standard : {r.get('standard','')}\n"
            f"Title    : {r.get('title','')}\n"
            f"{score_str}\n"
            f"Text     :\n{r.get('text','')}"
        )
    return "\n\n".join(parts)


# ============================================================
# ANSWER GENERATION
# ============================================================

def generate_answer(query: str, results: list[dict],
                    user_role: str = "general") -> str:
    """
    Generate a grounded answer.
    Tries Cohere chat first; falls back to extractive answer.
    
    Optimization: Only use top 3 results for answer generation to reduce
    Cohere API latency and token usage.
    """
    if not results:
        return (
            "I could not find sufficient information in the retrieved "
            "BIS standards to answer this reliably. "
            "Please rephrase your query or contact BIS at www.bis.gov.in."
        )

    # ── Cohere ────────────────────────────────────────────────
    if _cohere_client is not None:
        role_note = {
            "consumer":     "The user is a consumer — use plain language.",
            "msme":         "The user is an MSME manufacturer seeking compliance.",
            "professional": "The user is a technical engineer.",
            "bis_official": "The user is a BIS official — be precise.",
        }.get(user_role, "Use clear, accessible language.")

        # Optimization: Use only top 3 results for faster generation
        top_results = results[:3]
        
        prompt = (
            f"{_SYSTEM_PROMPT}\n\n"
            f"User role: {role_note}\n\n"
            f"## Retrieved BIS context\n{_format_context(top_results)}\n\n"
            f"## User query\n{query}\n\n"
            f"## Answer (1-2 concise paragraphs citing standard IDs)"
        )
        try:
            resp   = _cohere_client.chat(
                model=COHERE_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,  # Limit response length for faster generation
            )
            answer = resp.message.content[0].text.strip()
            logger.info("Cohere answer generated (%d chars).", len(answer))
            return answer
        except Exception as exc:
            logger.warning("Cohere generation failed (%s) — extractive fallback.", exc)

    # ── Extractive fallback ───────────────────────────────────
    return _extractive_answer(query, results)


# ============================================================
# MAIN PIPELINE
# ============================================================

def run_pipeline(
    query:           str,
    top_k:           int  = 5,
    include_graph:   bool = True,
    validate:        bool = True,
    generate_answer_flag: bool = True,
    user_role:       str  = "general",
    # legacy alias accepted from older callers
    generate_answer_legacy: Optional[bool] = None,
) -> dict:
    """
    Complete BIS Saarthi pipeline.

    Returns the structured dict described in the module docstring.
    Never raises — all errors are caught and logged.
    """
    if generate_answer_legacy is not None:        # honour legacy kwarg
        generate_answer_flag = generate_answer_legacy

    logger.info("Pipeline — role=%s  query=%r", user_role, query[:80])

    # ── 1. Validate ───────────────────────────────────────────
    validation_result = None
    if validate:
        validation_result = validate_query(query)
        if not validation_result["is_valid"]:
            logger.info("Query rejected: %s", validation_result["message"])
            return _build_result(
                query=query, valid=False,
                validation=validation_result,
                answer=f"Query not accepted: {validation_result['message']}",
                results=[], related=[], graph={},
                retrieval={"bm25": False, "semantic": False,
                           "reranker": False, "graph": False},
                user_role=user_role,
            )

    # ── 2. Detect explicit standard IDs in query ──────────────
    query_std_ids = detect_standard_ids(query)
    if query_std_ids:
        logger.info("Explicit standard IDs in query: %s", query_std_ids)

    # ── 3. Retrieve ───────────────────────────────────────────
    retriever = get_retriever()
    results   = retriever.retrieve(query, top_k=top_k)
    logger.info("Retriever returned %d results.", len(results))

    has_semantic = any(r.get("qdrant_score", 0) > 0 for r in results)
    has_rerank   = any("rerank_score" in r        for r in results)

    # ── 4. Graph enrichment ───────────────────────────────────
    graph_per_std: dict[str, list[dict]] = {}
    flat_related:  list[dict]            = []
    seen_related:  set[str]              = set()
    has_graph = False

    if include_graph and results:
        try:
            with BISKnowledgeGraph() as kg:
                for r in results:
                    std = r.get("standard", "")
                    if not std:
                        continue
                    rels = kg.get_related_standards(std, limit=3)
                    graph_per_std[std] = rels
                    for rel in rels:
                        rid = rel.get("standard_id") or rel.get("standard", "")
                        if rid and rid not in seen_related:
                            seen_related.add(rid)
                            flat_related.append(rel)
            has_graph = bool(flat_related)
            logger.info("Graph: %d related standards.", len(flat_related))
        except Exception as exc:
            logger.warning("Graph enrichment failed: %s", exc)

    # ── 5. Answer generation ──────────────────────────────────
    answer = ""
    if generate_answer_flag and results:
        answer = generate_answer(query, results, user_role=user_role)
    elif not results:
        answer = (
            "No relevant BIS standards were found for this query. "
            "Please try a more specific query or contact BIS directly."
        )

    # ── 6. Build structured response ──────────────────────────
    return _build_result(
        query=query, valid=True,
        validation=validation_result,
        answer=answer,
        results=results,
        related=flat_related,
        graph=graph_per_std,
        retrieval={
            "bm25":     True,
            "semantic": has_semantic,
            "reranker": has_rerank,
            "graph":    has_graph,
        },
        user_role=user_role,
    )


# ============================================================
# RESULT BUILDER
# ============================================================

def _build_result(
    query: str, valid: bool, validation, answer: str,
    results: list[dict], related: list[dict], graph: dict,
    retrieval: dict, user_role: str,
) -> dict:
    """Assemble the canonical structured response."""
    primary = None
    if results:
        top = results[0]
        primary = {
            "standard_id":     top.get("standard", ""),
            "title":           top.get("title",    ""),
            "relevance_score": top.get("score", top.get("rerank_score",
                                                         top.get("hybrid_score", 0.0))),
        }

    evidence = [
        {
            "standard_id":  r.get("standard",    ""),
            "title":        r.get("title",        ""),
            "text":         r.get("text",         ""),
            "score":        r.get("score",        r.get("hybrid_score", 0.0)),
            "rerank_score": r.get("rerank_score"),
            "hybrid_score": r.get("hybrid_score"),
            "bm25_score":   r.get("bm25_score"),
        }
        for r in results
    ]

    related_out = [
        {
            "standard_id": rel.get("standard_id") or rel.get("standard", ""),
            "title":       rel.get("title", ""),
            "text":        rel.get("text",  ""),
        }
        for rel in related
    ]

    return {
        # ── canonical fields ───────────────────────────────────
        "query":             query,
        "is_valid":          valid,
        "answer":            answer,
        "primary_standard":  primary,
        "evidence":          evidence,
        "related_standards": related_out,
        "retrieval":         retrieval,
        # ── legacy / backward-compat aliases ──────────────────
        "valid":             valid,
        "sources":           results,
        "results":           results,
        "related":           related_out,
        "graph":             graph,
        "validation":        validation,
        "user_role":         user_role,
    }


# ============================================================
# CONVENIENCE HELPERS
# ============================================================

def answer_query(query: str, user_role: str = "general") -> dict:
    """Full pipeline — validation + retrieval + graph + generation."""
    return run_pipeline(
        query, top_k=5, include_graph=True,
        validate=True, generate_answer_flag=True, user_role=user_role,
    )


def get_query_validation(query: str) -> dict:
    """Standalone classifier check — no retrieval."""
    return validate_query(query)
