#!/usr/bin/env bash
set -euo pipefail
mkdir -p '/home/omarchy/.config/omarchy/topic/Code iiddlgcnhm'
printf '%s' dG9waWMvZGVtbwo= | base64 -d > '/home/omarchy/.config/omarchy/topic/Code iiddlgcnhm/notes'
mkdir -p /home/omarchy/.config/omarchy/topic
printf '%s' cm9vdD0kUFdECjogPiAiJHJvb3QvdHJhY2UiCnJlY29yZCgpIHsganEgLWNuIC0tYXJncyAnJEFSR1MucG9zaXRpb25hbCcgLS0gIiRAIiA+PiAiJHJvb3QvdHJhY2UiOyB9CmdpdCgpIHsKICByZWNvcmQgZ2l0ICIkQCIKICBbWyAkRkFJTF9BREQgIT0gMSBdXSB8fCByZXR1cm4gMjMKICBta2RpciAtLSAiJDUiCn0KbWlzZSgpIHsgcmVjb3JkIG1pc2UgIiRAIjsgfQpzb3VyY2UgdG9waWMuc2gKY2QgLS0gIiRSRVBPIiB8fCBleGl0IDIKZ2EgIiRAIgpzdGF0dXM9JD8KcmVjb3JkIGN3ZCAiJChwd2QgLVApIgpleGl0ICIkc3RhdHVzIgo= | base64 -d > /home/omarchy/.config/omarchy/topic/replay.sh
mkdir -p /home/omarchy/.config/omarchy/topic
printf '%s' Z2EoKSB7CiAgW1sgLW4gJHsxOi19IF1dIHx8IHsgZWNobyAiVXNhZ2U6IGdhIFticmFuY2ggbmFtZV0iOyByZXR1cm4gMTsgfQogIGxvY2FsIGJyYW5jaD0iJDEiIGJhc2U9IiR7UFdEIyMqL30iCiAgbG9jYWwgc2x1Zz0iJHticmFuY2gvXC8vLX0iCiAgbG9jYWwgcGF0aD0iLi4vJGJhc2UtLSRzbHVnIgogIGdpdCB3b3JrdHJlZSBhZGQgLWIgIiRzbHVnIiAiJHBhdGgiIHx8IHJldHVybiAxCiAgbWlzZSB0cnVzdCAiJHBhdGgiCiAgY2QgIiRwYXRoIiB8fCByZXR1cm4gMQp9Cg== | base64 -d > /home/omarchy/.config/omarchy/topic/topic.sh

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/topic/topic.sh'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
