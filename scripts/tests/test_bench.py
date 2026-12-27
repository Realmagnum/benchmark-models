"""Tests of the shared measurement harness against a fake engine on a local port.

The fake engine answers /health and the two completion APIs the way a real one does, in
plain and in streaming form, with or without engine timings. No GPU and no network.

run: python -m unittest discover -s scripts/tests
"""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS / "lib"))
import bench  # noqa: E402

TIMINGS = {"prompt_n": 12, "prompt_ms": 120.0, "prompt_per_second": 100.0,
           "predicted_n": 4, "predicted_ms": 200.0, "predicted_per_second": 20.0,
           "draft_n": 8, "draft_n_accepted": 3}
USAGE = {"prompt_tokens": 12, "completion_tokens": 4}
PIECES = ["Hello", ", world", "!"]
FIRST_TOKEN_DELAY = 0.05  # a sleep can end one timer tick early on Windows; 0.03 is the safe lower bound
FIRST_TOKEN_MIN = 0.03


class FakeEngine:
    """A local HTTP server that behaves like an inference engine."""

    def __init__(self, *, timings=True, healthy_after=0, fail_with=None):
        engine = self
        self.healthy_after, self.fail_with, self.requests = healthy_after, fail_with, []

        def final():
            return {"usage": USAGE, "timings": TIMINGS} if timings else {"usage": USAGE}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send_json(self, status, data):
                body = json.dumps(data).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path != "/health":
                    return self.send_json(404, {"error": "not found"})
                if engine.healthy_after > 0:
                    engine.healthy_after -= 1
                    return self.send_json(503, {"status": "loading"})
                self.send_json(200, {"status": "ok"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                engine.requests.append((self.path, body))
                if engine.fail_with:
                    return self.send_json(engine.fail_with, {"error": "engine refused"})
                if self.path == "/v1/chat/completions":
                    self.openai(body)
                elif self.path == "/completion":
                    self.llama(body)
                else:
                    self.send_json(404, {"error": "not found"})

            def start_stream(self, content_type):
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.end_headers()

            def emit(self, text):
                self.wfile.write(text.encode("utf-8"))
                self.wfile.flush()

            def openai(self, body):
                if not body.get("stream"):
                    return self.send_json(200, {"choices": [{"index": 0, "finish_reason": "stop",
                                                             "message": {"role": "assistant", "content": "".join(PIECES)}}],
                                                   **final()})
                self.start_stream("text/event-stream")
                for index, piece in enumerate(PIECES):
                    time.sleep(FIRST_TOKEN_DELAY if index == 0 else 0)
                    self.emit(f"data: {json.dumps({'choices': [{'index': 0, 'delta': {'content': piece}, 'finish_reason': None}]})}\n\n")
                self.emit("data: " + json.dumps({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}) + "\n\n")
                if body.get("stream_options", {}).get("include_usage"):
                    self.emit("data: " + json.dumps({"choices": [], **final()}) + "\n\n")
                self.emit("data: [DONE]\n\n")

            def llama(self, body):
                if not body.get("stream"):
                    return self.send_json(200, {"content": "".join(PIECES), "stop": True, "stopped_eos": True, **final()})
                self.start_stream("application/json")
                for index, piece in enumerate(PIECES):
                    time.sleep(FIRST_TOKEN_DELAY if index == 0 else 0)
                    self.emit(json.dumps({"content": piece, "stop": False}) + "\n")
                self.emit(json.dumps({"content": "", "stop": True, "stopped_eos": True, **final()}) + "\n")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def engine_case(**options):
    """Decorator: a fake engine is running during the test as self.engine."""
    def decorate(test):
        def run(self):
            self.engine = FakeEngine(**options)
            self.addCleanup(self.engine.close)
            test(self)
        return run
    return decorate


class ClientTests(unittest.TestCase):
    @engine_case()
    def test_openai_request_and_answer(self):
        reply = bench.Client(self.engine.base_url, "openai", model="local").complete("Say hello.", max_tokens=16, system="Be brief.")
        self.assertEqual((reply.text, reply.finish_reason, reply.status), ("Hello, world!", "stop", 200))
        path, body = self.engine.requests[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual((body["model"], body["max_tokens"], body["temperature"], body["stream"]), ("local", 16, 0.0, False))
        self.assertEqual([message["role"] for message in body["messages"]], ["system", "user"])
        item = bench.Measurement.from_reply(reply)
        self.assertEqual((item.prompt_tokens, item.generated_tokens, item.rate_source), (12, 4, "engine"))
        self.assertEqual((round(item.prefill_s, 4), round(item.decode_s, 4)), (0.12, 0.2))
        self.assertEqual((item.prefill_tokens_per_s, item.decode_tokens_per_s), (100.0, 20.0))
        self.assertEqual((item.offered_drafts, item.accepted_drafts, item.ttft_s), (8, 3, None))
        self.assertAlmostEqual(item.throughput_tokens_per_s, 4 / reply.wall_s)

    @engine_case()
    def test_llama_request_and_answer(self):
        reply = bench.Client(self.engine.base_url, "llama").complete("Say hello.", max_tokens=16, extra={"seed": 7})
        self.assertEqual((reply.text, reply.finish_reason), ("Hello, world!", "stop"))
        path, body = self.engine.requests[0]
        self.assertEqual(path, "/completion")
        self.assertEqual((body["prompt"], body["n_predict"], body["cache_prompt"], body["seed"]), ("Say hello.", 16, False, 7))
        item = bench.Measurement.from_reply(reply)
        self.assertEqual((item.rate_source, item.decode_tokens_per_s), ("engine", 20.0))

    @engine_case()
    def test_streaming_measures_the_time_to_the_first_token(self):
        for api in bench.APIS:
            with self.subTest(api=api):
                reply = bench.Client(self.engine.base_url, api).complete("Say hello.", stream=True)
                self.assertEqual((reply.text, reply.finish_reason), ("Hello, world!", "stop"))
                self.assertGreaterEqual(reply.ttft_s, FIRST_TOKEN_MIN)
                self.assertLessEqual(reply.ttft_s, reply.wall_s)
                item = bench.Measurement.from_reply(reply)
                self.assertEqual((item.rate_source, item.generated_tokens, item.prompt_tokens), ("engine", 4, 12))

    @engine_case(timings=False)
    def test_engine_without_timings_reports_no_rates(self):
        for api in bench.APIS:
            with self.subTest(api=api):
                reply = bench.Client(self.engine.base_url, api).complete("Say hello.")
                item = bench.Measurement.from_reply(reply)
                self.assertEqual((item.rate_source, item.prompt_tokens, item.generated_tokens), ("usage", 12, 4))
                self.assertIsNone(item.decode_tokens_per_s)
                self.assertIsNone(item.prefill_tokens_per_s)
                self.assertAlmostEqual(item.throughput_tokens_per_s, 4 / reply.wall_s)

    @engine_case(fail_with=500)
    def test_error_status_is_an_engine_error(self):
        with self.assertRaises(bench.EngineError) as caught:
            bench.Client(self.engine.base_url).complete("Say hello.")
        self.assertIn("HTTP 500", str(caught.exception))

    def test_unreachable_engine(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        with self.assertRaises(bench.EngineError):
            bench.Client(f"http://127.0.0.1:{port}", timeout=1).complete("Say hello.")

    @engine_case(healthy_after=2)
    def test_wait_for_health(self):
        waited = bench.Client(self.engine.base_url).wait_healthy(timeout=10, interval=0.01)
        self.assertGreaterEqual(waited, 0.0)
        self.assertEqual(len(self.engine.requests), 0)

    @engine_case(healthy_after=10 ** 6)
    def test_wait_for_health_times_out(self):
        with self.assertRaises(bench.EngineError) as caught:
            bench.Client(self.engine.base_url).wait_healthy(timeout=0.05, interval=0.01)
        self.assertIn("/health", str(caught.exception))

    def test_unknown_api(self):
        with self.assertRaises(ValueError):
            bench.Client("http://127.0.0.1:1", "other")


class MeasurementTests(unittest.TestCase):
    def test_rates_are_derived_when_the_engine_reports_counts_and_times_only(self):
        reply = bench.Reply(text="x", wall_s=1.0, status=200,
                            timings={"predicted_n": 10, "predicted_ms": 500.0, "prompt_n": 50, "prompt_ms": 250.0})
        item = bench.Measurement.from_reply(reply)
        self.assertEqual((item.rate_source, item.decode_tokens_per_s, item.prefill_tokens_per_s), ("engine", 20.0, 200.0))

    def test_prompt_from_the_cache_reports_no_prefill(self):
        reply = bench.Reply(text="x", wall_s=0.5, status=200, usage=USAGE,
                            timings={"prompt_n": 0, "prompt_ms": 0.0, "predicted_n": 4, "predicted_ms": 400.0})
        item = bench.Measurement.from_reply(reply)
        self.assertEqual((item.prompt_tokens, item.prefill_s, item.prefill_tokens_per_s, item.decode_tokens_per_s),
                         (12, None, None, 10.0))

    def test_nothing_reported(self):
        item = bench.Measurement.from_reply(bench.Reply(text="", wall_s=0.5, status=200))
        self.assertEqual((item.rate_source, item.generated_tokens, item.decode_tokens_per_s), ("wall", None, None))
        self.assertEqual(item.as_dict()["wall_s"], 0.5)

    def test_aggregate(self):
        self.assertEqual(bench.aggregate([3, 1, 2, None]), {"n": 3, "median": 2, "mean": 2.0, "min": 1, "max": 3})
        self.assertEqual(bench.aggregate([None]), {"n": 0})

    def test_summarize_and_rows(self):
        items = [bench.Measurement(wall_s=1.23456, decode_tokens_per_s=20.0, prompt_tokens=12),
                 bench.Measurement(wall_s=2.0, decode_tokens_per_s=30.0, prompt_tokens=12, ttft_s=0.1)]
        summary = bench.summarize(items)
        self.assertEqual(summary["decode_tokens_per_s"], {"n": 2, "median": 25.0, "mean": 25.0, "min": 20.0, "max": 30.0})
        self.assertEqual(summary["ttft_s"]["n"], 1)
        self.assertNotIn("prefill_s", summary)
        restored = bench.from_dicts([{"repeat": 1, **item.as_dict()} for item in items])
        self.assertEqual([item.wall_s for item in restored], [1.2346, 2.0])
        self.assertEqual([item.decode_tokens_per_s for item in restored], [20.0, 30.0])


class EvidenceTests(unittest.TestCase):
    def test_writer_records_a_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "evidence"
            writer = bench.EvidenceWriter("T1", "20260101-baseline", root=root, repo_root=SCRIPTS.parent)
            data = writer.manifest(label="baseline", engine={"api": "openai"})
            self.assertEqual((data["experiment"], data["run_id"], data["label"]), ("T1", "20260101-baseline", "baseline"))
            self.assertIn("environment", data)
            writer.append("rows.jsonl", {"repeat": 1})
            writer.append("rows.jsonl", {"repeat": 2})
            writer.finish(aggregates={"decode_tokens_per_s": {"n": 2}})
            directory = root / "T1" / "20260101-baseline"
            self.assertEqual(sorted(path.name for path in directory.iterdir()),
                             ["manifest.json", "rows.jsonl", "summary.json"])
            self.assertEqual(len((directory / "rows.jsonl").read_text(encoding="utf-8").splitlines()), 2)
            summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual((summary["aggregates"], summary["ended_at"][:2]), ({"decode_tokens_per_s": {"n": 2}}, "20"))
            with self.assertRaises(FileExistsError):
                bench.EvidenceWriter("T1", "20260101-baseline", root=root)

    def test_writer_refuses_the_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            with self.assertRaises(ValueError):
                bench.EvidenceWriter("T1", "run", root=repo / "evidence", repo_root=repo)

    def test_new_run_id(self):
        self.assertEqual(bench.new_run_id("baseline", date(2026, 1, 2)), "20260102-baseline")


class TemplateTests(unittest.TestCase):
    def run_template(self, *args):
        result = subprocess.run([sys.executable, str(SCRIPTS.parent / "templates" / "run.py"), *args],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_help_and_dry_run(self):
        self.assertEqual(self.run_template("--help").returncode, 0)
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_template("--experiment", "T1", "--label", "baseline", "--dry-run", "--evidence-root", tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("dry run: nothing was sent and nothing was written", result.stdout)
            lines = result.stdout.splitlines()
            end = next(i for i, line in enumerate(lines) if line.startswith("dry run"))
            self.assertEqual(json.loads("\n".join(lines[:end]))["series"], {"warmup": 1, "repeats": 3})
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_rejects_a_bad_option(self):
        self.assertEqual(self.run_template("--experiment", "T1", "--repeats", "0").returncode, 2)
        self.assertEqual(self.run_template("--experiment", "T1", "--extra", "[1]").returncode, 2)

    @engine_case()
    def test_series_against_the_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_template("--experiment", "T1", "--label", "baseline n_predict 4", "--base-url",
                                       self.engine.base_url, "--repeats", "2", "--warmup", "1", "--evidence-root", tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(self.engine.requests), 3)
            directory = next((Path(tmp) / "T1").iterdir())
            self.assertTrue(directory.name.endswith("-baseline-n_predict-4"), directory.name)
            rows = (directory / "rows.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual([json.loads(row)["repeat"] for row in rows], [1, 2])
            self.assertEqual(json.loads(rows[0])["decode_tokens_per_s"], 20.0)
            summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual((summary["rate_source"], summary["aggregates"]["decode_tokens_per_s"]["n"]), (["engine"], 2))
            manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual((manifest["label"], manifest["series"]["repeats"]), ("baseline n_predict 4", 2))
            self.assertIn("rates from engine", result.stdout)

    @engine_case(fail_with=503)
    def test_stops_when_the_engine_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_template("--experiment", "T1", "--base-url", self.engine.base_url, "--evidence-root", tmp)
            self.assertEqual(result.returncode, 1)
            self.assertIn("HTTP 503", result.stderr)


if __name__ == "__main__":
    unittest.main()
