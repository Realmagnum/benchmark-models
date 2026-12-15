#!/usr/bin/env python3
"""Agentic/coding payloads: JSON write_file (escaped content) and unified-diff edit."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = Path(r"D:/!Projects/benchmark-models/scripts/mirai_validation_quality.py").read_text(encoding="utf-8")
old = "return actual == expected"

json_write = {
    "messages": [{
        "role": "user",
        "content": ("Вызови инструмент write_file: выведи ровно один JSON-объект без пояснений и без Markdown "
                    "вида {\"path\": \"scripts/mirai_validation_quality.py\", \"content\": \"<содержимое файла ниже>\"}, "
                    "где content — весь приведённый файл одной JSON-строкой (переводы строк \\n и кавычки "
                    "корректно экранированы).\n\nФайл:\n" + src),
    }],
    "max_tokens": 12288, "temperature": 0, "reasoning_effort": "off",
}
diff_edit = {
    "messages": [{
        "role": "user",
        "content": ("Ниже Python-файл. Выведи только unified diff (--- a/file, +++ b/file, @@ ... @@), без пояснений "
                    "и без Markdown, который меняет: (1) строку `return actual == expected` на "
                    "`return actual == expected  # edited`, (2) число 3 на 4 в первой строке, если оно там есть, "
                    "(3) добавляет комментарий `# agent` в конец файла.\n\nФайл:\n```python\n" + src + "\n```\n"),
    }],
    "max_tokens": 4096, "temperature": 0, "reasoning_effort": "off",
}
(HERE / "payloads" / "json-write.json").write_text(json.dumps(json_write, ensure_ascii=False, indent=2), encoding="utf-8")
(HERE / "payloads" / "diff-edit.json").write_text(json.dumps(diff_edit, ensure_ascii=False, indent=2), encoding="utf-8")
steps = [
    {"id": "code-edit", "payload": "payloads/code-edit.json", "repeats": 1},
    {"id": "json-write", "payload": "payloads/json-write.json", "repeats": 1},
    {"id": "diff-edit", "payload": "payloads/diff-edit.json", "repeats": 1},
]
(HERE / "steps-agent.json").write_text(json.dumps(steps, ensure_ascii=False, indent=2), encoding="utf-8")
print("ok")
