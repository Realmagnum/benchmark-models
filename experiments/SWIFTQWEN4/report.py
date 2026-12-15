#!/usr/bin/env python3
"""Summarise SWIFTQWEN4 runs into compact tables.

  python report.py <evidence-root>
Reads every */summary.json or */result.json under the root.
"""
import json
import sys
from pathlib import Path


def rows(root):
    out = []
    for p in sorted(Path(root).rglob("summary.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        run = p.parent.name
        for r in d.get("steps", []):
            t = r.get("timings") or {}
            u = r.get("usage") or {}
            out.append({
                "run": run, "step": r.get("step"), "prompt": u.get("prompt_tokens"),
                "out": u.get("completion_tokens"),
                "prefill": round(t.get("prompt_per_second") or 0, 1),
                "decode": round(t.get("predicted_per_second") or 0, 1),
                "ttft": round(r.get("first_delta_s") or 0, 1),
                "drafts": f"{t.get('draft_n_accepted')}/{t.get('draft_n')}",
                "finish": r.get("finish_reason"), "peak": d.get("gpu_peak_mib"),
            })
    return out


def main(root):
    print("| run | step | prompt | out | prefill | decode | TTFT | drafts | finish | peak MiB |")
    print("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for r in rows(root):
        print(f"| {r['run']} | {r['step']} | {r['prompt']} | {r['out']} | {r['prefill']} | "
              f"{r['decode']} | {r['ttft']} | {r['drafts']} | {r['finish']} | {r['peak']} |")


if __name__ == "__main__":
    main(sys.argv[1])
