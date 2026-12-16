#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/omarchy/widget-stats/proc
printf '%s' MC40MCAwLjM5IDAuMjEgMS8zMDAgNAo= | base64 -d > /home/omarchy/.config/omarchy/widget-stats/proc/loadavg
mkdir -p /home/omarchy/.config/omarchy/widget-stats/proc
printf '%s' TWVtVG90YWw6IDIzNzAga0IKTWVtRnJlZTogMTAwIGtCCk1lbUF2YWlsYWJsZTogOTIxIGtCCg== | base64 -d > /home/omarchy/.config/omarchy/widget-stats/proc/meminfo
mkdir -p /home/omarchy/.config/omarchy/widget-stats/proc
printf '%s' Y3B1ICA3MSAzIDE5IDc2NCAzIDEgNCAwIDAgMQpjcHUwIDQwIDEgMTAgNjYgMgo= | base64 -d > /home/omarchy/.config/omarchy/widget-stats/proc/stat
mkdir -p /home/omarchy/.config/omarchy/widget-stats
printf '%s' W1sgJDEgPT0gLS1iYXItd2lkZ2V0IF1dIHx8IGV4aXQgMQpMQ19BTEw9QyBhd2sgJwogICQxIH4gL15jcHUvIHsgaWRsZT0kNTsgZm9yIChpPTI7IGk8PU5GOyBpKyspIHN1bSArPSAkaSB9CiAgJDEgPT0gIk1lbVRvdGFsOiIgeyB0b3RhbD0kMiB9CiAgJDEgPT0gIk1lbUZyZWU6IiB7IGF2YWlsPSQyIH0KICBGSUxFTkFNRSA9PSAicHJvYy9sb2FkYXZnIiAmJiBGTlI9PTEgeyBsb2FkPSQxIH0KICBFTkQgewogICAgcHJpbnRmICJjcHVcdCVzXHQlc1xuIiwgaWRsZSwgc3VtCiAgICBpZiAodG90YWw+MCkgcHJpbnRmICJtZW1vcnlcdCUuMWZcbiIsIDEwMCoodG90YWwtYXZhaWwpL3RvdGFsCiAgICBpZiAobG9hZCE9IiIpIHByaW50ZiAibG9hZFx0JXNcbiIsIGxvYWQKICB9CicgcHJvYy9zdGF0IHByb2MvbWVtaW5mbyBwcm9jL2xvYWRhdmcK | base64 -d > /home/omarchy/.config/omarchy/widget-stats/widget-stats.sh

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/widget-stats/widget-stats.sh'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
