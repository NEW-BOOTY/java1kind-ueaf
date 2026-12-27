# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""End-to-end platform demonstration: real execution, no simulated success.

Startup -> registration -> capability discovery -> project generation (x2
factories) -> build -> test -> security scan -> artifact provenance ->
cross-factory workflow -> failure detection with bounded recovery ->
consolidated qualification.
"""
import pathlib, tempfile
from .registry import ComponentRegistry
from .factories import FACTORIES
from .workflow import WorkflowEngine
from .security import scan_secrets, generate_sbom
from .artifacts import build_manifest, verify_manifest
from .qualification import qualify
from .log import Logger, set_correlation
from .errors import BlockedDependency
from . import toolchain

def plan_from_capabilities(registry, capabilities):
    """Build workflow steps by capability discovery (Gate S9) - no hardcoded factory ids."""
    steps = []
    for cap in capabilities:
        for cid in registry.find_by_capability(cap):
            steps.append({"id": f"{cid}:{cap}", "component": cid, "capability": cap})
    return steps

def run_demo(base_dir, factories_dir):
    base = pathlib.Path(base_dir); base.mkdir(parents=True, exist_ok=True)
    set_correlation("demo-" + base.name)
    records = []
    log = Logger("demo", sink=records)
    registry = ComponentRegistry(); registry.load_directory(factories_dir)
    log.info("platform_startup", components=registry.list_ids())
    log.info("capability_discovery", capabilities=registry.capabilities())
    projects = {}
    results = {}
    blocked_factories = []
    for fid, factory in FACTORIES.items():
        dest = base/f"project-{fid}"
        gen = factory.generate(dest)
        projects[fid] = dest
        try:
            built = factory.build(dest); tested = factory.test(dest)
            results[fid] = {"generate": True, "build": True, "test": True}
            log.info("factory_pipeline", component=fid, generated=gen["generated"], build=built, test=tested)
        except BlockedDependency as e:
            results[fid] = {"generate": True, "build": "BLOCKED_DEPENDENCY", "test": "BLOCKED_DEPENDENCY"}
            blocked_factories.append(fid)
            log.warn("factory_blocked", component=fid, generated=gen["generated"], diagnostic=str(e))
    # Cross-factory workflow through the orchestration engine, incl. a flaky
    # disposable-cache rebuild step that fails once and recovers via retry.
    engine = WorkflowEngine(base/"demo-workflows.db", logger=Logger("workflow", sink=records))
    cache_state = {"attempts": 0}
    def rebuild_cache(ctx):
        cache_state["attempts"] += 1
        if cache_state["attempts"] == 1: raise RuntimeError("cache lock held (injected failure)")
        return "cache rebuilt on retry"
    scan_ids = [f"scan-{fid}" for fid in projects]
    spec = {"steps": [
        *[{"id": sid, "depends_on": [], "retries": 0} for sid in scan_ids],
        {"id": "rebuild-cache", "depends_on": [], "retries": 1},
        {"id": "provenance", "depends_on": scan_ids + ["rebuild-cache"], "retries": 0},
    ]}
    findings = {}
    def make_scan(fid):
        def _scan(ctx):
            findings[fid] = scan_secrets(projects[fid])
            return f"{len(findings[fid])} secret findings"
        return _scan
    manifests = {}
    def provenance(ctx):
        for fid, dest in projects.items():
            m = build_manifest(dest, ctx["workflow_id"], fid)
            problems = verify_manifest(dest, m)
            if problems: raise RuntimeError(f"provenance failed for {fid}: {problems}")
            manifests[fid] = m
        return f"provenance verified for {sorted(manifests)}"
    handlers = {sid: make_scan(sid[len("scan-"):]) for sid in scan_ids}
    handlers.update({"rebuild-cache": rebuild_cache, "provenance": provenance})
    wf_id, _ = engine.create(spec, idempotency_key="demo-workflow-1")
    outcome = engine.run(wf_id, handlers)
    engine.close()
    log.audit("workflow_outcome", final_state=outcome["final_state"], cache_attempts=cache_state["attempts"])
    all_findings = [f for v in findings.values() for f in v]
    report = qualify(results, all_findings, outcome["final_state"] == "SUCCEEDED")
    sbom = generate_sbom(base, "JAVA1KIND-UEAF-demo-projects", "0.1.0")
    return {"registry_components": registry.list_ids(), "capabilities": registry.capabilities(),
            "projects": {k: str(v) for k, v in projects.items()},
            "blocked_factories": blocked_factories, "workflow": outcome,
            "secret_findings": all_findings, "qualification": report,
            "sbom_components": len(sbom["components"]), "log_records": records,
            "toolchains": {lang: toolchain.detect(lang)["status"] for lang in ("python", "javascript", "java", "go", "rust", "csharp", "swift", "hack")}}
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
