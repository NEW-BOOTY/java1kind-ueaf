# DUKE integration — verified API contract

Copyright © 2026 Devin B. Royal. All Rights Reserved.

- System: **DUKE — Dynamic Universal Knowledge Engine**, JAVA1KIND™, v0.2.0
  (version read from the DUKE package itself at verification time).
- Contract: `contract.json` in this directory (`ueaf-duke-rest-v1`).
- Adapter: `source/ueaf/integrations.py` — `DukeIntegration`.
- Status: **VERIFIED_LOCAL** (v0.2). Verification runs against a live DUKE
  dashboard server hosted from the real DUKE source tree
  (`~/workspace/duke`, overridable via `UEAF_DUKE_ROOT`) on an ephemeral
  loopback port, and checks:
  1. All 5 contract endpoints (status codes + response schemas + the
     `/health` value assertions `status=ok`, `service=duke`).
  2. Both error shapes (unknown route, missing task → 404 `{"error": …}`).
  3. Cross-boundary consistency: a task created through DUKE's own
     TaskManager API is visible through the HTTP contract.
  4. DUKE's version equals the contract's `version_tested`.
- Security model: DUKE's local profile has **no API authentication** (its own
  documented limitation). Compensating control: loopback-only. The adapter
  refuses any non-loopback base URL, and the hosting helper binds 127.0.0.1.
  Never expose this API beyond localhost without a reverse proxy + auth.
- Use from a UEAF workflow: `DukeIntegration(base_url).workflow_handler` as a
  step handler (raises unless the contract verifies).

Copyright © 2026 Devin B. Royal. All Rights Reserved.
