"""Make the hooks in .githooks run on every branch of this clone.

The hooks are versioned in .githooks/, but with `core.hooksPath=.githooks` Git reads them from
the working tree. On a branch whose tree does not carry them (github-public follows the public
history) no hook runs at all, and a push to the public mirror would be unguarded.

This writes a launcher for each hook into the repository's own hooks directory, outside the
working tree, and points core.hooksPath there. A launcher loads the hook, and the tool it needs,
from the main branch every time it runs: it never goes stale and never depends on what is
checked out. Repeating the command rewrites the launchers.

usage: python scripts/install_hooks.py
"""
from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PRE_COMMIT = """#!/bin/sh
# Written by scripts/install_hooks.py; source: .githooks/pre-commit on the main branch.
hook=$(git show main:.githooks/pre-commit) || {
  echo "pre-commit: cannot load the hook from main" >&2
  exit 1
}
exec sh -c "$hook"
"""

PRE_PUSH = """#!/bin/sh
# Written by scripts/install_hooks.py; source: .githooks/pre-push on the main branch.
root=$(git rev-parse --show-toplevel) || exit 1
work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
mkdir "$work/scripts" || exit 1
git show main:.githooks/pre-push > "$work/pre-push" &&
  git show main:scripts/publish_check.py > "$work/scripts/publish_check.py" || {
  echo "pre-push: the publish guard is not on main; this push is not checked" >&2
  exit 0
}
cd "$work" || exit 1
BENCHMARK_MODELS_ROOT="$root" sh ./pre-push "$@"
"""

LAUNCHERS = {"pre-commit": PRE_COMMIT, "pre-push": PRE_PUSH}


def git(*args: str) -> str:
    result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True)
    return result.stdout.decode("utf-8", errors="replace").strip()


def main() -> int:
    # The common directory is used on purpose: `git rev-parse --git-path hooks` answers with
    # core.hooksPath when that is set, which here is the versioned .githooks directory.
    common = Path(git("rev-parse", "--git-common-dir"))
    hooks_dir = (common if common.is_absolute() else ROOT / common).resolve() / "hooks"
    if hooks_dir == (ROOT / ".githooks").resolve():
        raise SystemExit("refusing to write into .githooks: it holds the versioned hooks")
    hooks_dir.mkdir(parents=True, exist_ok=True)
    for name, text in LAUNCHERS.items():
        path = hooks_dir / name
        path.write_text(text, encoding="utf-8", newline="\n")
        if os.name != "nt":
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    subprocess.run(["git", "-C", str(ROOT), "config", "core.hooksPath", str(hooks_dir)], check=True)
    print(f"hooks installed into {hooks_dir}: {', '.join(sorted(LAUNCHERS))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
