import json
import random
from collections import defaultdict

# # 固定随机种子
# random.seed(42)

with open("configs/config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

# 读取原始数据
with open(config["data"]["original_data_path"], "r", encoding="utf-8") as f:
    raw_data = json.load(f)

# 1. 分层分组
group_dict = defaultdict(list)
idx = 0
for item in raw_data:
    sample = {
        "id": idx,
        "tool_name": item["tool_name"],
        "project_name_with_version": item["project_name_with_version"],
        "function_name": item["function_name"],
        "rule_id": item["rule_id"],
        "message": item["message"],
        "sliced_code": item["sliced_code"],
        "file_path": item["file_path"],
        "label": 1 if item["label"] == "TP" else 0
    }
    idx += 1
    group_dict[item["tool_name"]].append(sample)

train_all = []
dev_all = []
test_all = []
train_target = config["split"]["train_size"]
dev_target = config["split"]["dev_size"]

for tool, samples in group_dict.items():
    random.shuffle(samples)
    train_all.extend(samples)

random.shuffle(train_all)
train = train_all[:train_target]
dev = train_all[train_target: train_target + dev_target]
test = train_all[train_target + dev_target:]

def save_json(data, save_path):
    with open(save_path, "w", encoding="utf-8") as fw:
        json.dump(data, fw, ensure_ascii=False, indent=2)

save_json(train, config["data"]["train"])
save_json(dev, config["data"]["dev"])
save_json(test, config["data"]["test"])

# 打印校验数量
print(f"训练集：{len(train)} 条")
print(f"验证集：{len(dev)} 条")
print(f"测试集：{len(test)} 条")
print(f"总条数校验：{len(train)+len(dev)+len(test)}")