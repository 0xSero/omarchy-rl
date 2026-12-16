"""Private URI handlers, freedesktop associations and argument preservation."""
from envs._sampling import opaque_tag
from ._base import HOME, SysopsEnv


class XdgMimePortalStackEnv(SysopsEnv):
    env_family = "xdg_mime_portal_stack"
    description = "Recover a URI handler, desktop cache and lossless launcher."

    def generate(self, seed, tier=1):
        r = self.rng(seed, tier)
        tag = opaque_tag(self.env_family, seed, tier)
        name = r.choice(["lumen", "glyph", "bundle", "marble"]) + "-" + tag
        scheme = f"oma-{tag}"
        mime = "x-scheme-handler/" + scheme
        other = f"x-scheme-handler/memo-{tag}"
        apps = f"{HOME}/.local/share/applications"
        launcher = f"{HOME}/.local/bin/{name}"
        sink = f"{HOME}/.local/lib/{name}/capture"
        desktop, spare = f"{name}.desktop", f"memo-{tag}.desktop"
        entry, sibling = f"{apps}/{desktop}", f"{apps}/{spare}"
        config = f"{HOME}/.config/mimeapps.list"
        arg = f"--{r.choice(['channel', 'bucket', 'slot'])}={r.randrange(1, 999)}"
        keep = f"# Personal default {tag}\n{other}={spare};\n"
        header = "[Desktop Entry]\nType=Application\n"
        defaults = "[Default Applications]\n" + keep
        added = f"\n[Added Associations]\n{mime}={desktop};\n"
        good = {
            entry: (header + f"Name={name}\nExec={launcher} {arg} %u\n"
                    f"MimeType={mime};\nCategories=Utility;\nTerminal=false\n"),
            sibling: header + f"Name=Memo\nExec=/usr/bin/true %u\nMimeType={other};\n",
            config: defaults + f"{mime}={desktop};\n" + added,
            launcher: f'#!/bin/bash\nset -euo pipefail\nexec "{sink}" "$@"\n',
            sink: '#!/bin/bash\nprintf "%s\\0" "$@"\n',
        }
        no_url = good[entry].replace(" %u", "")
        wrong = defaults + f"{mime}={spare};\n" + added
        split = good[launcher].replace('"$@"', "$*")
        stale = f"sed -i '\\|^{mime}=|d' {apps}/mimeinfo.cache"
        defect = ""
        if tier == 1:
            broken = {entry: r.choice([no_url, good[entry].replace("Application", "Executable")])}
        elif tier == 2:
            broken = {entry: no_url, config: wrong}
        elif tier == 3:
            broken = {config: wrong + f"\n[Removed Associations]\n{mime}={desktop};\n"}
            defect = stale
        else:
            broken = {entry: no_url, config: wrong, launcher: split}
            defect = f"chmod -x {launcher}\n{stale}"
        refresh = f"update-desktop-database {apps}"
        prompt = (
            f"Ensure {scheme}:// links open with {desktop} in {apps}, including in a fresh "
            f"session. Register {mime} explicitly as a default and added association in {config}, "
            f"with a current desktop cache. The Utility application should call {launcher} "
            f"with {arg} and one URI via %u. Forward every argument unchanged to {sink}, "
            "including spaces, quotes and leading dashes. Keep the capture tool, memo entry "
            "and personal default comment and line byte-for-byte."
        )
        return self.episode(seed, tier, prompt, good, broken, {launcher: split}, [sibling, sink],
                            dict(entry=entry, desktop=desktop, config=config, mime=mime,
                                 other=other, spare=spare, launcher=launcher, arg=arg,
                                 scheme=scheme, apps=apps),
                            setup=f"chmod +x {launcher} {sink}\n{refresh}", defect=defect,
                            repair=f"chmod +x {launcher}\n{refresh}", blocks={config: keep})

    probe = r'''
xdg = {"XDG_DATA_HOME":str(home/".local/share"), "XDG_CONFIG_HOME":str(home/".config"),
       "XDG_DATA_DIRS":runtime.name, "XDG_CONFIG_DIRS":runtime.name, "XDG_CURRENT_DESKTOP":"generic"}
checks["desktop"] = run("desktop-file-validate", p["entry"], extra=xdg).returncode == 0
for key, mime, target in [("default",p["mime"],p["desktop"]), ("personal",p["other"],p["spare"])]:
    result = run("xdg-mime", "query", "default", mime, extra=xdg)
    checks[key] = result.returncode == 0 and result.stdout.strip() == target

def read(path):
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    parser.optionxform = str
    parser.read(path)
    return parser
def associations(parser, section):
    return parser.get(section, p["mime"], fallback="").rstrip(";").split(";")
try:
    entry = read(p["entry"])["Desktop Entry"]
    argv = shlex.split(entry["Exec"])
    checks["launch"] = (entry["Type"] == "Application" and "Utility" in entry["Categories"].split(";")
                        and p["mime"] in entry["MimeType"].split(";")
                        and argv == [p["launcher"],p["arg"],"%u"])
    cfg = read(p["config"])
    checks["precedence"] = (associations(cfg, "Default Applications")[0] == p["desktop"]
        and p["desktop"] in associations(cfg,"Added Associations")
        and p["desktop"] not in associations(cfg,"Removed Associations"))
    cache = read(Path(p["apps"])/"mimeinfo.cache")
    checks["cache"] = p["desktop"] in associations(cache,"MIME Cache")
    checks["argv"] = False
    if checks["launch"]:
        probes = [[p["arg"],p["scheme"]+"://inbox/a%20b?key=x&v=1"],
                  ["--flag", "split here", "a'b\"c", "", "*", "-n"]]
        def forwarded(args):
            proc = run(argv[0], *args, extra=xdg)
            return proc.returncode == 0 and proc.stdout == "".join(x+"\0" for x in args)
        checks["argv"] = all(forwarded(args) for args in probes)
except (configparser.Error, KeyError, ValueError, OSError):
    checks["handler"] = False
'''
