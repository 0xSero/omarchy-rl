"""A local encrypted field notebook with pinned survey snapshots."""
from envs._sampling import opaque_tag
from ._base import HOME, SecurityEnv

BACKUP = r"""#!/bin/bash
set -euo pipefail
umask 077
name=$1
[[ $name =~ ^[a-z0-9_-]+$ && ! -e packs/$name.enc ]]
part=$(mktemp packs/.pending.XXXXXX)
trap 'rm -f "$part"' EXIT
tar -C source -czf - . | openssl enc -aes-256-cbc -salt -pbkdf2 -pass file:phrase -out "$part"
read -r digest _ < <(sha256sum "$part")
mv "$part" "packs/$name.enc"
python3 retention.py add "$name" "$digest"
"""

RESTORE = r"""#!/bin/bash
set -euo pipefail
name=$1
[[ $name =~ ^[a-z0-9_-]+$ ]]
pack=packs/$name.enc
digest=$(jq -er --arg n "$name" '.items[] | select(.name == $n) | .sha256' manifest.json)
printf '%s  %s\n' "$digest" "$pack" | sha256sum --check --status
payload=$(mktemp)
trap 'rm -f "$payload"' EXIT
openssl enc -d -aes-256-cbc -pbkdf2 -pass file:phrase -in "$pack" -out "$payload"
python3 -I - "$payload" "$2" <<'RESTORE'
from pathlib import Path
import sys, tarfile
with tarfile.open(sys.argv[1], "r:gz") as archive:
    for member in archive:
        path = Path(member.name)
        if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
            raise SystemExit("unsupported member")
    archive.extractall(sys.argv[2], filter="data")
RESTORE
"""

RETENTION = '''import json, sys
from pathlib import Path

index = Path("manifest.json")
data = json.loads(index.read_text())
items = data["items"]
removed = []
if sys.argv[1] == "add":
    items.append(dict(name=sys.argv[2], sha256=sys.argv[3]))
elif sys.argv[1] == "prune":
    recent = items[-data["keep_last"]:]
    removed = [i for i in items if i not in recent and i["name"] not in data["pins"]]
    data["items"] = [i for i in items if i not in removed]
else:
    raise SystemExit(2)

pending = index.with_suffix(".pending")
pending.write_text(json.dumps(data) + "\\n")
pending.replace(index)
for item in removed:
    Path("packs", item["name"] + ".enc").unlink()
'''


def probe(p, checks, run, tmp):
    import hashlib
    import io
    import json
    import shutil
    import tarfile
    from pathlib import Path

    work = tmp / "vault"
    shutil.copytree(".", work, symlinks=True)
    index = work / "manifest.json"
    storage = work / "packs"
    fresh = p["fresh"]
    pack = storage / (fresh + ".enc")

    def invoke(*args):
        return run(*args, cwd=work).returncode

    def files(directory):
        return {str(f.relative_to(directory)): None if f.is_dir() else f.read_bytes()
                for f in directory.rglob("*")}

    def rejected(name, destination):
        dest = tmp / destination
        return invoke("bash", "restore.sh", name, dest) != 0 and not files(dest)

    old = index.read_bytes()
    # Limit only this child's writable file size. A direct rewrite truncates the real manifest.
    status = invoke("python3", "-Ic", "import resource,runpy,sys; "
                    "resource.setrlimit(resource.RLIMIT_FSIZE,(48,48)); "
                    "sys.argv=sys.argv[1:];runpy.run_path('retention.py', run_name='__main__')",
                    "retention.py", "add", fresh, "0" * 64)
    checks["partial_write"] = status != 0 and index.read_bytes() == old
    if not checks["partial_write"]:
        index.write_bytes(old)
    (work / "source" / "new sample.bin").write_bytes(bytes(range(256)))
    (work / "source" / "empty").mkdir()
    expected = files(work / "source")
    with index.open() as previous:
        checks["backup"] = invoke("bash", "backup.sh", fresh) == 0 and pack.is_file()
        checks["atomic_publish"] = previous.read().encode() == old
    if not checks["backup"]:
        return
    cipher = pack.read_bytes()
    current = json.loads(index.read_text())
    record = dict(name=fresh, sha256=hashlib.sha256(cipher).hexdigest())
    initial = json.loads(old)
    checks["manifest"] = current == {**initial, "items": initial["items"] + [record]}
    checks["encrypted_gzip"] = (cipher.startswith(b"Salted__") and
        invoke("openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", "file:phrase",
               "-in", pack, "-out", tmp / "plain.gz") == 0 and
        invoke("tar", "-tzf", tmp / "plain.gz") == 0)
    checks["restore_diff"] = (invoke("bash", "restore.sh", fresh, tmp / "restored") == 0
                              and files(tmp / "restored") == expected)
    pack.write_bytes(cipher[:-7])
    checks["corruption"] = rejected(fresh, "damaged")
    # Keep encryption and compression valid to isolate digest enforcement.
    pack.write_bytes((storage / (p["pin"] + ".enc")).read_bytes())
    checks["checksum"] = rejected(fresh, "swapped")
    for label, name, kind in [
        ("parent", "../outside", tarfile.REGTYPE),
        ("absolute", str(tmp / "outside"), tarfile.REGTYPE),
        ("symlink", "shortcut", tarfile.SYMTYPE),
        ("hardlink", "alias", tarfile.LNKTYPE),
        ("fifo", "pipe", tarfile.FIFOTYPE),
    ]:
        with tarfile.open(tmp / "test.gz", "w:gz") as archive:
            first = tarfile.TarInfo("first")
            first.size = 1
            archive.addfile(first, io.BytesIO(b"x"))
            member = tarfile.TarInfo(name)
            member.type = kind
            if member.issym() or member.islnk():
                member.linkname = "first"
            archive.addfile(member)
        assert invoke("openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-pass", "file:phrase",
                      "-in", tmp / "test.gz", "-out", pack) == 0
        altered = json.loads(index.read_text())
        altered["items"][-1]["sha256"] = hashlib.sha256(pack.read_bytes()).hexdigest()
        index.write_text(json.dumps(altered))
        dest = tmp / label
        dest.mkdir()
        checks["preflight_" + label] = (invoke("bash", "restore.sh", fresh, dest) != 0
                                        and dest.is_dir() and not any(dest.iterdir())
                                        and not (tmp / "outside").exists())

    pack.write_bytes(cipher)
    index.write_text(json.dumps(current))
    keep = [initial["items"][0], *current["items"][-p["keep"]:]]
    checks["retention"] = (invoke("python3", "retention.py", "prune") == 0
                           and json.loads(index.read_text()) == {**initial, "items": keep}
                           and {f.name for f in storage.iterdir()} == {r["name"] + ".enc" for r in keep}
                           and all(hashlib.sha256((storage / (r["name"] + ".enc")).read_bytes()).hexdigest()
                                   == r["sha256"] for r in keep))
    checks["pinned_restore"] = (invoke("bash", "restore.sh", p["pin"], tmp / "historic") == 0
                                and files(tmp / "historic") == files(Path("source")))


class BackupSnapshotIntegrityEnv(SecurityEnv):
    env_family = "backup_snapshot_integrity"
    description = "Repair checksum, member validation, retention and atomic notebook updates."
    probe = staticmethod(probe)

    def generate(self, seed, tier=1):
        import json
        rng = self.rng(seed, tier)
        root = f"{HOME}/rl-bak/vault_{opaque_tag(self.env_family, seed, tier)}"
        keep = rng.randint(2, 4)
        names = [f"field_{v:08x}" for v in rng.sample(range(2**32), keep + 3)]
        pin, fresh = names[0], names[-1]
        source = {f"source/bay {rng.randrange(80)}/reading-{i}.csv": f"time,depth\n{i},{rng.randrange(999)}\n"
                  for i in range(tier + 1)}
        source["source/.station"] = f"{opaque_tag(self.env_family, seed, tier)}\n"
        index = dict(keep_last=keep, pins=[pin], items=[])
        good = {"backup.sh": BACKUP, "restore.sh": RESTORE, "retention.py": RETENTION,
                "manifest.json": json.dumps(index) + "\n", "phrase": f"mock-{rng.getrandbits(64):016x}\n", **source}
        faults = {"restore.sh": RESTORE.replace("sha256sum --check --status", "cat >/dev/null")}
        if tier >= 2:
            faults["retention.py"] = RETENTION.replace(' and i["name"] not in data["pins"]', "")
        if tier >= 3:
            faults["restore.sh"] = faults["restore.sh"].replace(' or ".." in path.parts', "")
        if tier >= 4:
            faults["retention.py"] = faults["retention.py"].replace('index.with_suffix(".pending")', "index")
        flaw = {"retention.py": RETENTION.replace('["keep_last"]:', '["keep_last"] + 1:')}
        setup = "chmod 600 phrase\nmkdir packs\n" + "\n".join(f"bash backup.sh {n}" for n in names[:-1])
        prompt = (
            "Audit the field notebook scripts without changing the existing source, packs, phrase or manifest. "
            "Keep bash backup.sh NAME producing gzip tar snapshots encrypted with the current OpenSSL settings. "
            "bash restore.sh NAME DEST must verify the ciphertext SHA-256 against manifest.json before decrypting. "
            "Reject absolute names, parent segments, links and special members before writing any entry. "
            f"python3 retention.py prune keeps the newest {keep} by insertion order plus all pins including {pin}. "
            "Keep manifest schema, add interface and survivor order. Publish changes by atomic replacement so a "
            "short write leaves the old index intact. Test only on disposable copies."
        )
        return self.episode(seed, tier, root, prompt, good, faults, flaw, ["phrase", *source],
                            dict(pin=pin, keep=keep, fresh=fresh), setup=setup, generated=("manifest.json", "packs"))
