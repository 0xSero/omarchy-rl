"""https://github.com/omacom/omasnap/pull/47 resolves https://github.com/omacom/omasnap/issues/44
Merge f46200551c09a96189d783fdff51bdb1f6f40dd9. Model layer order and sampling.
"""

import random
from ._base import Repair


class Redaction(Repair):
    env_family = "redacted_spotlight"
    description = "Composite spotlights from an immutable masked image."
    origin = ("omacom/omasnap", 47)

    def background(self, key):
        return random.Random(key.split("/")[0]).randrange(256)

    def program(self, key, tier):
        spec = (
            "Each scene contains a strip of pixel values and operations [kind,dest,value]. "
            "Return the finished strip. Apply mask fills first, then lenses, then ink, preserving "
            "order within each layer. Lens value is a source index into the frozen masked strip. "
            "Other values are literal colors. A null mask color means the default fill DEFAULT. A pending mask applies after committed masks only in preview."
        )
        code = """def run(scene):
    base = scene["pixels"][:]
    ops = scene["ops"]
    for kind, dest, value in ops:
        if kind == "mask":
            base[dest] = DEFAULT if value is None else value
    if scene["preview"] and scene["pending"]:
        dest, value = scene["pending"]
        base[dest] = value
    out = base[:]
    for layer in ("lens", "ink"):
        for kind, dest, value in ops:
            if kind == layer:
                out[dest] = base[value] if layer == "lens" else value
    return out
"""
        errors = [
            code.replace("base[value]", 'scene["pixels"][value]'),
            code.replace('if kind == "mask":', 'if kind == "mask" and scene["preview"]:'),
            code.replace('if kind == "mask":', 'if kind == "mask" and not scene["preview"]:'),
        ]
        if tier >= 2:
            errors.append(code.replace('"lens", "ink"', '"ink", "lens"'))
        if tier >= 3:
            errors.append(code.replace("base[value]", "out[value]"))
        if tier >= 4:
            errors.append(code.replace('scene["preview"] and ', ""))
        default = str(self.background(key))
        return (
            spec.replace("DEFAULT", default),
            code.replace("DEFAULT", default),
            [s.replace("DEFAULT", default) for s in errors],
        )

    def cases(self, key, tier):
        rng = random.Random(key)
        for n in range(4):
            default = self.background(key)
            pixels = rng.sample(sorted(set(range(256)) - {default}), rng.randint(8, 24))
            src, dst, paint, chain, clear = rng.sample(range(len(pixels)), 5)
            mask, ink, live = rng.sample(sorted(set(range(256)) - set(pixels) - {default}), 3)
            ops = [["lens", dst, src], ["mask", src, mask if n % 2 else None], ["lens", clear, paint]]
            if tier >= 2:
                ops = [["ink", paint, ink], ["lens", paint, src]] + ops
            if tier >= 3:
                ops.append(["lens", chain, dst])
            if not n % 2:
                mask = default
            for preview in (False, True):
                result = pixels[:]
                result[src] = result[dst] = live if tier == 4 and preview and n > 0 else mask
                result[clear] = pixels[paint]
                if tier >= 2:
                    result[paint] = ink
                if tier >= 3:
                    result[chain] = pixels[dst]
                yield (
                    dict(
                        pixels=pixels,
                        ops=ops,
                        preview=preview,
                        pending=[src, live] if tier == 4 and n > 0 else None,
                    ),
                    result,
                )
