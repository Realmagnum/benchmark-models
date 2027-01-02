"""State of the working copy in one command; run it at both ends of a session.

  python scripts/repo_check.py          report only
  python scripts/repo_check.py --pre    before work: nothing interrupted, tree clean, not behind
  python scripts/repo_check.py --post   before leaving: all committed and pushed, links, size,
                                        author of the unpushed commits
  python scripts/repo_check.py --ci     what must hold in a fresh clone: links, size, raw
                                        artifacts, YAML, and the tree must pass publish_check
Exit status 1 when a check of the selected mode fails.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_links  # noqa: E402  (sibling scripts, not a package)
import publish_check  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_ROOT = Path(r"D:\AI\evidence\benchmark-models")
SIZE_LIMIT = 25 * 1024 * 1024
RAW_ARTIFACT = re.compile(r"^(scripts/[^/]+\.(log|json|jsonl)|downloads/[^/]+\.log)$")
YAML_FILES = ("catalog_models.yaml", "templates/experiment-manifest.yaml")
INTERRUPTED = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")


def git(*args: str, check: bool = True) -> str:
    return publish_check.git(*args, check=check).decode("utf-8", errors="replace")


def branch_state() -> dict:
    state = {"head": "(detached)", "upstream": "", "ahead": 0, "behind": 0, "modified": [], "untracked": []}
    records = publish_check.git("status", "--porcelain=v2", "--branch", "-z").split(b"\0")
    for raw in records:
        line = raw.decode("utf-8", errors="replace")
        if line.startswith("# branch.head "):
            state["head"] = line[len("# branch.head "):]
        elif line.startswith("# branch.upstream "):
            state["upstream"] = line[len("# branch.upstream "):]
        elif line.startswith("# branch.ab "):
            ahead, behind = line[len("# branch.ab "):].split()
            state["ahead"], state["behind"] = int(ahead[1:]), int(behind[1:])
        elif line.startswith("? "):
            state["untracked"].append(line[2:])
        elif line[:2] in ("1 ", "2 ", "u "):
            state["modified"].append(line.rsplit(" ", 1)[-1])
    return state


def interrupted() -> list[str]:
    found = []
    for name in INTERRUPTED:
        path = Path(git("rev-parse", "--git-path", name).strip())
        if (path if path.is_absolute() else ROOT / path).exists():
            found.append(name)
    return found


def oversized() -> list[str]:
    found = []
    for item in publish_check.git("ls-tree", "-r", "-l", "-z", "HEAD").split(b"\0"):
        if not item:
            continue
        meta, path = item.split(b"\t", 1)
        size = meta.split()[-1]
        if size.isdigit() and int(size) > SIZE_LIMIT:
            found.append(f"{path.decode('utf-8', 'replace')} ({int(size)} bytes)")
    return found


def tracked_raw_artifacts() -> list[str]:
    return [name for name in git("ls-files").splitlines() if RAW_ARTIFACT.match(name)]


def _strict_yaml() -> tuple:
    """Return (yaml, loader): the safe loader, but duplicate mapping keys are an error."""
    import yaml

    class StrictLoader(yaml.SafeLoader):
        pass

    def mapping(loader: yaml.SafeLoader, node: yaml.Node, deep: bool = False) -> dict:
        result: dict = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            if key in result:
                raise yaml.MLError(f"duplicate key {key!r} (line {key_node.start_mark.line + 1})")
            result[key] = loader.construct_object(value_node, deep=deep)
        return result

    StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    return yaml, StrictLoader


def yaml_problems() -> list[str]:
    try:
        yaml, loader = _strict_yaml()
    except ImportError:
        return ["pyyaml is not installed"]
    problems = []
    files = [ROOT / name for name in YAML_FILES] + sorted((ROOT / "experiments").glob("*/manifest*.yaml"))
    for path in files:
        try:
            yaml.load(path.read_text(encoding="utf-8-sig"), Loader=loader)
        except (OSError, yaml.YAMLError) as exc:
            problems.append(f"{path.relative_to(ROOT).as_posix()}: {str(exc).splitlines()[0]}")
    return problems


def hooks_launcher() -> Path:
    """The pre-push launcher written by install_hooks.py into the repository's own hooks directory.
    Not `rev-parse --git-path hooks`: that follows core.hooksPath."""
    common = Path(git("rev-parse", "--git-common-dir").strip())
    return (common if common.is_absolute() else ROOT / common) / "hooks" / "pre-push"


def hooks_installed() -> bool:
    """True when the launcher is there: it keeps the hooks active on every branch."""
    try:
        return "install_hooks.py" in hooks_launcher().read_text(encoding="utf-8")
    except OSError:
        return False


def experiments_without_evidence() -> list[str]:
    if not EVIDENCE_ROOT.is_dir():
        return []  # not on the rig: evidence lives outside the repository
    return sorted(entry.name for entry in (ROOT / "experiments").iterdir()
                  if entry.is_dir() and not (EVIDENCE_ROOT / entry.name).is_dir())


def branches() -> tuple[list[str], list[str]]:
    """Return (local branches merged into main, local branches sharing no history with main)."""
    merged = [line for line in git("branch", "--merged", "main", "--format=%(refname:short)").splitlines()
              if line and line != "main"]
    unrelated = [name for name in git("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()
                 if name != "main" and not git("merge-base", "main", name, check=False).strip()]
    return merged, unrelated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pre", action="store_true", help="checks before starting work")
    group.add_argument("--post", action="store_true", help="checks before leaving")
    group.add_argument("--ci", action="store_true", help="checks that hold in a fresh clone")
    parser.add_argument("--no-fetch", action="store_true",
                        help="--pre: compare with the refs known locally instead of fetching origin")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")
    mode = "pre" if args.pre else "post" if args.post else "ci" if args.ci else "report"

    if mode == "pre" and not args.no_fetch:
        fetched = subprocess.run(["git", "fetch", "--quiet", "origin"], cwd=ROOT).returncode == 0
    state = branch_state()
    rows: list[tuple[str, str, str]] = []

    def add(failed: bool, name: str, bad: str, good: str) -> None:
        rows.append(("FAIL" if failed else " OK ", name, bad if failed else good))

    add(bool(state["modified"] or state["untracked"]), "tree",
        f"{len(state['modified'])} modified, {len(state['untracked'])} untracked: "
        + ", ".join((state["modified"] + state["untracked"])[:5]), "clean")
    found = interrupted()
    add(bool(found), "operation", "interrupted: " + ", ".join(found), "none interrupted")
    broken, checked, external = check_links.check()
    add(bool(broken), "links", "; ".join(broken[:5]), f"{checked} relative links, {external} leave the root")
    add(False, "evidence", "", "every experiment has a directory under the evidence root"
        if not experiments_without_evidence() else "no evidence directory for: "
        + ", ".join(experiments_without_evidence()))
    if mode != "ci":
        add(not hooks_installed(), "hooks", "launcher not installed: python scripts/install_hooks.py",
            "installed; the hooks run on every branch")

    if mode in ("pre", "post"):
        if mode == "pre" and not args.no_fetch:
            add(False, "fetch", "", "origin fetched" if fetched else "origin not reached; comparing with known refs")
        behind = state["behind"] if state["head"] == "main" else int(
            git("rev-list", "--count", "main..origin/main", check=False).strip() or 0)
        add(behind > 0, "main", f"local main is {behind} commit(s) behind origin/main: fast-forward it",
            "not behind origin/main")
        add(bool(state["behind"]) and state["head"] != "main", "upstream",
            f"{state['behind']} commit(s) behind {state['upstream']}", f"upstream {state['upstream'] or 'none'}")
    if mode == "post":
        add(state["ahead"] > 0 or not state["upstream"], "pushed",
            f"{state['ahead']} commit(s) not on {state['upstream'] or 'any upstream'}", "nothing left to push")
        problems = publish_check.identity_problems(publish_check.commits_not_on_remote("HEAD", "origin"))
        add(bool(problems), "identity", "; ".join(problems[:3]),
            "author and committer of the unpushed commits are as required")
    if mode in ("post", "ci"):
        big = oversized()
        add(bool(big), "size", "; ".join(big[:5]), f"no tracked file above {SIZE_LIMIT // (1024 * 1024)} MiB")
        raw = tracked_raw_artifacts()
        add(bool(raw), "raw-artifacts", f"{len(raw)} tracked: " + ", ".join(raw[:5]),
            "no raw log or result file is tracked")
    if mode == "ci":
        problems = yaml_problems()
        add(bool(problems), "yaml", "; ".join(problems[:5]), "catalog and experiment manifests parse")
        problems, scanned, _ = publish_check.scan(publish_check.read_blobs(publish_check.tree_blobs("HEAD")))
        add(bool(problems), "publish", "; ".join(problems[:3]),
            f"the tree passes publish_check ({scanned} files scanned)")

    if mode == "report":
        merged, unrelated = branches()
        rows.append(("INFO", "branches", f"merged into main, can be deleted: {', '.join(merged) or 'none'}"))
        rows.append(("INFO", "unrelated", f"no shared history with main: {', '.join(unrelated) or 'none'}"))
    rows.insert(0, ("INFO", "branch", f"{state['head']}, upstream {state['upstream'] or 'none'}, "
                    f"ahead {state['ahead']}, behind {state['behind']}"))

    for status, name, detail in rows:
        print(f"[{status}] {name}: {detail}")
    failed = sum(1 for status, _, _ in rows if status == "FAIL")
    print(f"repo_check --{mode}: {'FAILED' if failed else 'OK'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
