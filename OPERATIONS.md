# Operations — UEAF v0.2.0

Copyright © 2026 Devin B. Royal. All Rights Reserved.

- **Run a demo / workflow:** `./deployment/start.sh demo` (artifacts land in the given workdir: generated projects, `demo-workflows.db`, manifests).
- **Logs:** structured JSON on stderr, one `correlation_id` per run; audit events mark workflow outcomes and state transitions.
- **Isolated execution:** factory build/test and `ueaf.sandbox.run_isolated` run in Linux namespaces by default. Check availability with `PYTHONPATH=source python3 -m ueaf sandbox check`. Postures: `network=none` (no network) vs `network=loopback` (host loopback; not network-isolated). On hosts without `unshare`, execution falls back to bounded mode and the result records the downgrade.
- **Supervisor service (v0.2):** independent daemon managing a worker process.
  - Start: `./deployment/supervisor-start.sh [run-dir] [port]` (setsid + pidfile; no systemd/Docker needed) or the systemd unit `deployment/ueaf-supervisor.service` on systemd hosts.
  - Status: `PYTHONPATH=source python3 -m ueaf supervisor status --port <port>` or `GET /status`; health: `GET /health`; manual restart: `POST /restart` (`ueaf supervisor restart`).
  - Stop: `./deployment/supervisor-stop.sh [run-dir]` (SIGTERM → worker stopped, state persisted, socket closed).
  - Semantics: heartbeat + process liveness, bounded restarts (`max_restarts`) with exponential backoff and a startup grace window; exhaustion is `RECOVERY_EXHAUSTED` in `<run-dir>/state.json` — it never loops forever and never escalates privileges. The in-process `ueaf.supervisor.Supervisor` class remains available for embedded use.
  - The HTTP API is loopback-only and unauthenticated (local profile) — do not expose it beyond localhost.
- **Recovery semantics:** failed steps retry up to their configured bound, then end FAILED with the error recorded; dependents end BLOCKED. Re-running with the same idempotency key returns the existing workflow instead of duplicating work. Workflow state is durable in SQLite and survives engine restarts (recovery-tested).
- **Approvals:** steps marked `approval_required` park in WAITING_APPROVAL; without an approver they end BLOCKED (fail-closed).
- **Backups:** the SQLite workflow DB, supervisor `state.json`, and evidence/ are the records; copy them with the run's workdir.
- **SEC-01:** if you complete SSH key rotation on your systems, record the confirmation against `security/SEC-01-CREDENTIAL-ROTATION.md` and decide on shredding the preserved original archive (mode 600).

Copyright © 2026 Devin B. Royal. All Rights Reserved.
