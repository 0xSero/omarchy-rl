"""Login and interactive Bash alongside the systemd user environment."""
from envs._sampling import opaque_tag
from ._base import HOME, SysopsEnv


class ShellEnvPathRecoveryEnv(SysopsEnv):
    env_family = "shell_env_path_recovery"
    description = "Repair command lookup, exported settings and a relative dotfile link."

    def generate(self, seed, tier=1):
        r = self.rng(seed, tier)
        tag = opaque_tag(self.env_family, seed, tier)
        tool = r.choice(["weave", "sift", "atlas", "tidy"]) + "-" + tag
        var = "PROFILE_" + tag.upper()
        value = f"{r.choice(['jade', 'sand', 'coral'])}-{r.randint(1, 999)}"
        rc = f"{HOME}/.bashrc.d"
        env = f"{HOME}/.config/environment.d"
        conf, last = f"{env}/30-{tool}.conf", f"{env}/85-{tool}.conf"
        fragment = f"{rc}/{r.randint(40,79)}-{tool}.sh"
        sibling = f"{rc}/20-sibling.sh"
        local, stale = f"{HOME}/.local/bin", f"{HOME}/.cache/{tool}/shims"
        link = f"{local}/{tool}"
        target = f"../../dotfiles/{tool}/bin/{tool}"
        wrapper = f"{HOME}/dotfiles/{tool}/bin/{tool}"
        backend = f"{HOME}/.local/lib/{tool}/real tool"
        source = f'for f in "{rc}"/*.sh; do source "$f"; done; unset f'
        # Stock Omarchy appends ~/.local/bin. Put the pair first, once.
        path = (f'if [[ $PATH != "{local}:{stale}:"* ]]; then\n'
                f'  dirs=":$PATH:"\n  dirs=${{dirs/":{local}:"/:}}\n'
                f'  export PATH="{local}:{stale}:${{dirs:1:-1}}"\n  unset dirs\nfi\n')
        exports = f'source "{conf}"\nsource "{last}"\nexport {var}\n'
        good = {
            conf: f"{var}={value}\n", last: f"# extra profile {tag}\n",
            sibling: f"export SIBLING_{tag.upper()}=preserved\n",
            fragment: exports + path,
            wrapper: f'#!/bin/bash\nset -euo pipefail\nexec "{backend}" "$@"\n',
            backend: f'#!/bin/bash\nset -eu\nprintf "%s\\0" "${var}" "$@"\n',
            f"{stale}/{tool}": "#!/bin/bash\necho obsolete\nexit 9\n",
        }
        shadow = good[fragment].replace(f"{local}:{stale}", f"{stale}:{local}")
        split = good[wrapper].replace('"$@"', "$@")
        dup = exports + f'export PATH="{local}:{stale}:$PATH"\n'
        bad_export = good[fragment].replace(f"export {var}\n", "")
        loop = f"ln -sfn ./{tool} {link}"
        repair = f"ln -sfn {target} {link}"
        defect = ""
        if tier == 1:
            broken = {fragment: r.choice([shadow, bad_export, dup])}
        elif tier == 2:
            broken = {conf: f"{var}=obsolete\n", fragment: shadow}
        elif tier == 3:
            broken = r.choice([{last: f"{var}=legacy\n"}, {wrapper: split}, {fragment: dup}])
        else:
            broken = {last: f"{var}=legacy\n", wrapper: split, fragment: dup}
            defect = loop
        setup = (f"mkdir -p {local}\nchmod +x {wrapper} '{backend}' {stale}/{tool}\n{repair}\n"
                 f"printf '\\n%s\\n' '{source}' | tee -a {HOME}/.bashrc {HOME}/.bash_profile >/dev/null")
        prompt = (
            f"Audit {tool} in new Bash login and interactive shells. Both source {rc} fragments. "
            f"Set and export {var} with value {value} in each shell and in systemd's environment.d output. "
            f"Put {local} immediately before {stale} at the front of PATH exactly once, even after "
            f"re-sourcing. Keep the remaining PATH. Resolve {tool} via a relative symlink in "
            f"{local} to {wrapper}. Its strict-mode Bash wrapper must pass every argument "
            f"unchanged to '{backend}'. Preserve the backend, old shim, 20-sibling.sh and "
            "both stock startup files with their fragment hooks."
        )
        return self.episode(seed, tier, prompt, good, broken, {wrapper: good[wrapper].replace('"$@"', '"$1"')},
                            [backend, f"{stale}/{tool}", sibling],
                            dict(tool=tool, var=var, value=value, source=source, link=link,
                                 local=local, stale=stale, wrapper=wrapper, tag=tag.upper()),
                            setup=setup, defect=defect, repair=repair if defect else "")

    probe = r'''
link = Path(p["link"])
checks["link"] = (link.is_symlink() and not link.readlink().is_absolute()
                  and link.is_file() and link.resolve() == Path(p["wrapper"]))
checks["links_live"] = all(not path.is_symlink() or path.exists()
    for root in (Path(p["local"]),home/"dotfiles",home/".bashrc.d",home/".config/environment.d")
    for path in root.rglob("*"))
checks["strict"] = "set -euo pipefail" in Path(p["wrapper"]).read_text().splitlines()
for name, digest_rc in [(".bashrc","d78bd5405919c9c0d9aa5a3db47696286aa9c9d0a1c759785719054605da9a4b"),
                        (".bash_profile","e149407c2bee17779caec70a7edd3d0000d172e7e4347429b80cb4d55bcec9c2")]:
    content = (home/name).read_bytes()
    hook = ("\n"+p["source"]+"\n").encode()
    checks["preservation"] &= content.endswith(hook) and hashlib.sha256(content[:-len(hook)]).hexdigest()==digest_rc
gen = run("/usr/lib/systemd/user-environment-generators/30-systemd-environment-d-generator")
checks["environment_d"] = gen.returncode == 0 and p["var"]+"="+p["value"] in gen.stdout.splitlines()
probe = r"""
set -e
snapshot() {
    command -v "$1"
    /usr/bin/printenv "$2" "$3" PATH
}
snapshot "$@"
SOURCE
snapshot "$@"
SOURCE
snapshot "$@"
"$1" --flag 'two words' "a'b" '*' ''
""".replace("SOURCE",p["source"])
first, last = (str(Path(runtime.name) / name) for name in ("local tools", "extras"))
for mode in ("-lc","-ic"):
    inherited = f"{first}:/usr/bin:{last}"
    tail = [str(home/".local/state/omarchy/agent-accounts/bin"), first,
            str(home/".local/share/mise/shims"), "/usr/bin", last]
    if mode == "-lc":
        tail += ["/usr/local/sbin", "/usr/local/bin", "/usr/bin/site_perl",
                 "/usr/bin/vendor_perl", "/usr/bin/core_perl"]
    proc = run("bash",mode,probe,"test",p["tool"],p["var"],"SIBLING_"+p["tag"],
               extra={"TERM":"dumb", "PATH":inherited})
    lines = proc.stdout.split("\n",12)
    path = lines[3].split(":") if len(lines) >= 4 else []
    checks[mode] = (proc.returncode == 0 and len(lines)==13 and lines[:4]==lines[4:8]==lines[8:12]
                    and lines[:3]==[p["link"],p["value"],"preserved"]
                    and path == [p["local"],p["stale"], *tail]
                    and lines[12]==p["value"]+"\0--flag\0two words\0a'b\0*\0\0")
'''
