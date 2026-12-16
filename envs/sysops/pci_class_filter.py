"""Match a PCI target and class on the same synthetic peripheral."""
from .soundwire_enumeration_wait import Replay, Replace, case, step


def devices(*rows):
    return {f"devices/{index}/{key}": "0x" + value + "\n"
            for index, row in enumerate(rows)
            for key, value in zip(("vendor", "device", "class"), row) if value is not None}


class PCIClass(Replay):
    env_family = "pci_class_filter"
    main = "match-pci.sh"
    description = "Check that the peripheral selector matches both IDs and class on a single device."
    contract = """Run match-pci.sh [--class PREFIX,...] TARGET... under the fixture root.
Silent status 2 for missing class argument or targets. Return 0 if one device
matches any 4-digit hex vendor:device pair or vendor:* and, when requested,
any hex class prefix. Otherwise return 1. Ignore malformed targets. Fold case,
strip 0x from file values and optional 0x from prefixes. Require both readable
IDs and, only when filtering, a readable class. Never change devices/."""
    unreadable = ("devices/2/device", "devices/3/vendor", "devices/4/class")
    faults = (
        Replace('spec == "$vendor:$id"', 'spec == "$vendor:"*'),
        Replace('[[ $spec == "$vendor:*" ]]', '[[ $spec == "$vendor:$id" ]]'),
        Replace('for prefix in "${classes[@]}"; do\n    [[ $code == "${prefix#0x}"* ]]',
                'for prefix in "${classes[0]}"; do\n    [[ $code == "${prefix#0x}" ]]'),
        Replace('matches_class "$dev" || continue',
                'found=0\n  for other in devices/*; do matches_class "$other" && found=1; done\n  (( found )) || continue'),
    )
    partial = Replace('${prefix#0x}', '${prefix}')
    review = faults[3]

    def source(self, train):
        fields = ("""  vendor=$(<"$dev/vendor")
  id=$(<"$dev/device")""" if train else """  mapfile -t pair < <(cat "$dev/vendor" "$dev/device")
  vendor=${pair[0]}
  id=${pair[1]}""")
        return r'''#!/bin/bash
classes=()
if [[ $1 == --class ]]; then
  [[ -n $2 ]] || exit 2
  IFS=, read -ra classes <<< "${2,,}"
  shift 2
fi
(( $# )) || exit 2
matches_class() {
  (( ${#classes[@]} )) || return 0
  [[ -r $1/class ]] || return 1
  local code prefix
  code=$(<"$1/class")
  code=${code,,}
  code=${code#0x}
  for prefix in "${classes[@]}"; do
    [[ $code == "${prefix#0x}"* ]] && return 0
  done
  return 1
}
for dev in devices/*; do
  [[ -r $dev/vendor && -r $dev/device ]] || continue
  matches_class "$dev" || continue
''' + fields + r'''
  vendor=${vendor,,}
  id=${id,,}
  vendor=${vendor#0x}
  id=${id#0x}
  for target in "$@"; do
    spec=${target,,}
    if [[ $spec =~ ^[a-f0-9]{4}:\*$ ]]; then
      [[ $spec == "$vendor:*" ]] && exit 0
    elif [[ $spec =~ ^[a-f0-9]{4}:[a-f0-9]{4}$ ]]; then
      [[ $spec == "$vendor:$id" ]] && exit 0
    fi
  done
done
exit 1
'''

    def sample(self, rng, train):
        vendor = f"{'AB' if train else 'CD'}{rng.randrange(256):02X}"
        return devices((vendor, "B00A", "0C0300"), (vendor, "DEAD", "078000"))

    def cases(self, rng, train):
        files = self.sample(rng, train)
        vendor = files["devices/0/vendor"][2:].strip()
        good, wild = vendor.lower() + ":B00A", vendor + ":*"
        yield case(files, step([], 2), step(["--class"], 2), step(["--class", "0C"], 2),
                   step([vendor + ":ABCD"], 1), step([wild]), step(["eeee:*"], 1),
                   step([good]), step(["bad", vendor + ":dead"]), step(["--class", "0x0C", wild]),
                   step([vendor, vendor + ":B*", "0x" + good, "*:*"], 1))
        args = ["--class", "09,0x0C03", vendor + ":dead"]
        yield case(files, step(args, 1), step(["--class", "0c0300", vendor + ":dead"], 1))
        yield case({**files, "devices/1/class": "0X0C03FF\n"}, step(args))
        gaps = devices((vendor, "B00A"), (vendor, None, "0C0300"),
                       ("CCDD", "EEFF", "0C0300"), ("DDCC", "EEFF", "0C0300"),
                       ("AABB", "EEFF", "0C0300"))
        yield case(gaps, step([good]), step(["--class", "0C", wild], 1),
                   step(["ccdd:*", "ddcc:eeff"], 1), step(["aabb:*"]),
                   step(["--class", "0C", "aabb:*"], 1))
