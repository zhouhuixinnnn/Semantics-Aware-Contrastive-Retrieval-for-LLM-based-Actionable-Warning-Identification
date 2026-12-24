import json
import os
import random
import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoModel
from contrastive_dataset import create_dataloader
from tqdm import tqdm

print("CUDA available:", torch.cuda.is_available())

# =============================
# 配置
# =============================
with open("configs/config.json") as f:
    config = json.load(f)

MODEL_NAME = config["embedding"]["embedding_model"]
TRAIN_DATA = config["data"]["train_augmented"]
DEV_DATA = config["data"]["dev_augmented"]

BATCH_SIZE = config["training"]["batch_size"]
EPOCHS = config["training"]["epochs"]
LR = config["training"]["learning_rate"]
TEMPERATURE = config["training"]["temperature"]

SAVE_PATH = config["training"]["model_output"]
CHECKPOINT_SAVE_DIR = config["training"]["checkpoint_dir"]
BEST_MODEL_PATH = config["training"]["best_model"]

os.makedirs(CHECKPOINT_SAVE_DIR, exist_ok=True)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")


# 随机种子

def set_seed(seed=42):
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)

set_seed(42)


# 加载 encoder
encoder = AutoModel.from_pretrained(MODEL_NAME)
encoder = encoder.to(device)

for param in encoder.parameters():
    param.requires_grad = False

encoder.eval()


# Projection Head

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


proj = ProjectionHead(encoder.config.hidden_size).to(device)


# dataloader

loader = create_dataloader(
    TRAIN_DATA,
    MODEL_NAME,
    batch_size=BATCH_SIZE
)

dev_loader = create_dataloader(
    DEV_DATA,
    MODEL_NAME,
    batch_size=BATCH_SIZE
)


# optimizer

optimizer = torch.optim.AdamW(
    proj.parameters(),
    lr=LR
)

# InfoNCE Loss

class InfoNCELoss(nn.Module):
    def __init__(self, temperature=0.1):
        super().__init__()
        self.temperature = temperature

    def forward(self, anchor, positive):
        anchor = F.normalize(anchor, dim=1)
        positive = F.normalize(positive, dim=1)

        logits = torch.matmul(anchor, positive.T) / self.temperature
        labels = torch.arange(anchor.size(0)).to(anchor.device)

        loss = nn.CrossEntropyLoss()(logits, labels)
        return loss


criterion = InfoNCELoss(TEMPERATURE)


# encode函数

@torch.no_grad()
def encode(input_ids, attention_mask):
    outputs = encoder(
        input_ids=input_ids,
        attention_mask=attention_mask
    )
    cls = outputs.last_hidden_state[:, 0, :]
    return cls


# 验证函数

@torch.no_grad()
def evaluate(dev_loader):
    """
    评估内容：
    1. Recall@1（same source）
    2. MRR
    3. Pos / Neg similarity（same source vs others）
    4. Label-aware similarity（TP vs FP separation）新增
    """

    proj.eval()

    total_queries = 0
    top1_correct = 0
    reciprocal_ranks = []

    pos_sims = []
    neg_sims = []

    label_pos_sims = []
    label_neg_sims = []

    for batch in dev_loader:

        anchor_ids = batch["anchor_input_ids"].to(device)
        anchor_mask = batch["anchor_attention_mask"].to(device)

        pos_ids = batch["positive_input_ids"].to(device)
        pos_mask = batch["positive_attention_mask"].to(device)

        labels = batch["label"].to(device)  # 关键

        # encode

        anchor_cls = encode(anchor_ids, anchor_mask)
        pos_cls = encode(pos_ids, pos_mask)

        anchor_emb = proj(anchor_cls)
        pos_emb = proj(pos_cls)

        anchor_emb = F.normalize(anchor_emb, dim=1)
        pos_emb = F.normalize(pos_emb, dim=1)

        # 相似度矩阵

        sim_matrix = torch.matmul(anchor_emb, pos_emb.T)  # [B, B]

        batch_size = sim_matrix.size(0)

        for i in range(batch_size):

            sims = sim_matrix[i]
            true_score = sims[i].item()
            pos_sims.append(true_score)

            for j in range(batch_size):

                if i == j:
                    continue

                score = sims[j].item()

                # 原始 negative（same source 评估）

                neg_sims.append(score)

                # ⭐ label-aware

                if labels[i] == labels[j]:
                    label_pos_sims.append(score)
                else:
                    label_neg_sims.append(score)

            # 排序指标

            ranked_indices = torch.argsort(sims, descending=True)
            rank = (ranked_indices == i).nonzero(as_tuple=True)[0].item() + 1

            if rank == 1:
                top1_correct += 1

            reciprocal_ranks.append(1.0 / rank)
            total_queries += 1

    # 原始指标

    recall_at_1 = top1_correct / total_queries if total_queries > 0 else 0.0
    mrr = sum(reciprocal_ranks) / len(reciprocal_ranks) if reciprocal_ranks else 0.0

    pos_mean = sum(pos_sims) / len(pos_sims) if pos_sims else 0.0
    neg_mean = sum(neg_sims) / len(neg_sims) if neg_sims else 0.0
    margin = pos_mean - neg_mean

    # label-aware指标

    label_pos_mean = sum(label_pos_sims) / len(label_pos_sims) if label_pos_sims else 0.0
    label_neg_mean = sum(label_neg_sims) / len(label_neg_sims) if label_neg_sims else 0.0
    label_margin = label_pos_mean - label_neg_mean

    proj.train()

    return {
        "recall_at_1": recall_at_1,
        "mrr": mrr,
        "pos_mean": pos_mean,
        "neg_mean": neg_mean,
        "margin": margin,

        # 新增
        "label_pos_mean": label_pos_mean,
        "label_neg_mean": label_neg_mean,
        "label_margin": label_margin
    }

# 断点恢复

start_epoch = 0

if os.path.exists(SAVE_PATH):
    print("Loading checkpoint:", SAVE_PATH)
    checkpoint = torch.load(SAVE_PATH, map_location=device)
    proj.load_state_dict(checkpoint["proj"])
    optimizer.load_state_dict(checkpoint["optimizer"])
    start_epoch = checkpoint["epoch"] + 1

# 训练历史记录

history = []

# 训练

proj.train()
best_score = -1.0  # 用于选最佳模型

for epoch in range(start_epoch, EPOCHS):

    total_loss = 0
    progress = tqdm(loader)

    for batch in progress:
        anchor_ids = batch["anchor_input_ids"].to(device)
        anchor_mask = batch["anchor_attention_mask"].to(device)

        pos_ids = batch["positive_input_ids"].to(device)
        pos_mask = batch["positive_attention_mask"].to(device)

        # encode
        anchor_cls = encode(anchor_ids, anchor_mask)
        pos_cls = encode(pos_ids, pos_mask)

        # projection
        anchor_emb = proj(anchor_cls)
        pos_emb = proj(pos_cls)

        # loss
        loss = criterion(anchor_emb, pos_emb)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        total_loss += loss.item()

        progress.set_description(
            f"Epoch {epoch+1}/{EPOCHS} Loss {loss.item():.4f}"
        )

    avg_loss = total_loss / len(loader)

    # dev evaluation

    metrics = evaluate(dev_loader)

    print("\n" + "=" * 60)
    print(f"Epoch {epoch+1} Evaluation")
    print(f"Avg Train Loss : {avg_loss:.4f}")
    print(f"Recall@1       : {metrics['recall_at_1']:.4f}")
    print(f"MRR            : {metrics['mrr']:.4f}")
    print(f"Pos Mean Sim   : {metrics['pos_mean']:.4f}")
    print(f"Neg Mean Sim   : {metrics['neg_mean']:.4f}")
    print(f"Margin         : {metrics['margin']:.4f}")
    print(f"Label Pos Mean : {metrics['label_pos_mean']:.4f}")
    print(f"Label Neg Mean : {metrics['label_neg_mean']:.4f}")
    print(f"Label Margin   : {metrics['label_margin']:.4f}")
    print("=" * 60 + "\n")

    # 保存训练历史

    epoch_record = {
        "epoch": epoch + 1,
        "train_loss": avg_loss,
        "recall_at_1": metrics["recall_at_1"],
        "mrr": metrics["mrr"],
        "pos_mean": metrics["pos_mean"],
        "neg_mean": metrics["neg_mean"],
        "margin": metrics["margin"],
        "label_pos_mean": metrics["label_pos_mean"],
        "label_neg_mean": metrics["label_neg_mean"],
        "label_margin": metrics["label_margin"]
    }
    history.append(epoch_record)

    with open(os.path.join(CHECKPOINT_SAVE_DIR, "training_history.json"), "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)

    # 模型选择策略

    # 主指标：Recall@1
    # 次指标：MRR + Margin + Label-aware Margin
    current_score = (
        metrics["recall_at_1"] * 5000 +
        metrics["mrr"] * 100 +
        metrics["margin"] * 10 +
        metrics["label_margin"] * 1000   # 核心
    )

    if current_score > best_score:
        best_score = current_score

        torch.save({
            "proj": proj.state_dict(),
            "optimizer": optimizer.state_dict(),
            "epoch": epoch,
            "metrics": metrics
        }, BEST_MODEL_PATH)

        print("Best model saved!")

    # 每轮保存 checkpoint

    torch.save({
        "proj": proj.state_dict(),
        "optimizer": optimizer.state_dict(),
        "epoch": epoch,
        "metrics": metrics
    }, f"{CHECKPOINT_SAVE_DIR}/epoch_{epoch}.pt")

    # 同时更新恢复用 SAVE_PATH
    torch.save({
        "proj": proj.state_dict(),
        "optimizer": optimizer.state_dict(),
        "epoch": epoch,
        "metrics": metrics
    }, SAVE_PATH)

    print(f"Checkpoint saved: {SAVE_PATH}")

print("Training finished.")