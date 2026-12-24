import numpy as np
import json
import faiss
import argparse


# 命令行参数（--config，默认 configs/config.json）

_parser = argparse.ArgumentParser()
_parser.add_argument("--config", type=str, default="configs/config.json",
                    help="config file path (default: configs/config.json)")
_args = _parser.parse_args()

# 读取配置

with open(_args.config, encoding="utf-8") as f:
    config = json.load(f)

# 路径

EMB_PATH = config["embedding"]["embedding_emb_path"]
META_PATH = config["embedding"]["embedding_meta_path"]

TP_INDEX_PATH = config["retrieval"]["tp_index_path"]
FP_INDEX_PATH = config["retrieval"]["fp_index_path"]

TP_META_PATH = config["retrieval"]["tp_meta_path"]
FP_META_PATH = config["retrieval"]["fp_meta_path"]

# 加载数据

print("Loading embeddings...")
embeddings = np.load(EMB_PATH)

print("Loading metadata...")
with open(META_PATH, "r", encoding="utf-8") as f:
    metadata = json.load(f)

print("Total embeddings:", embeddings.shape)

# 按 label 分组

tp_embeddings = []
fp_embeddings = []

tp_metadata = []
fp_metadata = []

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


# 构建 FAISS index

dim = embeddings.shape[1]

tp_index = faiss.IndexFlatIP(dim)
fp_index = faiss.IndexFlatIP(dim)

tp_index.add(tp_embeddings)
fp_index.add(fp_embeddings)

print("FAISS index built.")

# 保存 index

faiss.write_index(tp_index, TP_INDEX_PATH)
faiss.write_index(fp_index, FP_INDEX_PATH)

print("Saved TP index:", TP_INDEX_PATH)
print("Saved FP index:", FP_INDEX_PATH)

# 保存 metadata

with open(TP_META_PATH, "w", encoding="utf-8") as f:
    json.dump(tp_metadata, f, indent=2)

with open(FP_META_PATH, "w", encoding="utf-8") as f:
    json.dump(fp_metadata, f, indent=2)

print("Saved metadata.")
print("Index building finished.")

#test

# Recall@K evaluation

print("\nEvaluating Recall@K...")

# 使用全部 embedding 构建一个统一 index
dim = embeddings.shape[1]
index = faiss.IndexFlatIP(dim)
index.add(embeddings.astype("float32"))

# 查询自身
K = 10
scores, indices = index.search(embeddings.astype("float32"), K)

# 计算 recall@k
hits = 0

for i in range(len(embeddings)):

    if i in indices[i]:
        hits += 1

recall = hits / len(embeddings)

print(f"Recall@{K}: {recall:.4f}")