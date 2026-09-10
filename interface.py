"""
BIS Saarthi — Streamlit UI
===========================
Simple, professional interface for the BIS Standards Knowledge System.

Run:
    .venv\\Scripts\\streamlit.exe run interface.py
"""

import logging
import time

import streamlit as st

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)

# ── Page config ───────────────────────────────────────────────
st.set_page_config(
    page_title="BIS Saarthi",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Cache the retriever so the model loads only once per session ──
@st.cache_resource(show_spinner="Loading BIS retrieval engine … (first run only)")
def _warm_retriever():
    from src.retriever import get_retriever
    return get_retriever()

_warm_retriever()   # eager warm-up at startup

# ── Import pipeline AFTER warm-up ────────────────────────────
from src.pipeline import run_pipeline


# ============================================================
# STYLES
# ============================================================
st.markdown("""
<style>
.answer-box {
    background: #f0f7ff;
    border-left: 5px solid #1565c0;
    padding: 1.2rem 1.4rem;
    border-radius: 6px;
    font-size: 1.03rem;
    line-height: 1.75;
    margin: 0.8rem 0 1.2rem 0;
}
.std-card {
    border-left: 4px solid #4a90d9;
    padding: 0.7rem 1rem;
    margin: 0.5rem 0;
    background: #f8fbff;
    border-radius: 4px;
}
.rel-card {
    border-left: 4px solid #43a047;
    padding: 0.6rem 1rem;
    margin: 0.4rem 0;
    background: #f4faf4;
    border-radius: 4px;
}
.chip {
    display: inline-block;
    background: #e8f0fe;
    color: #1a56db;
    padding: 0.25rem 0.65rem;
    border-radius: 12px;
    font-size: 0.82rem;
    font-weight: 600;
    margin: 0.15rem 0.25rem 0.15rem 0;
}
.chip-ok   { background:#e6f4ea; color:#1e7e34; }
.chip-warn { background:#fff3e0; color:#e65100; }
</style>
""", unsafe_allow_html=True)


# ============================================================
# HEADER
# ============================================================
st.markdown("# 🏗️ BIS Saarthi")
st.markdown(
    "**AI-powered BIS Standards Knowledge System** — "
    "BM25 · BGE Semantic · Cohere Reranking · Neo4j Knowledge Graph"
)
st.divider()


# ============================================================
# SIDEBAR
# ============================================================
with st.sidebar:
    st.header("⚙️ Settings")

    user_role = st.selectbox(
        "I am a …",
        ["general", "consumer", "msme", "professional", "bis_official"],
        format_func=lambda x: {
            "general":      "General user",
            "consumer":     "👤 Consumer",
            "msme":         "🏭 MSME / Manufacturer",
            "professional": "🔧 Engineer / Professional",
            "bis_official": "🏛️  BIS Official",
        }[x],
    )

    enable_validation = st.checkbox("Validate query topic", value=True,
        help="Reject queries unrelated to BIS / building materials.")
    top_k = st.slider("Standards to retrieve", 3, 10, 5)
    enable_answer = st.checkbox("Generate grounded answer", value=True)

    st.divider()
    st.subheader("Pipeline")
    st.caption(
        "1. Query validation (Cohere)\n"
        "2. BM25 lexical retrieval\n"
        "3. BGE semantic retrieval (Qdrant)\n"
        "4. Hybrid scoring (60 % / 40 %)\n"
        "5. Cohere reranking (rerank-v3.5)\n"
        "6. Neo4j REFERENCES graph\n"
        "7. Grounded answer (Cohere / extractive)"
    )

    st.divider()
    st.caption("Answers cite only retrieved BIS source text.")


# ============================================================
# QUERY INPUT
# ============================================================
with st.form("query_form"):
    query_input = st.text_area(
        "Enter your query",
        height=100,
        placeholder="e.g.  maximum aggregate abrasion value for concrete",
    )
    col_go, col_clr, _ = st.columns([2, 1, 4])
    submitted = col_go.form_submit_button(
        "🔍  Find Standards", type="primary", use_container_width=True)
    cleared   = col_clr.form_submit_button("Clear", use_container_width=True)

if cleared:
    st.rerun()

active_query = query_input.strip() if submitted else ""


# ============================================================
# PROCESS
# ============================================================
if active_query and len(active_query) >= 3:

    with st.spinner("Searching BIS standards …"):
        t0 = time.perf_counter()
        try:
            result  = run_pipeline(
                active_query,
                top_k=top_k,
                include_graph=True,
                validate=enable_validation,
                generate_answer_flag=enable_answer,
                user_role=user_role,
            )
            elapsed = time.perf_counter() - t0
        except Exception as exc:
            st.error(f"Pipeline error: {exc}")
            with st.expander("Traceback"):
                import traceback
                st.code(traceback.format_exc())
            st.stop()

    # ── Validation failure ─────────────────────────────────────
    if not result.get("is_valid", result.get("valid", True)):
        val = result.get("validation") or {}
        st.warning(f"⚠️ {val.get('message', 'Query not accepted.')}")
        st.info("Please ask about a building material, BIS standard, or construction requirement.")
        st.stop()

    # ── Retrieval status chips ─────────────────────────────────
    r_flags = result.get("retrieval", {})
    chips = []
    chips.append(("BM25 ✓",     "chip-ok")   if r_flags.get("bm25")     else ("BM25 ✗",     "chip-warn"))
    chips.append(("Semantic ✓", "chip-ok")   if r_flags.get("semantic") else ("Semantic ✗", "chip-warn"))
    chips.append(("Reranker ✓", "chip-ok")   if r_flags.get("reranker") else ("Reranker ✗", "chip-warn"))
    chips.append(("Neo4j ✓",    "chip-ok")   if r_flags.get("graph")    else ("Neo4j ✗",    "chip-warn"))

    chip_html = " ".join(
        f'<span class="chip {cls}">{label}</span>' for label, cls in chips
    )
    st.markdown(chip_html, unsafe_allow_html=True)

    # ── Answer ────────────────────────────────────────────────
    answer = result.get("answer", "")
    if answer and enable_answer:
        st.markdown("### 💬 Answer")
        st.markdown(f'<div class="answer-box">{answer}</div>',
                    unsafe_allow_html=True)

    # ── Metrics ───────────────────────────────────────────────
    evidence = result.get("evidence", result.get("sources", []))
    related  = result.get("related_standards", result.get("related", []))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Standards found",  len(evidence))
    m2.metric("Related (Neo4j)",  len(related))
    m3.metric("Latency",          f"{elapsed:.2f} s")
    primary = result.get("primary_standard")
    m4.metric("Top standard",
              primary["standard_id"] if primary else "—")

    # ── Source standards ──────────────────────────────────────
    if evidence:
        st.divider()
        st.markdown("### 📚 Source Standards")
        for rank, hit in enumerate(evidence, 1):
            std_id = hit.get("standard_id") or hit.get("standard", "—")
            title  = hit.get("title") or "—"
            score  = hit.get("score", 0.0)
            rscore = hit.get("rerank_score")
            text   = hit.get("text", "")

            score_info = f"Score: {score:.4f}"
            if rscore is not None:
                score_info += f" · Rerank: {rscore:.4f}"

            st.markdown(
                f'<div class="std-card">'
                f'<strong>#{rank} &nbsp; {std_id}</strong><br>'
                f'<span style="color:#444">{title}</span><br>'
                f'<span style="font-size:0.82rem;color:#888">{score_info}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if text:
                with st.expander(f"View text — {std_id}"):
                    st.text(text[:2000] + ("…" if len(text) > 2000 else ""))

    # ── Related standards ──────────────────────────────────────
    if related:
        st.divider()
        st.markdown("### 🔗 Related Standards (Knowledge Graph)")
        for rel in related:
            rid    = rel.get("standard_id") or rel.get("standard", "—")
            rtitle = rel.get("title") or "Reference-only node"
            st.markdown(
                f'<div class="rel-card"><strong>{rid}</strong> — {rtitle}</div>',
                unsafe_allow_html=True,
            )

    # ── Technical detail (collapsed) ──────────────────────────
    with st.expander("🔧 Technical details"):
        import json as _json
        safe_result = {
            "query":      active_query[:200],
            "is_valid":   result.get("is_valid"),
            "retrieval":  r_flags,
            "latency_s":  round(elapsed, 4),
            "top_standard":  primary["standard_id"] if primary else None,
            "top_score":     primary["relevance_score"] if primary else None,
            "evidence_count":  len(evidence),
            "related_count":   len(related),
        }
        st.json(safe_result)

    st.success(f"✅ Done in {elapsed:.3f} s — {len(evidence)} standard(s) returned.")

elif submitted and len(active_query) < 3:
    st.warning("Please enter at least 3 characters.")


# ============================================================
# LANDING PAGE
# ============================================================
else:
    st.markdown("### Try these example queries")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.info("maximum aggregate abrasion value for concrete")
    with c2:
        st.info("Portland cement 33 grade requirements")
    with c3:
        st.info("IS 383 — coarse and fine aggregates")

    st.markdown("""
---
**How it works**
1. Your query is validated against BIS / building-material topics.
2. BM25 lexical search + BGE semantic search retrieve candidate standards.
3. Cohere reranks the candidates by relevance.
4. Neo4j supplies related standards via REFERENCES graph edges.
5. A grounded answer is generated from the retrieved BIS text only.

Supported topics: Cement · Concrete · Aggregates · Steel · Bricks · Tiles ·
Mortar · Pipes · Precast · Masonry · Asbestos-Cement · Bitumen · Glass · and more.
    """)
