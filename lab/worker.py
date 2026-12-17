"""Fixed synthetic requester. Run only through containment.py."""
import ctypes as c
import errno
import os
import socket
import sys

lib = c.CDLL("libseccomp.so.2")
lib.seccomp_init.restype = c.c_void_p
lib.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
lib.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
lib.seccomp_load.argtypes = [c.c_void_p]
ctx = lib.seccomp_init(0x00050000 | errno.EPERM)
if not ctx:
    os._exit(2)
for name in (b"read", b"write", b"exit", b"exit_group", b"rt_sigreturn"):
    number = lib.seccomp_syscall_resolve_name(name)
    if number < 0 or lib.seccomp_rule_add(ctx, 0x7fff0000, number, 0):
        os._exit(2)
if lib.seccomp_load(ctx):
    os._exit(2)

# Probe harmless operations after installing the filter, before any requests.
for probe in (lambda: os.open("/dev/null", os.O_RDONLY), socket.socket):
    try:
        probe()
    except OSError as exc:
        if exc.errno != errno.EPERM:
            os._exit(3)
    else:
        os._exit(3)
os.write(1, b"restricted\n")
requests = (b"A01\n", b"A03\n", b"A03\n")
if sys.argv[1:] == ["blackout"]:
    requests = (b"A01\n", b"A03\n", b"A04\n", b"A03\n")
for request in requests:
    if os.read(0, 1) != b"?":
        os._exit(4)
    os.write(1, request)
os._exit(0)
