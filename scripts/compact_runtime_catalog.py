"""Move file-level runtime inventory out of catalog_models.yaml.

Initial run compacts runtime artifact rows already present in the catalog.
Use --refresh-inventory only for an explicit full walk of runtime roots.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
AI = Path(r"D:\AI")
MANIFEST = AI / "manifests" / "runtime-inventory.json"
KEY_NAMES = {
    "llama-server.exe", "llama-server-impl.dll", "ggml.dll", "ggml-base.dll",
    "ggml-cuda.dll", "ggml-cpu.dll", "strata.exe", "infer-serve.exe",
    "infer.exe", "ninfer-serve.exe", "ninfer.exe", "python.exe",
    "python312.dll", "python311.dll",
}


def normalize_runtime_path(value: str) -> str:
    value = value.replace("/", "\\")
    stale = "runtimes\\benchmark-models\\"
    if value.casefold().startswith(stale.casefold()):
        value = "runtimes\\" + value[len(stale):]
    if not value.casefold().startswith("runtimes\\"):
        raise ValueError(f"Runtime path is outside D:\\AI\\runtimes: {value}")
    return value


def file_index(path: Path) -> str:
    return f"{path.stat().st_ino:016x}"


def key_record(bundle_root: Path, relative_path: str, expected_bytes: int | None = None) -> dict:
    full = bundle_root / relative_path
    stat = full.stat()
    if expected_bytes is not None and stat.st_size != expected_bytes:
        raise ValueError(f"Size changed while compacting runtime inventory: {full}")
    return {"path": relative_path.replace("/", "\\"), "bytes": stat.st_size,
            "file_index": f"{stat.st_ino:016x}"}


def bundle_kind(files: list[dict]) -> str:
    names = {Path(item["path"]).name.casefold() for item in files}
    if "llama-server.exe" in names:
        return "llama.cpp"
    if "strata.exe" in names:
        return "strata"
    if "infer-serve.exe" in names or "ninfer-serve.exe" in names:
        return "ninfer"
    if "python.exe" in names:
        return "python-environment"
    return "runtime-bundle"


def bundle_key_files(root: Path, rows: list[dict]) -> list[dict]:
    selected = []
    for row in rows:
        relative_to_ai = row["path"]
        under_root = relative_to_ai.split("\\", 1)[1]
        prefix = root.name + "\\"
        if not under_root.casefold().startswith(prefix.casefold()):
            raise ValueError(f"Runtime artifact does not belong to {root.name}: {relative_to_ai}")
        under_root = under_root[len(prefix):]
        if Path(under_root).name.casefold() not in KEY_NAMES:
            continue
        selected.append(key_record(root, under_root, row["bytes"]))
    return sorted(selected, key=lambda item: item["path"].casefold())


def write_manifest(files: list[dict], bundle_roots: dict[str, Path]) -> None:
    manifest = {
        "schema": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "root": str(AI / "runtimes"),
        "files": sorted(files, key=lambda item: item["path"].casefold()),
    }
    temp = MANIFEST.with_suffix(".json.tmp")
    temp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, MANIFEST)


def initial_compaction(data: dict) -> None:
    if MANIFEST.exists():
        raise FileExistsError(f"Refusing to overwrite existing runtime inventory: {MANIFEST}")
    artifacts = data.get("artifacts", [])
    runtime_artifacts = [a for a in artifacts if a.get("kind") == "runtime"]
    if not runtime_artifacts:
        raise ValueError("No file-level runtime artifacts found in catalog")

    runtimes_root = Path(data["roots"]["runtimes"])
    by_bundle: dict[str, list[dict]] = {}
    inventory_files = []
    for artifact in runtime_artifacts:
        path = normalize_runtime_path(artifact["path"])
        relative = path.split("\\", 1)[1]
        bundle_id, _, within = relative.partition("\\")
        if not within:
            raise ValueError(f"Runtime file is not inside a bundle folder: {path}")
        full = runtimes_root / relative
        stat = full.stat()
        expected_size = int(artifact["bytes"])
        if stat.st_size != expected_size:
            raise ValueError(f"Runtime size mismatch: {full}")
        expected_id = str(artifact.get("file_id", "")).removeprefix("0x").casefold()
        actual_index = f"{stat.st_ino:016x}"
        if expected_id and not expected_id.endswith(actual_index):
            raise ValueError(f"Runtime file ID mismatch: {full}")
        row = {"id": artifact["id"], "path": relative, "bytes": expected_size,
               "file_index": actual_index}
        if artifact.get("sha256") not in (None, "", "pending"):
            row["sha256"] = artifact["sha256"]
        inventory_files.append(row)
        by_bundle.setdefault(bundle_id, []).append({"path": path, "bytes": expected_size})

    bundles = []
    bundle_roots = {}
    for bundle_id, rows in sorted(by_bundle.items()):
        root = runtimes_root / bundle_id
        if not root.is_dir():
            raise FileNotFoundError(f"Runtime bundle root missing: {root}")
        bundle_roots[bundle_id] = root
        keys = bundle_key_files(root, rows)
        if not keys:
            raise ValueError(f"No recognized key files found for runtime bundle {bundle_id}")
        bundles.append({"id": bundle_id, "path": bundle_id, "kind": bundle_kind(keys),
                        "files_in_inventory": len(rows), "key_files": keys})

    data["schema"] = 2
    data["runtime_manifest"] = str(MANIFEST)
    data["runtimes"] = bundles
    data["artifacts"] = [a for a in artifacts if a.get("kind") != "runtime"]
    write_manifest(inventory_files, bundle_roots)
    catalog_path = ROOT / "catalog_models.yaml"
    temp_catalog = catalog_path.with_suffix(".yaml.tmp")
    temp_catalog.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    os.replace(temp_catalog, catalog_path)
    print(json.dumps({"model_artifacts": len(data["artifacts"]), "runtime_bundles": len(bundles),
                      "runtime_files": len(inventory_files), "manifest": str(MANIFEST),
                      "catalog": str(catalog_path)}, ensure_ascii=False, indent=2))


def refresh_inventory(data: dict) -> None:
    if not MANIFEST.exists() or not data.get("runtimes"):
        raise FileNotFoundError("Compact runtime catalog and runtime-inventory.json must exist first")
    runtimes_root = Path(data["roots"]["runtimes"])
    files = []
    updated_bundles = []
    for bundle in data["runtimes"]:
        bundle_root = runtimes_root / bundle["path"]
        if not bundle_root.is_dir():
            raise FileNotFoundError(f"Runtime bundle root missing: {bundle_root}")
        rows = []
        for current, dirs, names in os.walk(bundle_root):
            dirs.sort(key=str.casefold)
            names.sort(key=str.casefold)
            for name in names:
                full = Path(current) / name
                relative = full.relative_to(runtimes_root).as_posix().replace("/", "\\")
                stat = full.stat()
                row = {"path": relative, "bytes": stat.st_size,
                       "file_index": f"{stat.st_ino:016x}"}
                files.append(row)
                within = full.relative_to(bundle_root).as_posix().replace("/", "\\")
                if name.casefold() in KEY_NAMES:
                    rows.append({"path": within, "bytes": stat.st_size,
                                 "file_index": f"{stat.st_ino:016x}"})
        if not rows:
            raise ValueError(f"No recognized key files found for runtime bundle {bundle['id']}")
        updated = dict(bundle)
        updated["files_in_inventory"] = sum(1 for f in files if f["path"].casefold().startswith((bundle["path"] + "\\").casefold()))
        updated["key_files"] = sorted(rows, key=lambda item: item["path"].casefold())
        updated_bundles.append(updated)
    write_manifest(files, {})
    data["runtimes"] = updated_bundles
    catalog_path = ROOT / "catalog_models.yaml"
    temp_catalog = catalog_path.with_suffix(".yaml.tmp")
    temp_catalog.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    os.replace(temp_catalog, catalog_path)
    print(json.dumps({"runtime_bundles": len(updated_bundles), "runtime_files": len(files),
                      "manifest": str(MANIFEST)}, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-inventory", action="store_true",
                        help="explicitly walk each catalogued runtime root and refresh the deep inventory")
    args = parser.parse_args()
    catalog_path = ROOT / "catalog_models.yaml"
    data = yaml.safe_load(catalog_path.read_text(encoding="utf-8-sig"))
    if args.refresh_inventory:
        refresh_inventory(data)
    else:
        initial_compaction(data)


if __name__ == "__main__":
    main()
