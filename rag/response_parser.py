import re

def parse_response(text):

    result = {
        "raw_response": text,
        "prediction": "UNKNOWN"
    }

    match = re.search(r"Final Answer\s*:\s*[\*_`]*\s*(TP|FP)", text)

    if match:
        result["prediction"] = match.group(1)

    return result