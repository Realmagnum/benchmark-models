"""One shape for the timings of a request, whatever the engine reports.

Rates are taken from the engine where it reports them, and `rate_source` says where every
number of a measurement comes from:

  "engine"  llama.cpp-style `timings`: prefill and decode are measured by the engine.
  "usage"   OpenAI `usage` only: token counts are known, prefill and decode are not
            separated, so only the throughput of the whole request is derived.
  "wall"    neither: only the wall-clock time of the request is known.

Prefill and decode are different numbers and never stand in for each other; a value the
engine did not report stays None instead of being guessed.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import statistics

from .client import Reply

KEYS = ("wall_s", "prompt_tokens", "generated_tokens", "ttft_s", "prefill_s", "decode_s",
        "prefill_tokens_per_s", "decode_tokens_per_s", "throughput_tokens_per_s",
        "offered_drafts", "accepted_drafts")


def _count(*values) -> int | None:
    """The first value that is a number, as int."""
    for value in values:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return int(value)
    return None


def _float(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


@dataclass
class Measurement:
    wall_s: float
    prompt_tokens: int | None = None
    generated_tokens: int | None = None
    prefill_s: float | None = None
    decode_s: float | None = None
    prefill_tokens_per_s: float | None = None
    decode_tokens_per_s: float | None = None
    ttft_s: float | None = None
    throughput_tokens_per_s: float | None = None  # generated tokens per second of the whole request, prefill included
    offered_drafts: int | None = None             # speculative decoding, when the engine reports them
    accepted_drafts: int | None = None
    finish_reason: str | None = None
    rate_source: str = "wall"

    @classmethod
    def from_reply(cls, reply: Reply) -> Measurement:
        timings, usage = reply.timings or {}, reply.usage or {}
        item = cls(
            wall_s=reply.wall_s,
            prompt_tokens=_count(usage.get("prompt_tokens"), timings.get("prompt_n")),
            generated_tokens=_count(usage.get("completion_tokens"), timings.get("predicted_n")),
            ttft_s=reply.ttft_s,
            finish_reason=reply.finish_reason,
        )
        if item.generated_tokens and reply.wall_s > 0:
            item.throughput_tokens_per_s = item.generated_tokens / reply.wall_s
        predicted_ms = _float(timings.get("predicted_ms"))
        if item.generated_tokens and predicted_ms and predicted_ms > 0:
            item.decode_s = predicted_ms / 1000
            item.decode_tokens_per_s = _float(timings.get("predicted_per_second")) \
                or item.generated_tokens / item.decode_s
            prompt_ms, evaluated = _float(timings.get("prompt_ms")), _count(timings.get("prompt_n"))
            if evaluated and prompt_ms and prompt_ms > 0:  # zero when the whole prompt came from the cache
                item.prefill_s = prompt_ms / 1000
                item.prefill_tokens_per_s = _float(timings.get("prompt_per_second")) \
                    or evaluated / item.prefill_s
            item.offered_drafts = _count(timings.get("draft_n"))
            item.accepted_drafts = _count(timings.get("draft_n_accepted"))
            item.rate_source = "engine"
        elif item.generated_tokens:
            item.rate_source = "usage"
        return item

    def as_dict(self) -> dict:
        data = asdict(self)
        return {key: round(value, 4) if isinstance(value, float) else value for key, value in data.items()}


def aggregate(values: list) -> dict:
    """Count, median, mean, minimum and maximum over the values that are not None."""
    numbers = sorted(value for value in values if value is not None)
    if not numbers:
        return {"n": 0}
    return {"n": len(numbers), "median": round(statistics.median(numbers), 4),
            "mean": round(statistics.fmean(numbers), 4), "min": round(numbers[0], 4),
            "max": round(numbers[-1], 4)}


def summarize(measurements: list[Measurement]) -> dict:
    """Aggregate of every metric at least one measurement reports."""
    return {key: aggregate([getattr(item, key) for item in measurements])
            for key in KEYS if any(getattr(item, key) is not None for item in measurements)}


def from_dicts(rows: list[dict]) -> list[Measurement]:
    """Measurements from rows written with as_dict(); keys unknown here are ignored."""
    known = {field.name for field in fields(Measurement)}
    return [Measurement(**{key: value for key, value in row.items() if key in known}) for row in rows]
