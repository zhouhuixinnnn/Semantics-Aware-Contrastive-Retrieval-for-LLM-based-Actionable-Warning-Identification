import json
import argparse

# 读取config
with open("configs/config.json") as f:
    config = json.load(f)

# 读取参数 target: train or dev
parser = argparse.ArgumentParser()
parser.add_argument("--target", required=True)
args = parser.parse_args()

# 原始训练集
orig = json.load(open(config["data"][args.target]))

# 增强数据
aug = json.load(open(config["data"][f"{args.target}_augmented_slice"]))

# 用id建立原始数据索引
orig_dict = {x["id"]: x for x in orig}

final = []

# 1 先加入原始样本
for item in orig:
    new_item = item.copy()

    # 原始样本 source_id = 自己
    new_item["source_id"] = item["id"]

    final.append(new_item)

# 2 再加入增强样本
for item in aug:

    src = orig_dict[item["source_id"]]

    new_item = src.copy()

    # 替换代码为增强代码
    new_item["sliced_code"] = item["code"]

    # 新id
    new_item["id"] = item["id"]

    # 保留source_id
    new_item["source_id"] = item["source_id"]

    final.append(new_item)

# 保存
json.dump(final, open(config["data"][f"{args.target}_augmented"], "w"), indent=2)