import yaml
import argparse
import copy

# 1. 读取 YAML
def load_yaml(method_name):
    with open(f"configs/method/{method_name}.yaml", "r") as f:
        return yaml.safe_load(f)

# 2. 深度合并
def deep_update(base, new):
    for k, v in new.items():
        if isinstance(v, dict) and k in base:
            base[k] = deep_update(base.get(k, {}), v)
        else:
            base[k] = v
    return base

# 3. 命令行解析
def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument("--base_config", type=str, default="base")
    parser.add_argument("--method", type=str, default=None)

    # 覆盖参数
    parser.add_argument("--top_k", type=int, default=None)
    parser.add_argument("--use_retrieval", type=str, default=None)
    parser.add_argument("--use_contrastive", type=str, default=None)

    return parser.parse_args()

# 4. 构建最终 config
def build_config():
    args = parse_args()

    # 1. 加载 base
    config = load_yaml(args.base_config)

    # 2. 加载 method config
    if args.method:
        method_cfg = load_yaml(args.method)
        config = deep_update(config, method_cfg)

    # 3. 命令行覆盖
    if args.top_k is not None:
        config["retrieval"]["top_k"] = args.top_k

    if args.use_retrieval is not None:
        config["modules"]["use_retrieval"] = args.use_retrieval.lower() == "true"

    if args.use_contrastive is not None:
        config["modules"]["use_contrastive"] = args.use_contrastive.lower() == "true"

    return config