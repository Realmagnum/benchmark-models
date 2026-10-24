"""Validate the compact AI catalog; deep runtime inventory checks are opt-in."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def inside(base: Path, relative: str) -> Path:
    candidate = (base / relative).resolve()
    try:
        candidate.relative_to(base.resolve())
    except ValueError as exc:
        raise ValueError(f"Path escapes its declared root: {relative}") from exc
    return candidate


def expected_index(value: object) -> str:
    return str(value or "").removeprefix("0x").casefold()[-16:]


def check_file(path: Path, expected_bytes: object, expected_file_id: object, failures: list[str]) -> bool:
    try:
        stat = path.stat()
    except OSError:
        failures.append(f"missing/unreadable: {path}")
        return False
    if expected_bytes is not None and stat.st_size != int(expected_bytes):
        failures.append(f"size mismatch: {path} (expected {expected_bytes}, got {stat.st_size})")
    wanted = expected_index(expected_file_id)
    if wanted and f"{stat.st_ino:016x}".casefold() != wanted:
        failures.append(f"file identity mismatch: {path}")
    return True


def load_catalog() -> dict:
    return yaml.safe_load((ROOT / "catalog_models.yaml").read_text(encoding="utf-8-sig"))


def validate(data: dict, runtime_id: str | None, deep: bool) -> dict:
    failures: list[str] = []
    checked_models = checked_keys = checked_runtime_files = 0
    ai_root = Path(data["roots"]["ai"]).resolve()
    runtimes_root = Path(data["roots"]["runtimes"]).resolve()
    bundles = data.get("runtimes", [])
    by_id = {item["id"]: item for item in bundles}
    if runtime_id and runtime_id not in by_id:
        failures.append(f"unknown runtime bundle: {runtime_id}")

    # A targeted runtime check intentionally avoids scanning unrelated model artifacts.
    if runtime_id is None:
        ids: set[str] = set()
        paths: set[str] = set()
        for artifact in data.get("artifacts", []):
            artifact_id = str(artifact.get("id", ""))
            relative = str(artifact.get("path", ""))
            if artifact_id in ids:
                failures.append(f"duplicate artifact id: {artifact_id}")
            ids.add(artifact_id)
            if relative.casefold() in paths:
                failures.append(f"duplicate artifact path: {relative}")
            paths.add(relative.casefold())
            try:
                target = inside(ai_root, relative)
                check_file(target, artifact.get("bytes"), artifact.get("file_id"), failures)
            except (ValueError, OSError) as exc:
                failures.append(f"invalid artifact path {relative}: {exc}")
            checked_models += 1

    selected_bundles = [by_id[runtime_id]] if runtime_id in by_id else ([] if runtime_id else bundles)
    runtime_ids: set[str] = set()
    for bundle in selected_bundles:
        bundle_name = str(bundle.get("id", ""))
        relative_root = str(bundle.get("path", ""))
        if bundle_name in runtime_ids:
            failures.append(f"duplicate runtime id: {bundle_name}")
        runtime_ids.add(bundle_name)
        try:
            bundle_root = inside(runtimes_root, relative_root)
            if not bundle_root.is_dir():
                failures.append(f"runtime root missing: {bundle_root}")
                continue
        except (ValueError, OSError) as exc:
            failures.append(f"invalid runtime root {relative_root}: {exc}")
            continue
        key_paths: set[str] = set()
        for key in bundle.get("key_files", []):
            relative = str(key.get("path", ""))
            if relative.casefold() in key_paths:
                failures.append(f"duplicate key file in {bundle_name}: {relative}")
            key_paths.add(relative.casefold())
            try:
                target = inside(bundle_root, relative)
                check_file(target, key.get("bytes"), key.get("file_index"), failures)
            except (ValueError, OSError) as exc:
                failures.append(f"invalid key file {bundle_name}/{relative}: {exc}")
            checked_keys += 1

    if deep:
        manifest_path = Path(data.get("runtime_manifest", r"D:\AI\manifests\runtime-inventory.json"))
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            manifest_root = Path(manifest["root"]).resolve()
            if manifest_root != runtimes_root:
                failures.append(f"runtime inventory root mismatch: {manifest_root} != {runtimes_root}")
            allowed = {str(b["path"]).casefold() for b in selected_bundles}
            for item in manifest.get("files", []):
                relative = str(item.get("path", ""))
                bundle_prefix = relative.split("\\", 1)[0].casefold()
                if runtime_id and bundle_prefix not in allowed:
                    continue
                try:
                    target = inside(manifest_root, relative)
                    check_file(target, item.get("bytes"), item.get("file_index"), failures)
                except (ValueError, OSError) as exc:
                    failures.append(f"invalid runtime inventory path {relative}: {exc}")
                checked_runtime_files += 1
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            failures.append(f"cannot read deep runtime inventory: {exc}")

    return {"artifacts": checked_models, "runtime_bundles": len(selected_bundles),
            "runtime_key_files": checked_keys, "runtime_files_deep": checked_runtime_files,
            "mode": "deep" if deep else (f"runtime:{runtime_id}" if runtime_id else "quick"),
            "failures": failures, "passed": not failures}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", help="validate only this runtime bundle ID")
    parser.add_argument("--deep", action="store_true",
                        help="also validate every file recorded in D:\\AI\\manifests\\runtime-inventory.json")
    args = parser.parse_args()
    started = time.perf_counter()
    try:
        result = validate(load_catalog(), args.runtime, args.deep)
    except Exception as exc:  # Surface malformed catalog/schema as a concise failed result.
        result = {"artifacts": 0, "runtime_bundles": 0, "runtime_key_files": 0,
                  "runtime_files_deep": 0, "mode": "deep" if args.deep else "quick",
                  "failures": [f"catalog validation error: {type(exc).__name__}: {exc}"], "passed": False}
    result["elapsed_seconds"] = round(time.perf_counter() - started, 3)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
