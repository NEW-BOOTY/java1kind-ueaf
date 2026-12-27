# Synergy Gates Report — UEAF v0.1.0

All ten gates are implemented as executable tests in `tests/test_ueaf.py` (`SynergyGateTests`, plus unit coverage) and **pass** in the verified run recorded in `evidence/TEST-RESULTS.json` (30/30).

| Gate | Evidence |
|---|---|
| S1 Cross-Factory Workflow | One workflow runs scan steps for both factories + provenance; final state SUCCEEDED |
| S2 Shared Security Governance | Same policy engine denies a planted-secret artifact set; generated projects scan clean in the demo |
| S3 Unified Artifact Provenance | SHA-256 manifests for both factories verify through one interface; tamper test detects modification |
| S4 Cross-Component Failure Recovery | Injected cache-lock failure recovered on retry (attempts=2, SUCCEEDED); supervisor tests cover bounded restart + exhaustion |
| S5 Unified Observability | All demo log records share one correlation_id across `demo` and `workflow` components |
| S6 Independent Lifecycle | HackPulse unregistered → JAXNexus still generates/builds/tests |
| S7 Shared Identity & Authorization | Operator token authorized for both factories' permissions; viewer denied factory:build |
| S8 Unified Release Qualification | Demo produces one consolidated report covering both components: QUALIFIED_WITHIN_SCOPE |
| S9 Capability Discovery | Plan built from registry capability query returns both factories with no hardcoded ids |
| S10 Commercial Entitlement Enforcement | Developer license denied `workflow:orchestrate` by policy; Enterprise license allowed; tampered license rejected |

Scope: gates pass **within the local platform scope** (2 implemented factories). They do not certify the six discovered factories or any external integration.
