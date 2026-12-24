from openai import OpenAI as openai
import time
import json
import os


# 支持通过环境变量 CLRAG_CONFIG 指定配置路径（默认 configs/config.json）
_CONFIG_PATH = os.environ.get("CLRAG_CONFIG", "configs/config.json")
with open(_CONFIG_PATH, encoding="utf-8") as f:
    config = json.load(f)

API_URL = config["rag"]["api_url"]
API_KEY = config["rag"]["api_key"]
MODEL = config["rag"]["model"]
TOP_P = config["rag"]["top_p"]
TEMPERATURE = config["rag"]["temperature"]
MAX_RETRIES = config["rag"]["max_retries"]
EXTRA_BODY = config["rag"].get("extra_body", {"enable_thinking": False})
MAX_OUTPUT_TOKENS = config["rag"].get("max_tokens", 512)

# 新增参数
TRUNCATE_STEP = 0.9
MIN_PROMPT_LENGTH = 200
MAX_LEN_ERROR = "400"

# 截断函数
def truncate_message(message, step_ratio=TRUNCATE_STEP):
    new_len = int(len(message) * step_ratio)
    return message[:new_len]

# GPT API 调用函数
def get_response(message):
    client = openai(
        api_key=API_KEY,
        base_url=API_URL
    )

    retries = 0
    current_message = message

    while retries < MAX_RETRIES:
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "user", "content": current_message}
                ],         
                top_p=TOP_P,
                temperature=TEMPERATURE,
                stream=False,
                extra_body=EXTRA_BODY,
                max_tokens=MAX_OUTPUT_TOKENS
            )

            content = response.choices[0].message.content
            return content if content else ""

        except Exception as e:
            error_str = str(e)
            error_lower = error_str.lower()

            # 打印完整错误，方便确认具体原因
            print(f"API ERROR: {error_str}")

            if "429" in error_str or "rate limit" in error_lower:
                wait_time = min(60, 5 * (2 ** retries))
                print(
                    f"[429] Rate limit hit. "
                    f"Waiting {wait_time}s before retrying..."
                )
                time.sleep(wait_time)

            elif (
                "maximum context length" in error_lower
                or "context length" in error_lower
                or "too many tokens" in error_lower
                or "context_length_exceeded" in error_lower
                or "exceeds max length" in error_lower
            ):
                print("[Context limit] Attempting to truncate prompt...")

                if len(current_message) > MIN_PROMPT_LENGTH:
                    current_message = truncate_message(current_message)
                    print(
                        f"Prompt truncated to length: "
                        f"{len(current_message)}"
                    )
                else:
                    print("Prompt already minimal, cannot truncate further.")
                    raise

                time.sleep(2)

            else:
                print(f"Non-retryable error: {error_str}")
                raise

            retries += 1

    raise Exception("Max retries exceeded. Could not get response.")