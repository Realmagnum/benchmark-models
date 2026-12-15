#!/usr/bin/env python3
"""Paired comparison of quality_suite summary JSON files, by dataset/case index."""
import argparse
import json
import math
import pathlib


def load(path):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    by_dataset = {}
    for name, result in data["datasets"].items():
        by_dataset[name] = {case["index"]: bool(case["ok"]) for case in result["cases"]}
    return data, by_dataset


def mcnemar_exact(candidate_wins: int, reference_wins: int) -> float:
    """Two-sided exact McNemar/binomial p-value on discordant pairs."""
    n = candidate_wins + reference_wins
    if not n:
        return 1.0
    k = min(candidate_wins, reference_wins)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("reference", type=pathlib.Path, help="e.g. official Q4_K_M summary JSON")
    ap.add_argument("candidate", type=pathlib.Path, help="e.g. Q3_K_M summary JSON")
    ap.add_argument("--out", type=pathlib.Path, required=True)
    args = ap.parse_args()
    ref, ref_cases = load(args.reference)
    cand, cand_cases = load(args.candidate)
    if (ref["datasets"].keys() != cand["datasets"].keys()
            or ref["temperature"] != cand["temperature"]
            or ref["max_tokens"] != cand["max_tokens"]
            or ref.get("api_style") != cand.get("api_style")
            or ref.get("reasoning") != cand.get("reasoning")):
        raise SystemExit("Not a matched comparison: dataset/sampling/output-budget mismatch")

    report = {"reference": str(args.reference), "candidate": str(args.candidate), "datasets": {}}
    for name in ref_cases:
        if ref_cases[name].keys() != cand_cases[name].keys():
            raise SystemExit(f"Not a matched comparison for {name}: sampled row indices differ")
        pairs = [(ref_cases[name][i], cand_cases[name][i]) for i in sorted(ref_cases[name])]
        ties = sum(r == c for r, c in pairs)
        ref_only = sum(r and not c for r, c in pairs)
        cand_only = sum(c and not r for r, c in pairs)
        report["datasets"][name] = {
            "n": len(pairs), "both_correct": sum(r and c for r, c in pairs),
            "both_wrong": sum(not r and not c for r, c in pairs),
            "reference_only_correct": ref_only, "candidate_only_correct": cand_only,
            "ties_same_outcome": ties,
            "mcnemar_exact_two_sided_p": mcnemar_exact(cand_only, ref_only),
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
