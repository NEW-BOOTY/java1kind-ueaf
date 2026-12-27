# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Supervisor as an independently managed service (v0.2 upgrade).

v0.1 shipped a Supervisor *class* used in-process by tests. v0.2 promotes it
to a standalone daemon that manages a worker process from OUTSIDE it:

  * Separate OS process (own PID, own lifecycle) — started via
    deployment/supervisor-start.sh (setsid + pidfile, works anywhere) or
    deployment/ueaf-supervisor.service (systemd, where systemd is PID 1).
  * Worker liveness = process poll + heartbeat-file freshness (the worker
    writes the heartbeat via the built-in worker entry, or any program that
    touches the heartbeat path).
  * Bounded restarts with exponential backoff and a hard cap; beyond the cap
    the service reports RECOVERY_EXHAUSTED and stops — it never loops forever
    and never escalates its own privileges.
  * Durable state: every transition is persisted to <run_dir>/state.json
    (atomic rename), so the service's view survives its own restart and can
    be audited after the fact.
  * Loopback HTTP API (stdlib only, 127.0.0.1): GET /health, GET /status,
    POST /restart. No authentication — documented local-profile limitation,
    exactly like DUKE's dashboard; do not expose beyond localhost.
  * Graceful shutdown on SIGTERM/SIGINT: stop the worker, persist state,
    close the server socket (no leaked sockets — see the v0.2 socket fix).

Usage:
  python3 -m ueaf supervisor serve --run-dir DIR [--port 8791]
                                   [--worker-cmd "python3 -m ueaf.supervisor_service worker ..."]
  python3 -m ueaf.supervisor_service worker --heartbeat-file F [--interval 1]
                                            [--crash-after SECONDS]
"""
import argparse, json, os, pathlib, signal, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .supervisor import write_heartbeat

DEFAULT_PORT = 8791
SERVICE_NAME = "ueaf-supervisor"


class SupervisorService:
    def __init__(self, run_dir, worker_argv, stale_seconds=5.0, max_restarts=3,
                 backoff_base=0.5, backoff_cap=4.0, logger=None):
        self.run_dir = pathlib.Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.worker_argv = list(worker_argv)
        self.heartbeat_path = self.run_dir / "heartbeat.txt"
        self.state_path = self.run_dir / "state.json"
        self.worker_log_path = self.run_dir / "worker.log"
        self.stale_seconds = stale_seconds
        self.max_restarts = max_restarts
        self.backoff_base = backoff_base
        self.backoff_cap = backoff_cap
        self.log = logger
        self._proc = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.state = self._load_state()

    # ---- durable state -------------------------------------------------
    def _load_state(self):
        if self.state_path.exists():
            try:
                s = json.loads(self.state_path.read_text())
                s.setdefault("events", [])
                return s
            except (ValueError, OSError):
                pass
        return {"service": SERVICE_NAME, "version": __version__,
                "status": "STARTING", "restarts": 0, "manual_restarts": 0,
                "worker_pid": None, "started_at": time.time(),
                "last_event": None, "events": []}

    def _save_state(self):
        tmp = self.state_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.state, indent=1))
        os.replace(tmp, self.state_path)

    def _event(self, kind, **fields):
        ev = {"ts": time.time(), "kind": kind, **fields}
        self.state["events"] = (self.state.get("events") or [])[-99:] + [ev]
        self.state["last_event"] = ev
        self._save_state()
        if self.log:
            self.log.info("supervisor_" + kind, **fields)

    # ---- worker lifecycle ----------------------------------------------
    def start_worker(self, reason="initial"):
        with self._lock:
            logf = open(self.worker_log_path, "ab")
            try:
                self._proc = subprocess.Popen(
                    self.worker_argv, stdout=logf, stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL, start_new_session=True)
            finally:
                logf.close()
            self.state["worker_pid"] = self._proc.pid
            self.state["status"] = "RUNNING"
            self._worker_started_at = time.time()
            self._event("worker_started", pid=self._proc.pid, reason=reason)
            return self._proc.pid

    def stop_worker(self):
        with self._lock:
            proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=5)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.state["worker_pid"] = None

    def heartbeat_age(self):
        if not self.heartbeat_path.exists():
            return None
        return time.time() - self.heartbeat_path.stat().st_mtime

    def tick(self):
        """One monitor step. Returns the current status string."""
        alive = self._proc is not None and self._proc.poll() is None
        age = self.heartbeat_age()
        fresh = age is not None and age <= self.stale_seconds
        # Startup grace: a just-started worker has had no chance to write its
        # first heartbeat yet — treating age=None as stale inside the grace
        # window kills healthy workers in a restart loop (found in v0.2
        # service testing; the first worker was restarted after 0.5s).
        worker_age = time.time() - getattr(self, "_worker_started_at", 0)
        if alive and (fresh or worker_age < self.stale_seconds):
            if self.state["status"] != "RUNNING":
                self.state["status"] = "RUNNING"
                self._save_state()
            return "RUNNING"
        if self.state["restarts"] >= self.max_restarts:
            if self.state["status"] != "RECOVERY_EXHAUSTED":
                self.state["status"] = "RECOVERY_EXHAUSTED"
                self._event("recovery_exhausted", restarts=self.state["restarts"],
                            worker_alive=alive, heartbeat_age_s=age)
            return "RECOVERY_EXHAUSTED"
        # Worker dead or heartbeat stale: bounded restart with backoff.
        backoff = min(self.backoff_cap,
                      self.backoff_base * (2 ** self.state["restarts"]))
        self.stop_worker()
        if backoff:
            time.sleep(backoff)
        self.state["restarts"] += 1
        self.start_worker(reason="heartbeat_stale" if alive else "worker_exited")
        self._event("worker_restarted", restarts=self.state["restarts"],
                    backoff_s=backoff, heartbeat_age_s=age)
        return "RESTARTED"

    def manual_restart(self):
        self.stop_worker()
        self.state["manual_restarts"] += 1
        pid = self.start_worker(reason="manual")
        self._event("manual_restart", pid=pid,
                    manual_restarts=self.state["manual_restarts"])
        return pid

    def status(self):
        age = self.heartbeat_age()
        return {**self.state,
                "heartbeat_age_s": None if age is None else round(age, 2),
                "worker_alive": self._proc is not None and self._proc.poll() is None,
                "max_restarts": self.max_restarts,
                "stale_seconds": self.stale_seconds}

    # ---- serving ---------------------------------------------------------
    def serve_forever(self, host="127.0.0.1", port=DEFAULT_PORT, tick_interval=0.5):
        (self.run_dir / "supervisor.pid").write_text(str(os.getpid()))
        self.start_worker(reason="service_start")

        service = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, obj, code=200):
                body = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/health":
                    self._json({"status": "ok", "service": SERVICE_NAME,
                                "version": __version__,
                                "worker_status": service.state["status"]})
                elif self.path == "/status":
                    self._json(service.status())
                else:
                    self._json({"error": "not found"}, 404)

            def do_POST(self):
                if self.path == "/restart":
                    pid = service.manual_restart()
                    self._json({"restarted": True, "worker_pid": pid})
                else:
                    self._json({"error": "not found"}, 404)

        def monitor():
            while not self._stop.is_set():
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001 - monitor must survive
                    self._event("monitor_error", error=f"{type(e).__name__}: {e}")
                self._stop.wait(tick_interval)

        thread = threading.Thread(target=monitor, daemon=True, name="ueaf-supervisor-monitor")
        thread.start()
        server = ThreadingHTTPServer((host, port), Handler)

        def _shutdown_handler(signum, frame):
            threading.Thread(target=server.shutdown, daemon=True).start()

        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                signal.signal(sig, _shutdown_handler)
            except (ValueError, OSError):
                pass  # not the main thread (tests embed the service) — caller owns signals
        try:
            server.serve_forever(poll_interval=0.2)
        finally:
            server.server_close()
            self._stop.set()
            self.stop_worker()
            self.state["status"] = "STOPPED"
            self._event("service_stopped")
            try:
                (self.run_dir / "supervisor.pid").unlink()
            except OSError:
                pass


def run_worker(heartbeat_file, interval=1.0, crash_after=None):
    """Built-in managed worker: heartbeats until killed (or --crash-after)."""
    started = time.time()
    while True:
        write_heartbeat(heartbeat_file)
        if crash_after is not None and (time.time() - started) >= crash_after:
            print(f"worker exiting by --crash-after={crash_after}", flush=True)
            return 3
        time.sleep(interval)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ueaf-supervisor-service")
    sub = ap.add_subparsers(dest="cmd", required=True)
    wk = sub.add_parser("worker")
    wk.add_argument("--heartbeat-file", required=True)
    wk.add_argument("--interval", type=float, default=1.0)
    wk.add_argument("--crash-after", type=float, default=None)
    args = ap.parse_args(argv)
    if args.cmd == "worker":
        return run_worker(args.heartbeat_file, args.interval, args.crash_after)
    return 2


if __name__ == "__main__":
    sys.exit(main())
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
