#!/usr/bin/env bash
set -euo pipefail
mkdir -p '/home/omarchy/.config/omarchy/sync-vaults/Fresh elgmkadbfi/.obsidian'
printf '%s' e30K | base64 -d > '/home/omarchy/.config/omarchy/sync-vaults/Fresh elgmkadbfi/.obsidian/config.json'
mkdir -p /home/omarchy/.config/omarchy/sync-vaults/Journal/.obsidian/themes/Old
printf '%s' b2xkCg== | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/Journal/.obsidian/themes/Old/theme.css
mkdir -p /home/omarchy/.config/omarchy/sync-vaults/Journal/.obsidian/themes/Omarchy
printf '%s' eyAibmFtZSI6ICJDdXN0b20iIH0K | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/Journal/.obsidian/themes/Omarchy/manifest.json
mkdir -p /home/omarchy/.config/omarchy/sync-vaults/Journal/.obsidian/themes/Omarchy
printf '%s' c3RhbGUK | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/Journal/.obsidian/themes/Omarchy/theme.css
mkdir -p /home/omarchy/.config/omarchy/sync-vaults/Plain
printf '%s' ZWxnbWthZGJmaQ== | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/Plain/note
mkdir -p /home/omarchy/.config/omarchy/sync-vaults/Unlisted/.obsidian/themes/Omarchy
printf '%s' cHJpdmF0ZQo= | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/Unlisted/.obsidian/themes/Omarchy/theme.css
mkdir -p /home/omarchy/.config/omarchy/sync-vaults
printf '%s' ewogICJuYW1lIjogIk9tYXJjaHkiLAogICJ2ZXJzaW9uIjogIjEuMC4wIiwKICAibWluQXBwVmVyc2lvbiI6ICIwLjE2LjAiLAogICJkZXNjcmlwdGlvbiI6ICJBdXRvbWF0aWNhbGx5IHN5bmNzIHdpdGggeW91ciBjdXJyZW50IE9tYXJjaHkgc3lzdGVtIHRoZW1lIGNvbG9ycyBhbmQgZm9udHMiLAogICJhdXRob3IiOiAiT21hcmNoeSIsCiAgImF1dGhvclVybCI6ICJodHRwczovL29tYXJjaHkub3JnIgp9Cg== | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/packaged.json
mkdir -p /home/omarchy/.config/omarchy/sync-vaults
printf '%s' Ym9keSB7IGNvbG9yOiAjMTgwMmU2IH0K | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/rendered.css
mkdir -p /home/omarchy/.config/omarchy/sync-vaults
printf '%s' c2V0IC1lCltbIC1mIHJlbmRlcmVkLmNzcyBdXSB8fCBleGl0IDAKd2hpbGUgSUZTPSByZWFkIC1yIHBhdGg7IGRvCiAgcGF0aD0ke3BhdGglJSAqfQogIFtbIC1kICIkcGF0aC8ub2JzaWRpYW4iIF1dIHx8IG1rZGlyIC1wICIkcGF0aC8ub2JzaWRpYW4iCiAgdGhlbWU9IiRwYXRoLy5vYnNpZGlhbi90aGVtZXMvT21hcmNoeSIKICBta2RpciAtcCAiJHRoZW1lIgogIFtbIC1mICIkdGhlbWUvbWFuaWZlc3QuanNvbiIgXV0gfHwgY3AgcGFja2FnZWQuanNvbiAiJHRoZW1lL21hbmlmZXN0Lmpzb24iCiAgY3AgcmVuZGVyZWQuY3NzICIkdGhlbWUvdGhlbWUuY3NzIgogIGJyZWFrCmRvbmUgPCA8KGpxIC1yICcudmF1bHRzW10ucGF0aCcgdmF1bHQtbWFwLmpzb24pCg== | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/sync-vaults.sh
mkdir -p /home/omarchy/.config/omarchy/sync-vaults
printf '%s' eyJ2YXVsdHMiOiB7IjAiOiB7InBhdGgiOiAiSm91cm5hbCJ9LCAiMSI6IHsicGF0aCI6ICJGcmVzaCBlbGdta2FkYmZpIn0sICIyIjogeyJwYXRoIjogIkFic2VudCJ9LCAiMyI6IHsicGF0aCI6ICJQbGFpbiJ9fX0= | base64 -d > /home/omarchy/.config/omarchy/sync-vaults/vault-map.json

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/sync-vaults/sync-vaults.sh'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
