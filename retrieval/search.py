# 检索模块
import argparse
import json
import os
import torch
import faiss
import numpy as np
from transformers import AutoTokenizer, AutoModel
import torch.nn as nn
from retrieval.bm25_search import bm25_retrieve


# 支持通过环境变量 CLRAG_CONFIG 指定配置路径（默认 configs/config.json）
_CONFIG_PATH = os.environ.get("CLRAG_CONFIG", "configs/config.json")
with open(_CONFIG_PATH, encoding="utf-8") as f:
    config = json.load(f)

# 参数

MODEL_NAME = config["embedding"]["embedding_model"]
MODEL_PATH = config["retrieval"].get("encoder_checkpoint", config["training"]["model_output"])

TP_INDEX_PATH = config["retrieval"]["tp_index_path"]
FP_INDEX_PATH = config["retrieval"]["fp_index_path"]
TP_INDEX_RAG_PATH = config["retrieval"]["tp_index_path"].replace(".faiss", "_rag.faiss")
FP_INDEX_RAG_PATH = config["retrieval"]["fp_index_path"].replace(".faiss", "_rag.faiss")

TP_META_PATH = config["retrieval"]["tp_meta_path"]
FP_META_PATH = config["retrieval"]["fp_meta_path"]

TP_META_RAG_PATH = TP_META_PATH.replace(".json", "_rag.json")
FP_META_RAG_PATH = FP_META_PATH.replace(".json", "_rag.json")

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")


class ProjectionHead(nn.Module):
    def __init__(self, hidden_size):
        super().__init__()
        self.mlp = nn.Sequential(
            nn.Linear(hidden_size, hidden_size),
            nn.ReLU(),
            nn.Linear(hidden_size, 128)
        )

    def forward(self, x):
        return self.mlp(x)

DEFAULT_TOP_K = config["pipeline"]["top_k"]

# tokenizer & model

print("Loading model...")

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

encoder = AutoModel.from_pretrained(MODEL_NAME)

proj = ProjectionHead(encoder.config.hidden_size)

checkpoint = torch.load(MODEL_PATH, map_location=device)
proj.load_state_dict(checkpoint["proj"])

proj = proj.to(device)
proj.eval()

encoder = encoder.to(device)
encoder.eval()

# 加载 FAISS

print("Loading FAISS index...")

tp_index = faiss.read_index(TP_INDEX_PATH)
fp_index = faiss.read_index(FP_INDEX_PATH)

with open(TP_META_PATH, "r", encoding="utf-8") as f:
    tp_meta = json.load(f)

with open(FP_META_PATH, "r", encoding="utf-8") as f:
    fp_meta = json.load(f)

_tp_index_rag = None
_fp_index_rag = None
_tp_meta_rag = None
_fp_meta_rag = None


def _load_rag_indexes():
    """rag 模式才加载 _rag 索引/meta"""
    global _tp_index_rag, _fp_index_rag, _tp_meta_rag, _fp_meta_rag

    if _tp_index_rag is None:
        _tp_index_rag = faiss.read_index(TP_INDEX_RAG_PATH)
        _fp_index_rag = faiss.read_index(FP_INDEX_RAG_PATH)

        with open(TP_META_RAG_PATH, "r", encoding="utf-8") as f:
            _tp_meta_rag = json.load(f)

        with open(FP_META_RAG_PATH, "r", encoding="utf-8") as f:
            _fp_meta_rag = json.load(f)

    return _tp_index_rag, _fp_index_rag, _tp_meta_rag, _fp_meta_rag


# print("TP index size:", tp_index.ntotal)
# print("FP index size:", fp_index.ntotal)

# encode function
def encode(text, mode="cl_rag"):
    tokens = tokenizer(
        text,
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="pt"
    )

    input_ids = tokens["input_ids"].to(device)
    attention_mask = tokens["attention_mask"].to(device)

    with torch.no_grad():

        outputs = encoder(
            input_ids=input_ids,
            attention_mask=attention_mask
        )

        cls = outputs.last_hidden_state[:, 0, :]

        if mode == "cl_rag":
            emb = proj(cls)  # 使用训练后的投影层
        elif mode == "rag":
            emb = cls  # 直接用原始embedding
            # test
            # print("CLS shape:", cls.shape)
        else:
            raise ValueError(f"Unknown encode mode: {mode}")

        emb = torch.nn.functional.normalize(emb, dim=1)

    return emb.cpu().numpy()


def retrieve(query_sample, top_k=DEFAULT_TOP_K, mode="cl_rag"):
    if mode == "zero_shot":
        return [], []

    elif mode == "rag":
        return retrieve_cl(query_sample, top_k, mode="rag")

    elif mode == "cl_rag":
        return retrieve_cl(query_sample, top_k, mode)

    elif mode == "bm25":
        return bm25_retrieve(query_sample, top_k)

    else:
        raise ValueError(f"Unknown retrieval mode: {mode}")

# retrieval
def retrieve_cl(query_sample, top_k=DEFAULT_TOP_K, mode="cl_rag"):
    query_code = query_sample["sliced_code"]
    rule_id = query_sample["rule_id"]

    query_vec = encode(
        query_code,
        mode=mode
    ).astype("float32")

    if mode == "cl_rag":
        source_tp_meta = tp_meta
        source_fp_meta = fp_meta
    elif mode == "rag":
        # rag 基线才需要 _rag 索引/meta，这里按需加载
        _, _, _rag_tp_meta, _rag_fp_meta = _load_rag_indexes()
        source_tp_meta = _rag_tp_meta
        source_fp_meta = _rag_fp_meta
    else:
        raise ValueError(f"Unknown mode: {mode}")

    # 1. Rule-aware filtering
    tp_candidates = [
        (idx, item)
        for idx, item in enumerate(source_tp_meta)
        if item["rule_id"] == rule_id
    ]

    fp_candidates = [
        (idx, item)
        for idx, item in enumerate(source_fp_meta)
        if item["rule_id"] == rule_id
    ]

    if len(tp_candidates) < top_k:
        tp_candidates = list(enumerate(source_tp_meta))

    if len(fp_candidates) < top_k:
        fp_candidates = list(enumerate(source_fp_meta))

    # 2. semantic ranking
    tp_results = rank_candidates(
        query_vec,
        tp_candidates
    )

    fp_results = rank_candidates(
        query_vec,
        fp_candidates
    )

    return tp_results[:top_k], fp_results[:top_k]

def rank_candidates(query_vec, candidates):
    """按余弦相似度排序，返回**全部**候选（不截断）。"""

    if len(candidates) == 0:
        return []

    candidate_vecs = []

    items=[]

    for idx,item in candidates:

        candidate_vecs.append(
            np.array(item["embedding"])
        )

        items.append(item)


    candidate_vecs=np.array(candidate_vecs)


    scores=np.matmul(
        query_vec,
        candidate_vecs.T
    )[0]


    order=np.argsort(scores)[::-1]


    results=[]

    for i in order:

        item=items[i]

        item=item.copy()

        item["score"]=float(scores[i])

        results.append(item)


    return results

if __name__ == "__main__":

    query = tp_meta[0]

    tp, fp = retrieve(
        query,
        mode="cl_rag"
    )

    print("\nTop-K TP warnings:\n")

    for item in tp:
        print("Score:", item["score"])
        print("ID:", item["id"])
        print("Tool:", item["tool_name"])
        print("Project with Version:", item["project_name_with_version"])
        print("Function:", item["function_name"])
        print("Rule:", item["rule_id"])
        print("Message:", item["message"])
        print("File:", item["file_path"])
        print()

    print("\nTop-K FP warnings:\n")

    for item in fp:
        print("Score:", item["score"])
        print("ID:", item["id"])
        print("Tool:", item["tool_name"])
        print("Project with Version:", item["project_name_with_version"])
        print("Function:", item["function_name"])
        print("Rule:", item["rule_id"])
        print("Message:", item["message"])
        print("File:", item["file_path"])
        print()

    query_emb = encode(query["sliced_code"])

    print(query_emb[0][:10])
