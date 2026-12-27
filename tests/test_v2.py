# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""UEAF v0.2 test suite: isolated execution, supervisor service, new
factories, DUKE integration, integration/recovery/concurrency/reliability
tests, and the socket ResourceWarning regression tests."""
import concurrent.futures, json, os, pathlib, signal, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.request
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "source"))
ROOT = pathlib.Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "source"))

from ueaf import __version__ as UEAF_VERSION
from ueaf import toolchain
from ueaf.errors import BlockedDependency, ExecutionFailed, UEAFError
from ueaf.execution import run_bounded
from ueaf.factories import FACTORIES
from ueaf.registry import ComponentRegistry
from ueaf.security import scan_secrets
from ueaf.workflow import WorkflowEngine
from ueaf.sandbox import run_isolated, run_preferred, sandbox_diagnostics
from ueaf.supervisor_service import SupervisorService
from ueaf.integrations import DukeIntegration, local_duke_server, duke_version, default_duke_root

SANDBOX_READY = sandbox_diagnostics()["status"] == "READY"
DUKE_AVAILABLE = (default_duke_root() / "duke").exists()
IS_ROOT = os.geteuid() == 0


def write_workdir(base, name, files):
    dest = pathlib.Path(base) / name
    dest.mkdir(parents=True, exist_ok=True)
    for fname, content in files.items():
        (dest / fname).write_text(content)
    return dest


# ---------------------------------------------------------------- sandbox
@unittest.skipUnless(SANDBOX_READY, "namespace sandbox runtime unavailable")
class SandboxIsolationTests(unittest.TestCase):
    def test_diagnostics_record_absent_container_runtimes(self):
        d = sandbox_diagnostics()
        self.assertEqual(d["runtime"], "linux-namespaces+unshare+tmpfs")
        self.assertEqual(d["status"], "READY")
        self.assertTrue(d["unshare"])

    def test_pid_namespace_uid_and_proc_isolation(self):
        with tempfile.TemporaryDirectory() as t:
            wd = write_workdir(t, "w", {"proof.py":
                "import os\n"
                "procs = [p for p in os.listdir('/proc') if p.isdigit()]\n"
                "print(f'pid={os.getpid()} uid={os.getuid()} procs={len(procs)}')\n"})
            r = run_isolated(["python3", "proof.py"], wd, timeout=30)
            self.assertTrue(r["ok"], r["stderr"])
            out = r["stdout"]
            pid = int(out.split("pid=")[1].split()[0])
            uid = int(out.split("uid=")[1].split()[0])
            procs = int(out.split("procs=")[1].split()[0])
            self.assertLessEqual(pid, 3)               # deep in a fresh PID namespace
            self.assertLess(procs, 15)                 # cannot see host processes
            if IS_ROOT:
                self.assertEqual(uid, 65534)           # dropped to nobody
            self.assertEqual(r["isolation"]["target_pid_in_ns"], pid)
            self.assertIn("net", r["isolation"]["namespaces"])

    def test_network_none_blocks_external_and_host_loopback(self):
        # A server listening on the HOST loopback must be unreachable from
        # inside a network=none sandbox (fresh net namespace, no routes).
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0)); srv.listen(1)
        port = srv.getsockname()[1]
        try:
            with tempfile.TemporaryDirectory() as t:
                code = (
                    "import socket\n"
                    "def probe(addr):\n"
                    "    s = socket.socket(); s.settimeout(2)\n"
                    "    try:\n"
                    "        s.connect(addr); return 'REACHABLE'\n"
                    "    except Exception as e:\n"
                    "        return type(e).__name__\n"
                    "    finally:\n"
                    "        s.close()\n"
                    f"print('host_loopback:', probe(('127.0.0.1', {port})))\n"
                    "print('external:', probe(('1.1.1.1', 53)))\n")
                wd = write_workdir(t, "w", {"probe.py": code})
                r = run_isolated(["python3", "probe.py"], wd, timeout=30)
                self.assertTrue(r["ok"], r["stderr"])
                self.assertNotIn("REACHABLE", r["stdout"])
        finally:
            srv.close()

    def test_filesystem_isolation_and_copyback(self):
        with tempfile.TemporaryDirectory() as t:
            wd = write_workdir(t, "w", {"proof.py":
                "open('/tmp/sandbox-tmp-marker.txt', 'w').write('x')\n"
                "open('result.txt', 'w').write('from-sandbox')\n"
                "try:\n"
                "    open('/etc/ueaf-sandbox-marker.txt', 'w')\n"
                "    print('etc: WRITABLE')\n"
                "except Exception as e:\n"
                "    print('etc:', type(e).__name__)\n"
                "print('done')\n"})
            r = run_isolated(["python3", "proof.py"], wd, timeout=30)
            self.assertTrue(r["ok"], r["stderr"])
            self.assertIn("etc: PermissionError" if IS_ROOT else "etc:", r["stdout"])
            self.assertFalse(pathlib.Path("/tmp/sandbox-tmp-marker.txt").exists(),
                             "sandbox /tmp leaked onto the host")
            self.assertFalse(pathlib.Path("/etc/ueaf-sandbox-marker.txt").exists())
            self.assertEqual((wd / "result.txt").read_text(), "from-sandbox",
                             "copy-back of the work directory failed")

    def test_memory_limit_enforced(self):
        with tempfile.TemporaryDirectory() as t:
            wd = write_workdir(t, "w", {"hog.py": "x = bytearray(400 * 1024 * 1024)\nprint('allocated')\n"})
            r = run_isolated(["python3", "hog.py"], wd, timeout=30, limits={"mem_mb": 128})
            self.assertFalse(r["ok"])
            self.assertNotIn("allocated", r["stdout"])

    def test_timeout_enforced(self):
        with tempfile.TemporaryDirectory() as t:
            wd = write_workdir(t, "w", {"slow.py": "import time; time.sleep(60)\n"})
            with self.assertRaises(ExecutionFailed):
                run_isolated(["python3", "slow.py"], wd, timeout=3)

    def test_fails_closed_when_runtime_missing(self):
        with tempfile.TemporaryDirectory() as t:
            wd = write_workdir(t, "w", {"x.py": "print(1)\n"})
            real_which = __import__("shutil").which
            with mock.patch("ueaf.sandbox.shutil.which",
                            side_effect=lambda name: None if name == "unshare" else real_which(name)):
                with self.assertRaises(ExecutionFailed):
                    run_isolated(["python3", "x.py"], wd, timeout=10)

    def test_loopback_posture_allows_local_http(self):
        with tempfile.TemporaryDirectory() as t:
            wd = write_workdir(t, "w", {"web.py":
                "from http.server import HTTPServer, BaseHTTPRequestHandler\n"
                "import threading, urllib.request\n"
                "class H(BaseHTTPRequestHandler):\n"
                "    def do_GET(self):\n"
                "        b = b'ok'; self.send_response(200); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b)\n"
                "    def log_message(self, *a): pass\n"
                "srv = HTTPServer(('127.0.0.1', 0), H)\n"
                "threading.Thread(target=srv.serve_forever, daemon=True).start()\n"
                "print('http:', urllib.request.urlopen(f'http://127.0.0.1:{srv.server_address[1]}/', timeout=3).read())\n"
                "srv.shutdown(); srv.server_close()\n"})
            r = run_isolated(["python3", "web.py"], wd, timeout=30, network="loopback")
            self.assertTrue(r["ok"], r["stderr"])
            self.assertIn("http: b'ok'", r["stdout"])
            self.assertEqual(r["isolation"]["network"], "loopback")
            self.assertNotIn("net", r["isolation"]["namespaces"])  # posture recorded honestly


# ---------------------------------------------------------------- factories
class NewFactoryTests(unittest.TestCase):
    def test_lambdaloom_full_pipeline(self):
        with tempfile.TemporaryDirectory() as t:
            f = FACTORIES["lambdaloom"]; dest = pathlib.Path(t) / "ll"
            gen = f.generate(dest)
            self.assertIn("handler.py", gen["generated"])
            self.assertIn("template.yaml", gen["generated"])
            self.assertIn("python3.12", (dest / "template.yaml").read_text())
            built = f.build(dest); self.assertIn("execution", built)
            tested = f.test(dest); self.assertEqual(tested["tests"], "unittest ok")
            if SANDBOX_READY:
                self.assertEqual(tested["execution"]["runtime"], "linux-namespaces+unshare+tmpfs")

    def test_lambdaloom_handler_contract_direct(self):
        with tempfile.TemporaryDirectory() as t:
            f = FACTORIES["lambdaloom"]; dest = pathlib.Path(t) / "ll"
            f.generate(dest)
            sys.path.insert(0, str(dest))
            try:
                import handler
                r = handler.lambda_handler({"action": "sum", "numbers": [2, 3]})
                self.assertEqual(json.loads(r["body"])["sum"], 5.0)
                self.assertEqual(handler.lambda_handler({"action": "bogus"})["statusCode"], 400)
            finally:
                sys.path.remove(str(dest)); sys.modules.pop("handler", None)

    def test_oracleforge_generate_and_validate(self):
        with tempfile.TemporaryDirectory() as t:
            f = FACTORIES["oracleforge"]; dest = pathlib.Path(t) / "of"
            gen = f.generate(dest)
            self.assertTrue(any(p.endswith("App.java") for p in gen["generated"]))
            self.assertEqual(f.validate_source(dest), [])

    def test_oracleforge_esc_line_is_valid_java(self):
        # Regression (v0.2.1): the generated esc() line was under-escaped in
        # the Python template, so javac rejected it on JDK hosts ('illegal
        # character'). Build the expected Java text from parts so this test
        # file cannot re-introduce the same encoding confusion.
        q, b = '"', "\\"
        expected = (f"return s.replace({q}{b}{b}{q}, {q}{b}{b}{b}{b}{q})"
                    f".replace({q}{b}{q}{q}, {q}{b}{b}{b}{q}{q});")
        with tempfile.TemporaryDirectory() as t:
            f = FACTORIES["oracleforge"]; dest = pathlib.Path(t) / "of"
            f.generate(dest)
            app = (dest / "src/main/java/com/java1kind/oracleforge/App.java").read_text()
            self.assertIn(expected, app)

    def test_oracleforge_validator_catches_stray_backslash(self):
        # The lexical scanner in validate_source must flag the pre-fix
        # defect shape even on hosts without a JDK.
        from ueaf.factories import _java_literal_problems
        q, b = '"', "\\"
        broken = f"return s.replace({q}{b}{q}, {q}{b}{b}{q});"
        problems = _java_literal_problems(broken, "App.java")
        self.assertTrue(any("backslash outside string literal" in p for p in problems))

    def test_oracleforge_blocked_without_jdk(self):
        if toolchain.detect("java")["status"] == "READY":
            self.skipTest("JDK present - blocked path not applicable")
        with tempfile.TemporaryDirectory() as t:
            f = FACTORIES["oracleforge"]; dest = pathlib.Path(t) / "of"
            f.generate(dest)
            with self.assertRaises(BlockedDependency) as cm:
                f.build(dest)
            self.assertIn("BLOCKED_DEPENDENCY", str(cm.exception))
            with self.assertRaises(BlockedDependency):
                f.test(dest)

    def test_registry_reflects_new_factories(self):
        reg = ComponentRegistry(); reg.load_directory(ROOT / "factories")
        self.assertEqual(reg.get("lambdaloom")["implementation_status"], "implemented")
        self.assertEqual(reg.get("oracleforge")["implementation_status"], "implemented_toolchain_blocked")
        caps = reg.capabilities()
        self.assertEqual(caps["lambda:invoke"], ["lambdaloom"])
        self.assertEqual(caps["records:serve"], ["oracleforge"])


# ---------------------------------------------------------------- DUKE integration
@unittest.skipUnless(DUKE_AVAILABLE, "DUKE source tree not available")
class DukeIntegrationTests(unittest.TestCase):
    def test_contract_verification_live(self):
        with tempfile.TemporaryDirectory() as t:
            with local_duke_server(t) as (base, store):
                from duke.core.tasks import TaskManager
                task = TaskManager(store).create("default", "UEAF v0.2 probe", {"type": "local"})
                report = DukeIntegration(base).verify_contract(expected_task_id=task.id)
                self.assertTrue(report["passed"], json.dumps(report["checks"], indent=1))
                self.assertTrue(report["version_matches_contract"])
                self.assertEqual(report["system_version"], duke_version())
                self.assertEqual(len([c for c in report["checks"].values() if c]), len(report["checks"]))

    def test_adapter_refuses_non_loopback(self):
        with self.assertRaises(UEAFError):
            DukeIntegration("http://192.0.2.10:8785")
        with self.assertRaises(UEAFError):
            DukeIntegration("https://duke.example.com")

    def test_contract_failure_is_detected_not_passed(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        class Bad(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"status": "wrong", "service": "not-duke"}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            def log_message(self, *a): pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Bad)
        th = threading.Thread(target=server.serve_forever, daemon=True); th.start()
        try:
            report = DukeIntegration(f"http://127.0.0.1:{server.server_address[1]}").verify_contract()
            self.assertFalse(report["passed"])
            self.assertFalse(report["checks"]["endpoint:health"])
        finally:
            server.shutdown(); server.server_close(); th.join(timeout=5)

    def test_workflow_end_to_end_with_duke_step(self):
        with tempfile.TemporaryDirectory() as t:
            with local_duke_server(pathlib.Path(t) / "duke") as (base, store):
                adapter = DukeIntegration(base)
                eng = WorkflowEngine(pathlib.Path(t) / "wf.db")
                self.addCleanup(eng.close)
                spec = {"steps": [
                    {"id": "gen", "depends_on": [], "retries": 0},
                    {"id": "duke-contract", "depends_on": ["gen"], "retries": 0},
                    {"id": "scan", "depends_on": ["duke-contract"], "retries": 0}]}
                dest = pathlib.Path(t) / "ll"
                handlers = {
                    "gen": lambda ctx: str(FACTORIES["lambdaloom"].generate(dest)),
                    "duke-contract": adapter.workflow_handler,
                    "scan": lambda ctx: f"{len(scan_secrets(dest))} findings"}
                wf, _ = eng.create(spec, idempotency_key="duke-e2e")
                out = eng.run(wf, handlers)
                self.assertEqual(out["final_state"], "SUCCEEDED")
                self.assertEqual(out["steps"]["scan"]["detail"], "0 findings")


# ---------------------------------------------------------------- supervisor service
class SupervisorServiceTests(unittest.TestCase):
    def _service(self, run_dir, max_restarts=3):
        worker = [sys.executable, "-m", "ueaf.supervisor_service", "worker",
                  "--heartbeat-file", str(pathlib.Path(run_dir) / "heartbeat.txt"),
                  "--interval", "0.2"]
        return SupervisorService(run_dir, worker, stale_seconds=2.0,
                                 max_restarts=max_restarts, backoff_base=0.1, backoff_cap=0.5)

    def test_recovers_crashed_worker_and_persists_state(self):
        with tempfile.TemporaryDirectory() as t:
            svc = self._service(t)
            pid = svc.start_worker()
            try:
                time.sleep(0.6)
                self.assertEqual(svc.tick(), "RUNNING")
                self.assertEqual(svc.state["restarts"], 0)
                os.kill(pid, signal.SIGKILL)
                for _ in range(20):
                    if svc._proc is not None and svc._proc.pid != pid:
                        break
                    svc.tick(); time.sleep(0.2)
                self.assertEqual(svc.state["restarts"], 1)
                self.assertNotEqual(svc.state["worker_pid"], pid)
                self.assertTrue(svc.status()["worker_alive"])
                # State survives a fresh service object on the same run dir.
                svc2 = self._service(t)
                self.assertEqual(svc2.state["restarts"], 1)
                kinds = [e["kind"] for e in svc2.state["events"]]
                self.assertIn("worker_restarted", kinds)
            finally:
                svc.stop_worker()

    def test_recovery_exhaustion_is_terminal(self):
        with tempfile.TemporaryDirectory() as t:
            worker = [sys.executable, "-m", "ueaf.supervisor_service", "worker",
                      "--heartbeat-file", str(pathlib.Path(t) / "heartbeat.txt"),
                      "--interval", "0.2", "--crash-after", "0.3"]
            svc = SupervisorService(t, worker, stale_seconds=2.0, max_restarts=2,
                                    backoff_base=0.05, backoff_cap=0.1)
            svc.start_worker()
            deadline = time.time() + 30
            status = None
            while time.time() < deadline:
                status = svc.tick()
                if status == "RECOVERY_EXHAUSTED":
                    break
                time.sleep(0.3)
            svc.stop_worker()
            self.assertEqual(status, "RECOVERY_EXHAUSTED")
            self.assertEqual(svc.state["restarts"], 2)

    def test_daemon_http_api_and_graceful_shutdown(self):
        with tempfile.TemporaryDirectory() as t:
            run_dir = pathlib.Path(t) / "run"
            sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
            env = dict(os.environ); env["PYTHONPATH"] = str(ROOT / "source")
            proc = subprocess.Popen(
                [sys.executable, "-m", "ueaf", "supervisor", "serve",
                 "--run-dir", str(run_dir), "--port", str(port)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                env=env, start_new_session=True)
            def get(path, method="GET"):
                req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
                with urllib.request.urlopen(req, timeout=5) as r:
                    return json.loads(r.read())
            try:
                health = None
                for _ in range(60):
                    try:
                        health = get("/health"); break
                    except Exception:
                        time.sleep(0.25)
                self.assertIsNotNone(health, "supervisor daemon did not come up")
                self.assertEqual(health["service"], "ueaf-supervisor")
                self.assertEqual(health["version"], UEAF_VERSION)
                status = get("/status")
                self.assertTrue(status["worker_alive"], status)
                restarted = get("/restart", "POST")
                self.assertTrue(restarted["restarted"])
                self.assertEqual(get("/status")["manual_restarts"], 1)
                with self.assertRaises(Exception):
                    get("/no-such-route")
            finally:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL); proc.wait(timeout=5)
                    self.fail("supervisor daemon needed SIGKILL - graceful shutdown broken")
                if proc.stdout is not None:
                    proc.stdout.close()  # pipe hygiene: an unclosed Popen stdout is itself a ResourceWarning
            self.assertEqual(proc.returncode, 0)
            state = json.loads((run_dir / "state.json").read_text())
            self.assertEqual(state["status"], "STOPPED")
            self.assertFalse((run_dir / "supervisor.pid").exists())


# ---------------------------------------------------------------- recovery
class RecoveryTests(unittest.TestCase):
    def test_workflow_state_survives_engine_restart(self):
        with tempfile.TemporaryDirectory() as t:
            db = pathlib.Path(t) / "wf.db"
            eng = WorkflowEngine(db)
            wf, created = eng.create({"steps": [{"id": "a"}, {"id": "b", "depends_on": ["a"]}]},
                                     idempotency_key="durable-1")
            self.assertTrue(created)
            eng.close()  # simulate process death before running; state is durable in SQLite
            eng2 = WorkflowEngine(db)
            self.addCleanup(eng2.close)
            wf2, created2 = eng2.create({"steps": [{"id": "a"}]}, idempotency_key="durable-1")
            self.assertFalse(created2)
            self.assertEqual(wf2, wf)
            out = eng2.run(wf, {"a": lambda ctx: "A", "b": lambda ctx: "B"})
            self.assertEqual(out["final_state"], "SUCCEEDED")

    def test_failed_workflow_evidence_survives_restart(self):
        with tempfile.TemporaryDirectory() as t:
            db = pathlib.Path(t) / "wf.db"
            eng = WorkflowEngine(db)
            wf, _ = eng.create({"steps": [{"id": "boom"}]}, idempotency_key="fail-1")
            def boom(ctx): raise RuntimeError("injected failure")
            out = eng.run(wf, {"boom": boom})
            self.assertEqual(out["final_state"], "FAILED")
            eng.close()
            eng2 = WorkflowEngine(db)
            self.addCleanup(eng2.close)
            transitions = eng2.transitions(wf)
            self.assertTrue(any(to == "FAILED" for _, _, to, _ in transitions))
            rows = eng2.db.execute("SELECT ok, detail FROM step_results WHERE workflow_id=?", (wf,)).fetchall()
            self.assertEqual(rows[0][0], 0)
            self.assertIn("injected failure", rows[0][1])


# ---------------------------------------------------------------- concurrency
class ConcurrencyTests(unittest.TestCase):
    @unittest.skipUnless(SANDBOX_READY, "namespace sandbox runtime unavailable")
    def test_parallel_isolated_runs_are_independent(self):
        with tempfile.TemporaryDirectory() as t:
            def job(i):
                wd = write_workdir(t, f"w{i}", {"p.py":
                    f"open('out.txt', 'w').write('run-{i}')\nprint('run-{i}')\n"})
                r = run_isolated(["python3", "p.py"], wd, timeout=60)
                return i, r["ok"], (wd / "out.txt").read_text()
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                results = list(ex.map(job, range(4)))
            for i, ok, content in results:
                self.assertTrue(ok)
                self.assertEqual(content, f"run-{i}")

    def test_parallel_workflows_on_separate_engines(self):
        with tempfile.TemporaryDirectory() as t:
            def job(i):
                eng = WorkflowEngine(pathlib.Path(t) / f"wf{i}.db")
                try:
                    wf, _ = eng.create({"steps": [{"id": "a"}, {"id": "b", "depends_on": ["a"]}]},
                                       idempotency_key=f"c-{i}")
                    return eng.run(wf, {"a": lambda ctx: "A", "b": lambda ctx: "B"})["final_state"]
                finally:
                    eng.close()
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                self.assertEqual(list(ex.map(job, range(4))), ["SUCCEEDED"] * 4)

    @unittest.skipUnless(DUKE_AVAILABLE, "DUKE source tree not available")
    def test_concurrent_contract_verifications(self):
        with tempfile.TemporaryDirectory() as t:
            with local_duke_server(t) as (base, store):
                adapter = DukeIntegration(base)
                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
                    reports = list(ex.map(lambda _: adapter.verify_contract(), range(3)))
                self.assertTrue(all(r["passed"] for r in reports))


# ---------------------------------------------------------------- reliability
class ReliabilityTests(unittest.TestCase):
    def test_demo_is_repeatable(self):
        from ueaf.demo import run_demo
        with tempfile.TemporaryDirectory() as t:
            outs = []
            for i in range(2):
                out = run_demo(pathlib.Path(t) / f"demo{i}", ROOT / "factories")
                outs.append(out)
            for out in outs:
                self.assertEqual(out["workflow"]["final_state"], "SUCCEEDED")
                self.assertEqual(out["qualification"]["verdict"], "QUALIFIED_WITHIN_SCOPE")
                self.assertEqual(out["secret_findings"], [])
            self.assertEqual(outs[0]["qualification"]["blocked_components"],
                             outs[1]["qualification"]["blocked_components"])

    def test_flaky_step_recovers_within_retry_budget(self):
        with tempfile.TemporaryDirectory() as t:
            eng = WorkflowEngine(pathlib.Path(t) / "wf.db")
            self.addCleanup(eng.close)
            wf, _ = eng.create({"steps": [{"id": "flaky", "retries": 2}]}, idempotency_key="flaky")
            attempts = {"n": 0}
            def flaky(ctx):
                attempts["n"] += 1
                if attempts["n"] < 3:
                    raise RuntimeError(f"fail {attempts['n']}")
                return "recovered"
            out = eng.run(wf, {"flaky": flaky})
            self.assertEqual(out["final_state"], "SUCCEEDED")
            self.assertEqual(out["steps"]["flaky"]["attempts"], 3)

    def test_lambdaloom_pipeline_repeated(self):
        with tempfile.TemporaryDirectory() as t:
            for i in range(3):
                dest = pathlib.Path(t) / f"ll{i}"
                FACTORIES["lambdaloom"].generate(dest)
                FACTORIES["lambdaloom"].build(dest)
                self.assertTrue(FACTORIES["lambdaloom"].test(dest))

    def test_run_preferred_records_isolation_mode(self):
        with tempfile.TemporaryDirectory() as t:
            wd = write_workdir(t, "w", {"x.py": "print('hi')\n"})
            r = run_preferred(["python3", "x.py"], wd, timeout=30)
            self.assertTrue(r["ok"])
            if SANDBOX_READY:
                self.assertEqual(r["isolation"]["runtime"], "linux-namespaces+unshare+tmpfs")
            else:
                self.assertEqual(r["isolation"]["runtime"], "bounded_fallback_sandbox_unavailable")


# ---------------------------------------------------------------- socket hygiene (the v0.2 fix)
class SocketHygieneTests(unittest.TestCase):
    """Regression: v0.1 generated JAXNexus tests leaked the listening socket
    (tearDownClass called shutdown() but never server_close()), producing
    'ResourceWarning: unclosed socket'. These tests run the generated suites
    with ResourceWarning promoted to an error."""

    def _run_generated_suite_as_error(self, fid, dest):
        r = run_bounded(["python3", "-W", "error::ResourceWarning", "-m", "unittest"],
                        cwd=dest, timeout=180)
        self.assertTrue(r["ok"], r["stderr"][-1500:])
        self.assertNotIn("ResourceWarning", r["stderr"])

    def test_jaxnexus_generated_suite_no_resource_warning(self):
        with tempfile.TemporaryDirectory() as t:
            dest = pathlib.Path(t) / "jx"
            FACTORIES["jaxnexus"].generate(dest)
            self._run_generated_suite_as_error("jaxnexus", dest)

    def test_lambdaloom_generated_suite_no_resource_warning(self):
        with tempfile.TemporaryDirectory() as t:
            dest = pathlib.Path(t) / "ll"
            FACTORIES["lambdaloom"].generate(dest)
            self._run_generated_suite_as_error("lambdaloom", dest)

    @unittest.skipUnless(DUKE_AVAILABLE, "DUKE source tree not available")
    def test_duke_server_socket_closed_on_exit(self):
        with tempfile.TemporaryDirectory() as t:
            with local_duke_server(t) as (base, store):
                port = int(base.rsplit(":", 1)[1])
                with urllib.request.urlopen(base + "/health", timeout=5) as r:
                    self.assertEqual(json.loads(r.read())["status"], "ok")
            s = socket.socket(); s.settimeout(2)
            try:
                with self.assertRaises(OSError):
                    s.connect(("127.0.0.1", port))
            finally:
                s.close()

    def test_no_private_key_material_in_source_tree(self):
        # SEC-01 guard: the platform source must never carry key material.
        # (tests/ is excluded: it contains header-only fixture strings used
        # to prove the scanner works; no real key material anywhere.)
        for sub in ("source", "factories", "integrations", "security"):
            findings = scan_secrets(ROOT / sub)
            key_findings = [f for f in findings if f["pattern"] == "private_key"]
            self.assertEqual(key_findings, [], f"{sub}: {key_findings}")


if __name__ == "__main__":
    unittest.main()
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
