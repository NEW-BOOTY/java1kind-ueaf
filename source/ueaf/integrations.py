# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Verified ecosystem integrations (v0.2).

DUKE (Dynamic Universal Knowledge Engine) is the first JAVA1KIND™ system
integrated through a verified API contract, per the INTEGRATION-MATRIX rule:
source/API location identified, version verified, security model inspected,
written contract (integrations/duke/contract.json), an adapter (this module),
and independent + end-to-end tests with retained evidence.

Security posture, stated plainly: DUKE's local profile serves its REST API
with NO authentication and documents that it must not be exposed beyond
localhost. The adapter therefore REFUSES any non-loopback base URL, and the
local test/hosting helper binds 127.0.0.1 only.
"""
import contextlib, json, os, pathlib, sys, threading, urllib.error, urllib.parse, urllib.request
from http.server import ThreadingHTTPServer

from .errors import UEAFError

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_CONTRACT = ROOT / "integrations" / "duke" / "contract.json"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

_TYPES = {"string": str, "integer": int, "number": (int, float),
          "boolean": bool, "object": dict, "array": list}


def default_duke_root():
    env = os.environ.get("UEAF_DUKE_ROOT")
    if env:
        return pathlib.Path(env)
    return pathlib.Path.home() / "workspace" / "duke"


def duke_version(duke_root=None):
    """Read DUKE's own version from its package (not from our contract)."""
    root = pathlib.Path(duke_root or default_duke_root())
    init = root / "duke" / "__init__.py"
    if not init.exists():
        raise UEAFError(f"DUKE source tree not found at {root}")
    for line in init.read_text().splitlines():
        if line.startswith("__version__"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise UEAFError("DUKE __version__ not found")


def _schema_errors(data, schema):
    errors = []
    if schema.get("root_type"):
        expected = _TYPES[schema["root_type"]]
        if not isinstance(data, expected) or (schema["root_type"] == "integer" and isinstance(data, bool)):
            return [f"root: expected {schema['root_type']}"]
        return []
    if not isinstance(data, dict):
        return ["root: expected object"]
    for field in schema.get("required", []):
        if field not in data:
            errors.append(f"missing required field: {field}")
    for field, tname in (schema.get("properties") or {}).items():
        if field in data and tname in _TYPES:
            if not isinstance(data[field], _TYPES[tname]) or (tname == "integer" and isinstance(data[field], bool)):
                errors.append(f"field {field}: expected {tname}")
    for field, value in (schema.get("values") or {}).items():
        if data.get(field) != value:
            errors.append(f"field {field}: expected value {value!r}, got {data.get(field)!r}")
    return errors


class DukeIntegration:
    """Adapter for DUKE's REST API, gated by the written contract."""

    def __init__(self, base_url, contract_path=None, timeout=5):
        parsed = urllib.parse.urlparse(base_url)
        if parsed.hostname not in LOOPBACK_HOSTS:
            raise UEAFError(
                f"DUKE adapter refuses non-loopback base URL {base_url!r}: "
                "DUKE's local profile has no authentication (see contract)")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.contract = json.loads(
            pathlib.Path(contract_path or DEFAULT_CONTRACT).read_text())

    def _get(self, path, retries=2):
        last = None
        for _ in range(retries + 1):
            req = urllib.request.Request(self.base_url + path,
                                         headers={"Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return resp.status, json.loads(resp.read().decode())
            except urllib.error.HTTPError as e:
                try:
                    return e.code, json.loads(e.read().decode())
                except Exception:  # noqa: BLE001 - non-JSON error body is itself evidence
                    return e.code, None
            except Exception as e:  # noqa: BLE001 - retried, then reported
                last = e
        raise UEAFError(f"DUKE GET {path} failed after retries: {last}")

    def health(self):
        return self._get("/health")

    def status(self):
        return self._get("/api/status")

    def tasks(self):
        return self._get("/api/tasks")

    def verify_contract(self, expected_task_id=None):
        """Run every contract check against the LIVE server. Returns a report
        dict; 'passed' is True only if every check passed."""
        checks = {}
        observed = {}
        for ep in self.contract["endpoints"]:
            key = f"endpoint:{ep['id']}"
            try:
                status, data = self._get(ep["path"])
                observed[key] = {"status": status, "sample": data if ep["id"] != "status" else
                                 {k: data.get(k) for k in ("task_count", "completed", "audit_chain_valid")} if isinstance(data, dict) else data}
                errors = _schema_errors(data, ep["response_schema"]) if data is not None else ["no JSON body"]
                checks[key] = (status == ep["expect_status"] and not errors)
                if errors:
                    observed[key]["schema_errors"] = errors
            except UEAFError as e:
                checks[key] = False
                observed[key] = {"error": str(e)}
        for ep in self.contract["error_contract"]:
            key = f"error:{ep['id']}"
            try:
                status, data = self._get(ep["path"])
                errors = _schema_errors(data, ep["response_schema"]) if data is not None else ["no JSON body"]
                checks[key] = (status == ep["expect_status"] and not errors)
                observed[key] = {"status": status, "sample": data}
            except UEAFError as e:
                checks[key] = False
                observed[key] = {"error": str(e)}
        if expected_task_id is not None:
            try:
                _, tasks = self.tasks()
                checks["cross_boundary:task_visible_via_http"] = any(
                    t.get("id") == expected_task_id for t in (tasks or []))
            except UEAFError:
                checks["cross_boundary:task_visible_via_http"] = False
        return {"system": self.contract["system"]["id"],
                "contract": self.contract["contract_id"],
                "system_version": duke_version(),
                "version_matches_contract": duke_version() == self.contract["system"]["version_tested"],
                "checks": checks, "observed": observed,
                "passed": all(checks.values()) and duke_version() == self.contract["system"]["version_tested"]}

    def workflow_handler(self, ctx):
        """UEAF workflow step handler: contract verification as a step."""
        report = self.verify_contract()
        if not report["passed"]:
            failed = [k for k, v in report["checks"].items() if not v]
            raise RuntimeError(f"DUKE contract verification failed: {failed}")
        return (f"DUKE {report['system_version']} contract "
                f"{report['contract']} verified: {len(report['checks'])} checks passed")


@contextlib.contextmanager
def local_duke_server(workdir, duke_root=None):
    """Host the REAL DUKE dashboard server on an ephemeral loopback port.

    Yields (base_url, store). The server socket is shut down AND closed on
    exit (the v0.2 socket-hygiene rule applies to UEAF's own servers too).
    """
    root = pathlib.Path(duke_root or default_duke_root())
    if not (root / "duke").exists():
        raise UEAFError(f"DUKE source tree not found at {root}")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from duke.core.store import Store
    from duke.core.dashboard import make_handler
    workdir = pathlib.Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    store = Store(str(workdir / "duke-integration.db"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store, "default"))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", store
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
