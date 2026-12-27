# Release Qualification — UEAF v0.2.0

Copyright © 2026 Devin B. Royal. All Rights Reserved.

**Classification: TECHNICAL_BETA — scoped** (scope defined below; NOT production qualified)

## v0.2.1 patch addendum — 2026-10-30

The owner's first run on a JDK-equipped Mac (Temurin 21) exposed a defect
this report's scope made possible: OracleForge's generated Java had never
been compiled anywhere (no JDK in the build VM), and it did not compile —
the template's `esc()` line was under-escaped, producing
`s.replace("\", "\\")…` in `App.java` (javac: `illegal character: '\'`,
2 errors; demo and synergy-gate setup failed with it; 3 test errors).
v0.2.1 fixes the template, adds a lexical scanner to
`validate_source()` plus regression tests so the defect class is caught
without a JDK, and verifies the generated literals under Java escape
semantics (`evidence/oracleforge-fix-v0.2.1.json`). The same Mac run
surfaced `ResourceWarning: unclosed database` from `WorkflowEngine`;
v0.2.1 adds `close()`/context-manager support and closes engines in the
demo and tests (full suite: 65/65, 0 resource warnings). **Pending
verification:** recompiling OracleForge on a JDK host via the owner's
re-run — until that passes, OracleForge compile/test remains
`BLOCKED_DEPENDENCY` in this qualification's scope (now blocked on the
re-run, not on the defect). The 16 skips in the Mac run are by design:
8 sandbox tests (Linux namespaces — macOS has no `unshare`), 5 DUKE
tests (DUKE tree not present on that machine; set `UEAF_DUKE_ROOT` to a
DUKE checkout to enable), 1 OracleForge-blocked test (correctly skipped
because a JDK *is* present), 2 concurrency tests gated on the same two
conditions. The Mac run showed "Ran 53" instead of 63 because the
synergy-gate `setUpClass` error collapsed its 10 tests into one error
entry; that was a consequence of the same defect.

## What changed since v0.1.0 (TECHNICAL_ALPHA) — each item executed and evidenced

| # | Directive item | Result | Evidence |
|---|---|---|---|
| 1 | Resolve exposed SSH key + document rotation | **Locally resolved; external revocation pending owner** — loose key shredded, working archive cleaned, deliverables verified clean, this VM never trusted the key; rotation runbook + Mac script shipped (`security/SEC-01-CREDENTIAL-ROTATION.md`) | `security/SEC-01-CREDENTIAL-ROTATION.md`, `archive-2-0-audit/ROTATION-NOTE.md`, scanner guard test |
| 2 | Genuinely isolated execution | **Done** — Linux-namespace sandbox (mount/PID/IPC/UTS + network namespaces, tmpfs work copy with copy-back, rlimits, privilege drop to uid 65534, fail-closed). Runtime selection evidence-driven: docker/podman/bwrap absent, systemd bus unreachable in this VM | `source/ueaf/sandbox.py`, `source/ueaf/_sandbox_child.py`, `evidence/sandbox-proof-v0.2.0.json`, 8 sandbox tests |
| 3 | Supervisor → independently managed service | **Done** — standalone daemon process, loopback HTTP API (`/health`, `/status`, `/restart`), durable state file, bounded restarts with backoff + startup-grace fix, graceful SIGTERM shutdown; shipped both as systemd unit (for systemd hosts) and start/stop scripts (used for the evidence run, since systemd is not PID 1 here) | `source/ueaf/supervisor_service.py`, `deployment/ueaf-supervisor.service`, `deployment/supervisor-{start,stop}.sh`, `evidence/supervisor-service-v0.2.0.json` |
| 4 | Modernize OracleForge + LambdaLoom | **LambdaLoom fully qualified; OracleForge implemented, compile blocked** — LambdaLoom: Python 3.12 Lambda handler package (handler + local dev server + SAM template), generate/build/test pass in-sandbox. OracleForge: generates a JDK-stdlib Java records service + dependency-free tests, source structurally validated; compile/test raise structured `BLOCKED_DEPENDENCY` (no JDK in this VM — no install was authorized) | `source/ueaf/factories.py`, `factories/*/component.json`, demo log (`evidence/demo-structured-log.jsonl`) |
| 5 | One verified ecosystem integration | **Done — DUKE v0.2.0** — written contract (`integrations/duke/contract.json`), adapter with loopback-only enforcement, live verification: 5 endpoints + 2 error shapes + cross-boundary task visibility + version match (8/8 checks) | `source/ueaf/integrations.py`, `integrations/duke/`, `evidence/integration-duke-v0.2.0.json` |
| 6 | Integration / recovery / concurrency / reliability tests | **Done** — 33 new tests in `tests/test_v2.py` (sandbox isolation, supervisor service incl. exhaustion, DUKE contract incl. failure detection, cross-component workflow, workflow durability across engine restart, failure-evidence persistence, parallel isolated runs, parallel workflows, concurrent contract checks, demo repeatability, retry-budget recovery) | `tests/test_v2.py`, `evidence/TEST-RESULTS-v0.2.0.json` |
| 7 | Fix the socket resource warning | **Done at the root** — root cause: generated JAXNexus test suite called `shutdown()` but never `server_close()`, leaking the listening socket (`ResourceWarning: unclosed socket`). Fixed in the factory template, the generated app entry point, and every server UEAF v0.2 itself creates; a second instance (unclosed Popen stdout in the new supervisor test) was found by tracemalloc and fixed the same way. Regression tests run generated suites with `ResourceWarning` as an error | `source/ueaf/factories.py` (JAX_TEST), `tests/test_v2.py::SocketHygieneTests` |

## Execution evidence (all reproduced in a fresh tree copy, no `__pycache__`)

- **Tests: 63/63 PASS, 0 failed, 0 skipped** (30 v0.1 incl. synergy gates S1–S10 as updated for v0.2 scope + 33 v0.2). Full suite also run with `-W always::ResourceWarning` + tracemalloc: **0 resource warnings**. (`evidence/TEST-RESULTS-v0.2.0.json`)
- **Demo:** end-to-end run SUCCEEDED; qualification `QUALIFIED_WITHIN_SCOPE` with `blocked_components: [oracleforge]`; every factory build/test executed inside the namespace sandbox (execution metadata in `evidence/demo-structured-log.jsonl`).
- **Sandbox proofs:** target runs at PID 2 in a fresh PID namespace as uid 65534; `/proc` shows only sandbox processes; external network and host loopback unreachable in `network=none`; sandbox `/tmp` invisible on host; `/etc` write denied; 400 MB allocation killed under a 128 MB cap; timeout enforced; copy-back of the work directory verified. (`evidence/sandbox-proof-v0.2.0.json`)
- **Supervisor service:** started via the shipped start script → `/health` ok → worker SIGKILLed → service restarted it (restarts=1, new PID) → stop script → graceful exit, final state STOPPED with full event trail. (`evidence/supervisor-service-v0.2.0.json`)
- **DUKE integration:** 8/8 contract checks against the live DUKE server, including a task created through DUKE's own API being visible through the HTTP contract. (`evidence/integration-duke-v0.2.0.json`)

## Scope of this qualification — read before citing it

Qualified within scope: the platform core, factories **JAXNexus, HackPulse, LambdaLoom** (generate/build/test, isolated execution), the supervisor service, the DUKE integration, and the workflow/security/provenance engines as tested locally.

Explicitly NOT qualified:
- **OracleForge compile/test** — `BLOCKED_DEPENDENCY` (no JDK in this environment). Its generated Java code has never been compiled anywhere; it is structurally validated only. *(Corrected by the v0.2.1 addendum above: the first compilation attempt, on the owner's Mac, failed on a template escaping defect — fixed in v0.2.1, recompile pending the owner's re-run.)*
- **AzureWeave, GoBazelForge, WatsonWeft, SwiftSculpt** — still discovered-only, as in v0.1.
- **All other ecosystem integrations** (APIF, AFF+MIMIC, TrustStack, AURICORE, KAIROS, Bridge) — still `BLOCKED_EXTERNAL`; only DUKE moved.
- **SEC-01 rotation** — not complete until the owner confirms the old public key is removed from every system that trusted it.
- Sandbox `network=loopback` posture (used by factory HTTP tests) provides process/filesystem isolation but **not** network isolation; `network=none` is the network-isolated posture. This container cannot raise loopback inside a fresh network namespace (no CAP_NET_ADMIN) — a hard environment fact, recorded in the sandbox module.
- No independent security review, no performance/soak testing beyond the reliability tests listed, no production deployment. **Not production qualified, not certified.**

## Path to PRODUCTION_QUALIFIED (unchanged bar)

Independent security review; JDK installed (owner-authorized) and OracleForge compiled/qualified; the remaining factories modernized or formally retired; deployment + rollback evidence on a real host (systemd path); operational soak results; SEC-01 revocation confirmed by owner.

Copyright © 2026 Devin B. Royal. All Rights Reserved.
