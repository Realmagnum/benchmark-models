#!/usr/bin/env python3
"""Aggregate INKLING2 raw requests.jsonl into summary.json and markdown tables."""
import json
import statistics
from pathlib import Path

ROOT = Path(r"D:\AI\evidence\benchmark-models\INKLING2")
ORDER = [
    "smoke-32k-nodraft", "short-32k-nodraft", "short-32k-draft", "short-32k-ablate",
    "verify-prompt-32k", "ladder-262k-nodraft", "ladder262k-real", "ladder131k-nodraft",
    "short-131k-nodraft", "short-131k-draft", "long131k-draft", "long196k-nodraft", "long224k-nodraft",
    "stability262k", "stream262k-res3", "stream262k-res5", "stream262k-res6", "stream262k-res7",
    "short-220k-draft", "short-220k-draft-stream6", "long220k-draftflag",
    "draft-limit-192k", "draft-limit-160k", "draft-limit-176k", "draft-limit-168k",
    "draft-limit-168k-b", "draft-limit-164k", "draft-limit-162k", "draft-limit-163k",
    "long162k-draft", "draft-gate-off-163k", "draft-off-control-163k", "draft-forced-163k",
]


def load(run):
    p = ROOT / run / "bench" / "requests.jsonl"
    if not p.is_file():
        return [], {}
    recs = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    man = json.loads((ROOT / run / "manifest.json").read_text(encoding="utf-8"))
    return recs, man


def med(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.median(vals), 2) if vals else None


def main():
    out = {"experiment": "INKLING2", "runs": {}}
    for run in ORDER:
        recs, man = load(run)
        if not recs:
            continue
        summary = {
            "ctx": int(man["config"]["args"][man["config"]["args"].index("--max-context") + 1]),
            "draft": "on" if "--draft" in man["config"]["args"] else "off",
            "ablate": "on" if "--ablate" in man["config"]["args"] else "off",
            "startup_s": man.get("startup_s"),
            "vram_after_load_mib": man.get("vram_after_load_mib"),
            "vram_peak_mib": max((r["vram_peak_mib"] or 0) for r in recs) or None,
            "ram_peak_mib": max((r.get("ram_peak_mib") or 0) for r in recs) or None,
            "gpu_clock_sm_mhz": ([min(r["gpu_clock_sm_mhz"][0] for r in recs if r.get("gpu_clock_sm_mhz")),
                                  max(r["gpu_clock_sm_mhz"][1] for r in recs if r.get("gpu_clock_sm_mhz"))]
                                 if any(r.get("gpu_clock_sm_mhz") for r in recs) else None),
            "kv_streaming": "--kv-streaming" in man["config"]["args"],
            "kv_resident": (man["config"]["args"][man["config"]["args"].index("--kv-resident") + 1]
                            if "--kv-resident" in man["config"]["args"] else None),
            "errors": man.get("errors", []),
            "requests": len(recs),
            "retrieval_ok": all(r["retrieval_ok"] for r in recs),
            "median_decode_tps": med([r["decode_tps"] for r in recs]),
            "median_prefill_tps": med([r["prefill_tps"] for r in recs]),
            "points": [
                {"label": r["label"], "target": r["target_tokens"],
                 "actual_prompt_tokens": r["actual_prompt_tokens"],
                 "ttft_s": r["ttft_s"], "decode_tps": r["decode_tps"],
                 "prefill_tps": r["prefill_tps"], "retrieval_ok": r["retrieval_ok"],
                 "vram_peak_mib": r["vram_peak_mib"]}
                for r in recs
            ],
        }
        out["runs"][run] = summary
        print(f"## {run}: ctx={summary['ctx']} draft={summary['draft']} ablate={summary['ablate']} "
              f"kv_res={summary['kv_resident']} decode_med={summary['median_decode_tps']} "
              f"ram_peak={summary['ram_peak_mib']} sm={summary['gpu_clock_sm_mhz']} "
              f"retrieval={summary['retrieval_ok']}")
        for p in summary["points"]:
            print(f"  {p['label']:22} target={p['target']:>6} actual={p['actual_prompt_tokens']:>6} "
                  f"ttft={p['ttft_s']:>8} decode={p['decode_tps']:>6} prefill={p['prefill_tps']:>7} "
                  f"vram={p['vram_peak_mib']:>6} niah={p['retrieval_ok']}")
    (ROOT / "summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("wrote", ROOT / "summary.json")


if __name__ == "__main__":
    main()
