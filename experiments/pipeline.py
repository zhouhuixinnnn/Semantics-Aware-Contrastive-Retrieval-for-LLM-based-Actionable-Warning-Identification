import json
import argparse
import os
import traceback
from tqdm import tqdm

from rag.response_parser import parse_response
from rag.prompt_builder import (
    build_prompt,
    build_zero_shot_prompt,
    build_cot_prompt,
    build_fixed_fewshot_prompt
)

# 命令行参数
def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument("--config", type=str, default="configs/config.json",
                        help="config file path (default: configs/config.json)")

    parser.add_argument("--method", type=str, default=None,
                        help="method: zero_shot / random / few_shot / rag / cl_rag / bm25")

    parser.add_argument("--topk", type=int, default=None,
                        help="top_k for retrieval")

    return parser.parse_args()

# 读取已完成的样本 id（断点续跑核心）
def load_processed_ids(output_path):
    processed_ids = set()

    if not os.path.exists(output_path):
        return processed_ids

    with open(output_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            try:
                record = json.loads(line)
                if "id" in record:
                    processed_ids.add(record["id"])
            except Exception:
                continue

    return processed_ids


def extract_example_meta(examples):
    result = []

    for ex in examples:
        if isinstance(ex, dict):
            item = {
                "id": ex.get("id"),
                "source_id": ex.get("source_id"),
                "rule_id": ex.get("rule_id"),
                "score": ex.get("score")
            }
            result.append(item)

    return result

def run_pipeline():

    args = parse_args()

    os.environ["CLRAG_CONFIG"] = args.config

    with open(args.config, encoding="utf-8") as f:
        config = json.load(f)

    from retrieval.search import retrieve
    from rag.gpt_client import get_response

    TEST_DATA_PATH = config["pipeline"]["test"]
    OUTPUT_DIR = config["pipeline"]["output_dir"]

    # 优先使用命令行参数，否则用 config
    METHOD = args.method if args.method is not None else config["pipeline"]["method"]
    TOP_K = args.topk if args.topk is not None else config["pipeline"]["top_k"]

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(TEST_DATA_PATH, "r", encoding="utf-8") as f:
        test_data = json.load(f)

    output_path = f"{OUTPUT_DIR}/{METHOD}_top{TOP_K}.jsonl"

    # 断点续跑
    processed_ids = load_processed_ids(output_path)

    # 只保留未处理的数据
    remaining_data = [sample for sample in test_data if sample["id"] not in processed_ids]

    print("=" * 60)
    print(f"Method        : {METHOD}")
    print(f"Top-K         : {TOP_K}")
    print(f"Test samples  : {len(test_data)}")
    print(f"Already done  : {len(processed_ids)}")
    print(f"Remaining     : {len(remaining_data)}")
    print(f"Output file   : {output_path}")
    print("=" * 60)

    if len(remaining_data) == 0:
        print("All test samples have already been processed. Nothing to do.")
        return

    # 追加模式打开
    with open(output_path, "a", encoding="utf-8") as f_out:

        #for sample in tqdm(remaining_data[:1], desc="Running pipeline"):
        for sample in tqdm(remaining_data, desc="Running pipeline"):

            # 默认空检索结果
            tp_examples = []
            fp_examples = []
            tp_meta = []
            fp_meta = []
            tp_ids = []
            fp_ids = []

            try:
                # 1. prompt

                if METHOD == "zero_shot":

                    prompt = build_zero_shot_prompt(sample)


                elif METHOD == "few_shot":
                    # 固定示例 few-shot
                    prompt = build_fixed_fewshot_prompt(sample)


                elif METHOD in ["random", "rag", "cl_rag", "bm25"]:

                    tp_examples, fp_examples = retrieve(
                        sample,
                        TOP_K,
                        mode=METHOD
                    )

                    tp_meta = extract_example_meta(tp_examples)
                    fp_meta = extract_example_meta(fp_examples)

                    prompt = build_prompt(
                        sample,
                        tp_examples,
                        fp_examples
                    )


                else:
                    raise ValueError(f"Unknown method: {METHOD}")

                # 2. LLM
                response = get_response(prompt)

                # 3. parse
                parsed = parse_response(response)

                result = {
                    "id": sample["id"],
                    "prediction": parsed["prediction"],
                    "rule_id": sample["rule_id"],
                    "retrieved_examples": {
                        "tp_examples": tp_meta,
                        "fp_examples": fp_meta,
                        "tp_count": len(tp_meta),
                        "fp_count": len(fp_meta)
                    },
                    "response": parsed["raw_response"]
                }

            except Exception as e:

                print(f"\nError on sample id={sample['id']}: {repr(e)}")
                traceback.print_exc()

                result = {
                    "id": sample["id"],
                    "label": sample.get("label", None),
                    "prediction": "ERROR",
                    "retrieved_examples": {
                        "tp_ids": tp_ids,
                        "fp_ids": fp_ids,
                        "tp_count": len(tp_ids),
                        "fp_count": len(fp_ids)
                    },
                    "response": str(e)
                }

            # 每条立即写入
            f_out.write(json.dumps(result, ensure_ascii=False) + "\n")
            f_out.flush()

    print("Pipeline finished.")


if __name__ == "__main__":
    run_pipeline()