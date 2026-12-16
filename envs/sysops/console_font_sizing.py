"""Replay virtual terminal geometry and the plain and personalized PSF caches."""
from .soundwire_enumeration_wait import Replay, Replace, case, step

SMALL = "ter-v16b"
LARGE = "ter-v32b"


def geometry(rows, cols, w, h):
    return {"geometry.tsv": f"{rows}\t{cols}\t{w}\t{h}\n", "cache/.keep": ""}


class ConsoleFont(Replay):
    env_family = "console_font_sizing"
    main = "select-console.sh"
    description = "Check that the setup console keeps a stable font size on redraw and rebuilds personalized glyphs."
    contract = """Run select-console.sh TTY [ART [TEXT...]]. geometry.tsv has four positive
integers: rows, columns, cell width and height. Choose ter-v32b if
4 * floor(columns * width / 16) * floor(rows * height / 32) >= 22,000,
otherwise ter-v16b. Use build FONT cache/FONT.psf [ART TEXT...] and then
setfont -C TTY OUTPUT. Add -art before .psf for personalized output. Always
rebuild art, even for identical arguments. Reuse nonempty plain output.
Invalid geometry or builder failure returns 1 without setting the font."""
    mutable = ("cache/ter-v32b.psf", "cache/ter-v16b.psf")
    extras = {
        "bin/build": r'''#!/bin/bash
printf '%s\0' build "$@" >> "$TRACE"
[[ ! -e build-error ]] || exit 7
printf '%s\0' "$@" > "$2"
''',
        "bin/setfont": r'''#!/bin/bash
printf '%s\0' setfont "$@" >> "$TRACE"
[[ -s $3 ]]
''',
    }
    faults = (
        Replace('if (( cells >=', 'if (( rows * cols >='),
        Replace('4 * (cols * w / 16) * (rows * h / 32)', '4 * cols * w * rows * h / 512'),
        Replace('! -s $out', '! -e $out'),
        Replace(' || $# -gt 0', ''),
    )
    partial = Replace('build "$font" "$out" "$@"', 'build "$font" "$out" "$*"')
    review = Replace('[[ ! -s $out || $# -gt 0 ]]',
                     r"""[[ ! -s $out ]] || { (( $# )) && ! cmp -s "$out" <(printf '%s\0' "$font" "$out" "$@"); }""")

    def source(self, train):
        read = ('read -r rows cols w h extra < geometry.tsv || exit 1' if train else
                '''read -ra fields < geometry.tsv || exit 1
(( ${#fields[@]} == 4 )) || exit 1
rows=${fields[0]} cols=${fields[1]} w=${fields[2]} h=${fields[3]}''')
        return f"""#!/bin/bash
tty=$1
shift
{read}
[[ -z $extra ]] || exit 1
for n in "$rows" "$cols" "$w" "$h"; do
  [[ $n =~ ^[1-9][0-9]*$ ]] || exit 1
done
cells=$((4 * (cols * w / 16) * (rows * h / 32)))
font=ter-v16b
if (( cells >= 22 * 1000 )); then font=ter-v32b; fi
out=cache/$font${{1:+-art}}.psf
if [[ ! -s $out || $# -gt 0 ]]; then
  build "$font" "$out" "$@" || exit 1
fi
setfont -C "$tty" "$out"
"""

    def sample(self, rng, train):
        return geometry(55, rng.randrange(100, 140), 16, 32) if train else geometry(
            109, rng.randrange(203, 224, 2), 8, 16)

    def cases(self, rng, train):
        tty = f"/dev/tty{rng.randrange(1, 7) if train else rng.randrange(7, 12)}"
        def request(font, *art, cached=False, fail=False):
            path = "cache/" + font + ("-art" if art else "") + ".psf"
            payload = "\0".join([font, path, *art]) + "\0"
            build = "" if cached else "build\0" + payload
            bind = "" if fail else f"setfont\0-C\0{tty}\0{path}\0"
            return step([tty, *art], int(fail), build + bind, {} if cached or fail else {path: payload})
        for rows, cols, size, font in [(55, 100, 16, LARGE), (110, 200, 8, LARGE),
                                       (54, 100, 16, SMALL), (108, 200, 8, SMALL),
                                       (109, 203, 8, SMALL), (55, 101, 16, LARGE)]:
            yield case(geometry(rows, cols, size, 2 * size), request(font), request(font, cached=True))
        base = geometry(55, 100, 16, 32)
        plain = "cache/" + LARGE + ".psf"
        yield case({**base, plain: ""}, request(LARGE))
        yield case({**base, plain: "existing"}, request(LARGE, cached=True))
        art = request(LARGE, "logo", "one line", "two")
        yield case(base, art, art, request(LARGE, "logo", "three", "two"))
        yield case({**base, "build-error": ""}, request(LARGE, fail=True))
        for bad in ("", "55 100 16\n", "a 100 16 32\n", "0 100 16 32\n", "55 100 16 32 extra\n"):
            yield case({"geometry.tsv": bad}, step([tty], 1))
