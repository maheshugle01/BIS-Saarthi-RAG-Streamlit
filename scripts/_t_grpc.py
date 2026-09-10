import os, sys
sys.stdout.write("importing grpcio\n"); sys.stdout.flush()
try:
    import grpc
    sys.stdout.write(f"grpc version: {grpc.__version__}\n"); sys.stdout.flush()
except Exception as e:
    sys.stdout.write(f"grpc import failed: {e}\n"); sys.stdout.flush()

sys.stdout.write("importing qdrant_client directly\n"); sys.stdout.flush()
try:
    from qdrant_client import QdrantClient
    sys.stdout.write("QdrantClient imported\n"); sys.stdout.flush()
except Exception as e:
    sys.stdout.write(f"QdrantClient import failed: {e}\n"); sys.stdout.flush()

sys.stdout.write("DONE\n"); sys.stdout.flush()
