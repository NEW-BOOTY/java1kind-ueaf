# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Structured JSON logging with correlation IDs (unified observability, Gate S5)."""
import json, sys, time, uuid, threading
_ctx = threading.local()
def set_correlation(cid): _ctx.cid = cid
def get_correlation():
    if not getattr(_ctx, "cid", None): _ctx.cid = uuid.uuid4().hex[:12]
    return _ctx.cid
class Logger:
    def __init__(self, component, sink=None):
        self.component = component
        self.sink = sink  # optional list to collect records (tests/evidence)
    def _emit(self, level, event, **fields):
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "level": level,
               "component": self.component, "correlation_id": get_correlation(), "event": event, **fields}
        if self.sink is not None: self.sink.append(rec)
        print(json.dumps(rec), file=sys.stderr)
        return rec
    def info(self, event, **f): return self._emit("INFO", event, **f)
    def warn(self, event, **f): return self._emit("WARN", event, **f)
    def error(self, event, **f): return self._emit("ERROR", event, **f)
    def audit(self, event, **f): return self._emit("AUDIT", event, **f)
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
