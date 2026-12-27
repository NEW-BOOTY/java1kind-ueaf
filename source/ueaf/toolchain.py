# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Polyglot toolchain detection with structured BLOCKED_DEPENDENCY diagnostics (directive section 6)."""
import shutil
TOOLCHAINS = {
    "python": ["python3"], "javascript": ["node"], "typescript": ["node"],
    "java": ["javac", "java"], "go": ["go"], "rust": ["rustc", "cargo"],
    "csharp": ["dotnet"], "swift": ["swift"], "hack": ["hhvm"], "bash": ["bash"],
    "powershell": ["pwsh"],
}
REMEDIATION = {
    "java": "Install an approved JDK (owner authorization required for installs)",
    "go": "Install the approved Go toolchain (owner authorization required)",
    "rust": "Install the approved Rust toolchain (owner authorization required)",
    "csharp": "Install the approved .NET SDK (owner authorization required)",
    "swift": "Requires a macOS host with Xcode/Swift",
    "hack": "Install HHVM (owner authorization required)",
}
def detect(language):
    exes = TOOLCHAINS.get(language)
    if exes is None: return {"language": language, "status": "UNKNOWN_LANGUAGE", "missing": [], "present": []}
    present = [e for e in exes if shutil.which(e)]
    missing = [e for e in exes if not shutil.which(e)]
    status = "READY" if not missing else "BLOCKED_DEPENDENCY"
    return {"language": language, "status": status, "present": present, "missing": missing,
            "remediation": None if not missing else REMEDIATION.get(language, "Install the approved toolchain (owner authorization required)")}
def detect_all():
    return {lang: detect(lang) for lang in TOOLCHAINS}
def diagnostic_text(language):
    d = detect(language)
    lines = [f"LANGUAGE: {language}", f"TOOLCHAIN: {'Present' if d['status']=='READY' else 'Missing'}",
             f"STATUS: {d['status']}"]
    if d["missing"]: lines.append(f"MISSING: {', '.join(d['missing'])}")
    if d.get("remediation"): lines.append(f"REMEDIATION: {d['remediation']}")
    return "\n".join(lines)
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
