#!/usr/bin/env python3
"""Build vision and tool-call payloads for SWIFTQWEN4."""
import base64
import json
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "payloads"
IMG = Path(tempfile.gettempdir()) / "opencode" / "shapes.png"
b64 = base64.b64encode(IMG.read_bytes()).decode()

vision = {
    "messages": [{
        "role": "user",
        "content": [
            {"type": "text", "text": "Опиши одной фразой по-русски, что изображено и где."},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
        ],
    }],
    "max_tokens": 256, "temperature": 0, "reasoning_effort": "off",
}

tool = {
    "messages": [{"role": "user", "content": "Сколько будет 17+25? Используй инструмент calculator, затем ответь числом."}],
    "tools": [{
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate a simple arithmetic expression",
            "parameters": {"type": "object", "properties": {"expression": {"type": "string"}},
                           "required": ["expression"]},
        },
    }],
    "tool_choice": "auto",
    "max_tokens": 512, "temperature": 0, "reasoning_effort": "off",
}

(OUT / "vision.json").write_text(json.dumps(vision, ensure_ascii=False, indent=2), encoding="utf-8")
(OUT / "tool-call.json").write_text(json.dumps(tool, ensure_ascii=False, indent=2), encoding="utf-8")
print("vision", len(b64), "tool ok")
