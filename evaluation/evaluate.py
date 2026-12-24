import json
import os
import glob
import pandas as pd
import argparse

# 命令行参数（--config，默认 configs/config.json）
_parser = argparse.ArgumentParser()
_parser.add_argument("--config", type=str, default="configs/config.json",
                     help="config file path (default: configs/config.json)")
_parser.add_argument("--pattern", type=str, default="**/*.jsonl",
                     help="扫描模式，默认递归所有子目录；只想扫子目录不扫顶层时用 '*/**/*.jsonl'")
_args = _parser.parse_args()

with open(_args.config, encoding="utf-8") as f:
    config = json.load(f)

EVALUATION_DIR = config["evaluation"]["merged_output_dir"]
EVALUATION_RESULT = config["evaluation"]["evaluation_result"]


# TP/FP -> 1/0
def convert_pred(pred):
    if pred == "TP":
        return 1
    elif pred == "FP":
        return 0
    elif pred == "UNKNOWN":
        return 0
    return None


# 计算分类指标：Recall / Specificity / F1
def compute_metrics(y_true, y_pred):
    TP = FP = TN = FN = 0

    for t, p in zip(y_true, y_pred):
        if t == 1 and p == 1:
            TP += 1
        elif t == 0 and p == 1:
            FP += 1
        elif t == 0 and p == 0:
            TN += 1
        elif t == 1 and p == 0:
            FN += 1

    # Precision（仅用于计算 F1，不输出）
    precision = TP / (TP + FP) if (TP + FP) > 0 else 0

    # Recall / Sensitivity
    recall = TP / (TP + FN) if (TP + FN) > 0 else 0

    # Specificity / True Negative Rate
    specificity = TN / (TN + FP) if (TN + FP) > 0 else 0

    # F1
    if precision + recall == 0:
        f1 = 0
    else:
        f1 = 2 * precision * recall / (precision + recall)

    return recall, specificity, f1


# 分析单个文件
def analyze_file(path):
    y_true = []
    y_pred = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            item = json.loads(line)

            label = item.get("label")
            pred = convert_pred(item.get("prediction"))

            if label is None or pred is None:
                continue

            y_true.append(label)
            y_pred.append(pred)

    recall, specificity, f1 = compute_metrics(
        y_true,
        y_pred
    )

    result = {
        "samples": len(y_true),

        # Classification
        "specificity": specificity,
        "recall": recall,
        "f1": f1,
    }

    return result


# 主函数
def main():
    results = []

    pattern = os.path.join(EVALUATION_DIR, _args.pattern)
    paths = sorted(glob.glob(pattern, recursive=True))

    if not paths:
        print(f"No jsonl found under: {EVALUATION_DIR} (pattern={_args.pattern})")
        return

    for path in paths:
        # 用相对路径做标识：topk/cl_rag_top3、rag/rag_top3(deepseek)
        rel = os.path.relpath(path, EVALUATION_DIR)
        method = os.path.splitext(rel)[0].replace(os.sep, "/")

        res = analyze_file(path)

        if res["samples"] == 0:
            print(f"[WARN] 0 samples (缺 label 或 prediction): {rel}")
            continue

        res["file"] = method
        results.append(res)

    print("\n=== Full Analysis ===\n")

    json_results = []
    for r in results:

        print(f"{r['file']}")
        print(f"  samples: {r['samples']}")

        print("  --- Classification ---")
        print(f"  specificity: {r['specificity']:.4f}")
        print(f"  recall     : {r['recall']:.4f}")
        print(f"  f1         : {r['f1']:.4f}")

        print()

        json_results.append(r)

    # 写入 JSON 文件
    with open(EVALUATION_RESULT, "w", encoding="utf-8") as f:
        json.dump(
            json_results,
            f,
            indent=2,
            ensure_ascii=False
        )

    print(f"\nSaved JSON to: {EVALUATION_RESULT}")

    # 写入 Excel 文件
    excel_path = EVALUATION_RESULT.replace(".json", ".xlsx")

    df = pd.DataFrame(json_results)

    columns_order = [
        "file",
        "samples",

        # Classification
        "specificity",
        "recall",
        "f1"
    ]

    columns_order = [c for c in columns_order if c in df.columns]
    df = df[columns_order]

    df.to_excel(excel_path, index=False)

    print(f"Saved Excel to: {excel_path}")


if __name__ == "__main__":
    main()
