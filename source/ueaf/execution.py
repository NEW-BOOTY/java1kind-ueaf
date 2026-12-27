# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Bounded local execution adapter.

Runs commands WITHOUT a shell, in an isolated working directory, with a
timeout, an environment allowlist, and output caps. This is bounded local
execution, not a hardened OS sandbox; SECURITY.md states the limits plainly.
"""
import os, subprocess
from .errors import ExecutionFailed
ENV_ALLOWLIST = {"PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR", "PYTHONPATH", "NODE_PATH"}
MAX_OUTPUT = 200_000
def run_bounded(argv, cwd, timeout=60, env_extra=None):
    if not argv or any(not isinstance(a, str) for a in argv):
        raise ExecutionFailed("argv must be a non-empty list of strings")
    env = {k: v for k, v in os.environ.items() if k in ENV_ALLOWLIST}
    if env_extra: env.update(env_extra)
    try:
        proc = subprocess.run(argv, cwd=str(cwd), timeout=timeout, env=env,
                              capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        raise ExecutionFailed(f"timeout after {timeout}s: {argv[0]}")
    except FileNotFoundError:
        raise ExecutionFailed(f"executable not found: {argv[0]}")
    return {"argv": argv, "exit_code": proc.returncode,
            "stdout": proc.stdout[-MAX_OUTPUT:], "stderr": proc.stderr[-MAX_OUTPUT:],
            "ok": proc.returncode == 0}
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
