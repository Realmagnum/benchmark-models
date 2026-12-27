"""Run evidence outside the repository: <root>/<experiment>/<run-id>/.

The directory follows docs/EXPERIMENT_WORKFLOW.md: manifest.json with what was actually
run, rows with one line per request, summary.json with the aggregates. A directory that
already holds evidence is never reused, and nothing is written inside the repository.
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

# the canonical root of the rig; the same disk seen from WSL
DEFAULT_ROOT = Path(r"D:\AI\evidence\benchmark-models") if os.name == "nt" else Path("/mnt/d/AI/evidence/benchmark-models")


def new_run_id(slug: str, today: date | None = None) -> str:
    return f"{(today or date.today()).strftime('%Y%m%d')}-{slug}"


def environment() -> dict:
    """What makes a run reproducible later: interpreter, system, GPU when nvidia-smi answers."""
    info = {"python": platform.python_version(), "platform": platform.platform()}
    try:
        result = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version,clocks.sm",
                                 "--format=csv,noheader"], capture_output=True, text=True, timeout=10)
        if result.returncode == 0 and result.stdout.strip():
            info["gpu"] = result.stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        pass
    return info


def git_commit(repo_root: Path | None) -> str | None:
    if repo_root is None:
        return None
    result = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "HEAD"], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def _dump(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8", newline="\n")


class EvidenceWriter:
    def __init__(self, experiment: str, run_id: str, root: Path | str | None = None,
                 repo_root: Path | None = None) -> None:
        self.experiment, self.run_id = experiment, run_id
        self.repo_root = Path(repo_root) if repo_root is not None else None
        self.dir = Path(root or DEFAULT_ROOT) / experiment / run_id
        if self.repo_root is not None:
            repo, target = self.repo_root.resolve(), self.dir.resolve()
            if repo == target or target.is_relative_to(repo):
                raise ValueError(f"evidence must stay outside the repository: {self.dir}")
        if self.dir.exists() and any(self.dir.iterdir()):
            raise FileExistsError(f"{self.dir} already holds evidence; choose another run id")
        self.dir.mkdir(parents=True, exist_ok=True)

    def manifest(self, **fields) -> dict:
        """Write manifest.json: the fixed facts of the run plus the given ones."""
        data = {"experiment": self.experiment, "run_id": self.run_id,
                "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "environment": environment(), "git_commit": git_commit(self.repo_root),
                "arguments": sys.argv[1:]}
        data.update(fields)
        _dump(self.dir / "manifest.json", data)
        return data

    def append(self, name: str, row: dict) -> None:
        """Add one line to a JSON Lines file."""
        with (self.dir / name).open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def write_json(self, name: str, data) -> None:
        _dump(self.dir / name, data)

    def write_text(self, name: str, text: str) -> None:
        (self.dir / name).write_text(text, encoding="utf-8", newline="\n")

    def finish(self, **summary) -> None:
        """Write summary.json with the aggregates of the run."""
        _dump(self.dir / "summary.json",
              {"experiment": self.experiment, "run_id": self.run_id,
               "ended_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **summary})
