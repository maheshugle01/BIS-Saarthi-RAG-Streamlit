import os, sys, gc, json, re
os.environ["TRANSFORMERS_OFFLINE"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tracemalloc
tracemalloc.start()

sys.stdout.write("loading docs...\n"); sys.stdout.flush()
with open(os.path.join(ROOT, "data", "processed_data.json"), encoding="utf-8") as f:
    docs = json.load(f)

snap1 = tracemalloc.take_snapshot()

sys.stdout.write("building BM25 (title-only)...\n"); sys.stdout.flush()
from rank_bm25 import BM25Okapi
tok = lambda t: re.findall(r"\b[a-zA-Z0-9]+\b", str(t).lower())
corpus = [tok(str(d.get("standard","")) + " " + str(d.get("title",""))) for d in docs]
bm25_small = BM25Okapi(corpus); del corpus; gc.collect()
snap2 = tracemalloc.take_snapshot()
stats2 = snap2.compare_to(snap1, "lineno")
top2 = sum(s.size_diff for s in stats2)
sys.stdout.write(f"BM25 title-only added: {top2/1024/1024:.1f} MB\n"); sys.stdout.flush()
del bm25_small; gc.collect()

sys.stdout.write("building BM25 (title+300chars text)...\n"); sys.stdout.flush()
snap3 = tracemalloc.take_snapshot()
corpus2 = [tok(str(d.get("standard","")) + " " + str(d.get("title","")) + " " + str(d.get("text",""))[:300]) for d in docs]
bm25_med = BM25Okapi(corpus2); del corpus2; gc.collect()
snap4 = tracemalloc.take_snapshot()
stats4 = snap4.compare_to(snap3, "lineno")
top4 = sum(s.size_diff for s in stats4)
sys.stdout.write(f"BM25 title+300 added: {top4/1024/1024:.1f} MB\n"); sys.stdout.flush()
del bm25_med; gc.collect()

sys.stdout.write("building BM25 (full text)...\n"); sys.stdout.flush()
snap5 = tracemalloc.take_snapshot()
corpus3 = [tok(str(d.get("standard","")) + " " + str(d.get("title","")) + " " + str(d.get("text",""))) for d in docs]
bm25_full = BM25Okapi(corpus3); del corpus3; gc.collect()
snap6 = tracemalloc.take_snapshot()
stats6 = snap6.compare_to(snap5, "lineno")
top6 = sum(s.size_diff for s in stats6)
sys.stdout.write(f"BM25 full text added: {top6/1024/1024:.1f} MB\n"); sys.stdout.flush()

sys.stdout.write("DONE\n"); sys.stdout.flush()
