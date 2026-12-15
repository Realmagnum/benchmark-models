#!/usr/bin/env python3
"""Score SWIFTQWEN4 reasoning runs: expected exact answers and token/time accounting."""
import json
import re
import sys
from pathlib import Path

EXPECTED = {"r1-committee": "210", "r2-lru": "6", "r3-truth": "15",
            "r4-consistency": "1", "r5-intervals": "2", "r6-bytes": "35"}


def last_number(text):
    nums = re.findall(r"-?\d+", text.replace("**", " "))
    return nums[-1] if nums else None


def main(run_dir):
    root = Path(run_dir)
    rows = []
    for res in sorted(root.glob("*/r*/result.json")):
        d = json.loads(res.read_text(encoding="utf-8"))
        sid = res.parent.parent.name.split("-", 1)[1] if "-" in res.parent.parent.name else res.parent.parent.name
        ans = d.get("answer") or ""
        got = last_number(ans)
        rows.append({
            "id": sid, "expected": EXPECTED.get(sid), "got": got,
            "pass": got == EXPECTED.get(sid),
            "reasoning_tokens": (d.get("usage") or {}).get("completion_tokens_details", {}).get("reasoning_tokens"),
            "completion_tokens": (d.get("usage") or {}).get("completion_tokens"),
            "total_s": round(d.get("total_s") or 0, 1),
            "finish": d.get("finish_reason"),
        })
    total = len(rows)
    passed = sum(r["pass"] for r in rows)
    rt = sum((r["reasoning_tokens"] or 0) for r in rows)
    print(json.dumps({"run": str(root), "passed": passed, "total": total,
                      "reasoning_tokens": rt,
                      "wall_s": round(sum(r["total_s"] for r in rows), 1), "rows": rows},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
