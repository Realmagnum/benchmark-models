"""HTTP client for a running inference engine. Standard library only.

The client talks to an engine that is already running; it never starts, stops or
reconfigures one. Two endpoints are supported, selected by `api`:

  "openai"  POST {base}/v1/chat/completions — llama.cpp server, vLLM, Ollama, llama-swap, ...
  "llama"   POST {base}/completion — the native endpoint of the llama.cpp server

With stream=True the answer is read while it arrives and the time to the first token is
measured on the client side. Times come from time.perf_counter(): on Windows time.monotonic()
advances in steps of about 15 ms, which would round a short request to zero.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

APIS = ("openai", "llama")
PATHS = {"openai": "/v1/chat/completions", "llama": "/completion"}


class EngineError(RuntimeError):
    """The engine answered with an error, or not at all."""


@dataclass
class Reply:
    text: str
    wall_s: float
    status: int
    finish_reason: str | None = None
    ttft_s: float | None = None
    usage: dict = field(default_factory=dict)
    timings: dict = field(default_factory=dict)


class Client:
    def __init__(self, base_url: str, api: str = "openai", *, model: str = "", timeout: float = 600.0) -> None:
        if api not in APIS:
            raise ValueError(f"api must be one of {APIS}, not {api!r}")
        self.base_url = base_url.rstrip("/")
        self.api = api
        self.path = PATHS[api]
        self.model = model
        self.timeout = timeout

    def wait_healthy(self, timeout: float = 300.0, interval: float = 1.0) -> float:
        """Block until GET /health answers 200; return the seconds waited."""
        started = time.perf_counter()
        while True:
            try:
                with self._open("/health", None, 5.0) as response:
                    if response.status == 200:
                        return time.perf_counter() - started
            except EngineError:
                pass
            if time.perf_counter() - started >= timeout:
                raise EngineError(f"the engine at {self.base_url} did not answer /health within {timeout:g} s")
            time.sleep(interval)

    def complete(self, prompt: str, *, max_tokens: int = 64, temperature: float = 0.0, system: str | None = None,
                 stream: bool = False, extra: dict | None = None) -> Reply:
        """One request. `extra` adds or overrides body fields, for example a seed or a sampler."""
        body = self._body(prompt, max_tokens, temperature, system, stream, extra)
        request = urllib.request.Request(self.base_url + self.path, data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
        started = time.perf_counter()
        with self._open(request) as response:
            if not stream:
                return self._parse(response.read(), time.perf_counter() - started, response.status)
            parts: list[str] = []
            usage, timings, finish, first = {}, {}, None, None
            for raw in response:
                line = raw.decode("utf-8", errors="replace").strip()
                if line.startswith("data:"):
                    line = line[5:].strip()
                if not line or line == "[DONE]":
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(event, dict):
                    continue
                piece, reason = self._event(event)
                if piece:
                    if first is None:
                        first = time.perf_counter() - started
                    parts.append(piece)
                finish = reason or finish
                usage.update(event.get("usage") or {})
                timings.update(event.get("timings") or {})
            return Reply(text="".join(parts), wall_s=time.perf_counter() - started, status=response.status,
                         finish_reason=finish, ttft_s=first, usage=usage, timings=timings)

    def _body(self, prompt: str, max_tokens: int, temperature: float, system: str | None, stream: bool,
              extra: dict | None) -> dict:
        body: dict
        if self.api == "openai":
            messages = ([{"role": "system", "content": system}] if system else [])
            messages.append({"role": "user", "content": prompt})
            body = {"model": self.model, "messages": messages, "max_tokens": max_tokens,
                    "temperature": temperature, "stream": stream}
            if stream:
                body["stream_options"] = {"include_usage": True}
        else:
            body = {"prompt": prompt, "n_predict": max_tokens, "temperature": temperature, "stream": stream,
                    # a prompt taken from the cache reports no prefill: repeats would not be comparable
                    "cache_prompt": False}
            if system:
                body["system"] = system
        body.update(extra or {})
        return body

    def _event(self, event: dict) -> tuple[str, str | None]:
        """Text of one streamed event and its finish reason, if it is a final one."""
        if self.api == "openai":
            choices = event.get("choices") or []
            if not choices:
                return "", None
            first = choices[0]
            piece = (first.get("delta") or {}).get("content") or (first.get("message") or {}).get("content") or ""
            return piece, first.get("finish_reason")
        if not (event.get("stop") or event.get("done")):
            return event.get("content") or "", None
        return event.get("content") or "", "length" if event.get("stopped_limit") else "stop"

    def _parse(self, payload: bytes, wall: float, status: int) -> Reply:
        try:
            data = json.loads(payload)
            if self.api == "openai":
                first = data["choices"][0]
                text, finish = first["message"].get("content") or "", first.get("finish_reason")
            else:
                text = data.get("content") or ""
                finished = data.get("stop") or data.get("done")
                finish = ("length" if data.get("stopped_limit") else "stop") if finished else None
            usage, timings = data.get("usage") or {}, data.get("timings") or {}
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise EngineError(f"{self.path}: the answer does not have the expected shape") from None
        return Reply(text=text, wall_s=wall, status=status, finish_reason=finish, usage=usage, timings=timings)

    def _open(self, request, data: bytes | None = None, timeout: float | None = None):
        if isinstance(request, str):
            request = urllib.request.Request(
                self.base_url + request, data=data, method="POST" if data is not None else "GET",
                headers={"Content-Type": "application/json"} if data is not None else {})
        path = urllib.parse.urlparse(request.full_url).path
        try:
            return urllib.request.urlopen(request, timeout=self.timeout if timeout is None else timeout)
        except urllib.error.HTTPError as exc:
            detail = exc.read(300).decode("utf-8", errors="replace").strip()
            raise EngineError(f"{path}: HTTP {exc.code} {detail}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise EngineError(f"{path}: {exc.__class__.__name__}: {exc}") from None
