#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/omarchy/handler-order
printf '%s' dmFyIGhhbmRsZXJzID0gW10KZnVuY3Rpb24gcmVnaXN0ZXIoaCkgewogICAgaGFuZGxlcnMucHVzaChoKQp9CmZ1bmN0aW9uIHVucmVnaXN0ZXIoaCkgewogICAgY29uc3QgaW5kZXggPSBoYW5kbGVycy5pbmRleE9mKGgpCiAgICBpZiAoaW5kZXggPj0gMCkgaGFuZGxlcnMuc3BsaWNlKGluZGV4LCAxKQp9CmZ1bmN0aW9uIGxlYWRzKGgpIHsKICAgIHJldHVybiAhIWgudGFyZ2V0ICYmIGhhbmRsZXJzLmZpbmQoeCA9PiB4LnRhcmdldCA9PT0gaC50YXJnZXQpID09PSBoCn0KZnVuY3Rpb24gaGFuZGxlckZvcih0YXJnZXQpIHsKICAgIGZvciAoY29uc3QgaCBvZiBoYW5kbGVycy5zbGljZSgpLnJldmVyc2UoKSkKICAgICAgICBpZiAoaC50YXJnZXQgPT09IHRhcmdldCkgcmV0dXJuIGgKICAgIHJldHVybiBudWxsCn0KZnVuY3Rpb24gZGlzcGF0Y2godGFyZ2V0LCBhcmcpIHsKICAgIGNvbnN0IGggPSBoYW5kbGVyRm9yKHRhcmdldCkKICAgIHJldHVybiBoID8gaC5waW5nKGFyZykgOiBudWxsCn0K | base64 -d > /home/omarchy/.config/omarchy/handler-order/handler-order.js
mkdir -p /home/omarchy/.config/omarchy/handler-order
printf '%s' W3sidGFyZ2V0IjogInBhbmVsb2xuamZkY2NwbSIsICJlbmFibGVkIjogdHJ1ZX0sIHsidGFyZ2V0IjogInBhbmVsb2xuamZkY2NwbSIsICJlbmFibGVkIjogdHJ1ZX0sIHsidGFyZ2V0IjogInBhbmVsb2xuamZkY2NwbSIsICJlbmFibGVkIjogdHJ1ZX0sIHsidGFyZ2V0IjogIiIsICJlbmFibGVkIjogdHJ1ZX1d | base64 -d > /home/omarchy/.config/omarchy/handler-order/handlers.json
mkdir -p /home/omarchy/.config/omarchy/handler-order
printf '%s' W1sicmVnaXN0ZXIiLCAwXSwgWyJyZWdpc3RlciIsIDFdLCBbInJlZ2lzdGVyIiwgMl0sIFsicmVnaXN0ZXIiLCAwXSwgWyJyZWdpc3RlciIsIDNdLCBbImVuYWJsZWQiLCAwLCBmYWxzZV0sIFsiZW5hYmxlZCIsIDAsIHRydWVdLCBbInRhcmdldCIsIDAsICJtZW51b2xuamZkY2NwbSJdLCBbInJlbW92ZSIsIDFdLCBbInRhcmdldCIsIDMsICJtZW51b2xuamZkY2NwbSJdLCBbImVuYWJsZWQiLCAwLCBmYWxzZV0sIFsicmVtb3ZlIiwgMF0sIFsicmVnaXN0ZXIiLCAxXSwgWyJyZW1vdmUiLCAyXV0= | base64 -d > /home/omarchy/.config/omarchy/handler-order/route-transitions.json

# Environment fixture initialization
timeout 25 python3 -IB -c '
from pathlib import Path
import hashlib, json, os, stat
def snapshot(root, editable=()):
    digest = hashlib.sha256()
    parents = {Path(p).parent for p in editable}
    if Path(root) not in parents:
        digest.update(str(os.stat(root).st_ctime_ns).encode())
    for base, dirs, names in os.walk(root, onerror=fail):
        dirs.sort()
        for name in sorted(dirs + names):
            path = Path(base) / name
            s = path.lstat()
            if str(path) in editable:
                assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1, path
                continue
            stamp = None if path in parents else (s.st_ino, s.st_ctime_ns, s.st_size)
            digest.update(repr((str(path), stamp, s.st_mode, s.st_uid, s.st_gid)).encode())
            if path.is_symlink():
                digest.update(os.readlink(path).encode())
            elif stat.S_ISREG(s.st_mode) and root == "/home/omarchy":
                digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()

def fail(error):
    raise error

def state(editable):
    return [snapshot("/home/omarchy", editable), snapshot("/usr/share/omarchy")]
def scratch_stamps():
    return [os.stat(p).st_ctime_ns for p in ("/tmp", "/var/tmp", "/dev/shm")]

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/handler-order/handler-order.js'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
