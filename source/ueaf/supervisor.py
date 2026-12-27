# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Independent supervisor (directive section 8).

Monitors a worker's heartbeat file from OUTSIDE the worker process. Bounded
restarts with a hard cap; beyond the cap it stops and reports, never loops
forever and never escalates its own privileges.
"""
import pathlib, time
class Supervisor:
    def __init__(self, heartbeat_path, stale_seconds=5, max_restarts=3):
        self.hb = pathlib.Path(heartbeat_path)
        self.stale_seconds = stale_seconds
        self.max_restarts = max_restarts
        self.restarts = 0
        self.events = []
    def heartbeat_age(self):
        if not self.hb.exists(): return None
        return time.time() - self.hb.stat().st_mtime
    def check_and_recover(self, restart_fn):
        age = self.heartbeat_age()
        if age is not None and age <= self.stale_seconds:
            return {"status": "HEALTHY", "heartbeat_age_s": round(age, 2), "restarts": self.restarts}
        if self.restarts >= self.max_restarts:
            ev = {"status": "RECOVERY_EXHAUSTED", "restarts": self.restarts}
            self.events.append(ev); return ev
        restart_fn()
        self.restarts += 1
        ev = {"status": "RESTARTED", "heartbeat_age_s": None if age is None else round(age, 2), "restarts": self.restarts}
        self.events.append(ev); return ev
def write_heartbeat(path):
    p = pathlib.Path(path); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(str(time.time()))
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
