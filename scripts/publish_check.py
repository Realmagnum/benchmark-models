"""Decide whether commits are safe to publish to the public mirror.

Rules, from AGENTS.md ("Маскирование данных перед публикацией"):

  identity  every new commit has the author and committer required there;
  ref       only refs/heads/main may be pushed to the public remote, and it may not be deleted;
  content   files must not contain the address of the internal Git server, a Tailscale address
            other than the mask, a Windows profile path or home directory other than the mask,
            or token-shaped strings. Literature under corpus/ is deliberately unmasked and is
            checked for token shapes only.

Modes:
  --tree <rev>            scan every file of the tree
  --range <a>..<b>        check the author of these commits and scan the files they touched,
                          as those files stand at <b> (the tree is what gets published)
  --hook <remote> <url>   pre-push: ref updates on stdin (used by .githooks/pre-push); checks the
                          commits not yet on the remote and the whole tree being pushed.
                          The target is the public mirror when the remote is named "github"
                          or the URL points at it.
Exit status: 0 safe, 1 violations, 2 could not check.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from urllib.parse import urlsplit

# The launcher written by install_hooks.py runs a copy of this file outside the repository
# and names the repository in the environment.
ROOT = Path(os.environ.get("BENCHMARK_MODELS_ROOT") or Path(__file__).resolve().parents[1])
MASK_NAME, MASK_EMAIL = "Realmagnum", "realmagnum@gmail.com"
PUBLIC_REPOSITORY = "realmagnum/benchmark-models"
PUBLIC_BRANCH = "refs/heads/main"
ZERO = "0" * 40
BINARY_SNIFF = 8000
QUOTE = chr(34)  # a double quote, kept out of the string literals below

SECRET_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
    ("github-fine-grained-token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("api-key", re.compile(r"\bsk-[A-Za-z0-9_-]{24,}")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("bearer-token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{24,}")),
    ("credentials-in-url", re.compile(
        r"[a-z][a-z0-9+.-]*://[^\s/:@" + QUOTE + r"']+:[^\s/:@" + QUOTE + r"']+@")),
    ("assigned-api-key", re.compile(
        r"api[_-]?key[" + QUOTE + r"']?\s*[:=]\s*[" + QUOTE + r"'][A-Za-z0-9_-]{16,}[" + QUOTE + r"']")),
]


def git(*args: str, data: bytes | None = None, check: bool = True) -> bytes:
    result = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True)
    if check and result.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def internal_server_host() -> str | None:
    """Host of the private remote; it is taken from the configuration, never spelled out here."""
    url = git("remote", "get-url", "origin", check=False).decode(errors="replace").strip()
    if "://" in url:
        host = urlsplit(url).netloc.rsplit("@", 1)[-1].rsplit(":", 1)[0]
    elif "@" in url.split(":", 1)[0]:
        host = url.split(":", 1)[0].rsplit("@", 1)[-1]
    else:
        return None  # a local path: there is no internal server to look for
    host = host.lower()
    if not re.fullmatch(r"[a-z0-9.-]+", host) or host in ("", "github.com"):
        return None
    return host


def identity_rules() -> list[tuple[str, re.Pattern[str]]]:
    rules: list[tuple[str, re.Pattern[str]]] = []
    host = internal_server_host()
    if host:
        rules.append(("internal-git-server", re.compile(re.escape(host), re.IGNORECASE)))
    rules.append(("tailscale-address", re.compile(
        r"(?<![\d.])100\.64\.(?!0\.0(?![\d.]))\d{1,3}\.\d{1,3}(?![\d.])")))
    rules.append(("windows-profile-path", re.compile(
        r"(?<![A-Za-z0-9_])Users[\\/]+(?!realmagnum(?![A-Za-z0-9_.~-]))[A-Za-z0-9_.~-]+")))
    rules.append(("home-directory", re.compile(
        r"(?<![A-Za-z0-9_./-])/home/(?!realmagnum(?![A-Za-z0-9_.-]))[A-Za-z0-9_.-]+")))
    return rules


CONTEXT = 28
HIDDEN = "«…»"


def preview(text: str, start: int, end: int, found: list[tuple[int, int, str]]) -> str:
    """Context of one hit with every hit of the file removed, so no value reaches a log."""
    low, high = max(0, start - CONTEXT), min(len(text), end + CONTEXT)
    pieces: list[str] = []
    cursor = low
    for hit_start, hit_end, _ in found:
        if hit_end <= low or hit_start >= high:
            continue
        pieces.append(text[cursor:max(low, hit_start)])
        pieces.append(HIDDEN)
        cursor = max(cursor, min(high, hit_end))
    pieces.append(text[cursor:high])
    return "".join(pieces).replace("\r", " ").replace("\n", " ").strip()


def scan(blobs: Iterable[tuple[str, bytes]]) -> tuple[list[str], int, int]:
    """Return (problems, text files scanned, binary files skipped)."""
    identities = identity_rules()
    problems: list[str] = []
    scanned = skipped = 0
    for path, content in blobs:
        if b"\0" in content[:BINARY_SNIFF]:
            skipped += 1
            continue
        text = content.decode("utf-8", errors="replace")
        scanned += 1
        unmasked_by_design = path.replace(chr(92), "/").startswith("corpus/")
        rules = SECRET_RULES if unmasked_by_design else identities + SECRET_RULES
        found = sorted((match.start(), match.end(), name) for name, pattern in rules for match in pattern.finditer(text))
        for start, end, name in found:
            line = text.count("\n", 0, start) + 1
            problems.append(f"[{name}] {path}:{line}: {preview(text, start, end, found)}")
    return problems, scanned, skipped


def read_blobs(entries: Iterable[tuple[str, str]]) -> Iterator[tuple[str, bytes]]:
    """Yield (path, content) for (blob id, path) pairs from one `git cat-file --batch` stream."""
    pending = list(entries)
    if not pending:
        return
    stream = git("cat-file", "--batch", data="".join(f"{blob}\n" for blob, _ in pending).encode())
    offset = 0
    for _, path in pending:
        end = stream.index(b"\n", offset)
        _sha, kind, size = stream[offset:end].split()
        if kind != b"blob":
            raise RuntimeError(f"not a blob for {path}")
        content = stream[end + 1:end + 1 + int(size)]
        offset = end + 2 + int(size)
        yield path, content


def commits_not_on_remote(tip: str, remote: str) -> list[str]:
    """Commits reachable from tip that no ref of the remote contains, oldest first."""
    try:
        out = git("rev-list", "--reverse", tip, "--not", f"--remotes={remote}")
    except RuntimeError:
        out = git("rev-list", "--reverse", tip)
    return [line for line in out.decode().split() if line]


def identity_problems(commits: list[str]) -> list[str]:
    if not commits:
        return []
    fields = "%x01%H%x02%h%x02%ad%x02%an%x02%ae%x02%cn%x02%ce%x02%s"
    log = git("log", "--no-walk=unsorted", "--format=" + fields, "--stdin",
              data=("\n".join(commits) + "\n").encode())
    problems: list[str] = []
    for record in log.decode("utf-8", errors="replace").splitlines():
        short, date, author, email, committer, committer_email, subject = record.split("\x01", 1)[1].split("\x02")[1:]
        if (author, email) != (MASK_NAME, MASK_EMAIL):
            problems.append(f"[identity] {short} {date} {subject}: author is not the required one")
        if (committer, committer_email) != (MASK_NAME, MASK_EMAIL):
            problems.append(f"[identity] {short} {date} {subject}: committer is not the required one")
    return problems


def tree_blobs(rev: str) -> list[tuple[str, str]]:
    entries = []
    for item in git("ls-tree", "-r", "-z", rev).split(b"\0"):
        if item:
            meta, path = item.split(b"\t", 1)
            _mode, kind, blob = meta.split()
            if kind == b"blob":
                entries.append((blob.decode(), path.decode("utf-8")))
    return entries


def changed_paths(commits: list[str]) -> set[str]:
    """Paths the commits add or change (decode errors are tolerated for exotic names)."""
    if not commits:
        return set()
    # The trailing newline matters: without it Git drops the last record.
    raw = git("diff-tree", "--stdin", "-r", "--root", "--name-only", "--no-commit-id", "-z",
              data=("\n".join(commits) + "\n").encode())
    return {name.decode("utf-8", errors="replace") for name in raw.split(b"\0") if name}


def blobs_at(rev: str, paths: set[str]) -> list[tuple[str, str]]:
    """Blobs of the tree at rev restricted to paths: what a publish would actually carry."""
    return [(blob, path) for blob, path in tree_blobs(rev) if path in paths]


def parse_updates(text: str) -> list[tuple[str, str, str]] | None:
    """(local sha, remote ref, remote sha) for every record Git hands to the pre-push hook.

    Records are newline- or NUL-separated; a deletion reads "(delete) <zero sha> <ref> <sha>".
    None means a record could not be understood.
    """
    updates: list[tuple[str, str, str]] = []
    for record in re.split(r"[\0\n]+", text):
        if not record.strip():
            continue
        fields = record.split()
        if fields[:1] == ["(delete)"] and len(fields) == 4:
            local, remote_ref, remote_before = ZERO, fields[2], fields[3]
        elif len(fields) == 4:
            local, remote_ref, remote_before = fields[1], fields[2], fields[3]
        else:
            return None
        updates.append((local, remote_ref, remote_before))
    return updates


def is_public_target(remote: str, url: str) -> bool:
    return remote == "github" or PUBLIC_REPOSITORY in url.lower()


def run_hook(remote: str, url: str) -> int:
    if not is_public_target(remote, url):
        return 0  # not the public mirror; pushes to other remotes are not guarded here
    updates = parse_updates(sys.stdin.read())
    if updates is None:
        print("FAIL [ref] the list of ref updates from Git could not be read")
        return 1
    problems: list[str] = []
    commits_checked = scanned = skipped = 0
    checked: set[str] = set()
    for local, remote_ref, _remote_before in updates:
        if remote_ref != PUBLIC_BRANCH:
            problems.append(f"[ref] {remote_ref}: the public mirror has only {PUBLIC_BRANCH}")
            continue
        if local == ZERO:
            problems.append(f"[ref] {remote_ref}: the public main is not deleted from here")
            continue
        if local in checked:
            continue
        checked.add(local)
        commits = commits_not_on_remote(local, remote)
        commits_checked += len(commits)
        problems += identity_problems(commits)
        found, scanned, skipped = scan(read_blobs(tree_blobs(local)))
        problems += found
    return report(problems, commits_checked, scanned, skipped)


def report(problems: list[str], commits: int, scanned: int, skipped: int) -> int:
    for item in dict.fromkeys(problems):
        print(f"FAIL {item}")
    unique = len(set(problems))
    if problems:
        print(f"publish_check: FAILED — {unique} problem(s) in {commits} commit(s), {scanned} file(s) scanned")
        return 1
    print(f"publish_check: OK — {commits} commit(s), {scanned} file(s) scanned, {skipped} binary skipped")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tree", metavar="REV", help="scan every file of this tree")
    parser.add_argument("--range", metavar="A..B", dest="commit_range",
                        help="check these commits and scan the files they add or change")
    parser.add_argument("--hook", nargs=2, metavar=("REMOTE", "URL"))
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        if args.hook:
            return run_hook(*args.hook)
        if args.tree:
            found, scanned, skipped = scan(read_blobs(tree_blobs(args.tree)))
            return report(found, 0, scanned, skipped)
        if args.commit_range:
            commits = git("rev-list", "--reverse", args.commit_range).decode().split()
            end = args.commit_range.split("..", 1)[1] or "HEAD"
            problems = identity_problems(commits)
            found, scanned, skipped = scan(read_blobs(blobs_at(end, changed_paths(commits))))
            return report(problems + found, len(commits), scanned, skipped)
    except (RuntimeError, ValueError) as exc:
        print(f"publish_check: could not check — {exc}")
        return 2
    parser.print_usage()
    return 2


if __name__ == "__main__":
    sys.exit(main())
