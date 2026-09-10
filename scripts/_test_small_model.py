"""Verify bge-small-en-v1.5 dimensions and memory footprint."""
import os, gc, sys
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"]  = "1"

import torch
from sentence_transformers import SentenceTransformer

print("Loading bge-small-en-v1.5...")
model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")
model.half()

with torch.no_grad():
    v = model.encode("aggregate abrasion value concrete",
                     normalize_embeddings=True, convert_to_numpy=True)

print(f"dims  : {v.shape[0]}")
print(f"dtype : {v.dtype}")

# Try psutil
try:
    import psutil
    rss = psutil.Process(os.getpid()).memory_info().rss / 1024**2
    print(f"RSS   : {rss:.0f} MB")
except ImportError:
    print("RSS   : psutil not installed")

print("bge-small test OK")
