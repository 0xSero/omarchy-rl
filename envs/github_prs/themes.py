"""Palette consumers based on omawrite #34 + omacalc #17, and omawrite #93."""

import itertools
import random

from ._base import KeyedRepair


def color(rng):
    # Include letters so a palette entry cannot accidentally spell a seed.
    return "#" + f"{rng.randrange(256):02x}" + rng.choice("abcdef") + f"{rng.randrange(4096):03x}"


class ThemeToml(KeyedRepair):
    env_family = "theme_toml_consumer"
    description = "Recover colors from flat theme files with quoted comments and bare hex values."
    origin = ("omacom/omawrite", 34)
    companions = (("omacom/omacalc", 17),)

    def program(self, key, tier):
        spec = (
            "The palette preview can go blank after a designer annotates colors.toml. Each input is a flat "
            "theme file as text. Resolve foreground, background and accent in that order. Accept six-digit "
            "hex colors with a leading #, bare or in single or double TOML quotes, preserving case. "
            "Ignore trailing comments. Return null for missing or invalid values."
        )
        code = r"""import re, tomllib

def run(text):
    palette = {}
    for line in text.splitlines():
        key, _, raw = line.partition("=")
        raw = raw.strip()
        if raw.startswith("#"):
            value = raw.split()[0]
        else:
            try:
                value = tomllib.loads("v = " + raw)["v"]
            except ValueError:
                continue
        if isinstance(value, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", value):
            palette[key.strip()] = value
    return [palette.get(k) for k in ("foreground", "background", "accent")]
"""
        errors = [
            code.replace('tomllib.loads("v = " + raw)["v"]', """raw.strip("'").strip('"')"""),
            code.replace("raw.strip()", 'raw.split("#")[0].strip()'),
        ]
        if tier >= 2:
            errors.append(code.replace("raw.split()[0]", "raw"))
        if tier >= 3:
            errors.append(code.replace("re.fullmatch", "re.match"))
        if tier == 4:
            errors.append(code.replace("a-fA-F", "a-f"))
        return spec, code, errors

    def cases(self, key, tier):
        rng = random.Random(key)
        for i in range(4 + tier):
            fg, bg, accent = (color(rng) for _ in range(3))
            note = rng.choice(["canvas", "ink #2", "use = sparingly"])
            quoted = f'"{fg}"'
            if tier == 4 and i % 2:
                quoted = quoted.replace("#", r"\u0023")
            lines = [
                f"foreground = {quoted}  # {note}",
                f"background = {bg}" + (" # base" if tier >= 2 else ""),
            ]
            if tier >= 3 and i % 2:
                lines.append(f"accent = '{accent}ff'")
                accent = None
            elif i:
                accent = accent.upper() if tier == 4 else accent
                lines.append(f"accent = '{accent}' # {note}")
            else:
                accent = None
            rng.shuffle(lines)
            yield "\n".join(lines), [fg, bg, accent]


class ThemeFallback(KeyedRepair):
    env_family = "theme_key_fallback"
    description = "Resolve selection fill and text independently across themed applications."
    origin = ("omacom/omawrite", 93)

    def program(self, key, tier):
        spec = (
            "Highlighted text sometimes disappears. Each item maps application names to theme dictionaries. "
            "Return a map of the same apps to [fill, text]. Take the first nonempty value for fill from "
            "selection, selection_background, background and for text from selection_foreground, "
            "bright_foreground, foreground. Respect explicit choices even at low contrast."
        )
        code = """def run(apps):
    result = {}
    for app, theme in apps.items():
        fill = theme.get("selection") or theme.get("selection_background") or theme["background"]
        ink = theme.get("selection_foreground") or theme.get("bright_foreground") or theme["foreground"]
        result[app] = [fill, ink]
    return result
"""
        errors = [
            code.replace(f'theme.get("{k}") or ', "")
            for k in ("selection", "selection_background", "selection_foreground", "bright_foreground")
        ]
        if tier >= 2:
            errors.append(
                code.replace(
                    'theme.get("selection") or theme.get("selection_background")',
                    'theme.get("selection_background") or theme.get("selection")',
                )
            )
        if tier >= 3:
            errors.append(
                code.replace(
                    'theme.get("bright_foreground") or theme["foreground"]',
                    'theme.get("bright_foreground", theme["foreground"])',
                )
            )
        if tier == 4:
            errors.append(code.replace("[fill, ink]", '[fill, ink if ink != fill else "#000000"]'))
        return spec, code, errors

    def cases(self, key, tier):
        rng = random.Random(key)
        keys = ["selection_background", "selection", "bright_foreground", "selection_foreground"]
        for mask in itertools.product((False, True), repeat=4):
            apps, expected = {}, {}
            for name in rng.sample(["notes", "terminal", "launcher"], min(tier, 3)):
                fill, ink = color(rng), color(rng)
                theme = dict(background=fill, foreground=ink)
                for k, present in zip(keys, mask):
                    if present:
                        value = color(rng)
                        if "foreground" in k:
                            ink = fill if tier == 4 and all(mask) else value
                            theme[k] = ink
                        else:
                            fill = theme[k] = value
                    elif tier >= 3:
                        theme[k] = ""
                apps[name] = theme
                expected[name] = [fill, ink]
            yield apps, expected
