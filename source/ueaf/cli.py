# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""UEAF command-line interface."""
import argparse, json, pathlib, sys
from .registry import ComponentRegistry
from .factories import FACTORIES
from .security import scan_secrets, generate_sbom
from .licensing import LicenseManager
from .demo import run_demo
from . import toolchain
ROOT = pathlib.Path(__file__).resolve().parents[2]
def main(argv=None):
    ap = argparse.ArgumentParser(prog="ueaf", description="JAVA1KIND Universal Enterprise Automation Factory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("registry")
    sub.add_parser("capabilities")
    tc = sub.add_parser("toolchain"); tc.add_argument("language", nargs="?")
    fac = sub.add_parser("factory"); fac.add_argument("action", choices=["generate", "build", "test"]); fac.add_argument("id"); fac.add_argument("dest")
    sc = sub.add_parser("scan"); sc.add_argument("path")
    sb = sub.add_parser("sbom"); sb.add_argument("path")
    li = sub.add_parser("license"); li.add_argument("edition"); li.add_argument("licensee")
    dm = sub.add_parser("demo"); dm.add_argument("workdir")
    sv = sub.add_parser("supervisor"); sv.add_argument("action", choices=["serve", "status", "restart"])
    sv.add_argument("--run-dir", default="./ueaf-supervisor-run")
    sv.add_argument("--port", type=int, default=8791)
    sv.add_argument("--worker-cmd", default=None, help="worker command line (default: built-in heartbeat worker)")
    sv.add_argument("--stale-seconds", type=float, default=5.0)
    sv.add_argument("--max-restarts", type=int, default=3)
    sbx = sub.add_parser("sandbox"); sbx.add_argument("action", choices=["check"])
    args = ap.parse_args(argv)
    reg = ComponentRegistry(); reg.load_directory(ROOT/"factories")
    if args.cmd == "registry": print(json.dumps(reg.list_ids(), indent=2))
    elif args.cmd == "capabilities": print(json.dumps(reg.capabilities(), indent=2))
    elif args.cmd == "toolchain":
        print(toolchain.diagnostic_text(args.language) if args.language else json.dumps(toolchain.detect_all(), indent=2))
    elif args.cmd == "factory":
        factory = FACTORIES[args.id]
        print(json.dumps(getattr(factory, args.action)(pathlib.Path(args.dest)), indent=2))
    elif args.cmd == "scan": print(json.dumps(scan_secrets(args.path), indent=2))
    elif args.cmd == "sbom": print(json.dumps(generate_sbom(args.path, "ueaf-target", "0.1.0"), indent=2))
    elif args.cmd == "license":
        mgr = LicenseManager(ROOT/".ueaf-license-key")
        print(json.dumps(mgr.issue(args.edition, args.licensee), indent=2))
    elif args.cmd == "demo":
        out = run_demo(args.workdir, ROOT/"factories")
        out.pop("log_records", None)
        print(json.dumps(out, indent=2, default=str))
    elif args.cmd == "sandbox":
        from .sandbox import sandbox_diagnostics
        print(json.dumps(sandbox_diagnostics(), indent=2))
    elif args.cmd == "supervisor":
        import shlex, urllib.request
        if args.action == "serve":
            from .supervisor_service import SupervisorService
            run_dir = pathlib.Path(args.run_dir)
            if args.worker_cmd:
                worker_argv = shlex.split(args.worker_cmd)
            else:
                worker_argv = [sys.executable, "-m", "ueaf.supervisor_service", "worker",
                               "--heartbeat-file", str(run_dir/"heartbeat.txt")]
            svc = SupervisorService(run_dir, worker_argv,
                                    stale_seconds=args.stale_seconds,
                                    max_restarts=args.max_restarts)
            print(json.dumps({"service": "ueaf-supervisor", "run_dir": str(run_dir),
                              "port": args.port, "worker": worker_argv}), flush=True)
            svc.serve_forever(port=args.port)
        else:
            url = f"http://127.0.0.1:{args.port}/" + ("status" if args.action == "status" else "restart")
            req = urllib.request.Request(url, method="GET" if args.action == "status" else "POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                print(resp.read().decode())
    return 0
if __name__ == "__main__":
    sys.exit(main())
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
