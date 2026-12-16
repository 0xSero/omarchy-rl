#!/usr/bin/env bash
set -euo pipefail
mkdir -p '/home/omarchy/.config/omarchy/layout/Dev hgoelmlfch'
printf '%s' aGdvZWxtbGZjaA== | base64 -d > '/home/omarchy/.config/omarchy/layout/Dev hgoelmlfch/notes'
mkdir -p /home/omarchy/.config/omarchy/layout
printf '%s' dGRsKCkgewogIFtbIC1uICR7MTotfSAmJiAtbiAke1RNVVg6LX0gXV0gfHwgcmV0dXJuIDEKICBsb2NhbCBlZGl0b3I9IiRUTVVYX1BBTkUiIHJpZ2h0IGxvd2VyIHNlY29uZAogIHRtdXggcmVuYW1lLXdpbmRvdyAtdCAiJGVkaXRvciIgIiR7UFdEIyMqL30iCiAgbG93ZXI9JCh0bXV4IHNwbGl0LXdpbmRvdyAtdiAtcCAxNSAtdCAiJGVkaXRvciIgLWMgIiRQV0QiIC1QIC1GICcje3BhbmVfaWR9JykKICByaWdodD0kKHRtdXggc3BsaXQtd2luZG93IC1oIC1wIDMwIC10ICIkbG93ZXIiIC1jICIkUFdEIiAtUCAtRiAnI3twYW5lX2lkfScpCiAgaWYgW1sgLW4gJHsyOi19IF1dOyB0aGVuCiAgICBzZWNvbmQ9JCh0bXV4IHNwbGl0LXdpbmRvdyAtdiAtdCAiJHJpZ2h0IiAtYyAiJFBXRCIgLVAgLUYgJyN7cGFuZV9pZH0nKQogICAgdG11eCBzZW5kLWtleXMgLXQgIiRyaWdodCIgIiQyIiBDLW0KICBmaQogIHRtdXggc2VuZC1rZXlzIC10ICIkcmlnaHQiICIkMSIgQy1tCiAgdG11eCBzZW5kLWtleXMgLXQgIiQodG11eCBkaXNwbGF5LW1lc3NhZ2UgLXAgJyN7cGFuZV9pZH0nKSIgIiRFRElUT1IgLiIgQy1tCiAgdG11eCBzZWxlY3QtcGFuZSAtdCAiJHJpZ2h0Igp9Cg== | base64 -d > /home/omarchy/.config/omarchy/layout/layout.sh
mkdir -p /home/omarchy/.config/omarchy/layout
printf '%s' eyJlZGl0b3IiOiAiJTY1IiwgImFzc2lnbmVkIjogWyIlMjMiLCAiJTgzIiwgIiU3OSJdLCAiZm9jdXMiOiBbIiUzNSIsICIlNTciLCAiJTg1Il0sICJkcmlmdCI6ICIlNzEifQ== | base64 -d > /home/omarchy/.config/omarchy/layout/pane-events.json
mkdir -p /home/omarchy/.config/omarchy/layout
printf '%s' cm9vdD0kUFdECmV2ZW50cz0kcm9vdC9wYW5lLWV2ZW50cy5qc29uCmV4cG9ydCBUTVVYX1BBTkU9JChqcSAtciAuZWRpdG9yICIkZXZlbnRzIikKOiA+IHRyYWNlCmVjaG8gIiRUTVVYX1BBTkUiID4gZm9jdXMKdG11eCgpIHsKICBsb2NhbCBpbmRleAogIGluZGV4PSQoZ3JlcCAtYyAnInNwbGl0LXdpbmRvdyInICIkcm9vdC90cmFjZSIgfHwgOikKICBqcSAtY24gLS1hcmcgY3dkICIkUFdEIiAtLWFyZ3MgJ1skY3dkLCAkQVJHUy5wb3NpdGlvbmFsXScgLS0gIiRAIiA+PiAiJHJvb3QvdHJhY2UiCiAgY2FzZSAkMSBpbgogICAgc3BsaXQtd2luZG93KQogICAgICBqcSAtciAiLmZvY3VzWyRpbmRleF0iICIkZXZlbnRzIiA+ICIkcm9vdC9mb2N1cyIKICAgICAgaWYgW1sgIiAkKiAiID09ICoiIC1QICIqIF1dOyB0aGVuIGpxIC1yICIuYXNzaWduZWRbJGluZGV4XSIgIiRldmVudHMiOyBmaSA7OwogICAgc2VuZC1rZXlzKSBqcSAtciAnLmRyaWZ0JyAiJGV2ZW50cyIgPiAiJHJvb3QvZm9jdXMiIDs7CiAgICBkaXNwbGF5LW1lc3NhZ2UpIGNhdCAiJHJvb3QvZm9jdXMiIDs7CiAgICBzZWxlY3QtcGFuZSkgZWNobyAiJDMiID4gIiRyb290L2ZvY3VzIiA7OwogIGVzYWMKfQpzb3VyY2UgbGF5b3V0LnNoCmNkICIkUkVQTyIgfHwgZXhpdCAyCnRkbCAiJEAiCg== | base64 -d > /home/omarchy/.config/omarchy/layout/replay.sh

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/layout/layout.sh'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
