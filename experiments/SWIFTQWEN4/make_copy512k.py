#!/usr/bin/env python3
"""512K copy-heavy code-edit payload: ~465K-token document + script edit task at the end."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
raw = json.loads(Path(r"D:/AI/evidence/benchmark-models/QWEN4IQ4/20261204-intake/mtp2-real-repo-247k-clean/request.json").read_text(encoding="utf-8-sig"))
text = raw["messages"][0]["content"]
end_marker = 'if __name__ == "__main__": main()'
di = text.rfind(end_marker)
doc = text[:di + len(end_marker)].rstrip()
src = Path(r"D:/!Projects/benchmark-models/scripts/mirai_validation_quality.py").read_text(encoding="utf-8")
old = "return actual == expected"
assert old in src
body = ((doc + "\n\n") * 10)[:1_290_000].rstrip()
task = (
    "\n\nНиже приведён Python-файл. Замени в нём только строку\n"
    "`return actual == expected`\nна\n"
    "`return actual == expected  # edited by test`\n"
    "и выведи весь файл целиком, без пояснений, в одном блоке ```python ... ```.\n\n"
    "```python\n" + src + "\n```\n"
)
payload = {"messages": [{"role": "user", "content": body + task}],
           "max_tokens": 8192, "temperature": 0, "reasoning_effort": "off"}
(HERE / "payloads" / "code-edit-512k.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print("chars", len(body + task))
