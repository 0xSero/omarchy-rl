#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/omarchy/add-feature/.config
printf '%s' IyAtLWVuYWJsZS1mZWF0dXJlcz1wam9sZ2FhZGFiCi0tZW5hYmxlLWZlYXR1cmVzPUZhc3Q8VHJpYWwgIyBsb2NhbAo= | base64 -d > /home/omarchy/.config/omarchy/add-feature/.config/chrome-flags.conf
mkdir -p /home/omarchy/.config/omarchy/add-feature/.config
printf '%s' LS1lbmFibGUtZmVhdHVyZXM9cGpvbGdhYWRhYkxvbmcgIyBsb2NhbAo= | base64 -d > /home/omarchy/.config/omarchy/add-feature/.config/chromium-flags.conf
mkdir -p /home/omarchy/.config/omarchy/add-feature
printf '%s' cHl0aG9uMyAtSUIgLSAiJEAiIDw8J1BZJwppbXBvcnQgcmUsIHN5cwpmcm9tIHBhdGhsaWIgaW1wb3J0IFBhdGgKaWYgbGVuKHN5cy5hcmd2KSAhPSAyIG9yIG5vdCByZS5mdWxsbWF0Y2goIlthLXpBLVowLTldKyIsIHN5cy5hcmd2WzFdKToKICAgIHN5cy5leGl0KDEpCm5hbWUgPSBzeXMuYXJndlsxXQpiYXNlID0gUGF0aC5ob21lKCkgLyAiLmNvbmZpZyIKZm9yIHBhdGggaW4gKGJhc2UgLyAiY2hyb21pdW0tZmxhZ3MuY29uZiIsIGJhc2UgLyAiY2hyb21lLWZsYWdzLmNvbmYiKToKICAgIHBhdGgudG91Y2goZXhpc3Rfb2s9VHJ1ZSkKICAgIHRleHQgPSBwYXRoLnJlYWRfYnl0ZXMoKS5kZWNvZGUoKQogICAgYWN0aXZlID0gcmUuc3ViKHIiKD88IVxTKSMuKiIsIGxhbWJkYSBtOiAiICIgKiBsZW4obVswXSksIHRleHQpCiAgICBhY3RpdmUgPSB0ZXh0CiAgICBtYXRjaCA9IHJlLnNlYXJjaChyIig/PCFcUyktLWVuYWJsZS1mZWF0dXJlcz0oXFMqKSIsIGFjdGl2ZSkKICAgIGlmIG1hdGNoOgogICAgICAgIGl0ZW1zID0gbWF0Y2hbMV0KICAgICAgICBpZiBuYW1lIGluIGl0ZW1zOgogICAgICAgICAgICBjb250aW51ZQogICAgICAgIHBvcyA9IGxlbih0ZXh0LnJzdHJpcCgpKQogICAgICAgIHRleHQgPSB0ZXh0Wzpwb3NdICsgKCIsIiBpZiBpdGVtcyBlbHNlICIiKSArIG5hbWUgKyB0ZXh0W3BvczpdCiAgICBlbHNlOgogICAgICAgIGlmIHRleHQgYW5kIG5vdCB0ZXh0LmVuZHN3aXRoKCJcbiIpOgogICAgICAgICAgICB0ZXh0ICs9ICJcbiIKICAgICAgICB0ZXh0ICs9ICItLWVuYWJsZS1mZWF0dXJlcz0iICsgbmFtZSArICJcbiIKICAgIHBhdGgud3JpdGVfYnl0ZXModGV4dC5lbmNvZGUoKSkKUFkK | base64 -d > /home/omarchy/.config/omarchy/add-feature/add-feature.sh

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/add-feature/add-feature.sh'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
