"""Publish the tree of main to the public mirror as one snapshot commit.

The public repository has its own history: each public commit is a snapshot of the private main
tree with the required author. This command makes the next one without switching branches or
touching the working tree:

  1. refuses when the working tree is not clean, github cannot be reached, or the local
     github-public is not exactly on github/main;
  2. refuses when the identity about to be written is not the required one, or the tree of
     main does not pass publish_check;
  3. commits the tree of main on top of github/main, moves github-public to that commit and
     pushes it to the public main. The push is never forced; the pre-push hook repeats the
     checks on the commit and on the whole tree.

Run it only on an explicit request.
Exit status: 0 published (or already current), 1 refused, 2 could not run.
"""
from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_check  # noqa: E402  (sibling script, not a package)

PUBLIC_LOCAL_BRANCH = "github-public"


def rev(spec: str, check: bool = True) -> str:
    return publish_check.git("rev-parse", "--verify", "-q", spec, check=check).decode().strip()


def git_succeeds(*args: str) -> bool:
    return subprocess.run(["git", "-C", str(publish_check.ROOT), *args], capture_output=True).returncode == 0


def files_differing(old_tree: str, new_tree: str) -> int:
    out = publish_check.git("diff", "--name-only", "-z", old_tree, new_tree)
    return len([name for name in out.split(b"\0") if name])


def refused(problems: list[str]) -> int:
    for item in dict.fromkeys(problems):
        print(f"FAIL {item}")
    print(f"publish: refused — {len(set(problems))} problem(s)")
    return 1


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        problems: list[str] = []
        if publish_check.git("status", "--porcelain").strip():
            problems.append("the working tree is not clean")
        required = f"{publish_check.MASK_NAME} <{publish_check.MASK_EMAIL}> "
        if not publish_check.git("var", "GIT_AUTHOR_IDENT").decode(errors="replace").startswith(required):
            problems.append("the next commit would not be written as "
                            f"{publish_check.MASK_NAME} <{publish_check.MASK_EMAIL}> (user.name, user.email)")
        if not git_succeeds("fetch", "--quiet", "github"):
            problems.append("github could not be reached")
        if problems:
            return refused(problems)

        remote = rev("github/main")
        local = rev(PUBLIC_LOCAL_BRANCH, check=False)
        tree = rev("main^{tree}")
        if tree == rev("github/main^{tree}"):
            print("nothing to publish: the public main already has the tree of main")
            return 0
        problems += publish_check.scan(publish_check.read_blobs(publish_check.tree_blobs(tree)))[0]
        if local and local != remote:
            problems.append(f"{PUBLIC_LOCAL_BRANCH} is not on github/main (local {local[:10]}, remote {remote[:10]})")
        if problems:
            return refused(problems)

        changed = files_differing(rev("github/main^{tree}"), tree)
        subject = f"publish: snapshot of main {rev('main')[:10]} ({date.today().isoformat()})"
        commit = publish_check.git("commit-tree", tree, "-p", remote, "-m", subject,
                                   "-m", f"{changed} file(s) differ from the previous public tree.").decode().strip()
        if local:
            publish_check.git("update-ref", "refs/heads/" + PUBLIC_LOCAL_BRANCH, commit, remote)
        else:
            publish_check.git("branch", PUBLIC_LOCAL_BRANCH, commit)
        print(f"snapshot {commit[:10]}: {changed} file(s) differ from the previous public tree")
        return subprocess.run(["git", "-C", str(publish_check.ROOT), "push", "github",
                               f"{PUBLIC_LOCAL_BRANCH}:refs/heads/main"]).returncode
    except (RuntimeError, ValueError) as exc:
        print(f"publish: could not run — {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
