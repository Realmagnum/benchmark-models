#!/usr/bin/env python3
"""Copy-heavy code-edit payload for DFlash2 + prompt-lookup tests."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = Path(r"D:/!Projects/benchmark-models/scripts/mirai_validation_quality.py").read_text(encoding="utf-8")
old = "return actual == expected"
assert old in src
prompt = (
    "Ниже приведён Python-файл. Замени в нём только строку\n"
    "`return actual == expected`\nна\n"
    "`return actual == expected  # edited by test`\n"
    "и выведи весь файл целиком, без пояснений, в одном блоке ```python ... ```.\n\n"
    "```python\n" + src + "\n```\n"
)
payload = {"messages": [{"role": "user", "content": prompt}],
           "max_tokens": 8192, "temperature": 0, "reasoning_effort": "off"}
(HERE / "payloads" / "code-edit.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print("code-edit chars", len(prompt), "source lines", src.count("\n"))
