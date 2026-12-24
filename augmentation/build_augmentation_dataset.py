# 对训练集数据进行增强

import json

with open("configs/config.json") as f:
    config = json.load(f)

# 训练集

input_path = config["data"]["train"]
output_path = config["data"]["train_transform"]

data = json.load(open(input_path))

new_data = []

for item in data:

    new_data.append({
        "id": item["id"],
        "code": item["sliced_code"]
    })

json.dump(new_data, open(output_path, "w"), indent=2)

# 验证集

input_path = config["data"]["dev"]
output_path = config["data"]["dev_transform"]

data = json.load(open(input_path))

new_data = []

for item in data:

    new_data.append({
        "id": item["id"],
        "code": item["sliced_code"]
    })

json.dump(new_data, open(output_path, "w"), indent=2)