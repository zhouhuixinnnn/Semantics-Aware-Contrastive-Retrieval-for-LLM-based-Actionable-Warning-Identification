import json
import argparse
import torch
import numpy as np
import torch.nn as nn
from tqdm import tqdm
from transformers import AutoTokenizer, AutoModel

# 命令行参数（--config，默认 configs/config.json）

_parser = argparse.ArgumentParser()
_parser.add_argument("--config", type=str, default="configs/config.json",
                    help="config file path (default: configs/config.json)")
_args = _parser.parse_args()

# 读取配置

with open(_args.config, encoding="utf-8") as f:
    config = json.load(f)

MODEL_NAME = config["embedding"]["embedding_model"]
MODEL_PATH = config["training"]["best_model"]

DATA_PATH = config["embedding"].get("pool", config["embedding"]["train"])

BATCH_SIZE = config["embedding"]["batch_size"]
MAX_LEN = 512

SAVE_EMB = config["embedding"]["embedding_emb_path"]
SAVE_META = config["embedding"]["embedding_meta_path"]

# 设备

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print("device:", device)

# tokenizer

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

# 加载 encoder

encoder = AutoModel.from_pretrained(MODEL_NAME)
encoder = encoder.to(device)
encoder.eval()

print("Encoder loaded from pretrained:", MODEL_NAME)

# Projection Head（必须和训练时一致）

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

# 初始化
proj = ProjectionHead(encoder.config.hidden_size).to(device)

print("Loading checkpoint:", MODEL_PATH)

checkpoint = torch.load(MODEL_PATH, map_location=device)

proj.load_state_dict(checkpoint["proj"])
proj.eval()


# 读取数据

print("Loading dataset:", DATA_PATH)

with open(DATA_PATH, "r", encoding="utf-8") as f:
    data = json.load(f)

texts = []
metadata = []

for item in data:
    text = item["sliced_code"]
    texts.append(text)

    metadata.append({
        "id": item["id"],
        "label": item["label"],
        "tool_name": item["tool_name"],
        "project_name_with_version": item["project_name_with_version"],
        "function_name": item["function_name"],
        "rule_id": item["rule_id"],
        "message": item["message"],
        "file_path": item["file_path"],
        "sliced_code": item["sliced_code"],
        "source_id": item["source_id"]
    })

print("Total samples:", len(texts))

# embedding 函数

def encode_batch(text_batch):

    tokens = tokenizer(
        text_batch,
        padding=True,
        truncation=True,
        max_length=MAX_LEN,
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

        emb = proj(cls)

        emb = torch.nn.functional.normalize(emb, dim=1)
    return emb.cpu().numpy()


# 生成 embeddings

print("Building embeddings...")

all_embeddings = []

for i in tqdm(range(0, len(texts), BATCH_SIZE)):

    batch = texts[i:i + BATCH_SIZE]

    emb = encode_batch(batch)

    all_embeddings.append(emb)


embeddings = np.vstack(all_embeddings)

print("Embedding shape:", embeddings.shape)


# 保存 embeddings
np.save(SAVE_EMB, embeddings)

print("Saved embeddings:", SAVE_EMB)


# 保存 metadata

with open(SAVE_META, "w", encoding="utf-8") as f:
    json.dump(metadata, f, indent=2)

print("Saved metadata:", SAVE_META)


# test
# print(embeddings[44][:10])