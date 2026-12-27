# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""Sandbox supervisor — runs INSIDE the namespaces created by `unshare`.

This module is invoked by ueaf.sandbox as:
    unshare --mount --pid [--net] --ipc --uts --fork --mount-proc \
        python3 -m ueaf._sandbox_child '<spec-json>'

It is NOT a public API. Protocol:
  * spec (argv[1], JSON): {src_dir, argv, env, limits, drop_uid, result_fd}
  * It makes all mounts private, mounts a fresh tmpfs work area and /tmp,
    copies src_dir into the tmpfs, forks the target with rlimits applied and
    privileges dropped (when drop_uid is set), waits with rusage, copies the
    work area back over src_dir (additive/update only — deletions inside the
    sandbox do not delete host files), writes a one-line JSON result to
    result_fd, and exits with the target's exit code.

The target can therefore only ever modify a tmpfs copy of its own working
directory; the host tree changes exclusively through this supervisor's
copy-back of that one directory.
"""
import ctypes, json, os, resource, shutil, sys

SANDBOX_ROOT = "/ueaf-sandbox"
DROP_FSIZE_DEFAULT = 64 * 1024 * 1024


def _mount(source, target, fstype, flags, data):
    libc = ctypes.CDLL("libc.so.6", use_errno=True)
    r = libc.mount(
        source.encode() if source else None,
        target.encode(),
        fstype.encode() if fstype else None,
        flags,
        data.encode() if data else None,
    )
    if r != 0:
        err = ctypes.get_errno()
        raise OSError(err, f"mount {source}->{target} failed: {os.strerror(err)}")


def _copy_back(dst, src_fd):
    """Copy the tmpfs work tree back through a directory fd opened BEFORE
    any tmpfs was mounted over /tmp — path-based access to a src under /tmp
    would land in the sandbox's own tmpfs and vanish with the namespace
    (verified failure during development). Additive/update only."""
    for name in os.listdir(dst):
        dpath = os.path.join(dst, name)
        if os.path.isdir(dpath) and not os.path.islink(dpath):
            try:
                os.mkdir(name, 0o755, dir_fd=src_fd)
            except FileExistsError:
                pass
            sub_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=src_fd)
            try:
                _copy_back(dpath, sub_fd)
            finally:
                os.close(sub_fd)
        elif os.path.isfile(dpath):
            with open(dpath, "rb") as fsrc:
                fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644,
                             dir_fd=src_fd)
                try:
                    shutil.copyfileobj(fsrc, os.fdopen(fd, "wb"))
                except BaseException:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                    raise


def main():
    spec = json.loads(sys.argv[1])
    src = spec["src_dir"]
    result_fd = spec.get("result_fd", 3)
    drop_uid = spec.get("drop_uid")
    limits = spec.get("limits") or {}
    src_fd = os.open(src, os.O_RDONLY | os.O_DIRECTORY)

    MS_REC, MS_PRIVATE = 16384, 262144
    _mount(None, "/", None, MS_REC | MS_PRIVATE, None)
    os.makedirs(SANDBOX_ROOT, exist_ok=True)
    _mount("tmpfs", SANDBOX_ROOT, "tmpfs", 0, "size=256m,mode=755")

    # Copy BEFORE mounting tmpfs over /tmp: a src_dir under /tmp would be
    # hidden by that mount (verified failure during development).
    dst = os.path.join(SANDBOX_ROOT, "work")
    shutil.copytree(src, dst, symlinks=False)
    if drop_uid is not None:
        for root, dirs, files in os.walk(dst):
            os.chown(root, drop_uid, drop_uid)
            for name in files:
                os.chown(os.path.join(root, name), drop_uid, drop_uid)
    _mount("tmpfs", "/tmp", "tmpfs", 0, "size=64m,mode=1777")

    pid = os.fork()
    if pid == 0:  # ---- target grandchild: limit, drop, exec ----
        try:
            os.close(result_fd)
        except OSError:
            pass
        try:
            cpu = int(limits.get("cpu_s", 120))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
            fsize = int(limits.get("fsize_bytes", DROP_FSIZE_DEFAULT))
            resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
            nofile = int(limits.get("nofile", 256))
            resource.setrlimit(resource.RLIMIT_NOFILE, (nofile, nofile))
            nproc = int(limits.get("nproc", 512))
            try:
                resource.setrlimit(resource.RLIMIT_NPROC, (nproc, nproc))
            except (ValueError, OSError):
                pass
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            if limits.get("mem_mb"):
                mem = int(limits["mem_mb"]) * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
            if drop_uid is not None:
                os.setgroups([])
                os.setgid(drop_uid)
                os.setuid(drop_uid)
            os.chdir(dst)
            env = dict(spec.get("env") or {})
            env.setdefault("HOME", dst)
            env.setdefault("TMPDIR", "/tmp")
            os.execvpe(spec["argv"][0], spec["argv"], env)
        except BaseException:  # noqa: BLE001 - exec/setup failure must not hang the parent
            os._exit(127)

    _, status, ru = os.wait4(pid, 0)
    code = os.waitstatus_to_exitcode(status)

    if spec.get("copy_back", True):
        try:
            _copy_back(dst, src_fd)
        except OSError:
            pass

    result = {"exit_code": code, "maxrss_kb": int(ru.ru_maxrss),
              "target_pid_in_ns": pid, "uid": drop_uid}
    try:
        os.write(result_fd, (json.dumps(result) + "\n").encode())
    except OSError:
        pass
    return code if code >= 0 else 128 + abs(code)


if __name__ == "__main__":
    sys.exit(main())
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
