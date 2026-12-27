# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""UEAF test suite: unit, integration, failure-injection, and synergy gates S1-S10."""
import json, pathlib, sys, tempfile, time, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "source"))
from ueaf.registry import ComponentRegistry
from ueaf.identity import IdentityService
from ueaf.policy import PolicyEngine
from ueaf.workflow import WorkflowEngine
from ueaf.factories import FACTORIES
from ueaf.security import scan_secrets, generate_sbom
from ueaf.artifacts import build_manifest, verify_manifest
from ueaf.licensing import LicenseManager
from ueaf.supervisor import Supervisor, write_heartbeat
from ueaf.demo import run_demo, plan_from_capabilities
from ueaf.log import Logger, set_correlation
from ueaf import toolchain
from ueaf.errors import ValidationError, AuthorizationError, PolicyDenied, BlockedDependency
ROOT = pathlib.Path(__file__).resolve().parents[1]

def load_registry():
    reg = ComponentRegistry(); reg.load_directory(ROOT / "factories"); return reg

class RegistryTests(unittest.TestCase):
    def test_loads_all_eight_factories(self):
        self.assertEqual(len(load_registry().list_ids()), 8)
    def test_rejects_malformed_manifest(self):
        with self.assertRaises(ValidationError):
            ComponentRegistry().register({"id": "x"})
    def test_rejects_dependency_cycle(self):
        reg = ComponentRegistry()
        a = json.loads((ROOT / "factories/jaxnexus/component.json").read_text()); a["id"] = "a"; a["dependencies"] = ["b"]
        b = json.loads((ROOT / "factories/jaxnexus/component.json").read_text()); b["id"] = "b"; b["dependencies"] = ["a"]
        reg.register_lenient(a)
        with self.assertRaises(ValidationError):
            reg.register_lenient(b)
    def test_rejects_unknown_dependency_on_directory_load(self):
        with tempfile.TemporaryDirectory() as t:
            m = json.loads((ROOT / "factories/jaxnexus/component.json").read_text()); m["dependencies"] = ["ghost"]
            (pathlib.Path(t) / "component.json").write_text(json.dumps(m))
            with self.assertRaises(ValidationError):
                ComponentRegistry().load_directory(t)

class IdentityPolicyTests(unittest.TestCase):
    def test_rbac(self):
        ids = IdentityService(); tok = ids.create_user("op", "operator")
        self.assertTrue(ids.authorize("op", tok, "factory:build"))
        with self.assertRaises(AuthorizationError): ids.authorize("op", tok, "nonexistent:perm")
        with self.assertRaises(AuthorizationError): ids.authenticate("op", "wrong")
    def test_policy_denies_secret_artifacts(self):  # Gate S2 (unit half)
        with self.assertRaises(PolicyDenied):
            PolicyEngine().evaluate("deny_secrets_in_artifacts", {"secret_findings": [{"file": "x"}]})
    def test_policy_requires_approval_for_deploy(self):
        with self.assertRaises(PolicyDenied):
            PolicyEngine().evaluate("require_approval_for_deploy", {"action": "deploy", "approved": False})
        self.assertTrue(PolicyEngine().evaluate("require_approval_for_deploy", {"action": "deploy", "approved": True}))

class ToolchainTests(unittest.TestCase):
    def test_python_and_node_ready(self):
        self.assertEqual(toolchain.detect("python")["status"], "READY")
        self.assertEqual(toolchain.detect("javascript")["status"], "READY")
    def test_missing_toolchain_is_blocked_not_success(self):
        d = toolchain.detect("java")
        if d["status"] != "READY":
            self.assertEqual(d["status"], "BLOCKED_DEPENDENCY")
            self.assertTrue(d["remediation"])

class FactoryTests(unittest.TestCase):
    def test_both_factories_generate_build_test(self):
        # v0.2: four factories. Toolchain-ready factories must fully
        # generate/build/test; a toolchain-blocked factory (OracleForge
        # without a JDK) must generate and then raise BlockedDependency -
        # an honest block, never a simulated pass.
        with tempfile.TemporaryDirectory() as t:
            for fid, factory in FACTORIES.items():
                dest = pathlib.Path(t) / fid
                factory.generate(dest)
                try:
                    factory.build(dest)
                except BlockedDependency:
                    with self.assertRaises(BlockedDependency):
                        factory.test(dest)
                    continue
                self.assertTrue(factory.test(dest))

class WorkflowTests(unittest.TestCase):
    def _engine(self, t):
        eng = WorkflowEngine(pathlib.Path(t) / "wf.db")
        self.addCleanup(eng.close)
        return eng
    def test_states_and_success(self):
        with tempfile.TemporaryDirectory() as t:
            eng = self._engine(t)
            wf, created = eng.create({"steps": [{"id": "a"}, {"id": "b", "depends_on": ["a"]}]}, idempotency_key="k1")
            self.assertTrue(created)
            out = eng.run(wf, {"a": lambda c: "ok", "b": lambda c: "ok"})
            self.assertEqual(out["final_state"], "SUCCEEDED")
            self.assertEqual(out["order"], ["a", "b"])
    def test_idempotency(self):
        with tempfile.TemporaryDirectory() as t:
            eng = self._engine(t)
            wf1, c1 = eng.create({"steps": [{"id": "a"}]}, idempotency_key="dup")
            wf2, c2 = eng.create({"steps": [{"id": "a"}]}, idempotency_key="dup")
            self.assertEqual(wf1, wf2); self.assertTrue(c1); self.assertFalse(c2)
    def test_failure_blocks_dependents_and_is_recorded(self):
        with tempfile.TemporaryDirectory() as t:
            eng = self._engine(t)
            wf, _ = eng.create({"steps": [{"id": "a"}, {"id": "b", "depends_on": ["a"]}]})
            def boom(c): raise RuntimeError("injected")
            out = eng.run(wf, {"a": boom, "b": lambda c: "never"})
            self.assertEqual(out["final_state"], "FAILED")
            self.assertEqual(out["steps"]["a"]["state"], "FAILED")
            self.assertEqual(out["steps"]["b"]["state"], "BLOCKED")
            self.assertTrue(any(tr[2] == "FAILED" for tr in eng.transitions(wf)))
    def test_retry_recovers(self):
        with tempfile.TemporaryDirectory() as t:
            eng = self._engine(t)
            wf, _ = eng.create({"steps": [{"id": "a", "retries": 1}]})
            calls = {"n": 0}
            def flaky(c):
                calls["n"] += 1
                if calls["n"] == 1: raise RuntimeError("transient")
                return "recovered"
            out = eng.run(wf, {"a": flaky})
            self.assertEqual(out["final_state"], "SUCCEEDED"); self.assertEqual(calls["n"], 2)
    def test_approval_checkpoint(self):
        with tempfile.TemporaryDirectory() as t:
            eng = self._engine(t)
            wf, _ = eng.create({"steps": [{"id": "deploy", "approval_required": True}]})
            out = eng.run(wf, {"deploy": lambda c: "deployed"}, approver=lambda step: False)
            self.assertEqual(out["steps"]["deploy"]["state"], "BLOCKED")
            wf2, _ = eng.create({"steps": [{"id": "deploy", "approval_required": True}]})
            out2 = eng.run(wf2, {"deploy": lambda c: "deployed"}, approver=lambda step: True)
            self.assertEqual(out2["final_state"], "SUCCEEDED")

class SecurityArtifactTests(unittest.TestCase):
    def test_secret_scan_finds_planted_key(self):
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / "bad.py").write_text("k = '-----BEGIN OPENSSH PRIVATE KEY-----'\n")
            (pathlib.Path(t) / "good.py").write_text("x = 1\n")
            findings = scan_secrets(t)
            self.assertEqual(len(findings), 1); self.assertEqual(findings[0]["pattern"], "private_key")
    def test_sbom_lists_components_with_hashes(self):
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / "a.txt").write_text("hello")
            sbom = generate_sbom(t, "x", "1")
            self.assertEqual(len(sbom["components"]), 1)
            self.assertIn("SHA-256", sbom["components"][0]["hashes"])
    def test_provenance_verify_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            p = pathlib.Path(t) / "out.txt"; p.write_text("v1")
            m = build_manifest(t, "wf1", "jaxnexus")
            self.assertEqual(verify_manifest(t, m), [])
            p.write_text("tampered")
            self.assertTrue(verify_manifest(t, m))

class LicensingTests(unittest.TestCase):
    def test_editions_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            mgr = LicenseManager(pathlib.Path(t) / "key")
            dev = mgr.issue("developer", "Dev Co")
            ent = mgr.issue("enterprise", "Big Co")
            self.assertFalse(mgr.entitled(dev, "workflow:orchestrate"))   # Gate S10 deny
            self.assertTrue(mgr.entitled(ent, "workflow:orchestrate"))    # Gate S10 allow
            ent["edition"] = "developer"
            ok, _ = mgr.verify(ent); self.assertFalse(ok)

class SupervisorTests(unittest.TestCase):
    def test_bounded_recovery_and_exhaustion(self):
        with tempfile.TemporaryDirectory() as t:
            hb = pathlib.Path(t) / "hb"
            sup = Supervisor(hb, stale_seconds=0, max_restarts=2)
            r1 = sup.check_and_recover(lambda: write_heartbeat(hb)); self.assertEqual(r1["status"], "RESTARTED")
            hb.write_text("0"); import os; os.utime(hb, (0, 0))
            r2 = sup.check_and_recover(lambda: None); self.assertEqual(r2["status"], "RESTARTED")
            r3 = sup.check_and_recover(lambda: None); self.assertEqual(r3["status"], "RECOVERY_EXHAUSTED")

class SynergyGateTests(unittest.TestCase):
    """Gates S1-S10 as executable evidence. S2/S7/S10 also have unit coverage above."""
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.demo = run_demo(pathlib.Path(cls._tmp.name) / "demo", ROOT / "factories")
    @classmethod
    def tearDownClass(cls): cls._tmp.cleanup()
    def test_S1_cross_factory_workflow(self):
        self.assertEqual(self.demo["workflow"]["final_state"], "SUCCEEDED")
        steps = self.demo["workflow"]["steps"]
        self.assertIn("scan-jaxnexus", steps); self.assertIn("scan-hackpulse", steps)
    def test_S2_shared_security_governance(self):
        self.assertEqual(self.demo["secret_findings"], [])
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / "leak.txt").write_text("token = 'abcdefghijklmnop'\n-----BEGIN OPENSSH PRIVATE KEY-----\n")
            found = scan_secrets(t)
            with self.assertRaises(PolicyDenied):
                PolicyEngine().evaluate("deny_secrets_in_artifacts", {"secret_findings": found})
    def test_S3_unified_provenance(self):
        for fid, dest in self.demo["projects"].items():
            m = build_manifest(dest, "gate-s3", fid)
            self.assertEqual(verify_manifest(dest, m), [])
    def test_S4_cross_component_failure_recovery(self):
        steps = self.demo["workflow"]["steps"]
        self.assertEqual(steps["rebuild-cache"]["state"], "SUCCEEDED")
        self.assertEqual(steps["rebuild-cache"]["attempts"], 2)
    def test_S5_unified_observability(self):
        records = self.demo["log_records"]
        self.assertTrue(records)
        self.assertTrue(all(r["correlation_id"] == records[0]["correlation_id"] for r in records))
        self.assertTrue({r["component"] for r in records} >= {"demo", "workflow"})
    def test_S6_independent_lifecycle(self):
        reg = load_registry(); reg.unregister("hackpulse")
        self.assertIsNone(reg.get("hackpulse"))
        with tempfile.TemporaryDirectory() as t:
            dest = pathlib.Path(t) / "jx"; f = FACTORIES["jaxnexus"]
            f.generate(dest); f.build(dest); self.assertTrue(f.test(dest))
    def test_S7_shared_identity_authorization(self):
        ids = IdentityService(); tok = ids.create_user("op", "operator")
        reg = load_registry()
        for fid in ("jaxnexus", "hackpulse"):
            for perm in reg.get(fid)["permissions"]:
                self.assertTrue(ids.authorize("op", tok, perm))
        viewer = ids.create_user("v", "viewer")
        with self.assertRaises(AuthorizationError): ids.authorize("v", viewer, "factory:build")
    def test_S8_unified_release_qualification(self):
        q = self.demo["qualification"]
        self.assertEqual(q["verdict"], "QUALIFIED_WITHIN_SCOPE")
        self.assertEqual(set(q["components"]), {"jaxnexus", "hackpulse", "lambdaloom", "oracleforge"})
        expected_blocked = [] if toolchain.detect("java")["status"] == "READY" else ["oracleforge"]
        self.assertEqual(q["blocked_components"], expected_blocked)
    def test_S9_capability_discovery(self):
        plan = plan_from_capabilities(load_registry(), ["project:generate"])
        self.assertEqual({s["component"] for s in plan}, {"jaxnexus", "hackpulse", "lambdaloom", "oracleforge"})
    def test_S10_commercial_entitlement_enforcement(self):
        with tempfile.TemporaryDirectory() as t:
            mgr = LicenseManager(pathlib.Path(t) / "key")
            dev = mgr.issue("developer", "Dev Co")
            with self.assertRaises(PolicyDenied):
                PolicyEngine().evaluate("deny_unlicensed_capability",
                    {"entitled": mgr.entitled(dev, "workflow:orchestrate"), "capability": "workflow:orchestrate"})
            ent = mgr.issue("enterprise", "Big Co")
            self.assertTrue(PolicyEngine().evaluate("deny_unlicensed_capability",
                {"entitled": mgr.entitled(ent, "workflow:orchestrate"), "capability": "workflow:orchestrate"}))

if __name__ == "__main__":
    unittest.main()
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
