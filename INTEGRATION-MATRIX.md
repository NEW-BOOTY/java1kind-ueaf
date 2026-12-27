# Integration Matrix — JAVA1KIND™ UEAF

| System | Source located | Status | Notes |
|---|---|---|---|
| API-FACTORY / SPOS | Campaign folders only (`apif-acquisition-campaign/`, `apif-first-revenue/`); product source not inspected | `BLOCKED_EXTERNAL` | Adapter boundary defined (workflow step handler + capability `apif:evaluate`); no contract signed off, no tests claimed |
| AFF + MIMIC | Not in supplied archive; not located in this phase | `BLOCKED_EXTERNAL` | Boundary only |
| TrustStack | Not in supplied archive | `BLOCKED_EXTERNAL` | Boundary only |
| AURICORE | Source tree exists at `~/workspace/auricore-enterprise/` | `BLOCKED_EXTERNAL` | Version/security-model verification not performed in this phase; no adapter built, no integration claimed |
| KAIROS | Not in supplied archive | `BLOCKED_EXTERNAL` | Not used as supervisor. UEAF ships its own independent supervisor; KAIROS remains a candidate pending failure-injection qualification per directive §8 |
| JAVA1KIND Bridge | Build tree exists at `~/workspace/java1kind-ai-bridge-build/` | `BLOCKED_EXTERNAL` | Interface verification not performed in this phase |
| Enterprise Meta-Builder (Archive 2.0) | In archive, audited | `ISOLATED_LEGACY` | Runs/logs; audits are simulations; not a platform engine |
| DUKE (Dynamic Universal Knowledge Engine) | Source tree at `~/workspace/duke/` (v0.2.0, stdlib-only) | `VERIFIED_LOCAL` (v0.2) | Contract `integrations/duke/contract.json` (`ueaf-duke-rest-v1`); adapter `ueaf.integrations.DukeIntegration`; live verification: 5 endpoints + 2 error shapes + cross-boundary task visibility + version match. Security: no auth in DUKE local profile → adapter enforces loopback-only. Evidence: `evidence/integration-duke-v0.2.0.json` + integration tests |

Rule: an integration moves off `BLOCKED_EXTERNAL` only after source/API location, version verification, security-model inspection, a written contract, an adapter, and independent + end-to-end tests with retained evidence. DUKE satisfied every clause in v0.2; all other systems remain honestly blocked.
