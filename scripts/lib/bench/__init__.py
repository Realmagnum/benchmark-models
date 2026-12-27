"""Shared measurement harness for experiments: an HTTP client for a running engine, one
shape for timings, and a writer for run evidence. Standard library only.

    import sys

    sys.path.insert(0, "<repository>/scripts/lib")
    import bench

    client = bench.Client("http://127.0.0.1:8095", api="openai", model="local")
    client.wait_healthy()
    reply = client.complete("Say hello.", max_tokens=32)
    print(bench.Measurement.from_reply(reply).as_dict())

The starting point for a new runner is templates/run.py; the rules of a series — one
variable, matched baseline and candidate, alternating repeats — are in
docs/EXPERIMENT_WORKFLOW.md.
"""
from .client import APIS, Client, EngineError, Reply
from .evidence import DEFAULT_ROOT, EvidenceWriter, environment, new_run_id
from .measurement import Measurement, aggregate, from_dicts, summarize

__all__ = ["APIS", "Client", "EngineError", "Reply", "DEFAULT_ROOT", "EvidenceWriter", "environment",
           "new_run_id", "Measurement", "aggregate", "from_dicts", "summarize"]
