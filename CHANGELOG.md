# Changelog — JAVA1KIND™ UEAF

Copyright © 2026 Devin B. Royal. All Rights Reserved.

## v0.2.1 — 2026-10-30 — TECHNICAL_BETA (scoped), patch

Found by the owner's first run on a JDK-equipped host (macOS, Temurin 21):
v0.2.0's OracleForge compile had never actually been attempted anywhere
(the build VM has no JDK), and its generated Java did not compile.

- **OracleForge generated-source defect FIXED:** the `esc()` line in the
  `ORACLE_APP` template was under-escaped in its Python string, so the
  generated `App.java` contained `s.replace("\", "\\")…` and javac
  rejected it (`illegal character: '\'`). This also failed the demo and
  the synergy-gate setup on JDK hosts. `validate_source()` now includes
  a lexical scanner (unterminated literals, backslash outside a literal)
  that flags this defect class without a JDK, plus two regression tests;
  the generated literals were additionally verified by decoding them
  under Java escape semantics (`evidence/oracleforge-fix-v0.2.1.json`).
  Recompilation on a JDK host is the owner's re-run (see
  RELEASE-QUALIFICATION addendum).
- **SQLite ResourceWarning FIXED at the root:** `WorkflowEngine` owned a
  `sqlite3` connection that was never closed (`ResourceWarning: unclosed
  database` on the Mac run). The engine now has `close()` and context-
  manager support; the demo and all tests close their engines. Full
  suite re-run with `-W always::ResourceWarning`: 0 warnings.
- **Tests:** 65/65 pass (63 + 2 new OracleForge regression tests).

## v0.2.0 — 2026-10-30 — TECHNICAL_BETA (scoped)

- **SEC-01 credential resolution (local):** exposed Ed25519 private key
  (fp SHA256:3twstMKuy18xdoSprHDYUIhFc5nuWB+1bJlqgbWAXCM) — loose copy
  shredded, working `enterprise_automation.zip` cleaned, deliverables
  verified clean, VM verified never to have trusted it, original evidence
  zip restricted to mode 600. Rotation documented in
  `security/SEC-01-CREDENTIAL-ROTATION.md` with a Mac-side helper script;
  external revocation remains an owner action (tracked as open).
- **Isolated execution:** new `ueaf.sandbox` — Linux namespace runtime
  (mount/PID/IPC/UTS/network namespaces, tmpfs work copy + copy-back,
  rlimits, uid drop, fail-closed) with `run_preferred` recording any
  bounded fallback. Factories now build/test through it.
- **Supervisor service:** new `ueaf.supervisor_service` daemon + CLI
  (`ueaf supervisor serve|status|restart`), HTTP health/status API,
  durable state, bounded restarts with backoff, startup-grace fix,
  systemd unit + no-systemd start/stop scripts.
- **Factories:** LambdaLoom modernized (Python Lambda package, fully
  qualified); OracleForge modernized (Java records service generated +
  validated; compile/test `BLOCKED_DEPENDENCY` without a JDK).
  Registry now reports 4 `project:generate` providers.
- **Integration:** DUKE v0.2.0 integrated via verified contract
  `ueaf-duke-rest-v1` (`VERIFIED_LOCAL`); all other systems remain
  `BLOCKED_EXTERNAL`.
- **Socket warning fixed:** generated JAXNexus tests now `server_close()`
  after `shutdown()`; same hygiene applied platform-wide; regression
  tests promote `ResourceWarning` to an error. Full suite: 0 warnings.
- **Tests:** 63/63 pass (30 updated v0.1 + 33 new v0.2) incl. integration,
  recovery, concurrency, and reliability coverage; fresh-tree verified.
- **Qualification:** `qualify()` now reports `BLOCKED_DEPENDENCY`
  components explicitly instead of collapsing them into PASS/FAIL.

## v0.1.0 — 2026-10-30 — TECHNICAL_ALPHA

- Initial platform: registry, RBAC/policy, SQLite workflow engine,
  JAXNexus + HackPulse factories, bounded local execution, secret scan +
  SBOM, provenance, licensing, supervisor class, synergy gates S1–S10,
  30/30 tests, discovery pack from Archive 2.0.

Copyright © 2026 Devin B. Royal. All Rights Reserved.
