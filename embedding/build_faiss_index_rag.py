import numpy as np
import json
import faiss
import os
import argparse

# 命令行参数（--config，默认 configs/config.json）

_parser = argparse.ArgumentParser()
_parser.add_argument("--config", type=str, default="configs/config.json",
                    help="config file path (default: configs/config.json)")
_args = _parser.parse_args()

# 读取配置

with open(_args.config, encoding="utf-8") as f:
    config = json.load(f)

# 使用 RAG embedding

EMB_PATH = config["embedding"]["embedding_emb_path"].replace(".npy", "_rag.npy")
META_PATH = config["embedding"]["embedding_meta_path"].replace(".json", "_rag.json")

# rag模式下的新 index 路径
TP_INDEX_PATH = config["retrieval"]["tp_index_path"].replace(".faiss", "_rag.faiss")
FP_INDEX_PATH = config["retrieval"]["fp_index_path"].replace(".faiss", "_rag.faiss")

TP_META_PATH = config["retrieval"]["tp_meta_path"].replace(".json", "_rag.json")
FP_META_PATH = config["retrieval"]["fp_meta_path"].replace(".json", "_rag.json")

for _p in [TP_INDEX_PATH, FP_INDEX_PATH, TP_META_PATH, FP_META_PATH]:
    os.makedirs(os.path.dirname(_p), exist_ok=True) if os.path.dirname(_p) else None

# 加载数据

print("Loading RAG embeddings...")
embeddings = np.load(EMB_PATH)

print("Loading metadata...")
with open(META_PATH, "r", encoding="utf-8") as f:
    metadata = json.load(f)

print("Total embeddings:", embeddings.shape)

tp_embeddings, fp_embeddings = [], []
tp_metadata, fp_metadata = [], []

for emb, meta in zip(embeddings, metadata):

    meta["embedding"] = emb.tolist()

    if meta["label"] == 1:
        tp_embeddings.append(emb)
        tp_metadata.append(meta)
    else:
        fp_embeddings.append(emb)
        fp_metadata.append(meta)

tp_embeddings = np.array(tp_embeddings).astype("float32")
fp_embeddings = np.array(fp_embeddings).astype("float32")

print("TP samples:", len(tp_embeddings))
print("FP samples:", len(fp_embeddings))

# 构建 index

dim = embeddings.shape[1]

tp_index = faiss.IndexFlatIP(dim)
fp_index = faiss.IndexFlatIP(dim)

tp_index.add(tp_embeddings)
fp_index.add(fp_embeddings)

print("FAISS index built (RAG). Dim =", dim)

# 保存

faiss.write_index(tp_index, TP_INDEX_PATH)
faiss.write_index(fp_index, FP_INDEX_PATH)

print("Saved TP index:", TP_INDEX_PATH)
print("Saved FP index:", FP_INDEX_PATH)

with open(TP_META_PATH, "w", encoding="utf-8") as f:
    json.dump(tp_metadata, f, indent=2)

with open(FP_META_PATH, "w", encoding="utf-8") as f:
    json.dump(fp_metadata, f, indent=2)

print("Saved metadata.")
print("RAG index building finished.")