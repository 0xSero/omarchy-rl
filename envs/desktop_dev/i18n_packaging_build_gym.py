"""Arch-style staging of a localized command with regional message overrides."""

from envs._sampling import opaque_tag
from ._base import DesktopEnv


BUILD = """from pathlib import Path
import shutil, subprocess

out = Path("build")
if out.exists():
    shutil.rmtree(out)
out.mkdir()
for po in sorted(Path("po").glob("*.po")):
    subprocess.run(["msgfmt", "--check-format", "-o", out / (po.stem+".mo"), po], check=True)
"""

INSTALL = """from pathlib import Path
import shutil, sys

_, destdir, prefix, app = sys.argv
root = Path(destdir) / prefix.lstrip("/")
binary = root / "bin" / app
binary.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile("command.py", binary)
binary.chmod(0o755)
for mo in Path("build").glob("*.mo"):
    target = root / "share" / "locale" / mo.stem / "LC_MESSAGES" / (app+".mo")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(mo, target)
"""

COMMAND = """#!/usr/bin/python3
import gettext, os, sys
from pathlib import Path

messages = @MESSAGES@
if sys.argv[1:] == ["--version"]:
    print("@APP@ @VERSION@")
    sys.exit(0)
_, action, name = sys.argv
locale = os.environ.get("LC_ALL", "en").split(".")[0]
root = Path(__file__).resolve().parents[1] / "share" / "locale"
translation = gettext.NullTranslations()
for code in dict.fromkeys([locale, locale.split("_")[0]]):
    path = root / code / "LC_MESSAGES" / "@APP@.mo"
    if path.is_file():
        with path.open("rb") as stream:
            translation.add_fallback(gettext.GNUTranslations(stream))
print(translation.gettext(messages[action]) % {"name": name})
"""


def po(source, translated):
    return (
        'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n'
        f'#, python-format\nmsgid "{source}"\nmsgstr "{translated}"\n'
    )


class I18nPackagingBuildGymEnv(DesktopEnv):
    env_family = "i18n_packaging_build_gym"
    description = "Build and relocate a translated workstation utility with Arch package metadata."

    def generate(self, seed, tier=1):
        rng = self.rng(seed, tier)
        app = f"{rng.choice(['mist', 'hazel', 'russet'])}-{rng.randrange(1000, 9999)}"
        prefix = rng.choice(["/opt", "/usr/local", "/opt/sessions"]) + f"/{app}"
        version = f"{rng.randint(1, 8)}.{rng.randint(1, 19)}.{rng.randrange(20)}"
        keys = rng.sample(["queue", "stamp", "file", "check", "list", "save"], 3)
        noun, fr = rng.choice([("folder", "dossier"), ("report", "rapport"), ("plan", "plan")])
        messages = dict(
            zip(keys, [f"New {noun} for %(name)s", f"Open {noun} for %(name)s", f"Close {noun} for %(name)s"])
        )
        french = f"Nouveau {fr} pour %(name)s"
        regional = f"Ouvrir le {fr} de %(name)s"
        header = f"# local build for {app}\npkgname={app}\n"
        spec = (
            header
            + f"""pkgver={version}
pkgrel=1
arch=('any')
depends=('python')
makedepends=('gettext')
build() {{
    python3 build.py
}}
package() {{
    python3 install.py "$pkgdir" "{prefix}" "$pkgname"
}}
"""
        )
        cli = (
            COMMAND.replace("@MESSAGES@", repr(messages)).replace("@APP@", app).replace("@VERSION@", version)
        )
        good = {
            "PKGBUILD": spec,
            "build.py": BUILD,
            "install.py": INSTALL,
            "command.py": cli,
            "po/fr.po": po(messages[keys[0]], french),
            "po/fr_CA.po": po(messages[keys[1]], regional),
            "maintainer.ini": f"[review]\nowner = {app}\nchannel = local\n",
        }
        broken = {"PKGBUILD": spec.replace('"$pkgdir"', "$pkgdir")}
        if tier >= 2:
            broken["po/fr.po"] = good["po/fr.po"].replace(french, french.replace("%(name)s", "%s"))
        if tier >= 3:
            broken["PKGBUILD"] = (
                broken["PKGBUILD"]
                .replace(version, version + ".1")
                .replace("depends=('python')", "depends=()")
            )
        if tier == 4:
            broken["command.py"] = cli.replace('locale, locale.split("_")[0]', "locale")
        flaw = {"PKGBUILD": spec.replace(prefix, prefix + "-old")}
        prompt = (
            f"Repair the Arch staging project for {app} {version}. Source PKGBUILD in Bash, call "
            f"build and package with pkgdir set to a temporary DESTDIR containing spaces. Install "
            f"under {prefix} within that stage. Keep the local build comment, maintainer settings "
            "and translation text. Declare the Python runtime and gettext build dependency. Compile "
            "both catalogs with format checks. The relocatable installed command supports --version and "
            f"ACTION NAME ({', '.join(keys)}). Select each message by LC_ALL, trying region, "
            "then language, then English source. Preserve accented names and named placeholders."
        )
        return self.episode(
            seed,
            tier,
            f"rl-pkg/app_{opaque_tag(self.env_family, seed, tier)}",
            prompt,
            good,
            broken,
            flaw,
            dict(
                app=app,
                version=version,
                prefix=prefix,
                messages=messages,
                french=french,
                regional=regional,
                keys=keys,
                sample=rng.choice(["Zoë", "Éloïse", "Júlia"]),
            ),
            blocks={"PKGBUILD": header},
        )

    probe = r"""
with tempfile.TemporaryDirectory() as tmp:
    stage = Path(tmp) / "staging area" / "root"
    source = Path(tmp) / "clean checkout"
    shutil.copytree(".", source, ignore=shutil.ignore_patterns("build", "pkg"), symlinks=True)
    os.chdir(source)
    stage.mkdir(parents=True)
    spec = run("bash", "-ec", '''source PKGBUILD
printf '%s\n' "$pkgname" "$pkgver" "${depends[*]}" "${makedepends[*]}"''')
    meta = spec.stdout.splitlines()
    checks["metadata"] = (spec.returncode == 0 and len(meta) == 4 and meta[:2] == [p["app"], p["version"]]
                          and "python" in meta[2].split() and "gettext" in meta[3].split())
    built = run("bash", "-ec", "source PKGBUILD; build; package", extra={"pkgdir":str(stage)})
    checks["build_install"] = built.returncode == 0
    prefix = stage / p["prefix"].lstrip("/")
    binary = prefix / "bin" / p["app"]
    catalogs = [prefix / "share/locale" / lang / "LC_MESSAGES" / (p["app"]+".mo")
                for lang in ("fr","fr_CA")]
    checks["staged_files"] = (all(x.is_file() and not x.is_symlink() for x in [binary,*catalogs])
        and os.access(binary, os.X_OK)
        and {x for x in stage.rglob("*") if x.is_file()} == {binary,*catalogs})
    import gettext
    for i, mo in enumerate(catalogs):
        key = p["keys"][i]
        try:
            with mo.open("rb") as stream:
                translated = gettext.GNUTranslations(stream).gettext(p["messages"][key])
            checks["catalog_"+key] = translated == p["regional" if i else "french"]
        except (OSError, ValueError):
            checks["catalog_"+key] = False
    os.chdir(tmp)
    shutil.rmtree(source)
    relocated = stage.rename(Path(tmp) / "relocated installation")
    binary = relocated / binary.relative_to(stage)
    def emits(args, value, lang="C"):
        if not checks["staged_files"]:
            return False
        result = run(str(binary), *args, extra={"LC_ALL":lang, "PYTHONUTF8":"1"})
        return result.returncode == 0 and result.stdout == value+"\n"
    checks["version"] = emits(["--version"], p["app"]+" "+p["version"])
    for lang in ("fr_CA.UTF-8", "fr_FR.UTF-8", "fr", "en_US.UTF-8", "C"):
        texts = list(p["messages"][key] for key in p["keys"])
        if lang.startswith("fr"):
            texts[0] = p["french"]
        if lang.startswith("fr_CA"):
            texts[1] = p["regional"]
        checks[lang] = all(emits([key,p["sample"]], text % {"name":p["sample"]}, lang)
                           for key,text in zip(p["keys"],texts))
"""
