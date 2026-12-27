"""Is a branch safe to delete: does it hold anything that main does not have?

Run it before deleting a branch that Git cannot call merged (no shared history, or history
that was rewritten), and keep a bundle of the branch outside the repository all the same.
It was written for the ten pre-masking branches removed on 2026-12-26.

The history rewrite kept every commit's author timestamp, so an old commit has a counterpart
("twin") in main's history when a commit there carries the same timestamp. Per branch:

1. Commits with a twin: the two trees are compared. Files that differ must differ only at
   the masked positions (path, home directory, host, address); files present on one side
   only are listed. A difference beyond that is described token by token.
2. Commits without a twin never reached main as commits. Only what such a commit changed
   itself is its own work; for every file it touched the new content is looked up in
   main's history and, failing that, compared line by line with the file in main.

The original values are never printed; only counts, paths, the mask-side tokens and the
length and character class of a differing original token.

usage: python scripts/verify_branches.py <repo> <base-ref> <branch>...
example: python scripts/verify_branches.py . main agent/c4-reap20
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

MASK_TOKENS = ("realmagnum@gmail.com", "git.example.invalid", "router.example.invalid",
               "100.64.0.0", "Realmagnum", "realmagnum")
WILD = r"[^ \t]*"
CAP = 60


class Repo:
    def __init__(self, path: Path):
        self.path = str(path)

    def git(self, *args: str) -> bytes:
        return subprocess.run(["git", "-C", self.path, *args], capture_output=True, check=True).stdout

    def text(self, *args: str) -> str:
        return self.git(*args).decode("utf-8", errors="replace")

    def origin_host(self) -> str:
        url = subprocess.run(["git", "-C", self.path, "remote", "get-url", "origin"],
                             capture_output=True).stdout.decode(errors="replace").strip()
        host = re.sub(r"^[a-z]+://", "", url)
        host = re.sub(r"^[^@/]+@", "", host)
        host = re.sub(r"[:/].*$", "", host, flags=re.S)
        return host if re.fullmatch(r"[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", host) else ""

    def blobs_in_history(self, rev: str) -> set[str]:
        names = [line.split(" ", 1)[0] for line in self.text("rev-list", "--objects", rev).splitlines() if line]
        out = subprocess.run(["git", "-C", self.path, "cat-file", "--batch-check=%(objecttype) %(objectname)"],
                             input=("\n".join(names) + "\n").encode(), capture_output=True, check=True).stdout.decode()
        return {line.split()[1] for line in out.splitlines() if line.startswith("blob ")}

    @lru_cache(maxsize=None)
    def tree(self, rev: str) -> dict:
        blobs = {}
        for item in self.git("ls-tree", "-r", "-z", rev).split(b"\0"):
            if item:
                meta, path = item.split(b"\t", 1)
                mode, kind, sha = meta.decode().split()
                if kind == "blob":
                    blobs[path.decode("utf-8", "replace")] = sha
        return blobs

    @lru_cache(maxsize=None)
    def diff_names(self, a: str, b: str) -> tuple:
        return tuple(n for n in self.git("diff", "--name-only", "-z", a, b).decode("utf-8", "replace").split("\0") if n)

    @lru_cache(maxsize=None)
    def blob(self, sha: str) -> bytes:
        return self.git("cat-file", "blob", sha)

    def last_version(self, base: str, path: str) -> str:
        """Last commit in base that added or changed the path."""
        return self.text("log", "--format=%H", "--diff-filter=AM", "-n1", base, "--", path).strip()

    def parents(self, sha: str) -> list[str]:
        return self.text("rev-list", "--parents", "-n1", sha).split()[1:]


@lru_cache(maxsize=None)
def mask_pattern(line: str) -> str:
    pattern = re.escape(line)
    for token in MASK_TOKENS:
        pattern = pattern.replace(re.escape(token), WILD)
    return pattern


def is_binary(data: bytes) -> bool:
    return b"\0" in data[:8000]


def line_diff(old: bytes, new: bytes):
    """Return (removed, added) line multisets, or (None, None) for binary data."""
    if is_binary(old) or is_binary(new):
        return None, None
    old_lines = Counter(old.decode("utf-8", errors="replace").splitlines())
    new_lines = Counter(new.decode("utf-8", errors="replace").splitlines())
    return old_lines - new_lines, new_lines - old_lines


def mask_match(removed: Counter, added: Counter):
    """Pair the lines: every removed line must be an added line with other values at the masked
    positions. Return the lines that cannot be paired this way."""
    if not any(token in line for line in added for token in MASK_TOKENS):
        return list(removed.elements()), list(added.elements())
    remaining, representative, buckets = Counter(), {}, {}
    for line in added.elements():
        pattern = mask_pattern(line)
        remaining[pattern] += 1
        representative.setdefault(pattern, line)
        buckets.setdefault(len(line.split()), []).append(pattern)
    unexplained = []
    for line in removed.elements():
        hit = next((p for p in buckets.get(len(line.split()), ()) if remaining[p] and re.fullmatch(p, line)), None)
        if hit:
            remaining[hit] -= 1
        else:
            unexplained.append(line)
    unmatched = [representative[p] for p, left in remaining.items() for _ in range(left)]
    if unexplained and 1 < len(unmatched) <= 200:  # a line the rewrite wrapped onto two
        still = []
        for line in unexplained:
            hit = None
            for i in range(len(unmatched) - 1):
                for separator in ("", " "):
                    if re.fullmatch(mask_pattern(unmatched[i] + separator + unmatched[i + 1]), line):
                        hit = {i, i + 1}
                        break
                if hit:
                    break
            if hit:
                unmatched = [text for index, text in enumerate(unmatched) if index not in hit]
            else:
                still.append(line)
        unexplained, unmatched = still, unmatched
    return unexplained, unmatched


def token_class(token: str) -> str:
    if token.isdigit():
        return f"<{len(token)} digits>"
    if re.fullmatch(r"[A-Za-z]+", token):
        return f"<{len(token)} letters>"
    if re.fullmatch(r"[A-Za-z0-9_\-]+", token):
        return f"<{len(token)} [A-Za-z0-9_-]>"
    return f"<{len(token)} chars>"


def describe(old_line: str, new_line: str) -> str:
    """The main-side line as it is (redacted by the caller); the original tokens by class only."""
    old_tokens, new_tokens = old_line.split(), new_line.split()
    shown = []
    for index, token in enumerate(old_tokens):
        if token in new_tokens:
            shown.append(token)
        elif len(old_tokens) == len(new_tokens):
            shown.append(f"{token_class(token)}→{new_tokens[index]}")
        else:
            shown.append(token_class(token))
    return " ".join(shown) + "   ||   " + new_line


def closest(line: str, candidates: list[str]):
    tokens = Counter(line.split())
    return max(candidates, key=lambda c: sum((tokens & Counter(c.split())).values()), default=None)


def invisible_diff(old_line: str, new_line: str) -> str:
    """Why two lines that read the same are not equal: code points of the differing characters."""
    marks = "".join(chr(code) for code in (0xFEFF, 0x200B, 0x200C, 0x200D, 0x00A0, 0x3000))
    if old_line.strip().strip(marks) != new_line.strip().strip(marks):
        return ""
    out = []
    for index, (a, b) in enumerate(zip(old_line + "\n", new_line + "\n")):
        if a != b:
            out.append(f"at {index}: U+{ord(a):04X} vs U+{ord(b):04X}")
        if len(out) == 4:
            break
    return "same text, differing characters: " + "; ".join(out) if out else ""


def lines(data: bytes) -> Counter:
    return Counter(data.decode("utf-8", errors="replace").splitlines())


def survival(repo: Repo, parent_blob: str, blob: str, reference_blob: str):
    """Of the lines a commit added to a file: how many are in main's version of it. Returns
    (added, exact, modulo masking, missing)."""
    parent, mine, main = (lines(repo.blob(sha)) for sha in (parent_blob, blob, reference_blob))
    added = list((mine - parent).elements())
    exact = [line for line in added if line in main]
    patterns = {}
    for line in (main - mine).elements():
        if any(token in line for token in MASK_TOKENS):
            patterns.setdefault(len(line.split()), set()).add(mask_pattern(line))
    modulo = [line for line in added if line not in main
              and any(re.fullmatch(p, line) for p in patterns.get(len(line.split()), ()))]
    missing = [line for line in added if line not in main and line not in modulo]
    return len(added), len(exact), len(modulo), missing


def reference_of(repo: Repo, path: str, base: str, base_tree: dict):
    """The file in main to compare with: at the tip, else the last version main had."""
    if path in base_tree:
        return base_tree[path], "main"
    last = repo.last_version(base, path)
    blob = repo.tree(last).get(path) if last else None
    return (blob, f"main as of {last[:10]}") if blob else (None, "nothing")


def content_status(repo: Repo, blob: str, path: str, base: str, base_tree: dict, history: set[str]) -> tuple[str, str]:
    """How the content of one file version relates to main. Returns (kind, detail)."""
    if blob in history:
        return "exact", "this content is in the history of main"
    reference, where = reference_of(repo, path, base, base_tree)
    if reference is None:
        return "absent", f"no file at this path has ever been in main; {len(repo.blob(blob))} bytes"
    removed, added = line_diff(repo.blob(blob), repo.blob(reference))
    if removed is None:
        return "binary", f"binary, {len(repo.blob(blob))} vs {len(repo.blob(reference))} bytes vs {where}"
    if not removed and not added:
        return "exact", f"same lines as {where}"
    unexplained, unmatched = mask_match(removed, added)
    if not unexplained and not unmatched:
        return "mask-only", f"differs from {where} only at the masked values ({sum(removed.values())} line(s))"
    detail = [f"vs {where}: removed={sum(removed.values())} added={sum(added.values())} "
              f"not explained by masking: removed={len(unexplained)} added={len(unmatched)}"]
    for old_line in unexplained[:4]:
        near = closest(old_line, unmatched) or ""
        detail.append("      old: " + describe(old_line, near))
        if invisible_diff(old_line, near):
            detail.append("      " + invisible_diff(old_line, near))
    for line in unmatched[:4]:
        detail.append("      new: " + line)
    return "DIFFERS", "\n".join(detail)


def main() -> None:
    repo = Repo(Path(sys.argv[1]))
    base = sys.argv[2]
    host = repo.origin_host()

    def redact(text: str) -> str:
        if host:
            text = text.replace(host, "<host>")
        text = re.sub(r"(?i)Users[\\/]+[^\\/\s\"'`]+", "Users/<redacted>", text)
        text = re.sub(r"/home/[^/\s\"'`]+", "/home/<redacted>", text)
        text = re.sub(r"(?<![\d.])(\d{1,3}\.){3}\d{1,3}(?![\d.])", "<ip>", text)
        return text

    history = repo.blobs_in_history(base)
    base_commits: dict[str, list[str]] = {}
    for line in repo.text("log", "--format=%at %H", base).splitlines():
        stamp, sha = line.split()
        base_commits.setdefault(stamp, []).append(sha)
    base_tree = repo.tree(base)
    print(f"{base}: {sum(len(v) for v in base_commits.values())} commits, {len(history)} distinct blobs "
          f"in its history, {len(base_tree)} files at the tip")

    for branch in sys.argv[3:]:
        commits = repo.text("rev-list", branch).splitlines()
        stamps = {sha: stamp for stamp, sha in (line.split() for line in repo.text("log", "--format=%at %H", branch).splitlines())}
        twins, orphans = {}, []
        for sha in commits:
            candidates = base_commits.get(stamps[sha], [])
            if not candidates:
                orphans.append(sha)
                continue
            best = None
            for candidate in candidates:
                names = repo.diff_names(sha, candidate)
                if best is None or len(names) < len(best[1]):
                    best = (candidate, names)
            twins[sha] = best
        print(f"\n== {branch}: {len(commits)} commits; {len(twins)} have a counterpart in {base}, "
              f"{len(orphans)} do not")

        # 1. commits with a counterpart
        side_only: Counter = Counter()
        non_mask: dict[str, list] = {}
        differing = mask_only = 0
        for sha, (twin, names) in twins.items():
            old_tree, new_tree = repo.tree(sha), repo.tree(twin)
            for path in names:
                differing += 1
                old_blob, new_blob = old_tree.get(path), new_tree.get(path)
                if old_blob is None:
                    side_only["only in main's history: " + path] += 1
                elif new_blob is None:
                    side_only["only on the branch: " + path] += 1
                else:
                    removed, added = line_diff(repo.blob(old_blob), repo.blob(new_blob))
                    if removed is None:
                        non_mask.setdefault(path, []).append((sha, twin, ["binary differs"], []))
                        continue
                    unexplained, unmatched = mask_match(removed, added)
                    if unexplained or unmatched:
                        non_mask.setdefault(path, []).append((sha, twin, unexplained, unmatched))
                    else:
                        mask_only += 1
        print(f"   compared with their counterparts: {differing} differing files, {mask_only} only at the masked "
              f"values, {len(non_mask)} beyond them, {len(side_only)} on one side only")
        for path, pairs in non_mask.items():
            print(f"   BEYOND MASKING {path}: {len(pairs)} commit pair(s)")
            for sha, twin, unexplained, unmatched in pairs[:3]:
                print(f"      {sha[:10]} vs {twin[:10]} ({repo.text('log', '-1', '--format=%ad', '--date=short', sha).strip()}): "
                      f"removed={len(unexplained)} added={len(unmatched)}")
                for old_line in unexplained[:4]:
                    near = closest(old_line, unmatched) or ""
                    print("         old: " + redact(describe(old_line, near)))
                    if invisible_diff(old_line, near):
                        print("         " + invisible_diff(old_line, near))
                for line in unmatched[:4]:
                    print("         new: " + redact(line))
        for key, count in side_only.most_common(CAP):
            print(f"   {count:>4}x {key}")

        # 2. commits without a counterpart
        for sha in orphans:
            parents = repo.parents(sha)
            old_tree = repo.tree(parents[0]) if parents else {}
            new_tree = repo.tree(sha)
            changed = sorted(p for p in set(old_tree) | set(new_tree) if old_tree.get(p) != new_tree.get(p))
            print(f"   no counterpart: {repo.text('log', '-1', '--format=%h %ad %s', '--date=short', sha).strip()}"
                  f"  ({'root' if not parents else 'parent ' + parents[0][:10]}, {len(changed)} file(s) changed)")
            kinds = Counter()
            for path in changed:
                blob = new_tree.get(path)
                if blob is None:
                    kind = "still in main" if path in base_tree else "absent from main"
                    detail = "deleted on the branch"
                else:
                    kind, detail = content_status(repo, blob, path, base, base_tree, history)
                    if kind == "DIFFERS" and not detail.startswith("binary"):
                        reference, where = reference_of(repo, path, base, base_tree)
                        added, exact, modulo, missing = survival(
                            repo, old_tree.get(path, ""), blob, reference) if path in old_tree else (0, 0, 0, [])
                        detail = (f"lines the commit added to the file: {added}; in {where} exactly {exact}, "
                                  f"modulo masking {modulo}, missing {len(missing)}\n" + detail)
                        for line in missing[:3]:
                            detail += "\n      missing: " + describe(line, closest(line, list(lines(repo.blob(reference)))) or "")
                kinds[kind] += 1
                line = f"      {path}: {kind}"
                if kind in ("DIFFERS", "absent", "binary") or detail.startswith("binary"):
                    line += f" — {redact(detail)}"
                print(line)
            print(f"      changed files by status: {dict(kinds)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    main()
