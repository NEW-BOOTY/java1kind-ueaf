# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Genuinely isolated execution (v0.2) — Linux-namespace sandbox runtime.

Replaces the v0.1 caveat ("bounded local execution, NOT a hardened sandbox")
with real OS isolation, using the strongest runtime actually available in
this environment. Runtime selection was evidence-driven (2026-10-30 probe):

  * docker / podman: NOT INSTALLED — cannot be the runtime.
  * bubblewrap (bwrap): NOT INSTALLED.
  * systemd-run: present, but the systemd bus is unreachable in this VM
    ("Failed to connect to bus") — cannot schedule transient units here.
  * Linux namespaces via unshare(1): PRESENT AND FUNCTIONAL (mount, PID,
    IPC, UTS and network namespaces all verified), with tmpfs mounts and
    privilege drop verified end-to-end. => SELECTED.

Isolation layers applied to every run_isolated() call:
  1. NEW mount namespace (all mounts made recursively private), a fresh
     tmpfs work area, and a fresh tmpfs /tmp. The target works on a COPY of
     its directory inside the tmpfs; the host tree is only ever changed by
     the sandbox supervisor's copy-back of that single directory.
  2. NEW PID namespace (target cannot see or signal host processes),
     NEW IPC and UTS namespaces.
  3. Network posture "none" (default): NEW network namespace with no
     interfaces up — the target has NO network at all, not even loopback
     (this container lacks CAP_NET_ADMIN, so loopback cannot be raised
     inside a fresh net namespace; that is a hard, documented fact, not a
     silent gap). Posture "loopback": no new net namespace; the target
     shares the host loopback so in-process HTTP test servers work, and
     this posture therefore does NOT claim network isolation. Every result
     records which posture was used.
  4. Resource limits (rlimits): CPU seconds, max file size, open files,
     process count, zero core dumps, optional address-space cap.
  5. Privilege drop: when UEAF runs as root, the target is dropped to
     uid/gid 65534 (nobody) before exec; when UEAF runs unprivileged, the
     target keeps the caller's uid (recorded in the result).
  6. Environment scrubbed to an allowlist, stdin closed (/dev/null),
     hard timeout with process-group kill, output caps.

run_isolated FAILS CLOSED: if the namespace runtime is unavailable it
raises ExecutionFailed. It never silently downgrades to run_bounded();
callers that choose a fallback (factories do) must record that choice in
their result, and the qualification report surfaces it.
"""
import json, os, pathlib, shutil, subprocess, sys
from .errors import ExecutionFailed
from .execution import ENV_ALLOWLIST

MAX_OUTPUT = 200_000
RESULT_FD = 3
_PROBE_CACHE = {}


def sandbox_diagnostics():
    """Structured availability report for the namespace runtime."""
    unshare = shutil.which("unshare")
    python3 = shutil.which("python3")
    diag = {"runtime": "linux-namespaces+unshare+tmpfs",
            "unshare": unshare, "python3": python3,
            "docker": shutil.which("docker"), "podman": shutil.which("podman"),
            "bwrap": shutil.which("bwrap"),
            "status": "READY" if (unshare and python3) else "BLOCKED_DEPENDENCY",
            "remediation": None if (unshare and python3) else
            "Install util-linux (unshare) — owner authorization required for installs"}
    return diag


def run_isolated(argv, cwd, timeout=60, env_extra=None, network="none",
                 limits=None, copy_back=True):
    """Run argv isolated; return the run_bounded-shaped dict plus evidence:
    {argv, exit_code, stdout, stderr, ok, isolation: {runtime, network,
    namespaces, uid, target_pid_in_ns, maxrss_kb, copy_back}}.
    Raises ExecutionFailed on sandbox unavailability or timeout."""
    if network not in ("none", "loopback"):
        raise ExecutionFailed(f"unknown network posture: {network!r}")
    if not argv or any(not isinstance(a, str) for a in argv):
        raise ExecutionFailed("argv must be a non-empty list of strings")
    diag = sandbox_diagnostics()
    if diag["status"] != "READY":
        raise ExecutionFailed(
            f"isolated execution unavailable: {diag['remediation']}")
    cwd = pathlib.Path(cwd)
    if not cwd.is_dir():
        raise ExecutionFailed(f"isolated cwd does not exist: {cwd}")

    drop_uid = 65534 if os.geteuid() == 0 else None
    env = {k: v for k, v in os.environ.items() if k in ENV_ALLOWLIST}
    if env_extra:
        env.update(env_extra)
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    r_fd, w_fd = os.pipe()
    # The pipe's actual number is the result channel: Popen's pass_fds
    # preserves exactly this number into the sandbox supervisor, which
    # writes its JSON result line to it. (Hard-coding fd 3 lost the result
    # during development — the pipe is rarely fd 3 in the caller.)
    spec = {"src_dir": str(cwd), "argv": list(argv), "env": env,
            "limits": {"cpu_s": max(timeout, 1), **(limits or {})},
            "drop_uid": drop_uid, "result_fd": w_fd,
            "copy_back": copy_back}

    namespaces = ["mount", "pid", "ipc", "uts"]
    unshare_argv = ["unshare", "--mount", "--pid", "--ipc", "--uts",
                    "--fork", "--mount-proc"]
    if network == "none":
        unshare_argv.append("--net")
        namespaces.append("net")
    package_source = str(pathlib.Path(__file__).resolve().parent.parent)
    child_env = dict(os.environ)
    child_env["PYTHONPATH"] = package_source + os.pathsep + child_env.get("PYTHONPATH", "")
    cmd = unshare_argv + [diag["python3"], "-m", "ueaf._sandbox_child", json.dumps(spec)]

    os.set_inheritable(w_fd, True)
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, env=child_env, pass_fds=(w_fd,),
                                start_new_session=True)
    finally:
        os.close(w_fd)
    try:
        stdout, stderr = proc.communicate(timeout=timeout + 5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, 9)
        except ProcessLookupError:
            pass
        proc.communicate()
        os.close(r_fd)
        raise ExecutionFailed(f"isolated timeout after {timeout}s: {argv[0]}")
    raw = b""
    try:
        while True:
            chunk = os.read(r_fd, 4096)
            if not chunk:
                break
            raw += chunk
    finally:
        os.close(r_fd)
    meta = {}
    if raw:
        try:
            meta = json.loads(raw.decode().strip().splitlines()[-1])
        except (ValueError, IndexError):
            meta = {}
    exit_code = meta.get("exit_code", proc.returncode)
    return {"argv": list(argv), "exit_code": exit_code,
            "stdout": (stdout or "")[-MAX_OUTPUT:],
            "stderr": (stderr or "")[-MAX_OUTPUT:],
            "ok": exit_code == 0,
            "isolation": {"runtime": diag["runtime"], "network": network,
                          "namespaces": namespaces, "uid": drop_uid,
                          "target_pid_in_ns": meta.get("target_pid_in_ns"),
                          "maxrss_kb": meta.get("maxrss_kb"),
                          "copy_back": copy_back}}


def run_preferred(argv, cwd, timeout=60, env_extra=None, network="none",
                  limits=None):
    """Isolated when available; bounded otherwise — WITH the downgrade
    recorded in result['isolation'] so qualification can never overclaim."""
    from .execution import run_bounded
    try:
        return run_isolated(argv, cwd, timeout=timeout, env_extra=env_extra,
                            network=network, limits=limits)
    except ExecutionFailed:
        result = run_bounded(argv, cwd, timeout=timeout, env_extra=env_extra)
        result["isolation"] = {"runtime": "bounded_fallback_sandbox_unavailable",
                               "network": "host", "namespaces": [], "uid": None}
        return result
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
