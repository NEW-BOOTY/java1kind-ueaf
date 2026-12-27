# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Unified release qualification (Gate S8): one consolidated report, per-component evidence."""
import time
def qualify(component_results, security_findings, provenance_ok):
    """component_results: {component_id: {generate: bool, build: bool|"BLOCKED_DEPENDENCY", test: ...}}

    A component whose build/test is BLOCKED_DEPENDENCY (e.g. its toolchain is
    absent) is reported as BLOCKED_DEPENDENCY - never PASS, never FAIL - and
    is excluded from the qualified scope, which the report names explicitly.
    """
    components = {}
    blocked = []
    for cid, r in component_results.items():
        if any(v == "BLOCKED_DEPENDENCY" for v in r.values()):
            components[cid] = {**r, "verdict": "BLOCKED_DEPENDENCY"}
            blocked.append(cid)
        else:
            passed = all(v is True for v in r.values())
            components[cid] = {**r, "verdict": "PASS" if passed else "FAIL"}
    critical = [f for f in security_findings if f.get("severity") in ("CRITICAL", "HIGH")]
    in_scope = [c for cid, c in components.items() if cid not in blocked]
    overall = bool(in_scope) and all(c["verdict"] == "PASS" for c in in_scope) and not critical and provenance_ok
    return {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "components": components, "blocked_components": sorted(blocked),
            "security_critical_or_high": len(critical),
            "provenance_verified": provenance_ok,
            "verdict": "QUALIFIED_WITHIN_SCOPE" if overall else "NOT_QUALIFIED",
            "scope_note": "Qualification covers the local platform scope tested; it is not production certification."
                          + (f" Excluded from scope as BLOCKED_DEPENDENCY: {', '.join(sorted(blocked))}." if blocked else "")}
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
