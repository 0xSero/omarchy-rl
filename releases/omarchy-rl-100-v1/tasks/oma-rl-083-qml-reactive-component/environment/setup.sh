#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm
printf '%s' aW1wb3J0IFF0UXVpY2sKaW1wb3J0ICJTdHJlYW0uanMiIGFzIFN0cmVhbQoKSXRlbSB7CiAgICBwcm9wZXJ0eSB2YXIgc2FtcGxlczogW10KICAgIHJlYWRvbmx5IHByb3BlcnR5IGludCB2YWx1ZTogc2FtcGxlcy5sZW5ndGggPyBNYXRoLm1heC5hcHBseShudWxsLCBzYW1wbGVzKSA6IC0xCiAgICByZWFkb25seSBwcm9wZXJ0eSBzdHJpbmcgcGhhc2U6IHZhbHVlIDwgMCA/ICJpZGxlIiA6IHZhbHVlID49IDI3ID8gImhpZ2giIDogIm5vcm1hbCIKICAgIHJlYWRvbmx5IHByb3BlcnR5IHN0cmluZyBsYWJlbDogcGhhc2UgPT09ICJpZGxlIiA/ICItLSIgOiBwaGFzZSArICIgIiArIHZhbHVlICsgIiBDIgogICAgcmVhZG9ubHkgcHJvcGVydHkgYm9vbCBidXN5OiBxdWlldC5ydW5uaW5nCiAgICBUaW1lciB7IGlkOiBxdWlldDsgaW50ZXJ2YWw6IDEyMCB9CiAgICBmdW5jdGlvbiBpbmdlc3QocmF3KSB7CiAgICAgICAgY29uc3QgbmV4dCA9IFN0cmVhbS5kZWNvZGUocmF3KQogICAgICAgIGlmIChuZXh0ID09PSBudWxsKSByZXR1cm4KICAgICAgICBpZiAobmV4dCA9PT0gImNsZWFyIikgewogICAgICAgICAgICBxdWlldC5zdG9wKCkKICAgICAgICAgICAgc2FtcGxlcyA9IFtdCiAgICAgICAgICAgIHJldHVybgogICAgICAgIH0KICAgICAgICBzYW1wbGVzID0gU3RyZWFtLmFwcGVuZChzYW1wbGVzLCBuZXh0KQogICAgICAgIHF1aWV0LnJlc3RhcnQoKQogICAgfQp9Cg== | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm/Sampler.qml
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm
printf '%s' ZnVuY3Rpb24gZGVjb2RlKHJhdykgewogICAgbGV0IGRhdGEKICAgIHRyeSB7IGRhdGEgPSBKU09OLnBhcnNlKHJhdykgfSBjYXRjaCAoXykgeyByZXR1cm4gbnVsbCB9CiAgICBpZiAoZGF0YSAmJiBkYXRhLmNsZWFyID09PSB0cnVlKSByZXR1cm4gImNsZWFyIgogICAgaWYgKCFkYXRhIHx8ICFkYXRhLmV2ZW50KSByZXR1cm4gbnVsbAogICAgY29uc3QgbiA9IGRhdGEuZXZlbnQuY2Vsc2l1cwogICAgcmV0dXJuIE51bWJlci5pc0ludGVnZXIobikgJiYgbiA+PSAwICYmIG4gPD0gMTAwID8gbiA6IG51bGwKfQoKZnVuY3Rpb24gYXBwZW5kKHByZXZpb3VzLCBuKSB7CiAgICByZXR1cm4gcHJldmlvdXMuY29uY2F0KFtuXSkuc2xpY2UoLTgpCn0K | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm/Stream.js
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm
printf '%s' ewogICJzY2hlbWFWZXJzaW9uIjogMSwKICAiaWQiOiAibGFiLnRoZXJtYWxlZ2lqZG5jYmxtIiwKICAibmFtZSI6ICJUaGVybWFsIHNhbXBsZXIiLAogICJ2ZXJzaW9uIjogIjEuMC4wIiwKICAia2luZHMiOiBbCiAgICAic2VydmljZSIKICBdLAogICJlbnRyeVBvaW50cyI6IHsKICAgICJzZXJ2aWNlIjogIlNhbXBsZXIucW1sIgogIH0KfQo= | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm/manifest.json
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm
printf '%s' T3duZXI6IGxhYi50aGVybWFsZWdpamRuY2JsbQo= | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.thermalegijdncblm/notes.txt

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

print(json.dumps([state([]), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
