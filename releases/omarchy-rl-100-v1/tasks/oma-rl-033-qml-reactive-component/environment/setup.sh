#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib
printf '%s' aW1wb3J0IFF0UXVpY2sKaW1wb3J0ICJTdHJlYW0uanMiIGFzIFN0cmVhbQoKSXRlbSB7CiAgICBwcm9wZXJ0eSB2YXIgc2FtcGxlczogW10KICAgIHJlYWRvbmx5IHByb3BlcnR5IGludCB2YWx1ZTogc2FtcGxlcy5sZW5ndGggPyBzYW1wbGVzW3NhbXBsZXMubGVuZ3RoIC0gMV0gOiAtMQogICAgcmVhZG9ubHkgcHJvcGVydHkgc3RyaW5nIHBoYXNlOiB2YWx1ZSA8IDAgPyAiaWRsZSIgOiB2YWx1ZSA+IDYzID8gImhpZ2giIDogIm5vcm1hbCIKICAgIHJlYWRvbmx5IHByb3BlcnR5IHN0cmluZyBsYWJlbDogcGhhc2UgPT09ICJpZGxlIiA/ICItLSIgOiBwaGFzZSArICIgIiArIHZhbHVlICsgIiBtcyIKICAgIHJlYWRvbmx5IHByb3BlcnR5IGJvb2wgYnVzeTogcXVpZXQucnVubmluZwogICAgVGltZXIgeyBpZDogcXVpZXQ7IGludGVydmFsOiAxMjAgfQogICAgZnVuY3Rpb24gaW5nZXN0KHJhdykgewogICAgICAgIGNvbnN0IG5leHQgPSBTdHJlYW0uZGVjb2RlKHJhdykKICAgICAgICBpZiAobmV4dCA9PT0gbnVsbCkgcmV0dXJuCiAgICAgICAgaWYgKG5leHQgPT09ICJjbGVhciIpIHsKICAgICAgICAgICAgcXVpZXQuc3RvcCgpCiAgICAgICAgICAgIHNhbXBsZXMgPSBbXQogICAgICAgICAgICByZXR1cm4KICAgICAgICB9CiAgICAgICAgc2FtcGxlcyA9IFN0cmVhbS5hcHBlbmQoc2FtcGxlcywgbmV4dCkKICAgICAgICBxdWlldC5yZXN0YXJ0KCkKICAgIH0KfQo= | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib/Sampler.qml
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib
printf '%s' ZnVuY3Rpb24gZGVjb2RlKHJhdykgewogICAgbGV0IGRhdGEKICAgIHRyeSB7IGRhdGEgPSBKU09OLnBhcnNlKHJhdykgfSBjYXRjaCAoXykgeyByZXR1cm4gbnVsbCB9CiAgICBpZiAoZGF0YSAmJiBkYXRhLmNsZWFyID09PSB0cnVlKSByZXR1cm4gImNsZWFyIgogICAgaWYgKGZhbHNlKSByZXR1cm4gbnVsbAogICAgY29uc3QgbiA9IGRhdGEucmVwb3J0LmppdHRlcgogICAgcmV0dXJuIE51bWJlci5pc0ludGVnZXIobikgJiYgbiA+PSAwICYmIG4gPD0gMTAwID8gbiA6IG51bGwKfQoKZnVuY3Rpb24gYXBwZW5kKHByZXZpb3VzLCBuKSB7CiAgICByZXR1cm4gcHJldmlvdXMuY29uY2F0KFtuXSkuc2xpY2UoLTcpCn0K | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib/Stream.js
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib
printf '%s' ewogICJzY2hlbWFWZXJzaW9uIjogMSwKICAiaWQiOiAibGFiLnVwbGlua3BnbGlnY21iaWIiLAogICJuYW1lIjogIlVwbGluayBzYW1wbGVyIiwKICAidmVyc2lvbiI6ICIxLjAuMCIsCiAgImtpbmRzIjogWwogICAgInNlcnZpY2UiCiAgXSwKICAiZW50cnlQb2ludHMiOiB7CiAgICAic2VydmljZSI6ICJNaXNzaW5nLnFtbCIKICB9Cn0K | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib/manifest.json
mkdir -p /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib
printf '%s' T3duZXI6IGxhYi51cGxpbmtwZ2xpZ2NtYmliCg== | base64 -d > /home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib/notes.txt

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib/Sampler.qml'"'"', '"'"'/home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib/Stream.js'"'"', '"'"'/home/omarchy/.config/omarchy/plugins/lab.uplinkpgligcmbib/manifest.json'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
