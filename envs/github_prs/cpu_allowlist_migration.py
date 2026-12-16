"""CPU profile allowlist helper re-hosted from omacom/omarchy#23152.

A tuning installer reads ``/proc/cpuinfo``-style blocks from ``CPUINFO_PATH``,
matches them against an explicit vendor/family/model/flags allowlist and keeps a
single managed ``CPU_PROFILE=`` line in a user config. Every processor block
must match; unknown or mixed hosts stay untouched or have a stale managed line
removed, while comments and user overrides are preserved byte-for-byte.
"""

from __future__ import annotations

from envs import _mutators as M

from .locale_availability_guard import PinnedWave2Repair

PLATFORMS = (
    ("GenuineIntel", "6", "154", "lm", "mode-balanced"),
    ("GenuineIntel", "6", "186", "lm,avx2", "mode-guarded"),
    ("GenuineIntel", "6", "170", "lm,avx2,fma", "mode-balanced"),
    ("AuthenticAMD", "25", "33", "lm", "mode-guarded"),
    ("AuthenticAMD", "25", "17", "lm,sse4_2", "mode-balanced"),
)


def build_block(index, vendor, family, model, flags):
    return (
        f"processor\t: {index}\n"
        f"vendor_id\t: {vendor}\n"
        f"cpu family\t: {family}\n"
        f"model\t\t: {model}\n"
        f"model name\t: Test Platform CPU\n"
        f"flags\t\t: {flags}\n"
        "\n"
    )


def parse_rules(text):
    rules = []
    for line in text.splitlines():
        rest = line.strip()
        if not rest or rest.startswith("#"):
            continue
        fields = dict(token.split("=", 1) for token in rest.split() if "=" in token)
        vendor = fields.get("vendor", "")
        family = fields.get("family", "")
        model = fields.get("model", "")
        profile = fields.get("profile", "")
        if not (vendor and family and model and profile):
            continue
        flags = [f for f in fields.get("required_flags", "").split(",") if f]
        rules.append((vendor, family, model, flags, profile))
    return rules


def parse_blocks(text):
    blocks = []
    current = None
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        if line.startswith("processor"):
            if current is not None:
                blocks.append(current)
            current = {"vendor_id": "", "cpu family": "", "model": "", "flags": ""}
            continue
        if current is None or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if key in current:
            current[key] = value
    if current is not None:
        blocks.append(current)
    return blocks


def block_matches(block, rule):
    vendor, family, model, flags, _ = rule
    if (
        block["vendor_id"] != vendor
        or block["cpu family"] != family
        or block["model"] != model
    ):
        return False
    present = set(block["flags"].split())
    return all(flag in present for flag in flags)


def choose_profile(cpuinfo_text, allowlist_text):
    blocks = parse_blocks(cpuinfo_text)
    if not blocks:
        return None
    for rule in parse_rules(allowlist_text):
        if all(block_matches(block, rule) for block in blocks):
            return rule[4]
    return None


def update_profile_conf(text, profile):
    target = f"CPU_PROFILE={profile}" if profile else None
    if text is None:
        return target + "\n" if target else None
    out, found = [], False
    for line in text.splitlines():
        if line.startswith("CPU_PROFILE="):
            if not found and target is not None:
                out.append(target)
            found = True
        else:
            out.append(line)
    if not found and target is not None:
        out.append(target)
    return "\n".join(out) + ("\n" if out else "")


class CpuAllowlistMigration(PinnedWave2Repair):
    env_family = "cpu_allowlist_migration"
    description = (
        "Match every CPU block against an allowlist and maintain one managed profile line "
        "without disturbing unknown hosts or user overrides."
    )
    origin = ("omacom/omarchy", 23152)
    stems = ("cpu-profile", "hw-tuning", "cpu-migration")

    def world(self, rng, tier):
        target = rng.choice(PLATFORMS)
        other = rng.choice([p for p in PLATFORMS if p != target])
        tvendor, tfamily, tmodel, tflags, tprofile = target
        ovendor, ofamily, omodel, oflags, oprofile = other
        main = rng.choice(("apply-cpu-profile.sh", "cpu-tuning.sh", "install-cpu-hook.sh"))
        lib = rng.choice(("lib/cpuinfo.sh", "lib/host-parse.sh", "lib/cpu-match.sh"))
        allowlist_name = rng.choice(("cpu-profiles.conf", "allowlist.conf", "cpu-allowlist.conf"))
        main_text = f"""#!/bin/bash
set -eu
here=$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)
source "$here/{lib}"

CPUINFO_PATH=${{CPUINFO_PATH:-/proc/cpuinfo}}
CPU_ALLOWLIST=${{CPU_ALLOWLIST:-$here/{allowlist_name}}}
CPU_TUNING_CONF=${{CPU_TUNING_CONF:-/etc/omarchy/cpu-tuning.conf}}
export CPUINFO_PATH CPU_ALLOWLIST CPU_TUNING_CONF

profile=
if profile=$(rule_profile_for_host); then
  :
else
  profile=
fi
update_profile_conf "$CPU_TUNING_CONF" "$profile"
"""
        lib_text = """# CPU block parsing and conservative allowlist matching.
cpu_summary() {
  local line key value proc=0 vendor="" family="" model="" flags=""
  while IFS= read -r line || [[ -n $line ]]; do
    line=${line%%$'\\r'}
    if [[ $line == processor*:* ]]; then
      if (( proc == 1 )); then printf '%s|%s|%s|%s\\n' "$vendor" "$family" "$model" "$flags"; fi
      proc=1
      vendor=""; family=""; model=""; flags=""
      continue
    fi
    [[ $line == *:* ]] || continue
    key=${line%%:*}
    key=${key//[[:space:]]/}
    value=${line#*:}
    value=${value#"${value%%[![:space:]]*}"}
    case $key in
      vendor_id) vendor=$value ;;
      cpufamily) family=$value ;;
      model) model=$value ;;
      flags) flags=$value ;;
    esac
  done < "$CPUINFO_PATH"
  if (( proc == 1 )); then printf '%s|%s|%s|%s\\n' "$vendor" "$family" "$model" "$flags"; fi
}

cpu_line_matches() {
  local v=$1 f=$2 m=$3 fl=$4 want_vendor=$5 want_family=$6 want_model=$7 want_flags=$8 flag
  [[ $v == "$want_vendor" && $f == "$want_family" && $m == "$want_model" ]] || return 1
  local IFS=,
  for flag in $want_flags; do
    [[ -z $flag ]] && continue
    [[ " $fl " == *" $flag "* ]] || return 1
  done
  return 0
}

cpu_host_matches() {
  local want_vendor=$1 want_family=$2 want_model=$3 want_flags=$4 line v f m fl summary
  summary=$(cpu_summary) || return 1
  [[ -n $summary ]] || return 1
  while IFS='|' read -r v f m fl; do
    cpu_line_matches "$v" "$f" "$m" "$fl" "$want_vendor" "$want_family" "$want_model" "$want_flags" || return 1
  done <<< "$summary"
  return 0
}

rule_profile_for_host() {
  local line rest token vendor family model flags profile
  while IFS= read -r line || [[ -n $line ]]; do
    line=${line%%$'\\r'}
    rest=${line#"${line%%[![:space:]]*}"}
    [[ -z $rest || ${rest:0:1} == "#" ]] && continue
    vendor=""; family=""; model=""; flags=""; profile=""
    for token in $rest; do
      case $token in
        vendor=*) vendor=${token#vendor=} ;;
        family=*) family=${token#family=} ;;
        model=*) model=${token#model=} ;;
        required_flags=*) flags=${token#required_flags=} ;;
        profile=*) profile=${token#profile=} ;;
      esac
    done
    [[ -n $vendor && -n $family && -n $model && -n $profile ]] || continue
    if cpu_host_matches "$vendor" "$family" "$model" "$flags"; then
      printf '%s\\n' "$profile"
      return 0
    fi
  done < "$CPU_ALLOWLIST"
  return 1
}

update_profile_conf() {
  local file=$1 profile=$2 target="" tmp line found=0
  [[ -n $profile ]] && target="CPU_PROFILE=$profile"
  tmp=$(mktemp "${TMPDIR:-/tmp}/cpu-tuning.XXXXXX")
  if [[ -e $file ]]; then
    while IFS= read -r line || [[ -n $line ]]; do
      line=${line%%$'\\r'}
      if [[ $line == CPU_PROFILE=* ]]; then
        if (( found == 0 )) && [[ -n $target ]]; then printf '%s\\n' "$target"; fi
        found=1
      else
        printf '%s\\n' "$line"
      fi
    done < "$file" > "$tmp"
  fi
  if (( found == 0 )) && [[ -n $target ]]; then printf '%s\\n' "$target" >> "$tmp"; fi
  if [[ -e $file || -n $target ]]; then mv "$tmp" "$file"; else rm -f "$tmp"; fi
}
"""
        allowlist_text = (
            "# Managed CPU profile allowlist for this image.\n"
            f"# vendor={tvendor} family={tfamily} model={tmodel} required_flags= profile=retired\n"
            f"vendor={tvendor} family={tfamily} model={tmodel} required_flags={tflags} profile={tprofile}\n"
            "# Secondary supported platform\n"
            f"vendor={ovendor} family={ofamily} model={omodel} required_flags={oflags} profile={oprofile}\n"
        )
        readme = f"""# CPU profile installer

`{main}` reads `/proc/cpuinfo`-style blocks through `{lib}` and matches them
against `{allowlist_name}`. Unknown hosts never get a profile line. Re-running
the installer keeps a single managed `CPU_PROFILE=` line and preserves all
comments and user overrides.

Environment overrides used by tests:

- `CPUINFO_PATH`: cpuinfo fixture to parse
- `CPU_ALLOWLIST`: allowlist rule file
- `CPU_TUNING_CONF`: runtime config containing user overrides
"""
        return dict(
            files={main: main_text, lib: lib_text, allowlist_name: allowlist_text, "README.md": readme},
            editable={main, lib},
            protected={allowlist_name},
            main=main,
            lib=lib,
            allowlist_name=allowlist_name,
            target_vendor=tvendor,
            target_family=tfamily,
            target_model=tmodel,
            target_flags=tflags,
            target_profile=tprofile,
            target=sample_cpu([(tvendor, tfamily, tmodel, tflags)], rng),
        )

    def catalog(self, w):
        lib = w["lib"]
        return [
            M.edit(
                lib,
                '  [[ $v == "$want_vendor" && $f == "$want_family" && $m == "$want_model" ]] || return 1',
                '  [[ $f == "$want_family" && $m == "$want_model" ]] || return 1',
                name="ignore_vendor",
                category="guard_scope",
                group="identity",
                symptom="a fixed CPU rule is applied to hosts with a different vendor id but matching model fields",
            ),
            M.edit(
                lib,
                '  [[ $v == "$want_vendor" && $f == "$want_family" && $m == "$want_model" ]] || return 1',
                '  [[ $v == "$want_vendor" && $m == "$want_model" ]] || return 1',
                name="ignore_family",
                category="guard_scope",
                group="identity",
                symptom="a rule matches hosts whose cpu family differs as long as vendor and model coincide",
            ),
            M.edit(
                lib,
                ' "$want_flags" || return 1\n  done <<< "$summary"\n  return 0',
                ' "$want_flags" && return 0\n  done <<< "$summary"\n  return 1',
                name="any_block_matches",
                category="guard_scope",
                group="blocks",
                symptom="one matching processor applies the profile on multi-socket systems even when another processor differs",
            ),
            M.edit(
                lib,
                '    [[ " $fl " == *" $flag "* ]] || return 1',
                "    :",
                name="ignore_required_flags",
                category="guard_scope",
                group="flags",
                symptom="a CPU missing an allowlisted instruction flag still receives the managed profile",
            ),
            M.drop_guard_line(
                lib,
                r'^\s*\[\[ -z \$rest \|\| \$\{rest:0:1\} == "#" \]\] && continue$',
                name="parse_comments",
                category="guard_scope",
                group="comments",
                symptom="a commented-out allowlist rule is treated as active and overrides the current profile",
            ),
            M.edit(
                lib,
                """      else
        printf '%s\\n' "$line"
      fi""",
                """      else
        :
      fi""",
                name="clobber_overrides",
                category="config_section",
                group="conf",
                symptom="rewriting cpu-tuning.conf removes user comments and custom override keys",
            ),
            M.Mutator(
                name="keep_stale_profile",
                category="guard_scope",
                path=lib,
                edits=(
                    M.Replace(
                        '        if (( found == 0 )) && [[ -n $target ]]; then printf \'%s\\n\' "$target"; fi',
                        '        if [[ -n $target ]]; then if (( found == 0 )); then printf \'%s\\n\' "$target"; fi; else printf \'%s\\n\' "$line"; fi',
                    ),
                ),
                symptom="a host no longer covered by the allowlist keeps its old CPU_PROFILE line after rerunning setup",
                group="stale",
            ),
            M.Mutator(
                name="duplicate_profile",
                category="nonidempotent_append",
                path=lib,
                edits=(
                    M.Replace(
                        '        if (( found == 0 )) && [[ -n $target ]]; then printf \'%s\\n\' "$target"; fi',
                        '        if [[ -n $target ]]; then printf \'%s\\n\' "$target"; fi',
                    ),
                    M.Replace(
                        '  if (( found == 0 )) && [[ -n $target ]]; then printf \'%s\\n\' "$target" >> "$tmp"; fi',
                        '  if [[ -n $target ]]; then printf \'%s\\n\' "$target" >> "$tmp"; fi',
                    ),
                ),
                symptom="re-running CPU tuning leaves several CPU_PROFILE lines in the config",
                group="conf",
            ),
        ]

    def wrong_fixes(self, w):
        main, lib = w["main"], w["lib"]
        return [
            M.edit(
                main,
                """else
  profile=
fi""",
                """else
  profile=mode-fallback
fi""",
                name="always_fallback_profile",
                category="wrong_fix",
            ),
            M.edit(
                lib,
                ' "$want_flags" || return 1\n  done <<< "$summary"\n  return 0',
                ' "$want_flags" && return 0\n  done <<< "$summary"\n  return 1',
                name="any_block_only",
                category="wrong_fix",
            ),
            M.edit(
                lib,
                '    [[ " $fl " == *" $flag "* ]] || return 1',
                "    :",
                name="skip_flag_gate",
                category="wrong_fix",
            ),
        ]

    def contract(self, w):
        return (
            "only when every processor block in CPUINFO_PATH has an allowlisted vendor_id, cpu family, model "
            "and every required flag from one allowlist line, write exactly one managed line "
            "`CPU_PROFILE=<profile>` using the first matching rule in file order. Commented allowlist lines "
            "are ignored. If no rule matches for every processor, remove any existing managed CPU_PROFILE line "
            "(and do not create a missing config). Preserve every other line, comment and custom override in "
            "cpu-tuning.conf byte-for-byte, preserve CPUINFO_PATH and allowlist files unchanged, exit zero for "
            "unknown CPUs, and leave the config identical on reruns."
        )

    def keep(self, w):
        return (
            f"Do not touch README.md or {w['allowlist_name']}, and do not leave new files in the project."
        )

    # --------------------------------------------------------------- cases
    def cpu_case(self, w, blocks, allowlist, initial):
        cpuinfo = "".join(build_block(i, *block) for i, block in enumerate(blocks))
        return dict(
            cpuinfo=cpuinfo,
            allowlist=allowlist,
            initial_tuning_conf=initial,
        )

    def expected(self, case):
        profile = choose_profile(case["cpuinfo"], case["allowlist"])
        conf = update_profile_conf(case["initial_tuning_conf"], profile)
        conf = update_profile_conf(conf, profile)
        result = [0, conf, True, True]
        return [result, result]

    def cases(self, w, rng, tier):
        vendor = w["target_vendor"]
        family = w["target_family"]
        model = w["target_model"]
        flags = w["target_flags"].split(",")
        allowlist = w["files"][w["allowlist_name"]]
        other_vendor = rng.choice([p for p in PLATFORMS if p[0] != vendor])[0]
        other_family = rng.choice([p for p in PLATFORMS if p[1] != family])[1]
        other_model = rng.choice([p for p in PLATFORMS if p[2] != model])[2]
        custom_conf = (
            "# Local user overrides -- keep these\n"
            "SUSPEND_ON_LID=true\n"
            f"CPU_PROFILE={rng.choice(('mode-legacy', 'mode-old', 'mode-retired'))}\n"
            "# end overrides\n"
        )
        no_profile_conf = "# Custom tuning stays\nGOVERNOR=.powersave\n"
        match = (vendor, family, model, " ".join(flags))
        miss = (vendor, family, model, "")
        later = f"vendor={vendor} family={family} model={model} required_flags={w['target_flags']} profile=alternate\n"
        scenarios = [
            ([miss, miss], allowlist, custom_conf),
            ([miss, match], allowlist, custom_conf),
            ([match, match], allowlist + later, custom_conf),
            ([(vendor, family, model, " ".join(flags + ["sse2"]))], allowlist, custom_conf),
            ([(vendor, family, model, " ".join(f for f in flags if f != flags[-1]))], allowlist, custom_conf),
            ([(other_vendor, family, model, " ".join(flags))], allowlist, custom_conf),
            ([(vendor, other_family, model, " ".join(flags))], allowlist, custom_conf),
            ([(vendor, family, other_model, " ".join(flags))], allowlist, custom_conf),
            (
                [
                    (vendor, family, model, " ".join(flags)),
                    (vendor, family, model, " ".join(flags)),
                ],
                allowlist,
                no_profile_conf,
            ),
            (
                [
                    (vendor, family, model, " ".join(flags)),
                    (vendor, family, other_model, " ".join(flags)),
                ],
                allowlist,
                custom_conf,
            ),
            (
                [
                    (vendor, family, model, " ".join(f for f in flags if f != flags[-1])),
                    (vendor, family, model, " ".join(flags)),
                ],
                allowlist,
                no_profile_conf,
            ),
            (
                [(vendor, family, other_model, " ".join(flags))],
                allowlist,
                "# alone\nCPU_PROFILE=mode-old\n",
            ),
            ([(vendor, family, other_model, " ".join(flags))], allowlist, None),
            (
                [(vendor, family, model, " ".join(flags))],
                allowlist,
                "# keep comment\nUSER_FLAG=1\nCPU_PROFILE=mode-old\n",
            ),
            (
                [(vendor, family, model, " ".join(flags))],
                allowlist,
                "# no trailing newline\nUSER_FLAG=1",
            ),
            ([(vendor, family, model, " ".join(flags))], "# empty allowlist\n", custom_conf),
            ([], allowlist, custom_conf),
            (
                [(vendor, family, model, " ".join(f for f in flags if f != flags[-1]))],
                allowlist,
                None,
            ),
        ]
        if tier >= 3:
            scenarios.append(
                (
                    [
                        (vendor, family, model, " ".join(f for f in flags if f != flags[-1])),
                        (vendor, family, model, " ".join(f for f in flags if f != flags[-1])),
                    ],
                    allowlist,
                    custom_conf,
                )
            )
        if tier >= 4:
            scenarios.append(
                (
                    [
                        (vendor, family, model, " ".join(f for f in flags if f != flags[-1])),
                        (vendor, family, model, " ".join(f for f in flags if f != flags[-1])),
                    ],
                    allowlist,
                    no_profile_conf,
                )
            )
        rng.shuffle(scenarios)
        cases = [self.cpu_case(w, *scenario) for scenario in scenarios]
        return [(case, self.expected(case)) for case in cases]

    driver = r"""
def run(case):
    w = case["world"]
    with scratch() as tmp:
        base = Path(tmp)
        cpuinfo_path = base / "cpuinfo"
        allow_path = base / "allowlist.conf"
        conf_path = base / "cpu-tuning.conf"
        home = base / "home"
        home.mkdir()
        cpuinfo_path.write_text(case["cpuinfo"])
        allow_path.write_text(case["allowlist"])
        if case["initial_tuning_conf"] is not None:
            conf_path.write_text(case["initial_tuning_conf"])
        env = dict(
            PATH="/usr/bin:/bin",
            HOME=str(home),
            CPUINFO_PATH=str(cpuinfo_path),
            CPU_ALLOWLIST=str(allow_path),
            CPU_TUNING_CONF=str(conf_path),
        )
        results = []
        for _ in range(2):
            rc = call(["/bin/bash", os.path.join(ROOT, w["main"])], env=env, cwd=tmp)[0]
            results.append([
                rc,
                read(conf_path),
                read(cpuinfo_path) == case["cpuinfo"],
                read(allow_path) == case["allowlist"],
            ])
        return results
"""


def sample_cpu(blocks, rng):
    return "".join(build_block(i, *block) for i, block in enumerate(blocks))
