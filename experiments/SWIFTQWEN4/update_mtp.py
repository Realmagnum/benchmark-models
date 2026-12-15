#!/usr/bin/env python3
"""Point SWIFTQWEN4 serve profiles at the external Dec-7 MTP runtime and add spec 3."""
import json
from pathlib import Path

MTP = "D:/AI/models/qwen4-mtp-dec7/rt-q4_0"
root = Path(__file__).resolve().parent / "profiles" / "swift"

for p in sorted(root.glob("*.json")):
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    a = d.get("args") or []
    if "--mtp" in a:
        a[a.index("--mtp") + 1] = MTP
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")

base = json.loads((root / "128k-mtp2.json").read_text(encoding="utf-8"))
a = base["args"]
a[a.index("--spec") + 1] = "3"
base["args"] = a
(root / "128k-mtp3.json").write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
print("updated", [p.name for p in sorted(root.glob('*.json'))])
