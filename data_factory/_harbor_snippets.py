BASELINE_SNAPSHOT = r"""
import hashlib, json, os, stat
def snap(root):
    out = {}
    for base, dirs, names in os.walk(root):
        for name in dirs + names:
            path = os.path.join(base, name); st = os.lstat(path)
            stamp = (st.st_mode, st.st_uid, st.st_gid) if stat.S_ISDIR(st.st_mode) else (st.st_mode, st.st_uid, st.st_gid, st.st_size, int(st.st_mtime))
            h = hashlib.sha256(repr(stamp).encode())
            if stat.S_ISREG(st.st_mode):
                with open(path, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)) as fh:
                    while chunk := fh.read(262144): h.update(chunk)
            out[path] = h.hexdigest()
    return out
def digest(root): return hashlib.sha256(json.dumps(snap(root), sort_keys=True).encode()).hexdigest()
print(json.dumps({"home": snap("/home/omarchy"), "vendor": digest("/usr/share/omarchy"), "scratch": [digest(p) for p in ("/tmp", "/var/tmp", "/dev/shm")]}, sort_keys=True))"""

LOCAL_RUNNER_TEST = r"""#!/usr/bin/env bash
set -euo pipefail
mkdir -p /logs/verifier
printf '0\n' > /logs/verifier/reward.txt
chmod 0600 /logs/verifier/reward.txt
cd /tmp
ROOT="${OMARCHY_GYM_ROOT:-/var/lib/gym-verify/gym}"
if [ -z "${OMARCHY_GYM_ROOT:-}" ] || [ ! -d "$ROOT" ]; then
  rm -rf "$ROOT" && mkdir -p "$ROOT" && chmod 700 "$ROOT"
  tar --no-same-owner -xJf /tests/gym.tar.xz -C "$ROOT"
  chown -R root:root "$ROOT"
fi
exec env -i PATH=/usr/bin:/bin HOME=/home/omarchy LANG=C.UTF-8 LC_ALL=C.UTF-8 \
  PYTHONSAFEPATH=1 PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMARCHY_GYM_ROOT="$ROOT" \
  /usr/bin/python3 -I -P -B "$ROOT/core/harbor_verify.py"
"""
