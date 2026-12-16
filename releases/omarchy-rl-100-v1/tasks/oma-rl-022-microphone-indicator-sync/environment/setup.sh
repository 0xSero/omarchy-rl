#!/usr/bin/env bash
set -euo pipefail
mkdir -p /home/omarchy/.config/omarchy/mic-feedback
printf '%s' c291cmNlX2lkPUBERUZBVUxUX0FVRElPX1NJTktACmZlZWRiYWNrKCkgewogIG9tYXJjaHktb3NkIC1pICIkMSIgLW0gIiQob21hcmNoeS1pMThuICIkMiIpIgp9CmZpcnN0PSQod3BjdGwgZ2V0LXZvbHVtZSAiJHNvdXJjZV9pZCIpCmlmICEgZ3JlcCAtcSAnXlZvbHVtZTonIDw8PCAiJGZpcnN0IjsgdGhlbgogIHdwY3RsIHNldC1tdXRlICIkc291cmNlX2lkIiB0b2dnbGUKICBlY2hvICJObyBtaWNyb3Bob25lIGZvdW5kLiIgPiYyCiAgZmVlZGJhY2sgbWljcm9waG9uZS1vZmYgYXVkaW8ubm9NaWNyb3Bob25lCiAgZXhpdCAxCmZpCndwY3RsIHNldC1tdXRlICIkc291cmNlX2lkIiB0b2dnbGUKYWZ0ZXI9JCh3cGN0bCBnZXQtdm9sdW1lICIkc291cmNlX2lkIikKaWYgW1sgJGZpcnN0ID09ICpNVVRFRCogXV07IHRoZW4KICBvbWFyY2h5LWJyaWdodG5lc3Mta2V5Ym9hcmQtbXV0ZSBvbgogIGZlZWRiYWNrIG1pY3JvcGhvbmUtbXV0ZWQgYXVkaW8ubWljTXV0ZWQKZWxzZQogIG9tYXJjaHktYnJpZ2h0bmVzcy1rZXlib2FyZC1tdXRlIG9mZgogIGZlZWRiYWNrIG1pY3JvcGhvbmUgYXVkaW8ubWljT24KZmkK | base64 -d > /home/omarchy/.config/omarchy/mic-feedback/mic-feedback.sh
mkdir -p /home/omarchy/.config/omarchy/mic-feedback
printf '%s' cmVjb3JkKCkgeyBqcSAtY24gLS1hcmdzICckQVJHUy5wb3NpdGlvbmFsJyAtLSAiJEAiID4+IHRyYWNlOyB9CndwY3RsKCkgewogIGxvY2FsIGluZGV4CiAgaW5kZXg9JChncmVwIC1jICciZ2V0LXZvbHVtZSInIHRyYWNlIHx8IDopCiAgcmVjb3JkIHdwY3RsICIkQCIKICBpZiBbWyAkMSA9PSBnZXQtdm9sdW1lIF1dOyB0aGVuCiAgICBqcSAtciAiLnJlYWRzWyRpbmRleF0gLy8gZW1wdHkiIHJlc3BvbnNlcy5qc29uCiAgZmkKfQpvbWFyY2h5LWJyaWdodG5lc3Mta2V5Ym9hcmQtbXV0ZSgpIHsgcmVjb3JkIGxlZCAiJEAiOyB9Cm9tYXJjaHktaTE4bigpIHsgcmVjb3JkIHRyYW5zbGF0ZSAiJEAiOyBqcSAtciAtLWFyZyBrZXkgIiQxIiAnLm1lc3NhZ2VzWyRrZXldJyByZXNwb25zZXMuanNvbjsgfQpvbWFyY2h5LW9zZCgpIHsgcmVjb3JkIG9zZCAiJEAiOyB9CjogPiB0cmFjZQpzb3VyY2UgbWljLWZlZWRiYWNrLnNoCg== | base64 -d > /home/omarchy/.config/omarchy/mic-feedback/replay.sh
mkdir -p /home/omarchy/.config/omarchy/mic-feedback
printf '%s' eyJyZWFkcyI6IFsiVm9sdW1lOiAwLjc0IiwgIlZvbHVtZTogMC43NCBbTVVURURdIl0sICJtZXNzYWdlcyI6IHsiYXVkaW8ubm9NaWNyb3Bob25lIjogIm5vTWljcm9waG9uZSBkZmJwY2piaGZkIiwgImF1ZGlvLm1pY011dGVkIjogIm1pY011dGVkIGRmYnBjamJoZmQiLCAiYXVkaW8ubWljT24iOiAibWljT24gZGZicGNqYmhmZCJ9fQ== | base64 -d > /home/omarchy/.config/omarchy/mic-feedback/responses.json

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

print(json.dumps([state(['"'"'/home/omarchy/.config/omarchy/mic-feedback/mic-feedback.sh'"'"']), scratch_stamps()]))
'
chown -R omarchy:omarchy /home/omarchy 2>/dev/null || true
