# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Security assessment engine: real secret scanning and SBOM generation."""
import hashlib, json, pathlib, re
SECRET_PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN (?:OPENSSH|RSA|EC|DSA) PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("generic_secret_assignment", re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*=\s*['\"][^'\"]{12,}['\"]")),
    ("github_token", re.compile(r"\bghp_[A-Za-z0-9]{30,}\b")),
]
TEXT_SUFFIXES = {".py",".js",".ts",".java",".go",".rs",".cs",".swift",".sh",".json",".yaml",".yml",".toml",".md",".txt",".conf",".tf"}
def scan_secrets(root):
    findings = []
    for p in sorted(pathlib.Path(root).rglob("*")):
        if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIXES or p.stat().st_size > 1_000_000: continue
        try: text = p.read_text(errors="ignore")
        except OSError: continue
        for name, pat in SECRET_PATTERNS:
            for m in pat.finditer(text):
                findings.append({"file": str(p), "pattern": name, "line": text[:m.start()].count("\n") + 1})
    return findings
def generate_sbom(root, name, version):
    components = []
    for p in sorted(pathlib.Path(root).rglob("*")):
        if p.is_file():
            components.append({"type": "file", "name": str(p.relative_to(root)),
                               "hashes": {"SHA-256": hashlib.sha256(p.read_bytes()).hexdigest()},
                               "size": p.stat().st_size})
    return {"bomFormat": "CycloneDX", "specVersion": "1.5",
            "metadata": {"component": {"type": "application", "name": name, "version": version}},
            "components": components}
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
