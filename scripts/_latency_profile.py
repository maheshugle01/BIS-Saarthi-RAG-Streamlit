"""
Latency profiling: Measure each pipeline stage
"""
import sys
import os
import time
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_DATASETS_OFFLINE'] = '1'
sys.path.insert(0, '.')

# Patch logging to capture timestamps
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')

query = "maximum aggregate abrasion value for concrete"

print(f"\n{'='*70}")
print(f"LATENCY PROFILE: {query}")
print(f"{'='*70}\n")

# Stage 1: Warm-up / Load retriever
print("Stage 1: Loading retriever (models, BM25, Qdrant client)...")
t1 = time.perf_counter()
from src.retriever import get_retriever
retriever = get_retriever()
t1_elapsed = time.perf_counter() - t1
print(f"  [OK] Retriever loaded: {t1_elapsed:.3f}s\n")

# Stage 2: Query validation
print("Stage 2: Query validation...")
t2 = time.perf_counter()
from src.llm_classifier import validate_query
validation = validate_query(query)
t2_elapsed = time.perf_counter() - t2
print(f"  [OK] Validation: {t2_elapsed:.3f}s")
print(f"     Valid: {validation['is_valid']}\n")

# Stage 3: Retrieval (BM25 + Semantic + Hybrid + Rerank)
print("Stage 3: Hybrid retrieval (BM25 + Semantic + Cohere rerank)...")
t3 = time.perf_counter()
results = retriever.retrieve(query, top_k=5)
t3_elapsed = time.perf_counter() - t3
print(f"  [OK] Retrieval: {t3_elapsed:.3f}s")
print(f"     Results: {len(results)}\n")

# Stage 4: Neo4j graph
print("Stage 4: Neo4j REFERENCES graph...")
t4 = time.perf_counter()
from src.knowledge_graph import BISKnowledgeGraph
related_all = []
with BISKnowledgeGraph() as kg:
    for r in results[:3]:
        std = r.get('standard', '')
        if std:
            related = kg.get_related_standards(std, limit=3)
            related_all.extend(related)
t4_elapsed = time.perf_counter() - t4
print(f"  [OK] Neo4j: {t4_elapsed:.3f}s")
print(f"     Related standards: {len(related_all)}\n")

# Stage 5: Answer generation
print("Stage 5: Answer generation (Cohere chat)...")
t5 = time.perf_counter()
from src.pipeline import generate_answer
answer = generate_answer(query, results, user_role="general")
t5_elapsed = time.perf_counter() - t5
print(f"  [OK] Answer: {t5_elapsed:.3f}s")
print(f"     Answer length: {len(answer)} chars\n")

# Total
total = t1_elapsed + t2_elapsed + t3_elapsed + t4_elapsed + t5_elapsed

print(f"{'='*70}")
print("LATENCY BREAKDOWN")
print(f"{'='*70}")
print(f"1. Retriever load:     {t1_elapsed:6.3f}s  ({t1_elapsed/total*100:5.1f}%)")
print(f"2. Validation:         {t2_elapsed:6.3f}s  ({t2_elapsed/total*100:5.1f}%)")
print(f"3. Hybrid retrieval:   {t3_elapsed:6.3f}s  ({t3_elapsed/total*100:5.1f}%)")
print(f"4. Neo4j graph:        {t4_elapsed:6.3f}s  ({t4_elapsed/total*100:5.1f}%)")
print(f"5. Answer generation:  {t5_elapsed:6.3f}s  ({t5_elapsed/total*100:5.1f}%)")
print(f"{'─'*70}")
print(f"TOTAL:                {total:6.3f}s")
print(f"{'='*70}\n")

# Detailed retrieval breakdown
print(f"{'='*70}")
print("RETRIEVAL SUB-STAGES (from logs above)")
print(f"{'='*70}")
print("Look for:")
print("  - BM25 search time")
print("  - BGE encoding time")
print("  - Qdrant query time")
print("  - Cohere rerank time")
print(f"{'='*70}\n")
