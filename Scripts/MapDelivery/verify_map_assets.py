"""Verify saved map delivery files against their source SHA256 manifest."""

import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--runtime-only", action="store_true")
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
manifest = json.loads((root / "Docs/Map/ASSET_MANIFEST.json").read_text(encoding="utf-8-sig"))
checked = 0
errors = []
for item in manifest["files"]:
    if args.runtime_only and item["group"] != "runtime":
        continue
    target = (root / item["path"]).resolve()
    if not target.is_relative_to(root):
        errors.append("Invalid path: " + item["path"])
        continue
    if not target.is_file():
        errors.append("Missing: " + item["path"])
        continue
    data = target.read_bytes()
    if data.startswith(b"version https://git-lfs.github.com/spec/v1"):
        errors.append("LFS pointer not hydrated: " + item["path"])
        continue
    if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        errors.append("Hash/size mismatch: " + item["path"])
        continue
    checked += 1
print(json.dumps({"checked": checked, "errors": errors}, ensure_ascii=False))
raise SystemExit(1 if errors else 0)
