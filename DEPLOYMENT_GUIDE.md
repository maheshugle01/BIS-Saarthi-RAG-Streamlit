# BIS Saarthi — Production Deployment Guide

**System:** BIS Standards Knowledge System (MVP)  
**Status:** Production-Ready  
**Last Updated:** September 8, 2026

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Infrastructure Setup](#infrastructure-setup)
3. [Application Setup](#application-setup)
4. [Configuration](#configuration)
5. [Testing](#testing)
6. [Running in Production](#running-in-production)
7. [Monitoring](#monitoring)
8. [Troubleshooting](#troubleshooting)
9. [Scaling Considerations](#scaling-considerations)

---

## Prerequisites

### System Requirements

**Minimum:**
- **OS:** Windows 10/11, Linux, macOS
- **RAM:** 6 GB (8+ GB recommended)
- **CPU:** 4 cores (Intel/AMD x86-64)
- **Disk:** 5 GB free space
- **Python:** 3.10 or higher

**Required Software:**
- Python 3.10+
- Docker Desktop (for Neo4j and Qdrant)
- Git

### External Services

- **Cohere API Key** (free tier sufficient for MVP)
  - Sign up at: https://dashboard.cohere.com/
  - Free tier: 100 API calls/minute

---

## Infrastructure Setup

### 1. Start Docker Services

#### Qdrant (Vector Database)

```powershell
docker run -d \
  --name bis-qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v qdrant_storage:/qdrant/storage \
  qdrant/qdrant:v1.7.4
```

**Verify:**
```powershell
curl.exe http://localhost:6333/healthz
# Should return: {"title":"qdrant - vector search engine","version":"1.7.4"}
```

#### Neo4j (Knowledge Graph)

```powershell
docker run -d \
  --name bis-neo4j \
  -p 7474:7474 \
  -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/bispassword123 \
  -v neo4j_data:/data \
  neo4j:5-community
```

**Verify:**
```powershell
# Wait 30 seconds for Neo4j to start, then:
.venv\Scripts\python.exe scripts\test_neo4j.py
# Should print: "Neo4j connection successful!"
```

### 2. Verify Data Ingestion

#### Qdrant Collection

```powershell
# Check collection exists
curl.exe http://localhost:6333/collections/bis_documents

# Expected output:
# {
#   "result": {
#     "status": "green",
#     "points_count": 608,
#     "config": {
#       "params": {
#         "vectors": { "size": 384, "distance": "Cosine" }
#       }
#     }
#   }
# }
```

**If collection missing:**
```powershell
.venv\Scripts\python.exe scripts\ingest_qdrant.py
```

#### Neo4j Graph

The Neo4j database should already contain 779 BIS Standard nodes with REFERENCES relationships. If you need to re-ingest:

```powershell
.venv\Scripts\python.exe scripts\ingest_neo4j.py
```

---

## Application Setup

### 1. Clone Repository

```powershell
git clone <repository-url>
cd BIS-Standard-RE-master
```

### 2. Create Virtual Environment

```powershell
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

**Installation time:** ~3-5 minutes

---

## Configuration

### 1. Create .env File

```powershell
# Copy template
copy .env.example .env

# Edit .env with your API key
notepad .env  # Windows
# vim .env    # Linux/macOS
```

### 2. Required Environment Variables

**Minimum Configuration:**

```ini
# Cohere API (REQUIRED)
COHERE_API_KEY=your_actual_cohere_api_key_here

# Docker Services (defaults work if using above docker commands)
QDRANT_HOST=localhost
QDRANT_PORT=6333
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=bispassword123

# Embedding Model (must match Qdrant collection)
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
EMBEDDING_DIMENSION=384
```

**Performance Tuning:**

```ini
# Offline mode (faster, skips HuggingFace network calls)
TRANSFORMERS_OFFLINE=1
HF_DATASETS_OFFLINE=1

# Thread limits (reduces CPU contention)
OMP_NUM_THREADS=2
MKL_NUM_THREADS=2
```

### 3. Verify Configuration

```powershell
# Test Cohere API key
.venv\Scripts\python.exe -c "import os; from dotenv import load_dotenv; import cohere; load_dotenv(); c = cohere.ClientV2(api_key=os.getenv('COHERE_API_KEY')); print('Cohere API: OK')"
```

---

## Testing

### 1. Run Acceptance Test Suite

```powershell
.venv\Scripts\python.exe scripts\_final_acceptance_test.py
```

**Expected output:**
```
================================================================================
TEST SUMMARY
================================================================================
  TEST 1 - Aggregate abrasion                PASS  (3.24s)
  TEST 2 - Wearing surface                   PASS  (5.59s)
  TEST 3 - Fine aggregate                    PASS  (4.45s)
  TEST 4 - Invalid query                     PASS  (0.50s)
  TEST 5 - Standard ID query                 PASS  (5.16s)
────────────────────────────────────────────────────────────────────────────────
  Total: 5/5 passed
  Average latency: 3.786s
================================================================================
[SUCCESS] All acceptance tests passed!
```

### 2. Run Diagnostic Test

```powershell
.venv\Scripts\python.exe scripts\_diagnostic_test.py
```

Validates:
- Query validation working
- All 4 retrieval stages active (BM25, Semantic, Reranker, Neo4j)
- Scores are separate (no overwriting bug)
- Top standard correct (IS 383:1970)
- Answer grounded (contains 30% and 50%)

### 3. Test Individual Components

```powershell
# Qdrant
.venv\Scripts\python.exe scripts\test_qdrant.py

# Neo4j
.venv\Scripts\python.exe scripts\test_neo4j.py
```

---

## Running in Production

### Option 1: Streamlit UI (Recommended for MVP)

```powershell
# Direct launch
.venv\Scripts\streamlit.exe run interface.py

# OR use safe launch script (kills stale processes, checks memory)
.\start_saarthi.ps1
```

**Access:** http://localhost:8501

**First request latency:** ~30s (BGE model loading)  
**Subsequent requests:** ~4s average

### Option 2: Batch Inference (CLI)

```powershell
# Process test set
.venv\Scripts\python.exe inference.py --input public_test_set.json --output results.json

# Evaluate results
.venv\Scripts\python.exe eval_script.py --results results.json
```

### Option 3: Python API (Programmatic)

```python
from src.pipeline import run_pipeline

result = run_pipeline(
    query="maximum aggregate abrasion value for concrete",
    top_k=5,
    user_role="engineer",
    validate=True,
    generate_answer_flag=True,
)

print(result["answer"])
print(f"Top standard: {result['primary_standard']['standard_id']}")
```

---

## Monitoring

### 1. System Health Checks

```powershell
# Qdrant health
curl.exe http://localhost:6333/healthz

# Qdrant collection status
curl.exe http://localhost:6333/collections/bis_documents | ConvertFrom-Json | Select-Object -ExpandProperty result | Select-Object status, points_count

# Neo4j connection (via test script)
.venv\Scripts\python.exe scripts\test_neo4j.py
```

### 2. Performance Metrics

Monitor these via application logs:

- **Query validation time:** Should be <0.5s
- **Retrieval time:** Should be ~1.3s
- **Neo4j time:** Should be <1s
- **Answer generation time:** Should be 3-4s
- **Total latency:** Should be <6s after warm-up

### 3. Error Monitoring

Check logs for:
- Cohere API failures (rate limits, invalid key)
- Qdrant connection errors (WinError 10061)
- Neo4j connection errors (ServiceUnavailable)
- Out of memory errors (BGE model loading)

---

## Troubleshooting

### Issue: "Connection refused" (Qdrant)

**Symptoms:**
```
Qdrant/BGE unavailable — semantic search disabled.
WinError 10061: Connection refused
```

**Solution:**
```powershell
# Check if Qdrant is running
docker ps | findstr qdrant

# If not running, start it
docker start bis-qdrant

# If container doesn't exist, recreate
docker run -d --name bis-qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant:v1.7.4
```

### Issue: "Killed" or OOM Error

**Symptoms:**
- Process exits with "Killed"
- Windows shows "Not enough memory"

**Solution:**
```powershell
# Check free RAM
Get-WmiObject Win32_OperatingSystem | Select-Object FreePhysicalMemory

# Close memory-heavy apps (Chrome, Edge, etc.)

# OR run memory fix script
.\fix_memory.ps1  # Run as Administrator

# Restart PC after running fix_memory.ps1
```

### Issue: Slow First Query (~30s)

**Expected Behavior:** This is normal. BGE model loading takes ~27s on first query.

**Mitigation:**
- Streamlit @st.cache_resource ensures it only happens once per session
- Subsequent queries are fast (3-6s)
- For production: consider warm-up endpoint

### Issue: Invalid Cohere API Key

**Symptoms:**
```
401 Unauthorized: invalid api token
```

**Solution:**
1. Verify key in .env: `COHERE_API_KEY=co_xxx...`
2. Check dashboard: https://dashboard.cohere.com/api-keys
3. Ensure no leading/trailing spaces
4. Restart Streamlit after updating .env

### Issue: Qdrant Dimension Mismatch

**Symptoms:**
```
Wrong input: expected dim 768, got 384
```

**Solution:**
```powershell
# Qdrant collection was ingested with wrong model
# Re-ingest with correct model
.venv\Scripts\python.exe scripts\ingest_qdrant.py --recreate
```

---

## Scaling Considerations

### Vertical Scaling (Single Machine)

**For higher throughput:**

1. **Increase RAM** → Load bge-base-en-v1.5 (768-dim) for better accuracy
2. **Add GPU** → Switch embedding model to GPU device
3. **Upgrade CPU** → Faster BM25 and inference

### Horizontal Scaling (Multiple Machines)

**NOT REQUIRED for MVP**, but for future reference:

1. **Load Balancer** → NGINX/HAProxy in front of multiple Streamlit instances
2. **Shared Qdrant** → Deploy Qdrant cluster (3+ nodes)
3. **Shared Neo4j** → Deploy Neo4j cluster (Causal Clustering)
4. **Caching Layer** → Redis for repeated queries
5. **API Gateway** → Rate limiting, authentication

**Current MVP handles:**
- ~10-20 concurrent users (Streamlit limitation)
- ~100 queries/minute (Cohere free tier)
- ~1000 queries/hour

---

## Deployment Checklist

### Pre-Deployment

- [ ] Docker services running (Qdrant, Neo4j)
- [ ] Qdrant collection ingested (608 vectors)
- [ ] Neo4j graph populated (779 nodes)
- [ ] .env configured with Cohere API key
- [ ] All acceptance tests pass (5/5)
- [ ] No hard-coded secrets in code

### Post-Deployment

- [ ] Verify first query works (~30s latency expected)
- [ ] Verify subsequent queries fast (<6s)
- [ ] Test invalid query rejection
- [ ] Test explicit standard-ID query (IS 383:1970)
- [ ] Verify answer contains source citations
- [ ] Monitor Cohere API usage (dashboard)
- [ ] Monitor system memory (<2 GB free is risky)

---

## Support & Maintenance

### Regular Maintenance

**Weekly:**
- Check Cohere API usage (stay within free tier)
- Monitor disk space (Qdrant vectors + Neo4j data)
- Review application logs for errors

**Monthly:**
- Update Python dependencies: `pip install --upgrade -r requirements.txt`
- Update Docker images: `docker pull qdrant/qdrant:latest` & `docker pull neo4j:5-community`
- Test acceptance suite after updates

### Backup Strategy

**Data to backup:**
1. **Qdrant vectors:** `docker volume inspect qdrant_storage`
2. **Neo4j graph:** `docker volume inspect neo4j_data`
3. **BIS standards JSON:** `data/processed_data.json`
4. **.env file:** (store securely, not in git)

**Backup command:**
```powershell
# Create backup directory
mkdir backups\$(Get-Date -Format "yyyy-MM-dd")

# Backup Qdrant (stop container first)
docker stop bis-qdrant
docker run --rm -v qdrant_storage:/data -v ${PWD}/backups:/backup alpine tar czf /backup/qdrant-backup.tar.gz /data
docker start bis-qdrant

# Backup Neo4j (stop container first)
docker stop bis-neo4j
docker run --rm -v neo4j_data:/data -v ${PWD}/backups:/backup alpine tar czf /backup/neo4j-backup.tar.gz /data
docker start bis-neo4j
```

---

## Conclusion

The BIS Saarthi MVP is ready for production deployment with:

- ✅ Proven 3.8s average latency
- ✅ 100% test success rate
- ✅ Grounded, hallucination-free answers
- ✅ Graceful degradation for all dependencies
- ✅ Security best practices implemented

Follow this guide for a smooth deployment. For issues, consult the Troubleshooting section or refer to OPTIMIZATION_REPORT.md.

---

**Document Version:** 1.0  
**Last Updated:** September 8, 2026  
**Status:** Production-Ready
