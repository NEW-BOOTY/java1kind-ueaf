# Architecture — UEAF

**Principle:** one coordinated platform, independently maintainable components.

```
CLI (ueaf.cli)
  └─ Identity/RBAC ── Policy Engine ── Licensing/Entitlements   (shared governance)
  └─ Component Registry (contracts, validation, cycles, capability index)
  └─ Workflow Engine (DAG, state machine, retries, approvals, SQLite durability)
        └─ Step handlers → Factories (jaxnexus, hackpulse, lambdaloom implemented; oracleforge implemented/toolchain-blocked; 4 discovered)
        │                    └─ Isolated Execution (v0.2: Linux namespaces + tmpfs + rlimits + uid drop; bounded adapter as recorded fallback)
        ├─ Security Engine (secret scan, SBOM)
        ├─ Artifact Provenance (SHA-256 manifests ↔ workflow/component)
        ├─ Integrations (v0.2: DUKE via verified REST contract, loopback-only adapter)
        └─ Qualification Engine (consolidated per-component verdicts, BLOCKED_DEPENDENCY aware)
Supervisor (separate concern): v0.2 standalone service process — heartbeat + process liveness, bounded restarts with backoff, durable state file, loopback HTTP API (/health, /status, /restart); the original in-process Supervisor class remains for embedded use.
Observability: structured JSON logs, single correlation ID per run, audit events for transitions and workflow outcomes.
```

**Component contract** (`factories/<id>/component.json`): id, name, version, api_version, capabilities, dependencies, optional_dependencies, permissions, resource_limits, health_checks, configuration_schema, supported_platforms, execution_modes, licensing_requirements. Malformed registrations are rejected; dependency cycles are rejected; the orchestrator plans from discovered capabilities, not hardcoded component names.

**Factory independence:** factories share no code paths with each other; removing one from the registry leaves the others fully functional (Gate S6 test). Failure of a workflow step marks dependents BLOCKED and records the failure — nothing disappears silently.

**Data/state:** workflow state and transitions in SQLite under the run's work directory; license signing key is a local 0600 file; no external services, no network requirement for the core platform.
