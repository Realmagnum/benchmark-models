#!/usr/bin/env python3
"""MATH-500 subset runner with answer extraction and grading.

Usage:
  math500-bench.py BASE MODEL --limit 50 [--offset 0] [--maxtok 3072]
  math500-bench.py BASE MODEL --estimate 3      # измеряет среднее время на задачу
"""
import argparse
import json
import os
import re
import time
import urllib.request

DATA_URL = "https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/main/test.jsonl"
DATA_PATH = "/root/math500-test.jsonl"

PROMPT_TAIL = (
    "\n\nSolve the problem above. Reason carefully, then end the response with the final "
    "answer alone inside \\boxed{}."
)


def ensure_data():
    if not os.path.exists(DATA_PATH):
        urllib.request.urlretrieve(DATA_URL, DATA_PATH)
    out = []
    with open(DATA_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def ask(base, model, problem, maxtok):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": problem + PROMPT_TAIL}],
        "max_tokens": maxtok,
        "temperature": 0,
        "chat_template_kwargs": {"enable_thinking": True},
    }
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=5400) as r:
        d = json.load(r)
    dt = time.perf_counter() - t0
    msg = d["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    if not content:
        content = (msg.get("reasoning") or msg.get("reasoning_content") or "").strip()
    return content, d.get("usage", {}), dt, d["choices"][0].get("finish_reason")


def extract(text):
    matches = re.findall(r"\\boxed\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", text)
    if matches:
        return matches[-1].strip()
    tail = text.strip().splitlines()[-1] if text.strip() else ""
    return tail.strip()


def norm(s):
    s = s.replace("$", "").replace("\\%", "").replace("%", "")
    s = s.replace("\\left", "").replace("\\right", "").replace("\\,", "")
    s = s.replace("{,}", "").replace(",", "").replace(" ", "")
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    return s.strip().strip(".").lower()


def as_number(s):
    t = norm(s)
    m = re.fullmatch(r"-?\d+(?:\.\d+)?", t)
    if m:
        return float(t)
    m = re.fullmatch(r"-?\\frac\{(-?\d+)\}\{(-?\d+)\}", t)
    if m:
        return float(m.group(1)) / float(m.group(2))
    m = re.fullmatch(r"-?\d+/\d+", t)
    if m:
        num, den = t.split("/")
        return float(num) / float(den)
    return None


def grade(pred, gold):
    p, g = norm(pred), norm(gold)
    if p == g:
        return True, "exact"
    pn, gn = as_number(pred), as_number(gold)
    if pn is not None and gn is not None and abs(pn - gn) <= 1e-6 * max(1.0, abs(gn)):
        return True, "numeric"
    return False, "miss"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("model")
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--maxtok", type=int, default=4096)
    ap.add_argument("--estimate", type=int, default=0)
    ap.add_argument("--out", default="/root/math500-results.json")
    ap.add_argument("--stratify", action="store_true",
                    help="pick evenly across the five difficulty levels")
    ap.add_argument("--seed", type=int, default=20261126)
    args = ap.parse_args()

    rows = ensure_data()
    if args.stratify:
        import random
        rnd = random.Random(args.seed)
        buckets = {}
        for row in rows:
            buckets.setdefault(str(row.get("level", "?")), []).append(row)
        print("stratified levels:", {n: len(v) for n, v in sorted(buckets.items())})
        for items in buckets.values():
            rnd.shuffle(items)
        ordered, level_names = [], sorted(buckets, key=lambda k: (len(k), k))
        while len(ordered) < len(rows):
            for name in level_names:
                if buckets[name]:
                    ordered.append(buckets[name].pop())
        rows = ordered
        print("stratified levels:", {n: len(b) for n, b in buckets.items()})
    print(f"dataset={len(rows)} problems; base={args.base} model={args.model}")

    if args.estimate:
        subset = rows[args.offset:args.offset + args.estimate]
        total = 0.0
        for row in subset:
            content, usage, dt, finish = ask(args.base, args.model, row["problem"], args.maxtok)
            total += dt
            print(f"  est: {dt:6.1f}s completion={usage.get('completion_tokens')} finish={finish}")
        avg = total / max(1, len(subset))
        print(f"avg_per_problem={avg:.1f}s")
        for n in (25, 50, 100, 250, 500):
            print(f"  projected_{n}={avg * n / 60:.1f} min")
        return

    subset = rows[args.offset:args.offset + args.limit]
    results, ok = [], 0
    t_start = time.perf_counter()
    for i, row in enumerate(subset, 1):
        content, usage, dt, finish = ask(args.base, args.model, row["problem"], args.maxtok)
        pred = extract(content)
        hit, how = grade(pred, str(row.get("answer", "")))
        ok += int(hit)
        elapsed = time.perf_counter() - t_start
        eta = elapsed / i * (len(subset) - i) / 60
        results.append({
            "level": row.get("level"), "subject": row.get("subject"),
            "pred": pred, "gold": row.get("answer"), "hit": hit, "how": how,
            "seconds": round(dt, 2), "finish": finish,
            "completion_tokens": usage.get("completion_tokens"),
        })
        print(f"[{i}/{len(subset)}] {'PASS' if hit else 'FAIL'} acc={ok / i:.3f} "
              f"t={dt:5.1f}s tok={usage.get('completion_tokens')} finish={finish} "
              f"eta={eta:.1f}min pred={pred[:40]!r} gold={str(row.get('answer'))[:40]!r}",
              flush=True)

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print(f"final accuracy={ok}/{len(subset)} = {ok / len(subset):.3f}")
    print(f"total_minutes={(time.perf_counter() - t_start) / 60:.1f} saved={args.out}")


if __name__ == "__main__":
    main()
