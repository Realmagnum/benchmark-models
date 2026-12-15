#!/usr/bin/env python3
"""Build clean SWIFTQWEN4 payloads.

The recorded 247K request ends with a mojibake question block (wrong encoding).
Here the document body is kept (English code/docs, valid UTF-8) and a fresh
Russian question block is appended, so retrieval is actually asked for.

Targets are tokenized with the model's own tokenizer from the pack.
"""
import json
from pathlib import Path

from tokenizers import Tokenizer

BASE = Path(r"D:/AI/evidence/benchmark-models/QWEN4IQ4/20261204-intake")
OUT = Path(__file__).resolve().parent / "payloads"
OUT.mkdir(exist_ok=True)
TOKENIZER = Path(r"F:/_AI/models/Qwen4-35B-A3B-GSQ-RCO/SWIFT/prepared079/pack/tokenizer/tokenizer.json")

raw = json.loads((BASE / "mtp2-real-repo-247k-clean" / "request.json").read_text(encoding="utf-8-sig"))
text = raw["messages"][0]["content"]
end_marker = 'if __name__ == "__main__": main()'
end = text.rfind(end_marker)
assert end > 0
doc = text[:end + len(end_marker)].rstrip()

QUESTION = (
    "Ниже — фрагмент документации и кода репозитория benchmark-models.\n"
    "Ответь по-русски одним абзацем на четыре вопроса: (1) как функция `_same` сравнивает `bool` и `int`; "
    "(2) разрешает ли она лишние ключи словаря; (3) учитывает ли порядок элементов списка; "
    "(4) является ли запуск сгенерированного кода полноценной OS-песочницей?"
)
tok = None


def build(target_tokens):
    """Document prefix sized by the measured chars/token ratio of the same corpus."""
    tail = "\n\n[Фрагмент документа обрывается здесь.]\n\n" + QUESTION
    chars = int(target_tokens / 0.408)
    return doc[:chars].rstrip() + tail, chars


payloads = {
    "smoke": {
        "messages": [
            {"role": "system", "content": "Отвечай кратко."},
            {"role": "user", "content": "Вычисли 137*29-418. Выведи только число без Markdown."},
        ],
        "max_tokens": 512, "temperature": 0, "reasoning_effort": "off",
    },
}
for name, target, max_tokens, effort in (
        ("retrieval-56k", 53_000, 512, "high"),
        ("retrieval-120k", 114_000, 1024, "high"),
        ("retrieval-180k", 171_000, 1024, "high"),
        ("retrieval-240k", 228_000, 1024, "high")):
    content, n = build(target)
    payloads[name] = {"messages": [{"role": "user", "content": content}],
                      "max_tokens": max_tokens, "temperature": 0, "reasoning_effort": effort}
    print(name, "chars", n)

FULL = doc + "\n\n[Фрагмент документа обрывается здесь.]\n\n" + QUESTION
payloads["retrieval-full"] = {"messages": [{"role": "user", "content": FULL}],
                              "max_tokens": 1024, "temperature": 0, "reasoning_effort": "high"}
print("retrieval-full chars", len(FULL))


def repeated(target_chars):
    body = (doc + "\n\n") * (target_chars // (len(doc) + 2) + 1)
    text = body[:target_chars].rstrip() + "\n\n[Конец повторённого документа.]\n\n" + QUESTION
    return text

for name, chars in (("retrieval-480k", 1_310_000), ("retrieval-900k", 2_480_000)):
    text = repeated(chars)
    payloads[name] = {"messages": [{"role": "user", "content": text}],
                      "max_tokens": 512, "temperature": 0, "reasoning_effort": "high"}
    print(name, "chars", len(text))

REASONING = {
    "r1-committee": "В комитете 7 человек. Сколькими способами можно выбрать председателя, заместителя и секретаря, если один человек не может занимать две должности? Выведи только число.",
    "r2-lru": "Кэш LRU ёмкостью 3. Последовательность ключей: 1,2,3,1,4,2,5. Сколько промахов (cache misses) при условии, что кэш изначально пуст? Выведи только число.",
    "r3-truth": "Аня старше Бори на 3 года. Боря старше Веры на 5 лет. Сумма их возрастов 43. Сколько лет Боре? Выведи только число.",
    "r4-consistency": "Есть три утверждения: (1) ровно одно из них ложно; (2) ровно два из них ложны; (3) все три истинны. Какое количество утверждений истинно? Выведи только число.",
    "r5-intervals": "Интервалы [1,4],[2,6],[8,10],[9,12]. Минимальное число интервалов, которые нужно удалить, чтобы оставшиеся не пересекались? Выведи только число.",
    "r6-bytes": "Файл 3 ГиБ передаётся по каналу 12 Мбит/с. Сколько целых минут это займёт при ГиБ = 1024 МиБ и Мбит = 10^6 бит? Выведи только число.",
}
for rid, q in REASONING.items():
    payloads[rid] = {"messages": [{"role": "user", "content": q}],
                     "max_tokens": 8192, "temperature": 0, "reasoning_effort": "xhigh"}

for name, payload in payloads.items():
    (OUT / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
