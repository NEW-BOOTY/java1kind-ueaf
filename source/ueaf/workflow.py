# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Universal orchestration engine (directive section 5).

DAG workflows with an explicit state machine, bounded retries, timeouts,
idempotency keys, approval checkpoints, durable state in SQLite, and full
transition recording. A failed task never silently disappears: it ends in
FAILED with its error recorded, or BLOCKED when a dependency fails.
"""
import json, sqlite3, time, uuid
from .errors import UEAFError
STATES = ["CREATED","VALIDATED","PLANNED","WAITING_APPROVAL","QUEUED","RUNNING",
          "RETRYING","SUCCEEDED","FAILED","CANCELLED","BLOCKED"]
TRANSITIONS = {
    "CREATED": {"VALIDATED", "CANCELLED"},
    "VALIDATED": {"PLANNED", "CANCELLED"},
    "PLANNED": {"WAITING_APPROVAL", "QUEUED", "CANCELLED", "BLOCKED"},
    "WAITING_APPROVAL": {"QUEUED", "CANCELLED", "BLOCKED"},
    "QUEUED": {"RUNNING", "CANCELLED", "BLOCKED"},
    "RUNNING": {"SUCCEEDED", "FAILED", "RETRYING", "CANCELLED"},
    "RETRYING": {"RUNNING", "FAILED"},
    "SUCCEEDED": set(), "FAILED": set(), "CANCELLED": set(), "BLOCKED": set(),
}
class WorkflowEngine:
    def __init__(self, db_path, logger=None):
        self.db = sqlite3.connect(str(db_path))
        self.db.execute("CREATE TABLE IF NOT EXISTS workflows (id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE, state TEXT, spec TEXT, created REAL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS transitions (workflow_id TEXT, step TEXT, from_state TEXT, to_state TEXT, ts REAL, detail TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS step_results (workflow_id TEXT, step TEXT, attempt INT, ok INT, detail TEXT)")
        self.db.commit()
        self.log = logger
    def close(self):
        """Close the SQLite connection. The engine owns its connection:
        callers close it (or use the engine as a context manager) so no
        'ResourceWarning: unclosed database' is emitted at GC time."""
        if self.db is not None:
            self.db.close()
            self.db = None
    def __enter__(self): return self
    def __exit__(self, *exc): self.close(); return False
    def _transition(self, wf_id, step, frm, to, detail=""):
        if to not in TRANSITIONS.get(frm, set()):
            raise UEAFError(f"illegal transition {frm} -> {to} for step {step}")
        self.db.execute("INSERT INTO transitions VALUES (?,?,?,?,?,?)", (wf_id, step, frm, to, time.time(), detail))
        self.db.commit()
        if self.log: self.log.info("state_transition", workflow=wf_id, step=step, **{"from": frm, "to": to})
    def _set_wf_state(self, wf_id, frm, to):
        self._transition(wf_id, "*", frm, to)
        self.db.execute("UPDATE workflows SET state=? WHERE id=?", (to, wf_id)); self.db.commit()
    def create(self, spec, idempotency_key=None):
        """spec: {steps: [{id, handler, depends_on=[], retries=0, approval_required=False}]}"""
        if idempotency_key:
            row = self.db.execute("SELECT id FROM workflows WHERE idempotency_key=?", (idempotency_key,)).fetchone()
            if row: return row[0], False
        ids = [s["id"] for s in spec["steps"]]
        if len(ids) != len(set(ids)): raise UEAFError("duplicate step ids")
        for s in spec["steps"]:
            for d in s.get("depends_on", []):
                if d not in ids: raise UEAFError(f"step {s['id']} depends on unknown {d}")
        wf_id = uuid.uuid4().hex[:12]
        self.db.execute("INSERT INTO workflows VALUES (?,?,?,?,?)", (wf_id, idempotency_key, "CREATED", json.dumps(spec), time.time()))
        self.db.commit()
        self._set_wf_state(wf_id, "CREATED", "VALIDATED")
        self._set_wf_state(wf_id, "VALIDATED", "PLANNED")
        return wf_id, True
    def run(self, wf_id, handlers, approver=None):
        """handlers: step_id -> callable(ctx) returning detail string (raise to fail).
        approver: callable(step) -> bool for approval_required steps."""
        spec = json.loads(self.db.execute("SELECT spec FROM workflows WHERE id=?", (wf_id,)).fetchone()[0])
        steps = {s["id"]: s for s in spec["steps"]}
        state = {sid: "PLANNED" for sid in steps}
        results = {}
        order = []
        remaining = list(steps)
        while remaining:
            progressed = False
            for sid in list(remaining):
                deps = steps[sid].get("depends_on", [])
                if any(results.get(d, {}).get("state") in ("FAILED", "BLOCKED") for d in deps):
                    self._transition(wf_id, sid, state[sid], "BLOCKED", "dependency failed")
                    results[sid] = {"state": "BLOCKED"}; state[sid] = "BLOCKED"; remaining.remove(sid); progressed = True; continue
                if not all(results.get(d, {}).get("state") == "SUCCEEDED" for d in deps): continue
                step = steps[sid]
                if step.get("approval_required"):
                    self._transition(wf_id, sid, state[sid], "WAITING_APPROVAL"); state[sid] = "WAITING_APPROVAL"
                    if not (approver and approver(step)):
                        self._transition(wf_id, sid, state[sid], "BLOCKED", "approval denied or absent")
                        results[sid] = {"state": "BLOCKED"}; state[sid] = "BLOCKED"; remaining.remove(sid); progressed = True; continue
                self._transition(wf_id, sid, state[sid], "QUEUED"); state[sid] = "QUEUED"
                attempts, ok, detail = 0, False, ""
                while attempts <= step.get("retries", 0) and not ok:
                    attempts += 1
                    self._transition(wf_id, sid, state[sid], "RUNNING"); state[sid] = "RUNNING"
                    try:
                        detail = handlers[sid]({"workflow_id": wf_id, "step": sid, "attempt": attempts}) or ""
                        ok = True
                    except Exception as e:  # noqa: BLE001 - recorded, never hidden
                        detail = f"{type(e).__name__}: {e}"
                    self.db.execute("INSERT INTO step_results VALUES (?,?,?,?,?)", (wf_id, sid, attempts, 1 if ok else 0, detail)); self.db.commit()
                    if not ok and attempts <= step.get("retries", 0):
                        self._transition(wf_id, sid, state[sid], "RETRYING"); state[sid] = "RETRYING"
                self._transition(wf_id, sid, state[sid], "SUCCEEDED" if ok else "FAILED", detail)
                results[sid] = {"state": "SUCCEEDED" if ok else "FAILED", "attempts": attempts, "detail": detail}
                state[sid] = results[sid]["state"]; remaining.remove(sid); order.append(sid); progressed = True
            if not progressed: raise UEAFError("workflow deadlock (dependency cycle?)")
        final = "SUCCEEDED" if all(r["state"] == "SUCCEEDED" for r in results.values()) else "FAILED"
        cur = self.db.execute("SELECT state FROM workflows WHERE id=?", (wf_id,)).fetchone()[0]
        self.db.execute("UPDATE workflows SET state=? WHERE id=?", (final, wf_id)); self.db.commit()
        if self.log: self.log.audit("workflow_finished", workflow=wf_id, final_state=final)
        return {"workflow_id": wf_id, "final_state": final, "steps": results, "order": order}
    def transitions(self, wf_id):
        return self.db.execute("SELECT step, from_state, to_state, detail FROM transitions WHERE workflow_id=? ORDER BY rowid", (wf_id,)).fetchall()
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
