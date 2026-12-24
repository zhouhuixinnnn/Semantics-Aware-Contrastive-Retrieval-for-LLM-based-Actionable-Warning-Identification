import json
import os

# 要处理的文件路径
INPUT_PATH = "data/processed/test.json"
OUTPUT_PATH = "data/processed/test_pretty.json"

with open(INPUT_PATH, "r", encoding="utf-8") as f:
    data = json.load(f)

with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

# 统计label 0和1
count0 = sum(1 for item in data if item["label"] == 0)
count1 = sum(1 for item in data if item["label"] == 1)

print(f"Pretty JSON saved to: {OUTPUT_PATH}")
print(f"Total samples: {len(data)}")
print(f"label=0 数量：{count0}")
print(f"label=1 数量：{count1}")