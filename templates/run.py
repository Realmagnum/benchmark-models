"""Runner of one measurement series against a running engine. Copy to experiments/<ID>/run.py.

Waits for the engine, makes one warm-up request, then N measured repeats of one prompt.
Every request becomes a row; the aggregates go to summary.json in the evidence directory.
The runner never starts, stops or reconfigures the engine: start it by hand or with the
experiment's own script, and record its exact command line in the plan.

Baseline and candidate are two runs of this file with the engine reconfigured in between;
--label says which is which, and the manifest keeps it.

  python experiments/<ID>/run.py --experiment CXX --label baseline --dry-run
  python experiments/<ID>/run.py --experiment CXX --label baseline --repeats 5
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
import bench  # noqa: E402  (the shared harness of the repository)

DEFAULT_PROMPT = "Explain in two sentences how a hash map works."
SHOWN = ("wall_s", "prompt_tokens", "generated_tokens", "ttft_s", "prefill_tokens_per_s", "decode_tokens_per_s")


def parse(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--experiment", required=True, help="ID; also the directory under the evidence root")
    parser.add_argument("--label", default="", help="what this run is, for example 'baseline' or 'candidate: n_predict 4'")
    parser.add_argument("--run-id", default="", help="directory name of the run; default: <date>-<label>")
    parser.add_argument("--base-url", default="http://127.0.0.1:8095")
    parser.add_argument("--api", choices=bench.APIS, default="openai")
    parser.add_argument("--model", default="", help="model name or alias the engine expects")
    parser.add_argument("--prompt-file", type=Path, help="UTF-8 text; default: a short built-in prompt")
    parser.add_argument("--system", default=None)
    parser.add_argument("--max-tokens", type=int, default=128)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--warmup", type=int, default=1, help="requests made before the measured ones")
    parser.add_argument("--stream", action="store_true",
                        help="read the answer as it comes, to measure the time to the first token")
    parser.add_argument("--extra", default="", help="JSON object added to the request body, for example a seed")
    parser.add_argument("--evidence-root", type=Path, default=bench.DEFAULT_ROOT)
    parser.add_argument("--dry-run", action="store_true", help="print the plan; send nothing, write nothing")
    args = parser.parse_args(argv)
    if args.repeats < 1 or args.warmup < 0:
        parser.error("--repeats must be at least 1 and --warmup at least 0")
    return args


def main(argv=None) -> int:
    args = parse(argv)
    try:
        extra = json.loads(args.extra) if args.extra else {}
        if not isinstance(extra, dict):
            raise ValueError
    except ValueError:
        print("--extra must be a JSON object", file=sys.stderr)
        return 2
    slug = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in (args.label or "run")).strip("-")
    run_id = args.run_id or bench.new_run_id(slug)
    prompt = args.prompt_file.read_text(encoding="utf-8") if args.prompt_file else DEFAULT_PROMPT
    plan = {
        "experiment": args.experiment, "run_id": run_id, "label": args.label,
        "engine": {"base_url": args.base_url, "api": args.api, "model": args.model},
        "request": {"max_tokens": args.max_tokens, "temperature": args.temperature, "stream": args.stream,
                    "system": args.system, "extra": extra, "prompt_chars": len(prompt)},
        "series": {"warmup": args.warmup, "repeats": args.repeats},
        "evidence_dir": str(args.evidence_root / args.experiment / run_id),
    }
    if args.dry_run:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        print("dry run: nothing was sent and nothing was written")
        return 0

    client = bench.Client(args.base_url, args.api, model=args.model)
    try:
        waited = client.wait_healthy()
        evidence = bench.EvidenceWriter(args.experiment, run_id, root=args.evidence_root, repo_root=ROOT)
        evidence.manifest(label=args.label, engine=plan["engine"], request=plan["request"], series=plan["series"],
                          waited_for_health_s=round(waited, 3))

        def once() -> bench.Measurement:
            reply = client.complete(prompt, max_tokens=args.max_tokens, temperature=args.temperature,
                                    system=args.system, stream=args.stream, extra=extra)
            return bench.Measurement.from_reply(reply)

        for _ in range(args.warmup):
            once()
        measurements = []
        for repeat in range(1, args.repeats + 1):
            item = once()
            measurements.append(item)
            row = item.as_dict()
            evidence.append("rows.jsonl", {"repeat": repeat, **row})
            print(f"repeat {repeat:>2}: " + ", ".join(f"{key}={row[key]}" for key in SHOWN if row[key] is not None))
    except (bench.EngineError, OSError, ValueError) as exc:
        print(f"run stopped: {exc}", file=sys.stderr)
        return 1

    summary = bench.summarize(measurements)
    sources = sorted({item.rate_source for item in measurements})
    evidence.finish(label=args.label, rate_source=sources, aggregates=summary)
    shown = ", ".join(f"{key} median {summary[key]['median']}" for key in
                      ("ttft_s", "prefill_tokens_per_s", "decode_tokens_per_s", "wall_s") if key in summary)
    print(f"{args.repeats} repeat(s), rates from {', '.join(sources)}: {shown}")
    print(f"evidence: {evidence.dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
