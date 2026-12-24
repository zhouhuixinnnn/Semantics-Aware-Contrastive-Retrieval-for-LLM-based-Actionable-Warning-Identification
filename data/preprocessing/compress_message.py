import re
import json
from rag.gpt_client import get_response


def normalize_line_for_redundancy_check(line: str) -> str:
    """
    用于判断重复性的归一化：
    - 去掉 markdown 引用编号  -> [xxx]
    - 去掉独立编号 (1)(2)(3)
    - 压缩空白
    """
    if not line:
        return ""

    line = re.sub(r"\[([^\]]+)\]\(\d+\)", r"[\1]", line)
    line = re.sub(r"\(\d+\)", "", line)
    line = re.sub(r"\s+", " ", line).strip()
    return line


def should_use_ai_compression(
    message: str,
    max_chars_threshold: int = 300,
    max_lines_threshold: int = 3,
    duplicate_ratio_threshold: float = 0.4
) -> bool:
    """
    判断一个 warning message 是否需要调用 AI 压缩。

    触发条件（满足任一即可）：
    1. 总字符数较长
    2. 行数较多
    3. 重复率较高
    """

    if not message or not isinstance(message, str):
        return False

    message = message.strip()
    if not message:
        return False

    # 条件1：字符太长
    if len(message) > max_chars_threshold:
        return True

    lines = [line.strip() for line in message.split("\n") if line.strip()]

    # 条件2：行数过多
    if len(lines) > max_lines_threshold:
        return True

    # 条件3：重复率较高
    if len(lines) >= 2:
        normalized_lines = [normalize_line_for_redundancy_check(line) for line in lines]
        unique_count = len(set(normalized_lines))
        total_count = len(normalized_lines)

        duplicate_ratio = 1 - (unique_count / total_count)

        if duplicate_ratio >= duplicate_ratio_threshold:
            return True

    return False



def compress_message_if_needed(message: str, max_chars: int = 200) -> str:
    """
    如果 message 需要压缩，则调用 AI 压缩；
    否则原样返回。

    参数：
    - message: 原始 warning message
    - llm_func: 你已有的 LLM 调用函数，比如 get_response
    - max_chars: 希望压缩后的目标长度
    """

    if not should_use_ai_compression(message):
        return message

    print(f"Compressing Message with AI...")
    prompt = build_message_compression_prompt(message, max_chars=max_chars)

    try:
        compressed = get_response(prompt).strip()

        # 安全保护：如果模型返回空，回退原文
        if not compressed:
            return message

        # 安全保护：如果模型反而压缩失败，返回更长内容，也回退原文
        if len(compressed) > len(message):
            return message

        return compressed

    except Exception as e:
        print(f"[Message Compression Error] {e}")
        return message



def build_message_compression_prompt(message: str, max_chars: int = 220) -> str:
    return f"""Compress the following static analysis warning message for downstream classification.

Goal:
Reduce length while preserving all important technical signals.

Requirements:
- Preserve original meaning
- Preserve technical wording as much as possible
- Preserve function names, variable names, offsets, source types, check types, and statistics
- Remove only redundancy, repeated traces, repeated path descriptions, and low-value repetition
- If multiple similar paths are described, summarize them as "multiple related paths/traces were reported" when appropriate
- Do NOT add explanation
- Do NOT infer anything not explicitly stated
- Output ONLY the compressed message
- Keep it within {max_chars} characters if possible

Warning message:
{message}

Compressed message:
"""


def process_json(input_path: str, output_path: str, max_chars: int = 200):
    # 读取 JSON
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    count = 0

    # 情况1：顶层就是 list（最常见）
    if isinstance(data, list):
        for item in data:
            if "message" in item:
                item["message"] = compress_message_if_needed(
                    item["message"], max_chars
                )
            count += 1
            print(f"{count} items compressed", end="\r")

    # # 情况2：dict 包含 warnings 字段
    # elif isinstance(data, dict) and "warnings" in data:
    #     for item in data["warnings"]:
    #         if "message" in item:
    #             item["message"] = compress_message_if_needed(
    #                 item["message"], max_chars
    #             )

    else:
        raise ValueError("Unsupported JSON structure")

    # 写回
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    # 处理测试集中的警告 message
     #process_json("data/processed/test.json", "data/compressed/test.json", max_chars=200)
    # 处理训练集（数据增强后的）中的警告 message
    process_json("data/augmented/train.json", "data/compressed/train.json", max_chars=200)


    # 简单测试
    # test_message = "This 'call to strcat' with input from [an environment variable](1) may overflow the destination.\nThis 'call to strcat' with input from [an environment variable](2) may overflow the destination.\nThis 'call to strcat' with input from [an environment variable](3) may overflow the destination.\nThis 'call to strcat' with input from [an environment variable](4) may overflow the destination.\nThis 'call to strcat' with input from [an environment variable](5) may overflow the destination.\nThis 'call to strcat' with input from [an environment variable](6) may overflow the destination.\nThis 'call to strcat' with input from [buffer read by read](7) may overflow the destination.\nThis 'call to strcat' with input from [string read by fgets](8) may overflow the destination.\nThis 'call to strcat' with input from [string read by fread](9) may overflow the destination.\nThis 'call to strcat' with input from [string read by fgets](10) may overflow the destination.\nThis 'call to strcat' with input from [string read by fgets](11) may overflow the destination.\nThis 'call to strcat' with input from [buffer read by read](12) may overflow the destination.\nThis 'call to strcat' with input from [string read by fread](13) may overflow the destination.\nThis 'call to strcat' with input from [string read by fread](14) may overflow the destination.\nThis 'call to strcat' with input from [external](15) may overflow the destination.\nThis 'call to strcat' with input from [external](16) may overflow the destination.\nThis 'call to strcat' with input from [external](17) may overflow the destination.\nThis 'call to strcat' with input from [external](18) may overflow the destination.\nThis 'call to strcat' with input from [external](19) may overflow the destination.\nThis 'call to strcat' with input from [external](20) may overflow the destination."
    
    # print("Original Message:")
    # print(test_message)
    # print("\nCompressed Message:")
    # print(compress_message_if_needed(test_message))
    

    # 处理json文件中的警告
