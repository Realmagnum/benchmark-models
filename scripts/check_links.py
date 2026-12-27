"""Check relative links in tracked Markdown files.

A link is valid when its target, after resolving `..` and URL decoding, is a tracked file or a
directory with tracked files. Links that leave the repository root are counted separately: they
point at sibling projects on the rig and cannot resolve in a clone by design.

usage: python scripts/check_links.py        exit status 1 when a link is broken
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\((<[^>]*>|[^)]*)\)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
BACKSLASH = chr(92)


def tracked_files() -> tuple[set[str], set[str]]:
    files = {p for p in git("ls-files", "-z").split("\0") if p}
    dirs = {parent.as_posix() for name in files for parent in Path(name).parents if parent.as_posix() != "."}
    return files, dirs


def git(*args: str) -> str:
    result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True)
    return result.stdout.decode("utf-8")


def resolve(target: str, referrer: str) -> tuple[str | None, bool]:
    """Return the repository-relative path and whether the link leaves the repository root."""
    parts: list[str] = []
    for part in referrer.split("/")[:-1] + target.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None, True
            parts.pop()
            continue
        parts.append(part)
    return "/".join(parts), False


def link_target(raw: str) -> str:
    target = raw.strip()
    if target.startswith("<"):
        target = target[1:].split(">", 1)[0]
    elif target:
        target = target.split()[0]
    return unquote(target.split("#", 1)[0].replace(BACKSLASH, "/"))


def check() -> tuple[list[str], int, int]:
    """Return (broken links as 'file:line -> target', links checked, links leaving the root)."""
    files, dirs = tracked_files()
    broken: list[str] = []
    checked = external = 0
    for name in sorted(f for f in files if f.endswith(".md")):
        text = (ROOT / name).read_text(encoding="utf-8-sig", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            for raw in LINK.findall(line):
                target = link_target(raw)
                if not target or SCHEME.match(target):
                    continue
                resolved, leaves_root = resolve(target, name)
                if leaves_root:
                    external += 1
                    continue
                checked += 1
                if resolved not in files and resolved not in dirs:
                    broken.append(f"{name}:{number} -> {target}")
    return broken, checked, external


def main() -> int:
    broken, checked, external = check()
    for item in broken:
        print(f"BROKEN {item}")
    if broken:
        print(f"check_links: FAILED — {len(broken)} broken of {checked} relative links "
              f"({external} leave the repository root)")
        return 1
    print(f"check_links: OK — {checked} relative links ({external} leave the repository root)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
