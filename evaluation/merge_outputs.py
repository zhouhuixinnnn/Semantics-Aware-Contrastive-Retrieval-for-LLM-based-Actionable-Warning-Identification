import json
import os
import argparse

# 命令行参数（--config，默认 configs/config.json）
_parser = argparse.ArgumentParser()
_parser.add_argument("--config", type=str, default="configs/config.json",
                     help="config file path (default: configs/config.json)")
_args = _parser.parse_args()

with open(_args.config, encoding="utf-8") as f:
    config = json.load(f)

# 路径配置
OUTPUT_DIR = config["rag"]["output_dir"]
TEST_PATH = config["evaluation"]["ground_truth"]
SAVE_DIR = config["evaluation"]["merged_output_dir"]

os.makedirs(SAVE_DIR, exist_ok=True)


# 加载 test.json
def load_test_data(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    id2item = {}
    for item in data:
        id2item[item["id"]] = item

    return id2item


# 合并单个文件
def merge_file(output_file, id2test):
    merged_lines = []

    with open(output_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            output_item = json.loads(line)
            sample_id = output_item.get("id")

            if sample_id not in id2test:
                continue

            test_item = id2test[sample_id]

            merged = output_item.copy()
            merged.update(test_item)

            merged_lines.append(merged)

    return merged_lines


# 主函数
def merge_files_in_outputs():
    id2test = load_test_data(TEST_PATH)

    for root, dirs, files in os.walk(OUTPUT_DIR):
        for file_name in sorted(files):
            if not file_name.endswith(".jsonl"):
                continue

            input_path = os.path.join(root, file_name)

            # 保持原目录层级
            rel_dir = os.path.relpath(root, OUTPUT_DIR)
            save_dir = SAVE_DIR if rel_dir == "." else os.path.join(SAVE_DIR, rel_dir)
            os.makedirs(save_dir, exist_ok=True)

            output_path = os.path.join(save_dir, file_name)

            merged_data = merge_file(input_path, id2test)

            if not merged_data:
                print(f"Skip (0 matched): {os.path.join(rel_dir, file_name)}")
                continue

            with open(output_path, "w", encoding="utf-8") as f:
                for item in merged_data:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")

            print(f"Saved: {os.path.join(rel_dir, file_name)} (samples={len(merged_data)})")

if __name__ == "__main__":
    merge_files_in_outputs()
