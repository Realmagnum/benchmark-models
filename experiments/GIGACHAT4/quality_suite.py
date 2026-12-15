#!/usr/bin/env python3
"""Reproducible paired task checks for GigaChat4 quantizations.

Downloads fixed public test splits via the Hugging Face Dataset Viewer API,
verifies their locked JSONL hashes, then evaluates an OpenAI-compatible server.
Only Python's standard library is needed. Raw datasets/results belong under ``D:/AI``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request

DATASETS = {
    "gsm8k": {
        "repo": "openai/gsm8k", "config": "main", "split": "test",
        "revision": "740312add88f781978c0658806c59bc2815b9866",
        "count": 1319,
        "sha256": "752adc99f23132275139f1f7be57126b08735a55daf0c56859ee6df70abafbac",
        "file": "gsm8k_test.jsonl", "language": "en",
    },
    "mgsm_ru": {
        "repo": "juletxara/mgsm", "config": "ru", "split": "test",
        "revision": "702348e17ce32f1afcdf90af7dc8f6b3c6ebc6c9",
        "count": 250,
        "sha256": "69089d8891a6df7cb9654706cccef210b180aaf61049b946eea5f0cfebcdca81",
        "file": "mgsm_ru_test.jsonl", "language": "ru",
    },
}


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def fetch_rows(meta: dict) -> list[dict]:
    rows = []
    for offset in range(0, meta["count"], 100):
        query = urllib.parse.urlencode({
            "dataset": meta["repo"], "config": meta["config"],
            "split": meta["split"], "offset": offset,
            "length": min(100, meta["count"] - offset),
        })
        req = urllib.request.Request(
            "https://datasets-server.huggingface.co/rows?" + query,
            headers={"User-Agent": "GIGACHAT4-reproducible-eval/1.0"},
        )
        with urllib.request.urlopen(req, timeout=60) as response:
            page = json.load(response)
        if page.get("num_rows_total") != meta["count"] or page.get("partial"):
            raise RuntimeError(f"Unexpected/partial dataset response for {meta['repo']}")
        rows.extend(item["row"] for item in page["rows"])
    return rows


def load_dataset(name: str, root: pathlib.Path, download: bool) -> list[dict]:
    meta = DATASETS[name]
    path = root / meta["file"]
    if not path.exists():
        if not download:
            raise FileNotFoundError(f"Missing {path}; rerun with --download")
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = fetch_rows(meta)
        payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(payload, encoding="utf-8")
        actual = sha256(temp)
        if len(rows) != meta["count"] or actual != meta["sha256"]:
            temp.unlink(missing_ok=True)
            raise RuntimeError(f"Dataset lock mismatch for {name}: rows={len(rows)}, sha256={actual}")
        temp.replace(path)
    actual = sha256(path)
    if actual != meta["sha256"]:
        raise RuntimeError(f"Dataset hash mismatch for {path}: {actual}")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if len(rows) != meta["count"]:
        raise RuntimeError(f"Dataset row count mismatch for {name}: {len(rows)}")
    return rows


def sample(rows: list[dict], count: int, name: str) -> list[tuple[int, dict]]:
    # Stable deterministic sample independent of Python's random implementation.
    indexed = list(enumerate(rows))
    if count <= 0 or count >= len(indexed):
        return indexed
    indexed.sort(key=lambda pair: hashlib.sha256(f"GIGACHAT4:{name}:{pair[0]}".encode()).digest())
    return sorted(indexed[:count], key=lambda pair: pair[0])


def normalize_number(value: str) -> str | None:
    value = value.strip().replace(",", "").replace("$", "")
    value = re.sub(r"\s+", "", value)
    value = value.rstrip(".!?;:")
    m = re.fullmatch(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", value)
    if not m:
        return None
    try:
        number = float(value)
        if not math.isfinite(number):
            return None
        return str(int(number)) if number.is_integer() else format(number, ".12g")
    except ValueError:
        return None


def expected_answer(name: str, row: dict) -> str:
    if name == "mgsm_ru":
        n = row.get("answer_number")
        if n is not None:
            return str(n)
        return str(row["answer"])
    # GSM8K's canonical answer ends with #### <number>.
    match = re.search(r"####\s*([-+]?[\d,]+(?:\.\d+)?)", row["answer"])
    if not match:
        raise ValueError("Could not parse canonical GSM8K answer")
    return match.group(1)


def prompt(name: str, row: dict) -> str:
    if name == "mgsm_ru":
        return ("Реши задачу. В конце напиши только строку вида «Ответ: <число>».\n\n"
                f"Задача: {row['question']}\nОтвет:")
    return ("Solve the problem. End with exactly one line: Answer: <number>.\n\n"
            f"Problem: {row['question']}\nAnswer:")


def request(base: str, model: str, text: str, max_tokens: int, api_style: str) -> tuple[str, dict]:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": text}],
        "temperature": 0, "top_p": 1, "max_tokens": max_tokens,
        "stream": False,
    }
    if api_style == "llama.cpp":
        payload["chat_template_kwargs"] = {"reasoning": False}
    else:
        payload["reasoning_effort"] = "none"
        payload["enable_thinking"] = False
    body = json.dumps(payload).encode()
    req = urllib.request.Request(base.rstrip("/") + "/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as response:
        result = json.load(response)
    choice = result["choices"][0]
    message = choice.get("message", {})
    text_out = message.get("content") or message.get("reasoning_content") or ""
    return text_out, {"finish_reason": choice.get("finish_reason"), "usage": result.get("usage", {})}


def extract_answer(text: str) -> str | None:
    # Strictly score the final explicit Answer line; do not cherry-pick a number
    # from chain-of-thought or an intermediate calculation.
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in reversed(lines):
        match = re.match(r"^(?:ответ|answer)\s*:\s*(.+?)\s*$", line, re.I)
        if match:
            return normalize_number(match.group(1))
    return None


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total == 0:
        return 0.0, 0.0
    p = successes / total
    den = 1 + z * z / total
    center = (p + z * z / (2 * total)) / den
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / den
    return max(0, center - half), min(1, center + half)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("base", help="OpenAI-compatible base URL, e.g. http://127.0.0.1:8080")
    ap.add_argument("model", help="Explicit served model ID / alias")
    ap.add_argument("--data-dir", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--download", action="store_true", help="Download/lock test splits if absent")
    ap.add_argument("--gsm8k-n", type=int, default=200, help="Deterministic paired sample; 0 means full test")
    ap.add_argument("--mgsm-n", type=int, default=0, help="Default: all 250 Russian MGSM cases")
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--api-style", choices=("llama.cpp", "strata"), default="llama.cpp",
                    help="Use runtime-specific instant-mode request parameters")
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    summary = {"model": args.model, "base_url": args.base, "temperature": 0,
               "top_p": 1, "reasoning": False, "max_tokens": args.max_tokens,
               "api_style": args.api_style,
               "gsm8k_sample_n": args.gsm8k_n, "mgsm_sample_n": args.mgsm_n,
               "datasets": {}, "started_unix": time.time()}
    with args.out.open("w", encoding="utf-8") as out:
        for name, n in (("mgsm_ru", args.mgsm_n), ("gsm8k", args.gsm8k_n)):
            rows = load_dataset(name, args.data_dir, args.download)
            cases = sample(rows, n, name)
            wins = 0
            case_rows = []
            for idx, row in cases:
                expected = normalize_number(expected_answer(name, row))
                error = None
                response = ""
                meta = {}
                try:
                    response, meta = request(args.base, args.model, prompt(name, row), args.max_tokens, args.api_style)
                    predicted = extract_answer(response)
                    truncated = meta.get("finish_reason") == "length"
                    ok = not truncated and predicted is not None and predicted == expected
                except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
                    predicted, ok, error = None, False, repr(exc)
                wins += int(ok)
                record = {"dataset": name, "index": idx, "language": DATASETS[name]["language"],
                          "ok": ok, "expected": expected, "predicted": predicted,
                          "truncated": meta.get("finish_reason") == "length",
                          "error": error, **meta, "output": response}
                case_rows.append(record)
                # Stream records for crash recovery; the summary stores full output too.
                out.write(json.dumps({k: v for k, v in record.items() if k != "output"}, ensure_ascii=False) + "\n")
                out.flush()
                print(f"{name} {len(case_rows)}/{len(cases)} {'PASS' if ok else 'FAIL'}", flush=True)
            lo, hi = wilson(wins, len(cases))
            summary["datasets"][name] = {
                "source": f"{DATASETS[name]['repo']}@{DATASETS[name]['revision']}:{DATASETS[name]['config']}/{DATASETS[name]['split']}",
                "dataset_sha256": DATASETS[name]["sha256"], "sample_n": len(cases),
                "full_n": len(rows), "correct": wins, "accuracy": wins / len(cases),
                "wilson95": [lo, hi], "cases": case_rows,
            }
    summary["finished_unix"] = time.time()
    summary_path = args.out.with_suffix(args.out.suffix + ".summary.json")
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("summary:", summary_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
