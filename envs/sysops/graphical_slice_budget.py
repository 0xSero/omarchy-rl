"""Observe actual publication, including the inode held by existing readers."""
from .soundwire_enumeration_wait import DRIVER, Replay, Replace, case, step

DIR = "app-graphical.slice.d/"
NAME = "10-omarchy-high-memory.conf"
DEST = DIR + NAME
LIMIT = 56 * 1024 * 1024
OLD = "[Slice]\nMemoryMax=1G\n"


class SliceBudget(Replay):
    env_family = "graphical_slice_budget"
    main = "slice-limit.sh"
    description = "Check that the graphical slice installer reserves enough memory for the system on large desktops."
    contract = """Run slice-limit.sh without arguments (extra arguments return 2).
Read the first MemTotal in meminfo, in KiB. Missing, malformed or below 56 GiB
means do nothing and return 0. Otherwise subtract 11 GiB from the whole MiB total.
Publish app-graphical.slice.d/10-omarchy-high-memory.conf by one atomic rename,
mode 0644. Write just [Slice] and MemoryMax=<limit>M on separate newline-terminated
lines. Keep overrides unchanged, leave no temporary files and return 0."""
    mutable = (DEST,)
    faults = (
        Replace("MemTotal:", "MemAvailable:"),
        Replace("total >= 56", "total > 56"),
        Replace("total / 1024 - 11 * 1024", "(total - 11 * 1024) / 1024"),
        Replace('mv -f "$tmp" "$dest"', 'cat "$tmp" > "$dest"'),
    )
    partial = Replace('chmod 0644', 'chmod 0600')
    review = Replace('mv -f "$tmp" "$dest"', 'cat "$tmp" > "$dest"\nchmod 0644 "$dest"\nrm "$tmp"')

    def source(self, train):
        read = ("""total=$(awk '$1=="MemTotal:" {print $2; exit}' meminfo)""" if train else
                """while read -r key value rest; do
  if [[ $key == MemTotal: ]]; then total=$value; break; fi
done < meminfo""")
        return f"""#!/bin/bash
set -e
(( $# == 0 )) || exit 2
[[ -r meminfo ]] || exit 0
{read}
[[ $total =~ ^[0-9]+$ ]] || exit 0
total=$((10#$total))
(( total >= 56 * 1024 * 1024 )) || exit 0
limit=$((total / 1024 - 11 * 1024))
dest={DEST}
tmp=$(mktemp {DIR}.limit.XXXXXX)
printf '[Slice]\\nMemoryMax=%sM\\n' "$limit" > "$tmp"
chmod 0644 "$tmp"
mv -f "$tmp" "$dest"
"""

    def sample(self, rng, train):
        total = LIMIT + rng.randrange(1, 2000) * (1 if train else 3) + (0 if train else 10240)
        return {"meminfo": f"MemAvailable: 8192 kB\nMemTotal: {total} kB\n",
                DEST: OLD, DIR + "90-personal.conf": "[Slice]\nCPUWeight=90\n"}

    driver = DRIVER + r'''
import ctypes, struct
from contextlib import contextmanager, ExitStack

@contextmanager
def observe(base):
    libc = ctypes.CDLL(None)
    folder = base/"app-graphical.slice.d"
    dest = folder/"10-omarchy-high-memory.conf"
    with ExitStack() as stack:
        old = stack.enter_context(dest.open("rb")) if dest.exists() else None
        fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        assert fd >= 0
        stack.callback(os.close, fd)
        assert libc.inotify_add_watch(fd, bytes(folder), 0x80) >= 0  # IN_MOVED_TO
        events = []
        yield events
        names = []
        try:
            while True:
                data = os.read(fd, 65536)
                while data:
                    _, mask, cookie, size = struct.unpack_from("iIII", data)
                    names.append(data[16:16+size].rstrip(b"\0").decode())
                    data = data[16+size:]
        except BlockingIOError:
            pass
        events.extend([names, old.read().decode() if old else None,
                       stat.S_IMODE(dest.stat().st_mode) if dest.exists() else None])
'''

    def cases(self, rng, train):
        files = self.sample(rng, train)
        unchanged = [[], OLD, 0o644]
        yield case(files, step(["extra"], 2, publication=unchanged))
        for bad in (None, "", "MemAvailable: 70000000 kB\n", "MemTotal: bad kB\nMemTotal: 70000000 kB\n",
                    f"MemTotal: {LIMIT-1} kB\nMemTotal: 80000000 kB\n"):
            inputs = files.copy()
            del inputs["meminfo"]
            if bad is not None:
                inputs["meminfo"] = bad
            yield case(inputs, step(publication=unchanged))
        for total in (LIMIT, LIMIT + 1, LIMIT + 2047, int(files["meminfo"].split()[-2])):
            inputs = dict(files, meminfo=f"MemAvailable: 81 kB\nMemTotal: {total} kB\nMemTotal: 8 kB\n")
            old = inputs.pop(DEST) if total == LIMIT + 1 else None
            value = f"[Slice]\nMemoryMax={total//1024 - 11264}M\n"
            yield case(inputs, step(changes={DEST: value}, publication=[[NAME], None if old else OLD, 0o644]))
