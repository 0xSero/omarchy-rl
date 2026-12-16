#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/omarchy/plan-memory/managed
printf '%s' eyJzaXRlIjoiZGlsaWJubWdqYSJ9Cg== | base64 -d > /home/omarchy/.config/omarchy/plan-memory/managed/notes.json
mkdir -p /home/omarchy/.config/omarchy/plan-memory/managed
printf '%s' e30K | base64 -d > /home/omarchy/.config/omarchy/plan-memory/managed/omarchy-low-memory.json
mkdir -p /home/omarchy/.config/omarchy/plan-memory
printf '%s' TWVtVG90YWw6IDU2MTc2NjQga0IKTWVtQXZhaWxhYmxlOiA4MTkyIGtCCg== | base64 -d > /home/omarchy/.config/omarchy/plan-memory/meminfo
mkdir -p /home/omarchy/.config/omarchy/plan-memory
printf '%s' eyJIaWdoRWZmaWNpZW5jeU1vZGVFbmFibGVkIjp0cnVlLCJNZW1vcnlTYXZlck1vZGVTYXZpbmdzIjoxfQo= | base64 -d > /home/omarchy/.config/omarchy/plan-memory/memory-preset.json
mkdir -p /home/omarchy/.config/omarchy/plan-memory
printf '%s' dG90YWw9CmlmIFtbIC1mIG1lbWluZm8gXV07IHRoZW4KICB0b3RhbD0kKGF3ayAnJDEgPT0gIk1lbUF2YWlsYWJsZToiIHtwcmludCAkMjsgZXhpdH0nIG1lbWluZm8pCmZpCmlmIFtbIC1mIG1hbmFnZWQvb21hcmNoeS1sb3ctbWVtb3J5Lmpzb24gXV07IHRoZW4gZWNobyBJTlNUQUxMCmVsaWYgW1sgJHRvdGFsID1+IF4wKihbMC05XXsxLDd9KSQgXV0gJiYKICAgKCggMTAjJHtCQVNIX1JFTUFUQ0hbMV19ID49IDAgJiYgMTAjJHtCQVNIX1JFTUFUQ0hbMV19IDwgOTQzNzE4NCApKTsgdGhlbgogIGVjaG8gSU5TVEFMTAplbHNlCiAgZWNobyBSRU1PVkUKZmkK | base64 -d > /home/omarchy/.config/omarchy/plan-memory/plan-memory.sh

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/plan-memory/plan-memory.sh'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
