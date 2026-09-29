"""Run the first 50 LiveCodeBench Lite cases against the isolated C16 server."""
from __future__ import annotations

import base64
import json
import os
import pickle
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(r"D:\!Projects\benchmark-models\third_party\LiveCodeBench\data\code_generation_lite_test.jsonl")
OUT = ROOT / "scripts" / "c16_livecodebench_dflash_n4.jsonl"
URL = "http://127.0.0.1:18110/v1/chat/completions"
LIMIT = 50


def call(row: dict) -> tuple[str, dict, dict, float]:
    system = "You are an expert Python programmer. Return only correct Python in one ```python code block. Do not explain."
    format_note = "Use the starter code and preserve its interface." if row["starter_code"] else "Read stdin and write stdout."
    user = f"### Question:\n{row['question_content']}\n\n### Format:\n{format_note}\n"
    user += f"```python\n{row['starter_code']}\n```\n" if row["starter_code"] else "```python\n# YOUR CODE HERE\n```\n"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.2, "top_p": 0.95, "max_tokens": 2000,
            "chat_template_kwargs": {"enable_thinking": False}}
    started = time.monotonic()
    request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=900) as response:
        reply = json.load(response)
    content = reply.get("choices", [{}])[0].get("message", {}).get("content", "")
    return content, reply.get("usage", {}), reply.get("timings", {}), time.monotonic() - started


def code_from(content: str) -> str:
    match = re.search(r"```(?:python|py)?\s*(.*?)```", content, re.S | re.I)
    return (match.group(1) if match else content).replace("```python", "").replace("```", "").strip()


def test_stdio(code: str, tests: list[dict]) -> tuple[bool, str]:
    fd, filename = tempfile.mkstemp(suffix=".py", prefix="c16_lcb_")
    os.close(fd)
    try:
        Path(filename).write_text(code, encoding="utf-8")
        for test in tests:
            input_value = "\n".join(map(str, test["input"])) if isinstance(test["input"], list) else str(test["input"])
            output_value = "\n".join(map(str, test["output"])) if isinstance(test["output"], list) else str(test["output"])
            completed = subprocess.run([sys.executable, filename], input=input_value, text=True,
                                       capture_output=True, timeout=8)
            if completed.returncode:
                return False, "runtime:" + completed.stderr[-300:]
            actual = "\n".join(line.strip() for line in completed.stdout.strip().splitlines())
            expected = "\n".join(line.strip() for line in output_value.strip().splitlines())
            if actual != expected:
                return False, "wrong_answer"
        return True, ""
    except subprocess.TimeoutExpired:
        return False, "timeout"
    finally:
        Path(filename).unlink(missing_ok=True)


def test_function(code: str, tests: list[dict], metadata: dict) -> tuple[bool, str]:
    namespace: dict = {}
    try:
        exec("from typing import *\nfrom collections import *\nimport math, itertools, functools, bisect, heapq, json, sys\n" + code, namespace, namespace)
        container = namespace["Solution"]() if "Solution" in namespace else namespace
        function = getattr(container, metadata["func_name"])
        for test in tests:
            raw = test["input"]
            lines = raw.split("\n") if isinstance(raw, str) else raw
            arguments = [json.loads(item) for item in lines if str(item).strip()]
            expected = json.loads(test["output"]) if isinstance(test["output"], str) else test["output"]
            actual = function(*arguments)
            if isinstance(actual, tuple):
                actual = list(actual)
            if actual != expected:
                return False, "wrong_answer"
        return True, ""
    except Exception as exc:
        return False, "runtime:" + repr(exc)


def private_cases(row: dict) -> list[dict]:
    try:
        return json.loads(row["private_test_cases"])
    except (TypeError, json.JSONDecodeError):
        raw = pickle.loads(zlib.decompress(base64.b64decode(row["private_test_cases"])))
        return json.loads(raw) if isinstance(raw, (str, bytes, bytearray)) else raw


def main() -> None:
    rows = [json.loads(line) for line in DATA.open(encoding="utf-8") if line.strip()][:LIMIT]
    done = {json.loads(line)["question_id"] for line in OUT.open(encoding="utf-8")} if OUT.exists() else set()
    for index, row in enumerate(rows, 1):
        if row["question_id"] in done:
            continue
        try:
            content, usage, timings, wall = call(row)
            code = code_from(content)
            tests = json.loads(row["public_test_cases"]) + private_cases(row)
            kinds = {case.get("testtype") for case in tests}
            passed, error = (test_function(code, tests, json.loads(row["metadata"])) if "functional" in kinds and "stdin" not in kinds else test_stdio(code, tests))
            result = {"index": index, "question_id": row["question_id"], "passed": passed, "error": error,
                      "usage": usage, "timings": timings, "wall_s": round(wall, 2), "code": code[:4000]}
        except Exception as exc:
            result = {"index": index, "question_id": row["question_id"], "passed": False, "error": repr(exc)}
        with OUT.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(result, ensure_ascii=False) + "\n")
        print(json.dumps({key: result.get(key) for key in ("index", "question_id", "passed", "error", "wall_s")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
