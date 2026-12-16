"""Board identifiers are literal NUL fields, not shell patterns."""
from .soundwire_enumeration_wait import Replay, Replace, case, step

PROC = "proc/device-tree/compatible"
SYS = "sys/firmware/devicetree/base/compatible"


class DeviceTree(Replay):
    env_family = "device_tree_compatibility"
    main = "match-board.sh"
    description = "Check the board detector against the firmware snapshots and supplied queries."
    contract = """Run match-board.sh QUERY... in this directory. Use the first readable
compatible file (proc before sys), even when empty. Match any complete NUL field
literally against any query with C-locale case folding. Silent exit 0 for a match,
1 otherwise, including absent sources and no queries."""
    faults = (
        Replace("    done\n  done", "    done\n    break\n  done"),
        Replace("shopt -s nocasematch", "shopt -u nocasematch"),
        Replace('== "$query"', '== $query'),
        Replace("\n  break\n", "\n  continue\n"),
    )
    partial = Replace('== "$query"', '== "$query"*')
    review = Replace('[[ -r $src ]]', '[[ -r $src && -s $src ]]')

    def source(self, train):
        scan, end = ("while IFS= read -r -d '' id; do", 'done < "$src"') if train else (
            'mapfile -d "" -t ids < "$src"\n  for id in "${ids[@]}"; do', 'done')
        return f"""#!/bin/bash
export LC_ALL=C
shopt -s nocasematch
for src in {PROC} {SYS}; do
  [[ -r $src ]] || continue
  {scan}
    for query in "$@"; do
      [[ $id == "$query" ]] && exit 0
    done
  {end}
  break
done
exit 1
"""

    def sample(self, rng, train):
        board = rng.choice(("fir", "elm") if train else ("ash", "oak")) + str(rng.randrange(99))
        return {PROC: f"lab,{board}-pro\0lab,{board}*\0", SYS: f"lab,{board}\0",
                "queries.txt": f"lab,{board}\nLAB,{board}*\n"}

    def cases(self, rng, train):
        board = self.sample(rng, train)["queries.txt"].splitlines()[0]
        other = board + "-pro"
        query = board.upper() + "*"
        yield case({PROC: other + "\0" + board + "*\0", SYS: "other\0"},
                   step(["missing", query]), step([board], 1), step(["other"], 1), step([], 1))
        yield case({PROC: other + "\0"}, step([board + "*"], 1), step([other.upper()]),
                   step([board], 1), step(["*" + other[-3:]], 1))
        yield case({PROC: "", SYS: board + "\0"}, step([board], 1))
        yield case({SYS: "first\0" + board + "\0"}, step([board]), step([board.upper()]))
        yield case({}, step([board], 1))
