"""Deny IP socket creation for trusted cloud checks on Linux. / 限制云端检查进程创建 IP 套接字。"""
import ctypes as c
import errno
import os
import socket
import sys


def restrict():
    # libseccomp's scmp_arg_cmp ABI, native architecture only.
    class Arg(c.Structure):
        _fields_ = [("arg", c.c_uint), ("op", c.c_int), ("a", c.c_uint64), ("b", c.c_uint64)]

    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.seccomp_init(c.c_uint32(0x7fff0000)))  # SCMP_ACT_ALLOW
    if not ctx.value:
        raise SystemExit("seccomp unavailable")
    try:
        nr = lib.seccomp_syscall_resolve_name(b"socket")
        if nr < 0:
            raise SystemExit("socket syscall unavailable")
        for family in (socket.AF_INET, socket.AF_INET6):
            rule = Arg(0, 4, family, 0)  # SCMP_CMP_EQ
            if lib.seccomp_rule_add_array(ctx, 0x50000 | errno.EPERM, nr, 1, c.byref(rule)):
                raise SystemExit("cannot prepare socket restriction")
        if lib.seccomp_load(ctx):
            raise SystemExit("cannot apply socket restriction")
    finally:
        lib.seccomp_release(ctx)
    for family in (socket.AF_INET, socket.AF_INET6):
        try:
            with socket.socket(family):
                raise SystemExit("IP socket restriction failed")
        except PermissionError as exc:
            if exc.errno != errno.EPERM:
                raise


if __name__ == "__main__":
    restrict()
    os.execvp(sys.argv[1], sys.argv[1:])
