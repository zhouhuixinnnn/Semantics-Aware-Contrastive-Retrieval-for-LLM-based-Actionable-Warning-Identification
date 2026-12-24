import json
import random
from torch.utils.data import Dataset, DataLoader
from transformers import AutoTokenizer
from collections import defaultdict


class WarningContrastiveDataset(Dataset):

    def __init__(self, data_path, tokenizer_name, max_length=512):

        with open(data_path, "r", encoding="utf-8") as f:
            self.data = json.load(f)

        self.tokenizer = AutoTokenizer.from_pretrained(tokenizer_name)
        self.max_length = max_length

        # -----------------------------
        # source 分组（用于 positive）
        # -----------------------------
        self.source_groups = defaultdict(list)

        # -----------------------------
        # label 分组（用于 balanced sampling）
        # -----------------------------
        self.tp_data = []
        self.fp_data = []

        for sample in self.data:
            self.source_groups[sample["source_id"]].append(sample)

            if sample["label"] == 1:
                self.tp_data.append(sample)
            else:
                self.fp_data.append(sample)

        print(f"[Dataset] Total: {len(self.data)}")
        print(f"[Dataset] TP: {len(self.tp_data)} | FP: {len(self.fp_data)}")

        assert len(self.tp_data) > 0 and len(self.fp_data) > 0, \
            "TP 或 FP 为空，无法进行对比学习"

    # -----------------------------
    # Balanced anchor sampling
    # -----------------------------
    def sample_anchor(self):
        if random.random() < 0.5:
            return random.choice(self.tp_data)
        else:
            return random.choice(self.fp_data)

    # -----------------------------
    # same-source positive
    # -----------------------------
    def get_positive(self, sample):

        source_id = sample["source_id"]
        candidates = self.source_groups[source_id]

        # 如果该 source 只有一个样本，fallback
        if len(candidates) == 1:
            return sample

        positive = sample
        while positive["id"] == sample["id"]:
            positive = random.choice(candidates)

        return positive

    # -----------------------------
    # 构造输入
    # -----------------------------
    def build_input(self, sample):

        warning = f"""
[WARNING]
tool: {sample['tool_name']}
rule: {sample['rule_id']}
message: {sample['message']}
"""

        context = f"""
[CONTEXT]
function: {sample['function_name']}
project_name_with_version: {sample['project_name_with_version']}
file_path: {sample['file_path']}
"""

        code = f"""
[CODE]
{sample['sliced_code']}
"""

        return warning + context + code

    # -----------------------------
    # tokenize
    # -----------------------------
    def encode(self, text):

        tokens = self.tokenizer(
            text,
            padding="max_length",
            truncation=True,
            max_length=self.max_length,
            return_tensors="pt"
        )

        return tokens["input_ids"].squeeze(0), tokens["attention_mask"].squeeze(0)

    # -----------------------------
    # Dataset size
    # -----------------------------
    def __len__(self):
        return len(self.data)

    # -----------------------------
    # 核心逻辑
    # -----------------------------
    def __getitem__(self, idx):

        # ❗不再使用 self.data[idx]
        anchor = self.sample_anchor()

        positive = self.get_positive(anchor)

        anchor_text = self.build_input(anchor)
        positive_text = self.build_input(positive)

        anchor_ids, anchor_mask = self.encode(anchor_text)
        pos_ids, pos_mask = self.encode(positive_text)

        return {
            "anchor_input_ids": anchor_ids,
            "anchor_attention_mask": anchor_mask,

            "positive_input_ids": pos_ids,
            "positive_attention_mask": pos_mask,

            "label": anchor["label"]
        }


# -----------------------------
# dataloader
# -----------------------------
def create_dataloader(data_path, tokenizer_name, batch_size=8):

    dataset = WarningContrastiveDataset(
        data_path,
        tokenizer_name
    )

    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=True,
        drop_last=True
    )

    return loader