import json
import os
import numpy as np
from rank_bm25 import BM25Okapi

_CONFIG_PATH = os.environ.get("CLRAG_CONFIG", "configs/config.json")
with open(_CONFIG_PATH, encoding="utf-8") as f:
    config = json.load(f)

TRAIN_PATH = config["embedding"].get("pool", "data/compressed/train_original.json")


def build_text(item):
    return str(item.get("sliced_code", ""))


tp_items = None
fp_items = None
tp_bm25 = None
fp_bm25 = None


def init_bm25():
    global tp_items, fp_items, tp_bm25, fp_bm25
    if tp_bm25 is not None:
        return

    with open(TRAIN_PATH, "r", encoding="utf-8") as f:
        train_data = json.load(f)

    tp_items = []
    fp_items = []
    for item in train_data:
        if item["label"] == 1:
            tp_items.append(item)
        else:
            fp_items.append(item)

    print("=" * 50)
    print("Building BM25 index")
    print(f"Total samples: {len(train_data)}")
    print(f"TP samples   : {len(tp_items)}")
    print(f"FP samples   : {len(fp_items)}")

    tp_corpus = [build_text(x).split() for x in tp_items]
    fp_corpus = [build_text(x).split() for x in fp_items]

    print(f"TP documents : {len(tp_corpus)}")
    print(f"FP documents : {len(fp_corpus)}")

    tp_bm25 = BM25Okapi(tp_corpus)
    fp_bm25 = BM25Okapi(fp_corpus)
    print("BM25 index built successfully")
    print("=" * 50)


def bm25_retrieve(query_sample, top_k):
    # 首次检索自动初始化
    if tp_bm25 is None:
        init_bm25()

    query = build_text(query_sample).split()

    # TP retrieval
    tp_scores = tp_bm25.get_scores(query)
    tp_ids = np.argsort(tp_scores)[::-1][:top_k]
    tp_results = []
    for idx in tp_ids:
        item = tp_items[idx].copy()
        item["score"] = float(tp_scores[idx])
        tp_results.append(item)

    # FP retrieval
    fp_scores = fp_bm25.get_scores(query)
    fp_ids = np.argsort(fp_scores)[::-1][:top_k]
    fp_results = []
    for idx in fp_ids:
        item = fp_items[idx].copy()
        item["score"] = float(fp_scores[idx])
        fp_results.append(item)

    return tp_results, fp_results


if __name__ == "__main__":
    # 直接运行脚本才触发加载
    init_bm25()
#
#     import json
#
#
#     # 读取测试样本
#     with open(
#         "data/processed/test.json",
#         "r",
#         encoding="utf-8"
#     ) as f:
#         test_data = json.load(f)
#
#
#     # 取一个warning测试
#     query = test_data[0]
#
#
#     tp_results, fp_results = bm25_retrieve(
#         query,
#         3
#     )
#
#
#     print("=" * 50)
#     print("Query warning:")
#     print(query["rule_id"])
#     print(query["message"])
#
#
#     print("\nTop-3 TP examples:")
#     for item in tp_results:
#
#         print(
#             "id:",
#             item["id"],
#             "score:",
#             item["score"],
#             "rule:",
#             item["rule_id"]
#         )
#
#
#     print("\nTop-3 FP examples:")
#     for item in fp_results:
#
#         print(
#             "id:",
#             item["id"],
#             "score:",
#             item["score"],
#             "rule:",
#             item["rule_id"]
#         )