# Security Report — UEAF v0.2.0

Copyright © 2026 Devin B. Royal. All Rights Reserved.

- Own-code secret scan (platform scanner over `source/`, `factories/`, `integrations/`, `security/`): no private-key material — now enforced by an automated guard test (`SocketHygieneTests.test_no_private_key_material_in_source_tree`). The only pattern hits elsewhere are the scanner's own regex definitions and planted temp-dir test fixtures — no real credentials in the package.
- **SEC-01 (exposed Ed25519 private key, Archive 2.0): LOCALLY RESOLVED 2026-10-30.** Loose extracted copy shredded (3-pass + unlink, fingerprint verified first); working `enterprise_automation.zip` entries removed and re-verified; cleaned + UEAF deliverables verified free of the key; this VM has no `authorized_keys` and never trusted the key; the preserved original zip was restricted to mode 600. **Rotation is NOT complete** until the owner revokes the old public key on his own systems — runbook + script: `security/SEC-01-CREDENTIAL-ROTATION.md`, `security/rotate-ssh-key-mac.sh`. Status: OPEN — locally contained, externally unrevoked.
- Source-material findings (Archive 2.0): see `discovery/SECURITY-FINDINGS.json` — SEC-02 curl-pipe installers in legacy scripts (HIGH, do not run unreviewed), SEC-03 GPL third-party code (MEDIUM, isolated), SEC-04 unverified binary (MEDIUM, not executed), SEC-05 password-protected PDF (LOW).
- Platform controls tested: RBAC denials, policy denials, license tamper rejection, approval fail-closed, bounded + isolated execution (namespace, network, filesystem, memory, timeout proofs in `evidence/sandbox-proof-v0.2.0.json`), supervisor restart bounds, DUKE adapter loopback-only refusal.
- Residual risks: sandbox `network=loopback` posture is not network isolation (documented in SECURITY.md); DUKE's local API has no authentication (loopback is the compensating control — do not expose); license key is a local file — protect it like any signing key.

Copyright © 2026 Devin B. Royal. All Rights Reserved.
