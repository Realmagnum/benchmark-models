"""C15 DFlash n4 reference TG measurement at a real ~64k-token prompt."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus" / "books" / "Лабиринт отражений.txt"
URL = "http://127.0.0.1:18111/v1/chat/completions"
OUT = ROOT / "scripts" / "c15_apex_dflash_n4_64k_reference.json"


def request(body: dict) -> dict:
    req = urllib.request.Request(URL, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as response:
        return json.load(response)


def main() -> None:
    source = CORPUS.read_text(encoding="cp1251")
    # Same conservative 3.2 chars/token sizing used by the C15/C16 retrieval
    # ladder.  Server-reported prompt_tokens is the authoritative depth.
    archive = (source * (210000 // len(source) + 1))[:210000]
    rows = []
    for run in range(1, 4):
        body = {"messages": [
            {"role": "system", "content": "Read the supplied archive. Reply with exactly: acknowledged."},
            {"role": "user", "content": archive + "\n\nAcknowledge the archive exactly."},
        ], "max_tokens": 128, "temperature": 0, "seed": 7,
                 "chat_template_kwargs": {"enable_thinking": False}}
        started = time.monotonic()
        reply = request(body)
        rows.append({"run": run, "wall_s": round(time.monotonic() - started, 2),
                     "usage": reply.get("usage", {}), "timings": reply.get("timings", {}),
                     "answer": reply.get("choices", [{}])[0].get("message", {}).get("content", "")[:300]})
        print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    OUT.write_text(json.dumps({"mode": "dflash_n4", "context_allocated": 262144,
                               "target_chars": len(archive), "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
