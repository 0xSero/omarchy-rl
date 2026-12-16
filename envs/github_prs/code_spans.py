"""https://github.com/omacom/omawrite/pull/48 resolves https://github.com/omacom/omawrite/issues/47
Merge 853dd87b4d9f900d185dbf7727b30a7513658ea2.
"""

import random
from ._base import Repair


class CodeSpans(Repair):
    env_family = "inline_code_shield"
    description = "Protect Markdown literals from emphasis and link highlighting."
    origin = ("omacom/omawrite", 48)

    def offset(self, key):
        return random.Random(key.split("/")[0]).randrange(1, 100000)

    def program(self, key, tier):
        spec = (
            "Filter candidate [start,end,style] spans for a Markdown line, preserving input order. "
            "Use half-open Unicode code point offsets. Pair maximal backtick runs with the next run of "
            "equal length, ignoring shorter or longer runs inside. An unmatched run is literal and "
            "scanning resumes after it. Drop every candidate touching any protected character, including "
            "the paired delimiters. Keep adjacent spans."
        )
        code = """import re

def run(item):
    runs = list(re.finditer(r"`+", item["line"]))
    blocked = set()
    while runs:
        first = runs.pop(0)
        for i, last in enumerate(runs):
            if last.group() == first.group():
                blocked.update(range(first.start(), last.end()))
                del runs[:i+1]
                break
    return [s for s in item["spans"] if blocked.isdisjoint(range(s[0], s[1]))]
"""
        errors = [
            code.replace("blocked.update", "set().update"),
            code.replace("if blocked.", 'if s[2] == "link" or blocked.'),
            code.replace("if blocked.", 'if s[2] == "italic" or blocked.'),
        ]
        if tier >= 2:
            errors.append(code.replace("while runs:", "if runs:"))
        if tier >= 3:
            errors.append(code.replace("range(s[0], s[1])", "[s[0]]"))
        if tier >= 4:
            errors.append(code.replace("last.group() == first.group()", "True"))
        offset = self.offset(key)
        spec += f" The line begins at document offset {offset}. Candidate offsets are document-relative."

        def adjust(source):
            return source.replace("first.start()", f"first.start()+{offset}").replace(
                "last.end()", f"last.end()+{offset}"
            )

        return spec, adjust(code), list(map(adjust, errors))

    def cases(self, key, tier):
        rng = random.Random(key)
        offset = self.offset(key)
        styles = [("italic", "_a_"), ("link", "[b](c)"), ("bold", "**ok**")]
        for n in range(5):
            line = rng.choice(["é ", "筆記 ", "🖋 "]) + str(rng.getrandbits(24))
            spans = []
            for _ in range(tier):
                for kind, token in rng.sample(styles, 3 if n == 0 else rng.randint(1, 3)):
                    spans.append(([len(line), len(line) + len(token), kind], True))
                    line += token
                start = len(line)
                fence = "`" * (rng.randrange(2, 5) if tier == 4 else 1)
                line += fence + ("x`" if tier == 4 else "")
                for kind, token in rng.sample(styles, 3):
                    line += " " * rng.randrange(4)
                    spans.append(([len(line), len(line) + len(token), kind], False))
                    line += token
                line += fence
                if tier >= 3:
                    spans.append(([start - 1, start + 1, "italic"], False))
                line += " "
            if tier == 4:
                line += "`tail _ok_"
                spans.append(([len(line) - 4, len(line), "italic"], True))
            for span, _ in spans:
                span[0] += offset
                span[1] += offset
            rng.shuffle(spans)
            yield dict(line=line, spans=[s for s, _ in spans]), [s for s, keep in spans if keep]
