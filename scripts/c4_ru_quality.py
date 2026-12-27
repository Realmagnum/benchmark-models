"""C4 reproducible Russian/agent-quality smoke battery on its isolated server."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:18110/v1/chat/completions"
OUT = ROOT / "scripts" / "c4_ru_quality.json"

QUESTIONS = [
    ("ru_math", "У Кости было 4 ряда по 6 яблок. Он съел 7 яблок, потом купил ещё в 3 раза больше, чем съел. Сколько теперь яблок? Дай число и краткое объяснение."),
    ("ru_literature", "Кто написал «Мастера и Маргариты» и в каком году роман впервые издан полностью? Ответь кратко по-русски."),
    ("json_tool", "Ты агент с инструментом get_weather(city). Пользователь: «Какая погода в Казани?». Ответь строго JSON вида {\"tool\":\"...\",\"args\":{...}} без пояснений."),
    ("json_extract", "Из текста «Иван Петров, 34 года, Москва» сделай JSON {\"name\",\"age\",\"city\"}. Только JSON."),
    ("ru_coherence", "Объясни в пяти предложениях, почему большое контекстное окно замедляет генерацию токенов в трансформере."),
]


def main() -> None:
    rows = []
    for name, prompt in QUESTIONS:
        body = json.dumps({"model": "local", "max_tokens": 250, "temperature": 0.2,
                           "chat_template_kwargs": {"enable_thinking": False},
                           "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
        request = urllib.request.Request(BASE, data=body, headers={"Content-Type": "application/json"})
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                result = json.load(response)
            rows.append({"name": name, "wall_s": round(time.monotonic() - started, 2),
                         "usage": result.get("usage", {}), "timings": result.get("timings", {}),
                         "answer": result["choices"][0]["message"].get("content", "")})
        except Exception as exc:
            rows.append({"name": name, "error": repr(exc)})
        OUT.write_text(json.dumps({"model": "C4 REAP20 Q3_K_M", "port": 18110, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(name, rows[-1].get("error", "ok"), flush=True)


if __name__ == "__main__":
    main()
