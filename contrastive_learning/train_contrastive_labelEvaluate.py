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

# 配置

with open("configs/config.json") as f:
    config = json.load(f)

MODEL_NAME = config["embedding"]["embedding_model"]
TRAIN_DATA = config["data"]["train_augmented"]
DEV_DATA = config["data"]["dev"]

BATCH_SIZE = config["training"]["batch_size"]
EPOCHS = config["training"]["epochs"]
LR = config["training"]["learning_rate"]
TEMPERATURE = config["training"]["temperature"]

SAVE_PATH = config["training"]["model_output"]
CHECKPOINT_SAVE_DIR = config["training"]["checkpoint_dir"]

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

encoder.eval()  # 很关键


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


# 计算 AUC

def compute_auc(labels, scores):
    """
    labels: list[int], 1 for positive, 0 for negative
    scores: list[float], similarity score
    """
    pos_scores = [s for l, s in zip(labels, scores) if l == 1]
    neg_scores = [s for l, s in zip(labels, scores) if l == 0]

    if len(pos_scores) == 0 or len(neg_scores) == 0:
        return 0.0

    correct = 0.0
    total = 0.0

    for ps in pos_scores:
        for ns in neg_scores:
            if ps > ns:
                correct += 1
            elif ps == ns:
                correct += 0.5
            total += 1

    return correct / total if total > 0 else 0.0


# 验证函数

@torch.no_grad()
def evaluate(dev_loader, threshold=0.7):
    """
    评估目标：
    - 同一个 source_id 的 warning 对，相似度应该高
    - 不同 source_id 的 warning 对，相似度应该低

    做法：
    1. 正样本：batch 中的 (anchor_i, positive_i)
    2. 负样本：batch 中的 (anchor_i, positive_j), i != j
    3. 计算：
       - 正样本平均相似度
       - 负样本平均相似度
       - pair accuracy
       - AUC（推荐用来选 best model）
    """
    proj.eval()

    pos_sims = []
    neg_sims = []

    for batch in dev_loader:
        anchor_ids = batch["anchor_input_ids"].to(device)
        anchor_mask = batch["anchor_attention_mask"].to(device)

        pos_ids = batch["positive_input_ids"].to(device)
        pos_mask = batch["positive_attention_mask"].to(device)

        anchor_cls = encode(anchor_ids, anchor_mask)
        pos_cls = encode(pos_ids, pos_mask)

        anchor_emb = proj(anchor_cls)
        pos_emb = proj(pos_cls)

        anchor_emb = F.normalize(anchor_emb, dim=1)
        pos_emb = F.normalize(pos_emb, dim=1)

        # 相似度矩阵 [B, B]
        sim_matrix = torch.matmul(anchor_emb, pos_emb.T)

        batch_size = sim_matrix.size(0)

        # 正样本：对角线
        positive_scores = sim_matrix.diag()
        pos_sims.extend(positive_scores.cpu().tolist())

        # 负样本：非对角线
        for i in range(batch_size):
            for j in range(batch_size):
                if i != j:
                    neg_sims.append(sim_matrix[i, j].item())

    # 统计指标

    labels = [1] * len(pos_sims) + [0] * len(neg_sims)
    scores = pos_sims + neg_sims

    # Pair Accuracy
    preds = [1 if s >= threshold else 0 for s in scores]
    correct = sum([1 if p == y else 0 for p, y in zip(preds, labels)])
    pair_acc = correct / len(labels) if len(labels) > 0 else 0.0

    # AUC
    auc = compute_auc(labels, scores)

    pos_mean = sum(pos_sims) / len(pos_sims) if len(pos_sims) > 0 else 0.0
    neg_mean = sum(neg_sims) / len(neg_sims) if len(neg_sims) > 0 else 0.0
    margin = pos_mean - neg_mean

    proj.train()

    return {
        "pair_acc": pair_acc,
        "auc": auc,
        "pos_mean": pos_mean,
        "neg_mean": neg_mean,
        "margin": margin
    }


# 断点恢复

start_epoch = 0

if os.path.exists(SAVE_PATH):
    print("Loading checkpoint:", SAVE_PATH)
    checkpoint = torch.load(SAVE_PATH, map_location=device)
    proj.load_state_dict(checkpoint["proj"])
    optimizer.load_state_dict(checkpoint["optimizer"])
    start_epoch = checkpoint["epoch"] + 1


# 训练

proj.train()
best_auc = -1.0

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

    metrics = evaluate(dev_loader, threshold=0.7)

    print("\n" + "=" * 60)
    print(f"Epoch {epoch+1} Evaluation")
    print(f"Avg Train Loss : {avg_loss:.4f}")
    print(f"Dev Pair Acc   : {metrics['pair_acc']:.4f}")
    print(f"Dev AUC        : {metrics['auc']:.4f}")
    print(f"Pos Mean Sim   : {metrics['pos_mean']:.4f}")
    print(f"Neg Mean Sim   : {metrics['neg_mean']:.4f}")
    print(f"Margin         : {metrics['margin']:.4f}")
    print("=" * 60 + "\n")

    # 用验证集 AUC 选择最佳模型

    if metrics["auc"] > best_auc:
        best_auc = metrics["auc"]

        torch.save({
            "proj": proj.state_dict(),
            "optimizer": optimizer.state_dict(),
            "epoch": epoch,
            "metrics": metrics
        }, f"{CHECKPOINT_SAVE_DIR}/best_model.pt")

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