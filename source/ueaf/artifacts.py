# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Unified artifact provenance (Gate S3): hash manifest binding artifacts to a workflow."""
import hashlib, json, pathlib
def build_manifest(root, workflow_id, component_id):
    entries = []
    for p in sorted(pathlib.Path(root).rglob("*")):
        if p.is_file():
            entries.append({"path": str(p.relative_to(root)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                            "size": p.stat().st_size, "component": component_id, "workflow_id": workflow_id})
    return {"workflow_id": workflow_id, "component": component_id, "artifacts": entries}
def write_manifest(manifest, path):
    pathlib.Path(path).write_text(json.dumps(manifest, indent=2))
def verify_manifest(root, manifest):
    problems = []
    for e in manifest["artifacts"]:
        p = pathlib.Path(root)/e["path"]
        if not p.exists(): problems.append(f"missing: {e['path']}"); continue
        if hashlib.sha256(p.read_bytes()).hexdigest() != e["sha256"]: problems.append(f"hash mismatch: {e['path']}")
    return problems
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
