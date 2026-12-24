import json
import os
import argparse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font


# -----------------------------
# TP/FP/UNKNOWN -> 1/0
# -----------------------------
def convert_pred(pred):
    if pred == "TP":
        return 1
    if pred in ("FP", "UNKNOWN"):
        return 0
    return None


# -----------------------------
# 单个文件算指标
# -----------------------------
def analyze_file(path):
    TP = FP = TN = FN = 0
    n = 0

    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)

            label = item.get("label")
            pred = convert_pred(item.get("prediction"))
            if label is None or pred is None:
                continue

            n += 1
            if label == 1 and pred == 1:
                TP += 1
            elif label == 0 and pred == 1:
                FP += 1
            elif label == 0 and pred == 0:
                TN += 1
            elif label == 1 and pred == 0:
                FN += 1

    precision = TP / (TP + FP) if (TP + FP) else 0
    recall = TP / (TP + FN) if (TP + FN) else 0
    specificity = TN / (TN + FP) if (TN + FP) else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0

    return {
        "samples": n,
        "tp": TP, "fp": FP, "fn": FN, "tn": TN,
        "specificity": specificity,
        "recall": recall,
        "f1": f1,
    }


# -----------------------------
# 递归统计 + 写成一个汇总表
# -----------------------------
def export_summary(input_dir, output_path):
    results = []

    for root, dirs, files in os.walk(input_dir):
        dirs.sort()
        for file_name in sorted(files):
            if not file_name.endswith(".jsonl"):
                continue

            path = os.path.join(root, file_name)
            rel_dir = os.path.relpath(root, input_dir)
            method = "" if rel_dir == "." else rel_dir.replace("\\", "/")
            stem = file_name[:-len(".jsonl")]

            res = analyze_file(path)
            if res["samples"] == 0:
                print(f"[WARN] no usable samples, skipped: {path}")
                continue

            res["method"] = method
            res["file"] = stem
            results.append(res)
            print(f"{method + '/' if method else ''}{stem:34s} "
                  f"samples={res['samples']:3d}  "
                  f"Spec={res['specificity']:.4f}  "
                  f"Recall={res['recall']:.4f}  "
                  f"F1={res['f1']:.4f}")

    # ---------- 写 Excel ----------
    wb = Workbook()
    ws = wb.active
    ws.title = "summary"

    headers = ["Method", "File", "Samples", "Specificity", "Recall", "F1"]
    ws.append(headers)

    for res in results:
        ws.append([
            res["method"],
            res["file"],
            res["samples"],
            round(res["specificity"], 4),
            round(res["recall"], 4),
            round(res["f1"], 4),
        ])

    # 样式：表头加粗、冻结首行、指标列四位小数
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")
    ws.freeze_panes = "A2"

    for row in ws.iter_rows(min_row=2, min_col=4, max_col=6):
        for cell in row:
            cell.number_format = "0.0000"

    widths = {"A": 12, "B": 34, "C": 10, "D": 13, "E": 10, "F": 10}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    wb.save(output_path)
    print(f"\nSaved: {output_path}  (files={len(results)})")


# -----------------------------
# CLI
# -----------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default="evaluation/merged_outputs",
                        help="Input dir with merged .jsonl (sub-folders supported)")
    parser.add_argument("--output", default=None,
                        help="Output .xlsx, default: <input-dir>_summary.xlsx")
    args = parser.parse_args()

    input_dir = args.input_dir.rstrip("\\/")
    output = args.output or (input_dir + "_summary.xlsx")
    export_summary(input_dir, output)


if __name__ == "__main__":
    main()
