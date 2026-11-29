#!/usr/bin/env python3
"""Add the Unicode 16 block octants to upstream Kawkab Mono's .glyphs source.

Draws every 2x4 octant mask that has a standard codepoint and that the font
doesn't already cover with an existing Block Element or quadrant:
U+1CD00..1CDE5 (230 BLOCK OCTANT-*), plus the six Legacy Computing glyphs
that complete the set (U+1CEA0/1CEA3/1CEA8/1CEAB, U+1FB82/1FB85). The two
masks with no codepoint anywhere are NOT added; a private-use assignment
has no place upstream.

Geometry is the font's own FULL BLOCK: x 0/350/700, y -233..933 in four
rows (291.5 units, rounded to 58/642 like the existing quarter blocks), identical in both masters (blocks don't vary by weight).
Inserted textually right after the existing block elements (U+259F), in the
file's own format. The file can't be round-tripped through glyphsLib as-is
(see upstream PR #14).

    python tools/add_block_octants.py "src/Kawkab Mono.glyphs" UnicodeData.txt   (UnicodeData.txt from https://www.unicode.org/Public/16.0.0/ucd/)
"""
import io, re, sys

X = (0, 350, 700)
Y = (-233, 58, 350, 642, 933)         # row edges, bottom to top — the values the existing quarter blocks use
EXISTING = {0x00, 0xFF, 0x0F, 0xF0, 0x55, 0xAA, 0x05, 0x0A, 0x50, 0xA0,
            0xA5, 0x5A, 0x5F, 0xAF, 0xF5, 0xFA, 0xC0, 0xFC}
STAMP = "2026-11-29 12:00:00 +0000"


def octants(ucd):
    """mask -> codepoint for every octant with a standard codepoint."""
    m = {}
    for line in io.open(ucd, encoding="utf-8"):
        f = line.split(";")
        g = re.fullmatch(r"BLOCK OCTANT-(\d+)", f[1])
        if g:
            mask = 0
            for d in g.group(1):
                mask |= 1 << (int(d) - 1)
            m[mask] = int(f[0], 16)
    # Legacy Computing glyphs that are octant masks under other names
    m.update({0x01: 0x1CEA8, 0x02: 0x1CEAB, 0x40: 0x1CEA3, 0x80: 0x1CEA0,
              0x03: 0x1FB82, 0x3F: 0x1FB85})
    return {k: v for k, v in m.items() if k not in EXISTING}


def num(v):
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def rects(mask):
    """Merge each row's filled octants into one rectangle (left, right or both)."""
    out = []
    for row in range(4):                 # row 0 is the TOP
        bits = [(mask >> (row * 2 + col)) & 1 for col in (0, 1)]
        if not any(bits):
            continue
        x0 = X[0] if bits[0] else X[1]
        x1 = X[2] if bits[1] else X[1]
        y0, y1 = Y[3 - row], Y[4 - row]
        out.append((x0, y0, x1, y1))
    # merge vertically adjacent identical spans into one path
    merged = []
    for r in sorted(out, key=lambda r: (r[0], r[2], r[1])):
        if merged and merged[-1][0] == r[0] and merged[-1][2] == r[2] and merged[-1][3] == r[1]:
            merged[-1] = (r[0], merged[-1][1], r[2], r[3])
        else:
            merged.append(r)
    return merged


def glyph(cp, mask, masters):
    name = f"u{cp:X}"
    layers = []
    for mid in masters:
        paths = []
        for x0, y0, x1, y1 in rects(mask):
            paths.append("{\nclosed = 1;\nnodes = (\n"
                         f'"{num(x0)} {num(y0)} LINE",\n"{num(x1)} {num(y0)} LINE",\n'
                         f'"{num(x1)} {num(y1)} LINE",\n"{num(x0)} {num(y1)} LINE"\n'
                         ");\n}")
        layers.append(f'{{\nlayerId = "{mid}";\npaths = (\n' + ",\n".join(paths) +
                      "\n);\nwidth = 700;\n}")
    return (f"{{\nglyphname = {name};\nlastChange = \"{STAMP}\";\nlayers = (\n"
            + ",\n".join(layers) + f"\n);\nunicode = {cp:X};\n}}")


def main(path, ucd):
    s = io.open(path, encoding="utf-8").read()
    masters = re.findall(r'^id = "([0-9A-F-]+)";', s[s.index("fontMaster = ("):s.index("glyphs = (")], re.M)
    assert len(masters) == 2, masters
    table = octants(ucd)
    have = set(re.findall(r"^unicode = ([0-9A-F]+);", s, re.M))
    new = [(cp, mask) for mask, cp in table.items() if f"{cp:X}" not in have]
    new.sort()
    anchor = "unicode = 259F;\n}"
    i = s.index(anchor) + len(anchor)
    block = ",\n" + ",\n".join(glyph(cp, mask, masters) for cp, mask in new)
    s = s[:i] + block + s[i:]
    io.open(path, "w", encoding="utf-8").write(s)
    print(f"added {len(new)} glyphs ({new[0][1] and hex(new[0][0])}..{hex(new[-1][0])}) to both masters")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
