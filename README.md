# JAVA1KIND UEAF

Created by Devin B. Royal

Copyright © 2026 Devin B. Royal. All Rights Reserved.

## Proprietary source snapshot

This repository contains proprietary JAVA1KIND™ source code created by Devin B. Royal. Publication of this source does not grant a licence to use, copy, modify, distribute, or create derivative works, except where a separate licence file in this repository expressly grants those rights.

Repository visibility at publication: **public**.

### Included source components

- `.` — source component `JAVA1KIND-UEAF` (78 files)

Runtime state, credentials, private keys, environment files, dependency directories, databases, logs, backups, and generated build caches were excluded from this snapshot.

---

## Project README

# JAVA1KIND™ Universal Enterprise Automation Factory (UEAF)

**Version 0.2.1 — Classification: TECHNICAL_BETA (scoped)** (see RELEASE-QUALIFICATION.md for the exact scope — this is not production-qualified)

One coordinated enterprise automation platform with independently maintainable
factory components, built from the Archive 2.0 collection under the UEAF Master
Directive v1.0. Copyright © Devin B. Royal. All Rights Reserved.

## What actually works today (verified by execution, 65/65 tests)

- **Component registry** — schema validation, malformed-manifest rejection, dependency + cycle detection, capability discovery.
- **Identity/RBAC + shared policy engine** — one authorization and policy model enforced across all factories.
- **Workflow orchestration engine** — DAG steps, explicit state machine (CREATED→…→SUCCEEDED/FAILED/BLOCKED), bounded retries, timeouts, idempotency keys, approval checkpoints, durable SQLite state, full transition recording.
- **Four modernized factories** — JAXNexus (Python inference service), HackPulse (Node telemetry service), LambdaLoom (Python AWS Lambda package) each independently generate, build, and test a real project; OracleForge generates + validates a Java records service (compile/test blocked without a JDK — reported, never faked).
- **Genuinely isolated execution (v0.2)** — Linux-namespace sandbox (mount/PID/IPC/UTS/network namespaces, tmpfs work copy, rlimits, privilege drop) for factory build/test and general commands; fails closed when unavailable, with any fallback recorded (`ueaf sandbox check`).
- **Supervisor as a managed service (v0.2)** — standalone daemon with loopback HTTP API, durable state, bounded restarts; systemd unit + start/stop scripts in `deployment/`.
- **Verified ecosystem integration (v0.2)** — DUKE v0.2.0 through a written, live-verified API contract (`integrations/duke/`); all other systems remain honestly `BLOCKED_EXTERNAL`.
- **Security assessment** — real secret-pattern scanning + CycloneDX-style SBOM generation.
- **Artifact provenance** — SHA-256 manifests binding artifacts to workflow + component, with tamper detection.
- **Licensing/entitlements** — HMAC-signed edition licenses (Developer/Professional/Enterprise/OEM) with capability enforcement; safety functions never depend on license state.
- **Unified observability** — structured JSON logs with one correlation ID across components.
- **Synergy gates S1–S10** — all ten implemented as executable tests and passing within the local scope (SYNERGY-GATES-REPORT.md).

## What is NOT claimed

- AzureWeave, GoBazelForge, WatsonWeft, SwiftSculpt are registered and toolchain-diagnosed but **not implemented**; OracleForge is implemented but its compile/test is `BLOCKED_DEPENDENCY` (no JDK here). The platform reports these instead of faking success.
- JAVA1KIND™ ecosystem integrations other than DUKE (APIF, AURICORE, Bridge, KAIROS, …) are `BLOCKED_EXTERNAL` documented boundaries — no integration is claimed for them.
- The sandbox's `network=loopback` posture does not provide network isolation (see `source/ueaf/sandbox.py`); `network=none` does.
- SEC-01 (exposed SSH key in Archive 2.0) is locally resolved; rotation completes only when the owner confirms revocation on his systems (`security/SEC-01-CREDENTIAL-ROTATION.md`).
- No vendor endorsement/partnership/certification is implied by factory names.

## Quick start (no Docker required)

```bash
./deployment/start.sh demo        # full end-to-end demonstration
python3 -m unittest discover -s tests -v   # 65 tests incl. synergy gates + v0.2 suites
PYTHONPATH=source python3 -m ueaf registry
PYTHONPATH=source python3 -m ueaf sandbox check   # isolated-execution diagnostics
PYTHONPATH=source python3 -m ueaf supervisor serve --run-dir ./ueaf-supervisor-run   # managed supervisor service
PYTHONPATH=source python3 -m ueaf toolchain java   # structured BLOCKED_DEPENDENCY diagnostic
```

Requires only Python 3.12+ (stdlib) and Node 24 for the HackPulse factory. Isolated execution additionally uses Linux `unshare` when available. Docker is optional and never required (an optional Dockerfile is in `deployment/`).

---

Created by Devin B. Royal

Copyright © 2026 Devin B. Royal. All Rights Reserved.
