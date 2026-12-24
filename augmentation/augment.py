import json
import re
import random
import argparse
from copy import deepcopy

# C语言关键字（避免被重命名）
C_KEYWORDS = {
    "int","char","float","double","return","if","else","for","while","switch",
    "case","break","continue","struct","typedef","static","const","void",
    "unsigned","signed","sizeof","long","short"
}

with open("configs/config.json") as f:
    config = json.load(f)


# 1 变量提取

def extract_identifiers(code):

    tokens = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', code)

    identifiers = set()

    for t in tokens:
        if t not in C_KEYWORDS and not t.startswith("ff_"):
            identifiers.add(t)

    return list(identifiers)


# 2 变量重命名

def rename_variables(code, rng):

    identifiers = extract_identifiers(code)

    rename_map = {}

    for i, var in enumerate(identifiers):
        rename_map[var] = f"var_{rng.randint(1,999)}"

    new_code = code

    for old, new in rename_map.items():
        new_code = re.sub(r'\b{}\b'.format(old), new, new_code)

    return new_code


# 3 常量扰动

def perturb_constants(code, rng):

    def replace(match):

        num = match.group()

        choices = [
            f"({num})",
            f"{num}+0",
            f"{num}-0",
            f"0x{int(num):x}" if num.isdigit() else num
        ]

        return rng.choice(choices)

    return re.sub(r'\b\d+\b', replace, code)


# 4 括号增强

def add_parentheses(code, rng):

    pattern = r'([a-zA-Z0-9_]+\s*[\+\-\*/]\s*[a-zA-Z0-9_]+)'

    matches = re.findall(pattern, code)

    for m in matches:

        if rng.random() < 0.5:
            code = code.replace(m, f"({m})")

    return code


# 5 dead code 插入

DEAD_CODE = [
    "int _unused = 0;",
    "_unused += 1;",
    "(void)_unused;",
    ";"
]

def insert_dead_code(code, rng):

    lines = code.split("\n")

    insert_line = rng.randint(0, len(lines)-1)

    dead = rng.choice(DEAD_CODE)

    lines.insert(insert_line, dead)

    return "\n".join(lines)


# 6 单次增强 pipeline

def augment_code(code, rng):

    code = rename_variables(code, rng)
    code = perturb_constants(code, rng)
    code = add_parentheses(code, rng)
    code = insert_dead_code(code, rng)

    return code


# 7 构建增强数据集

def build_augmented_dataset(data, variants_per_sample, seed, new_id_start):

    rng = random.Random(seed)

    augmented = []
    new_id = new_id_start

    for sample in data:

        source_id = sample["id"]
        code = sample["code"]

        # ---------- 1 加入原始样本 ----------
        # original_sample = deepcopy(sample)

        # original_sample["source_id"] = source_id
        # original_sample["id"] = source_id
        # original_sample["is_augmented"] = False

        # augmented.append(original_sample)

        # ---------- 2 生成增强样本 ----------
        for i in range(variants_per_sample):

            new_sample = deepcopy(sample)

            new_sample["source_id"] = source_id
            new_sample["id"] = new_id
            new_sample["code"] = augment_code(code, rng)

            new_sample["is_augmented"] = True

            augmented.append(new_sample)

            new_id += 1

    return augmented


# 8 main

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--variants", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)

    args = parser.parse_args()

    if args.input and "train" in args.input:
        new_id = config["data"]["data_size"] + 1
    elif args.input and "dev" in args.input:
        new_id = config["data"]["data_train_augmented_size"] + 1
    else:
        new_id = 50000
        print("\nWarning: Unrecognized input file, starting new_id from 50000\n")

    data = json.load(open(args.input, encoding="utf-8"))

    augmented = build_augmented_dataset(
        data,
        variants_per_sample=args.variants,
        seed=args.seed,
        new_id_start=new_id
    )

    json.dump(
        augmented,
        open(args.output,"w",encoding="utf-8"),
        indent=2,
        ensure_ascii=False
    )

    print("Input samples:", len(data))
    print("Output samples:", len(augmented))
    print("Variants per sample:", args.variants)


if __name__ == "__main__":
    main()