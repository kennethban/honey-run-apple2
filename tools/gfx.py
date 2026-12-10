"""Art and table generator for HONEY RUN.

All art is drawn as text at full hi-res resolution (one character = one
pixel) using colour letters:
    .  transparent / black background     K  opaque black
    W  white      G  green      V  violet      O  orange      B  blue
On the Apple II a lit pixel is violet/blue on even screen columns and
green/orange on odd ones, so a colour letter lights the pixel only when the
screen column has the right parity.  That is why every background tile is
emitted twice (for even and odd map columns) and every sprite seven times
(pre-shifted by 0,2,..12 pixels).

Outputs build/gen_equ.s (constants) and build/gen_data.s (tables + unrolled
cell blitters), plus build/art_preview.png.
"""
import math
import os

from hires import line_addr, render
import sound

MAP = 0x0800
ROWS = 20            # playfield rows of 8 lines, starting at screen line 16
TOP = 16

# ----------------------------------------------------------------- tiles


def canopy():
    blobs = [(9, 13, 9, 9), (21, 10, 13, 10), (32, 13, 9, 9), (15, 16, 11, 7.5), (27, 16, 11, 7.5)]
    rows = []
    for y in range(24):
        r = ''
        for x in range(42):
            inside = any(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1 for cx, cy, rx, ry in blobs)
            if not inside:
                r += '.'
            elif (x * 5 + y * 11) % 17 < 2 and 2 < y < 21:
                r += 'K'
            else:
                r += 'G'
        rows.append(r)
    return rows


def hive():
    rows = []
    for y in range(32):
        if y < 14:
            hw = 14 * math.sqrt(max(0.0, 1 - ((13 - y) / 14.0) ** 2))
        elif y < 29:
            hw = 14
        else:
            hw = 14 - (y - 28) * 1.5
        hw = max(hw, 3)
        r = ''
        for x in range(28):
            dx = abs(x - 13.5)
            if dx > hw:
                r += '.'
            elif ((x - 13.5) / 4.0) ** 2 + ((y - 22) / 5.0) ** 2 <= 1:
                r += 'K'
            elif y % 6 == 5:
                r += 'K'
            elif y % 6 == 0:
                r += 'W'
            else:
                r += 'O'
        rows.append(r)
    return rows


def cloud():
    blobs = [(7, 10, 6.5, 5), (14, 7, 8, 6.5), (21, 10, 6.5, 5)]
    rows = []
    for y in range(16):
        r = ''
        for x in range(28):
            inside = any(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1 for cx, cy, rx, ry in blobs)
            r += 'W' if inside and y <= 13 else '.'
        rows.append(r)
    return rows


STEM_ROW = ".....GGGG....."

TILE_OBJECTS = [
    ("GRASS", 1, 1, [
        ".......",
        ".......",
        ".......",
        "..GG...",
        "..GG.GG",
        "GGGG.GG",
        "GGGGGGG",
        "GGGGGGG"]),
    ("GRASSB", 1, 1, [
        ".......",
        ".......",
        ".......",
        ".......",
        "....GG.",
        ".GG.GG.",
        ".GGGGGG",
        "GGGGGGG"]),
    ("STEM", 2, 1, [STEM_ROW] * 8),
    ("STEMLEAF", 2, 1, [
        ".....GGGG.....",
        ".GG..GGGG.....",
        "GGGG.GGGG..GG.",
        ".GGGGGGGG.GGGG",
        "...GGGGGGGGGG.",
        ".....GGGGGG...",
        ".....GGGG.....",
        ".....GGGG....."]),
    ("CLOUD", 4, 2, cloud()),
    ("BUD", 2, 2, [".............."] * 9 + [
        ".....GGGG.....",
        "....GGGGGG....",
        "....GGGGGG....",
        "....GGGGGG....",
        ".....GGGG.....",
        ".....GGGG.....",
        ".....GGGG....."]),
    ("BLOSSOM", 2, 2, [                 # white daisy, 1 nectar
        ".....WWWW.....",
        "....WWWWWW....",
        ".WW.WWWWWW.WW.",
        "WWWW.WWWW.WWWW",
        "WWWWW.OO.WWWWW",
        "WWWW.OOOO.WWWW",
        ".WW.OOOOOO.WW.",
        "....OOOOOO....",
        ".WW.OOOOOO.WW.",
        "WWWW.OOOO.WWWW",
        "WWWWW.OO.WWWWW",
        "WWWW.WWWW.WWWW",
        ".WW.WWWWWW.WW.",
        "....WWWWWW....",
        ".....WWWW.....",
        ".....GGGG....."]),
    ("BLOSSOM1", 2, 2, [                # violet, 2 nectar
        "..VVVV..VVVV..",
        ".VVVVVVVVVVVV.",
        "VVVVVVVVVVVVVV",
        "VVVVVVVVVVVVVV",
        "VVVVVWWWWVVVVV",
        ".VVVWWWWWWVVV.",
        ".VVVWWWWWWVVV.",
        "VVVVVWWWWVVVVV",
        "VVVVVVVVVVVVVV",
        "VVVVVVVVVVVVVV",
        ".VVVVVVVVVVVV.",
        "..VVVVVVVVVV..",
        "...VVVVVVVV...",
        ".....VVVV.....",
        ".....GGGG.....",
        ".....GGGG....."]),
    ("BLOSSOM2", 2, 2, [                # orange poppy, 3 nectar
        "....OOOOOO....",
        "..OOOOOOOOOO..",
        ".OOOOOOOOOOOO.",
        ".OOOOOOOOOOOO.",
        "OOOOOOKKOOOOOO",
        "OOOOOKWWKOOOOO",
        "OOOOOKWWKOOOOO",
        "OOOOOOKKOOOOOO",
        ".OOOOOOOOOOOO.",
        ".OOOOOOOOOOOO.",
        "..OOOOOOOOOO..",
        "....OOOOOO....",
        ".....GGGG.....",
        ".....GGGG.....",
        ".....GGGG.....",
        ".....GGGG....."]),
    ("BLOSSOM3", 2, 2, [                # blue star, 4 nectar
        "......BB......",
        ".....BBBB.....",
        ".BB..BBBB..BB.",
        ".BBBBBBBBBBBB.",
        "..BBBBBBBBBB..",
        "..BBBBWWBBBB..",
        "BBBBBWWWWBBBBB",
        "BBBBBWWWWBBBBB",
        "..BBBBWWBBBB..",
        "..BBBBBBBBBB..",
        ".BBBBBBBBBBBB.",
        ".BB..BBBB..BB.",
        ".....BBBB.....",
        "......BB......",
        ".....GGGG.....",
        ".....GGGG....."]),
    ("TRAP", 2, 2, [                    # flytrap: deadly
        "..............",
        "WW..........WW",
        "GGW........WGG",
        "GGGWVVVVVVWGGG",
        "GGGGWVVVVWGGGG",
        "GGGGGWVVWGGGGG",
        "GGGGGGWWGGGGGG",
        ".GGGGGGGGGGGG.",
        ".GGGGGGGGGGGG.",
        "..GGGGGGGGGG..",
        "...GGGGGGGG...",
        ".....GGGG.....",
        ".....GGGG.....",
        ".....GGGG.....",
        ".....GGGG.....",
        ".....GGGG....."]),
    ("HIVE", 4, 4, hive()),
    ("TRUNK", 2, 1, [                   # first solid tile
        "..OOOOOOOOOO..",
        "..OOOOOOKOOO..",
        "..OOKOOOOOOO..",
        "..OOOOOOOOOO..",
        "..OOOOOKOOOO..",
        "..OOOOOOOOOO..",
        "..OOKOOOOOKO..",
        "..OOOOOOOOOO.."]),
    ("CANOPY", 6, 3, canopy()),
]

# --------------------------------------------------------------- sprites

BEE_BODY = [
    "..OOKKKOOOWW..",
    ".OOOKKKOOOWWW.",
    "WOOOKKKOOOWKW.",
    ".OOOKKKOOOWWW.",
    "..OOKKKOOOWW.."]
BEE_A = [
    "....WW..WW....",
    "...WWW.WWW....",
    "...WWWWWWW....",
    "....WWWWW....."] + BEE_BODY + [".............."]
BEE_B = [
    "..............",
    "..............",
    ".WWWWWWWW.....",
    "..WWWWWWWW...."] + BEE_BODY + ["....WW.WW....."]

WASP_BODY = [
    "...BBKKKBBBWW.",
    "..BBBKKKBBBWWW",
    "WWBBBKKKBBBWKW",
    "..BBBKKKBBBWWW",
    "...BBKKKBBBWW."]
WASP_A = [
    "....WW..WW....",
    "....WWW.WWW...",
    "....WWWWWWW...",
    ".....WWWWW...."] + WASP_BODY + [".............."]
WASP_B = [
    "..............",
    "..............",
    "..WWWWWWWW....",
    "...WWWWWWWW..."] + WASP_BODY + [".....WW.WW...."]

BIRD_A = [
    "..........BBBB.......",
    ".........BBBBBB......",
    "...WW...BBBBBB.......",
    "..WKWBBBBBBBBBBB.....",
    "OOWWWBBBBBBBBBBBBBB..",
    "..WWWWWBBBBBBBBBBBBBB",
    "...WWWWWWWBBBB....BB.",
    "....WWWWWWW..........",
    ".....WWWW............",
    "....................."]
BIRD_B = [
    ".....................",
    ".....................",
    "...WW................",
    "..WKWBBBBBBBBBBB.....",
    "OOWWWBBBBBBBBBBBBBB..",
    "..WWWWWBBBBBBBBBBBBBB",
    "...WWWWWWBBBBBB...BB.",
    "....WWWWWBBBBBB......",
    ".....WWWW.BBBB.......",
    "...........BB........"]

SPIDER_A = [
    "......WW......",
    "..W...WW...W..",
    "...W.VVVV.W...",
    "....VVVVVV....",
    "WWWVVKVVKVVWWW",
    "....VVVVVV....",
    "...WVVVVVVW...",
    "..W..VVVV..W..",
    ".W..........W.",
    ".............."]
SPIDER_B = [
    "......WW......",
    "......WW......",
    ".WW..VVVV..WW.",
    "...WVVVVVVW...",
    "..WVVKVVKVVW..",
    "WW..VVVVVV..WW",
    "....VVVVVV....",
    ".WW..VVVV..WW.",
    "W............W",
    ".............."]


def flip(art):
    return [r[::-1] for r in art]


# Order matters to src/bee.s: the two wing positions of a picture are an even
# id and the next one, the bee comes first (right-facing pair, then left).
IMAGES = [
    ("BEE_R0", BEE_A), ("BEE_R1", BEE_B), ("BEE_L0", flip(BEE_A)), ("BEE_L1", flip(BEE_B)),
    ("BIRD_L0", BIRD_A), ("BIRD_L1", BIRD_B), ("BIRD_R0", flip(BIRD_A)), ("BIRD_R1", flip(BIRD_B)),
    ("WASP_R0", WASP_A), ("WASP_R1", WASP_B), ("WASP_L0", flip(WASP_A)), ("WASP_L1", flip(WASP_B)),
    ("SPIDER_0", SPIDER_A), ("SPIDER_1", SPIDER_B),
]
assert [n for n, _ in IMAGES[:4]] == ["BEE_R0", "BEE_R1", "BEE_L0", "BEE_L1"]
assert all(IMAGES[i][0][:-1] == IMAGES[i + 1][0][:-1] for i in range(0, len(IMAGES), 2))

# ------------------------------------------------------------------ font

FONT_ART = {
    ' ': ["......"] * 7,
    'A': [".####.", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    'B': ["#####.", "##..##", "##..##", "#####.", "##..##", "##..##", "#####."],
    'C': [".####.", "##..##", "##....", "##....", "##....", "##..##", ".####."],
    'D': ["####..", "##.##.", "##..##", "##..##", "##..##", "##.##.", "####.."],
    'E': ["######", "##....", "##....", "####..", "##....", "##....", "######"],
    'F': ["######", "##....", "##....", "####..", "##....", "##....", "##...."],
    'G': [".####.", "##..##", "##....", "##.###", "##..##", "##..##", ".####."],
    'H': ["##..##", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    'I': [".####.", "..##..", "..##..", "..##..", "..##..", "..##..", ".####."],
    'J': ["....##", "....##", "....##", "....##", "##..##", "##..##", ".####."],
    'K': ["##..##", "##.##.", "####..", "###...", "####..", "##.##.", "##..##"],
    'L': ["##....", "##....", "##....", "##....", "##....", "##....", "######"],
    'M': ["##..##", "######", "######", "##..##", "##..##", "##..##", "##..##"],
    'N': ["##..##", "###.##", "######", "##.###", "##..##", "##..##", "##..##"],
    'O': [".####.", "##..##", "##..##", "##..##", "##..##", "##..##", ".####."],
    'P': ["#####.", "##..##", "##..##", "#####.", "##....", "##....", "##...."],
    'Q': [".####.", "##..##", "##..##", "##..##", "##.###", "##.##.", ".##.##"],
    'R': ["#####.", "##..##", "##..##", "#####.", "####..", "##.##.", "##..##"],
    'S': [".####.", "##..##", "##....", ".####.", "....##", "##..##", ".####."],
    'T': ["######", "..##..", "..##..", "..##..", "..##..", "..##..", "..##.."],
    'U': ["##..##", "##..##", "##..##", "##..##", "##..##", "##..##", ".####."],
    'V': ["##..##", "##..##", "##..##", "##..##", "##..##", ".####.", "..##.."],
    'W': ["##..##", "##..##", "##..##", "##..##", "######", "######", "##..##"],
    'X': ["##..##", "##..##", ".####.", "..##..", ".####.", "##..##", "##..##"],
    'Y': ["##..##", "##..##", ".####.", "..##..", "..##..", "..##..", "..##.."],
    'Z': ["######", "....##", "...##.", "..##..", ".##...", "##....", "######"],
    '0': [".####.", "##..##", "##.###", "######", "###.##", "##..##", ".####."],
    '1': ["..##..", ".###..", "..##..", "..##..", "..##..", "..##..", ".####."],
    '2': [".####.", "##..##", "....##", "...##.", "..##..", ".##...", "######"],
    '3': [".####.", "##..##", "....##", "..###.", "....##", "##..##", ".####."],
    '4': ["...###", "..####", ".##.##", "##..##", "######", "....##", "....##"],
    '5': ["######", "##....", "#####.", "....##", "....##", "##..##", ".####."],
    '6': [".####.", "##....", "##....", "#####.", "##..##", "##..##", ".####."],
    '7': ["######", "....##", "...##.", "..##..", "..##..", "..##..", "..##.."],
    '8': [".####.", "##..##", "##..##", ".####.", "##..##", "##..##", ".####."],
    '9': [".####.", "##..##", "##..##", ".#####", "....##", "....##", ".####."],
    '-': ["......", "......", "......", ".####.", "......", "......", "......"],
    '.': ["......", "......", "......", "......", "......", "..##..", "..##.."],
    ':': ["......", "..##..", "..##..", "......", "..##..", "..##..", "......"],
    '/': ["....##", "....##", "...##.", "..##..", ".##...", "##....", "##...."],
    '!': ["..##..", "..##..", "..##..", "..##..", "..##..", "......", "..##.."],
    '#': ["..##..", ".####.", "######", "######", "######", ".####.", "..##.."],   # full cell
    '_': ["......", "......", "......", "..##..", "..##..", "......", "......"],   # empty cell
}
FONT_ORDER = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.:/!#_"

# ------------------------------------------------------------ conversion


def lit(ch, xpar):
    """Is a pixel of colour ch lit at a screen column of parity xpar?"""
    if ch == 'W':
        return 1
    if ch in 'VB':
        return 1 if xpar == 0 else 0
    if ch in 'GO':
        return 1 if xpar == 1 else 0
    return 0


def default_pal(rows):
    text = ''.join(rows)
    hi = sum(text.count(c) for c in 'OB')
    lo = sum(text.count(c) for c in 'GV')
    return 1 if hi > lo else 0


def byte_pal(chars, default, what):
    hi = any(c in 'OB' for c in chars)
    lo = any(c in 'GV' for c in chars)
    if hi and lo:
        raise SystemExit("palette clash inside one byte in %s: %s" % (what, chars))
    return 1 if hi else 0 if lo else default


def make_tiles():
    """Returns (ids: name -> first id, tiles: list of 8-byte lists indexed by id)."""
    tiles = [[0] * 8, [0] * 8]
    ids = {}
    for name, w, h, art in TILE_OBJECTS:
        assert len(art) == 8 * h, name
        for r in art:
            assert len(r) == 7 * w, (name, r)
        ids[name] = len(tiles)
        dpal = default_pal(art)
        for ty in range(h):
            for tx in range(w):
                for par in (0, 1):
                    t = []
                    for line in range(8):
                        chars = art[ty * 8 + line][tx * 7:tx * 7 + 7]
                        b = 0
                        for i, ch in enumerate(chars):
                            b |= lit(ch, (par + i) & 1) << i
                        if b and byte_pal(chars, dpal, name):
                            b |= 0x80
                        t.append(b)
                    tiles.append(t)
    return ids, tiles


def make_sprite(art):
    """Returns (wbytes, h, [7 variants of (data, mask)])."""
    h = len(art)
    w = len(art[0])
    for r in art:
        assert len(r) == w, r
    wb = (12 + w + 6) // 7
    pal = default_pal(art)
    variants = []
    for v in range(7):
        data, mask = [], []
        for r in art:
            row = ['.'] * (wb * 7)
            row[2 * v:2 * v + w] = list(r)
            for bx in range(wb):
                chars = row[bx * 7:bx * 7 + 7]
                d = 0
                m = 0x7F
                for i, ch in enumerate(chars):
                    if ch != '.':
                        m &= ~(1 << i)
                        d |= lit(ch, i & 1 if (bx & 1) == 0 else (i + 1) & 1) << i
                if m != 0x7F:
                    if pal:
                        d |= 0x80
                else:
                    m |= 0x80
                data.append(d)
                mask.append(m & 0xFF)
        variants.append((data, mask))
    return wb, h, variants


def trim_sprite(wb, h, variants):
    """Drop what is transparent in every copy: blank lines at the top and
    bottom of the image, and for each shifted copy its blank byte columns.
    Returns (y offset, height, [(lead column, width, data, mask)])."""
    def blank_row(r):
        return all(m[r * wb + b] == 0xFF for _, m in variants for b in range(wb))
    top = 0
    while blank_row(top):
        top += 1
    bot = h
    while blank_row(bot - 1):
        bot -= 1
    out = []
    for data, mask in variants:
        cols = [b for b in range(wb) if any(mask[r * wb + b] != 0xFF for r in range(top, bot))]
        b0, b1 = cols[0], cols[-1] + 1
        d = [data[r * wb + b] for r in range(top, bot) for b in range(b0, b1)]
        m = [mask[r * wb + b] for r in range(top, bot) for b in range(b0, b1)]
        out.append((b0, b1 - b0, d, m))
    return top, bot - top, out


# Occupancy maps: one byte per cell, 40 per row, for each hi-res page.  They
# sit in memory nothing else uses, six rows to a 256-byte page so that
# indexing a row never crosses a page (which would cost a cycle each time).
#   $0400-$07FF  the text screen's memory (never shown)
#   $1C00-$1CFF  between the tile map and the flower table
#   $1E00-$1FFF  between the flower table and hi-res page 1
OCC_AREAS = [("OCCA", 0x0400, 4), ("OCCB", 0x1C00, 1), ("OCCC", 0x1E00, 2)]
OCC_ROWS = ([0x0400 + 256 * (r // 6) + 40 * (r % 6) for r in range(18)] + [0x0700, 0x0728] +
            [0x1C00 + 40 * r for r in range(6)] + [0x1E00 + 256 * (r // 6) + 40 * (r % 6) for r in range(12)] +
            [0x0750, 0x0778])
assert len(OCC_ROWS) == 2 * ROWS and len(set(OCC_ROWS)) == 2 * ROWS
assert all(a >> 8 == (a + 39) >> 8 for a in OCC_ROWS)


def pack_hot(start, tables, fillers):
    """Lay out the tables the blitters index (150 bytes each, read with
    lda table,x) so that none crosses a page: one per page, with the rest
    of each page filled with sprite copies.  Returns (lines, fillers left)."""
    out, pos, left = [], start, sorted(fillers, key=lambda f: -len(f[1]))
    for lab, data in tables:
        room = 256 - pos % 256
        if room < len(data):
            out.append("        .res %d" % room)
            pos += room
        out += bytes_block(lab, data)
        pos += len(data)
        while True:
            room = (256 - pos % 256) % 256
            fit = next((f for f in left if len(f[1]) <= room), None)
            if fit is None:
                break
            left.remove(fit)
            out += bytes_block(*fit)
            pos += len(fit[1])
    return out, left


HOT_START = 0x6003                      # after the jmp at the program's start


def make_font():
    out = []
    for ch in FONT_ORDER:
        g = FONT_ART[ch]
        assert len(g) == 7 and all(len(r) == 6 for r in g), ch
        for r in g:
            out.append(sum(1 << i for i, c in enumerate(r) if c == '#'))
        out.append(0)
    return out

def make_logo(text="HONEY RUN", scale=3):
    """Big title lettering: returns (width in bytes, lines, bytes).  It is
    drawn starting at an even byte column."""
    rows = []
    for fr in range(7):
        line = ''
        for ch in text:
            line += ''.join(('O' if c == '#' else '.') * scale for c in FONT_ART[ch][fr] + '.')
        rows += [line] * scale
    wb = (len(rows[0]) + 6) // 7
    out = []
    for r in rows:
        r = r.ljust(wb * 7, '.')
        for bx in range(wb):
            b = 0
            for i, ch in enumerate(r[bx * 7:bx * 7 + 7]):
                b |= lit(ch, (bx * 7 + i) & 1) << i
            out.append(b | 0x80 if b else 0)
    return wb, len(rows), out


# ---------------------------------------------------------------- output


def bytes_block(label, data, per=16):
    lines = [label + ":"]
    for i in range(0, len(data), per):
        lines.append("        .byte " + ",".join("$%02X" % (b & 0xFF) for b in data[i:i + per]))
    return lines


def generate(outdir):
    os.makedirs(outdir, exist_ok=True)
    ids, tiles = make_tiles()
    assert len(tiles) <= 256
    # src/bee.s tells what the bee is over by comparing tile ids, so the
    # kinds must come in this order: harmless, blossoms, flytrap, hive, solid.
    order = [ids[k] for k in ("GRASS", "BLOSSOM", "TRAP", "HIVE", "TRUNK", "CANOPY")]
    assert order == sorted(order), "TILE_OBJECTS is in an order src/bee.s cannot use"
    sprites = [(name,) + make_sprite(art) for name, art in IMAGES]

    equ = ["; generated by tools/gfx.py - do not edit",
           "MAP     = $%04X" % MAP,
           "NTILEID = %d" % len(tiles)]
    for name, first in ids.items():
        equ.append("T_%-10s = %d" % (name, first))
    equ.append("T_SOLID   = T_TRUNK")
    for i, (name, wb, h, _) in enumerate(sprites):
        equ.append("IMG_%-8s = %d" % (name, i))
    snd, gtlen = sound.tables()
    lw, lh, logo = make_logo()
    equ.append("C_DIGIT = %d" % FONT_ORDER.index('0'))
    equ.append("C_FULL  = %d" % FONT_ORDER.index('#'))
    equ.append("C_EMPTY = %d" % FONT_ORDER.index('_'))
    equ.append("GTLEN   = %d" % gtlen)
    equ.append("LOGOW   = %d" % lw)
    equ.append("LOGOH   = %d" % lh)
    with open(os.path.join(outdir, "gen_equ.s"), "w") as f:
        f.write("\n".join(equ) + "\n")

    for name, addr, pages in OCC_AREAS:
        equ.append("%s = $%04X" % (name, addr))
        equ.append("%s_PAGES = %d" % (name, pages))
    with open(os.path.join(outdir, "gen_equ.s"), "a") as f:
        f.write("\n".join(equ[-2 * len(OCC_AREAS):]) + "\n")

    hot, blocks = [], []                    # tile tables, sprite copies
    d = ["; generated by tools/gfx.py - do not edit", "tables:"]
    # screen line address tables (page 1)
    d += bytes_block("hgrlo", [line_addr(y) & 0xFF for y in range(192)])
    d += bytes_block("hgrhi", [line_addr(y) >> 8 for y in range(192)])
    # sprite x tables, indexed by x/2
    d += bytes_block("base2", [2 * (cx // 7) for cx in range(160)])
    d += bytes_block("mod7", [cx % 7 for cx in range(160)])
    d += bytes_block("pxdiv7", [(2 * cx) // 7 for cx in range(160)])
    d += bytes_block("threadbit", [1 << ((2 * v) % 7) for v in range(7)])
    # tiles, one table per line so the tile id indexes directly
    for line in range(8):
        hot.append(("tl%d" % line, [t[line] for t in tiles]))
    d += bytes_block("font", make_font(), 8)
    # sprites
    # sprites: each image in 7 shifted copies, trimmed to what is not
    # transparent.  Per copy: lead byte column, width, size of the image
    # part (the mask follows it).  Per image: lines skipped at the top, height.
    ptrs = []
    varlead, varw, varsize, imgyo, imgh = [], [], [], [], []
    for name, wb, h, variants in sprites:
        top, hh, copies = trim_sprite(wb, h, variants)
        imgyo.append(top)
        imgh.append(hh)
        for v, (lead, w, data, mask) in enumerate(copies):
            lab = "spr_%s_%d" % (name.lower(), v)
            ptrs.append(lab)
            varlead.append(lead)
            varw.append(w)
            varsize.append(w * hh)
            blocks.append((lab, data + mask))
    d.append("sprlo:")
    d += ["        .byte " + ",".join("<" + p for p in ptrs[i:i + 7]) for i in range(0, len(ptrs), 7)]
    d.append("sprhi:")
    d += ["        .byte " + ",".join(">" + p for p in ptrs[i:i + 7]) for i in range(0, len(ptrs), 7)]
    d += bytes_block("img7", [i * 7 for i in range(len(sprites))])
    d += bytes_block("imgh", imgh)
    d += bytes_block("imgyo", imgyo)
    d += bytes_block("varlead", varlead)
    d += bytes_block("varw", varw)
    d += bytes_block("varsize", varsize)
    # tiles shifted left by 4 and by 1 pixels for the in-between scroll
    # positions: tr = the part that stays in the tile's own byte, tq = the
    # part that spills into the byte on its left, tf = "tq is not empty"
    def shr(b, s):
        v = (b & 0x7F) >> s
        return v | (b & 0x80) if v else 0

    def shl(b, s):
        v = ((b & 0x7F) << (7 - s)) & 0x7F
        return v | (b & 0x80) if v else 0

    for s in (4, 1):
        for line in range(8):
            hot.append(("tr%d_%d" % (s, line), [shr(t[line], s) for t in tiles]))
            hot.append(("tq%d_%d" % (s, line), [shl(t[line], s) for t in tiles]))
        hot.append(("tf%d" % s, [1 if any(shl(b, s) for b in t) else 0 for t in tiles]))
    h, rest = pack_hot(HOT_START, hot, blocks)
    for b in rest:
        d += bytes_block(*b)
    with open(os.path.join(outdir, "gen_hot.s"), "w") as f:
        f.write("\n".join(["; generated by tools/gfx.py - do not edit"] + h) + "\n")
    # cell blitters: X = tile id, Y = screen byte column, ln0-ln7 point at
    # the 8 screen lines of the row, pd0-pd7 hold the spill from the right
    d.append("blit0:")
    for n in range(8):
        d.append("        lda tl%d,x" % n)
        d.append("        sta (ln%d),y" % n)
    d.append("        jmp r_nxt")
    # For the shifted positions each blitter first asks whether the tile
    # spills at all (tf).  If not, it only has to store the tile's own part
    # and can go straight back to scanning.
    for s in (4, 1):
        d.append("blita_%d:" % s)
        d += ["        lda tf%d,x" % s, "        beq blita_%dn" % s]
        for n in range(8):
            d += ["        lda tr%d_%d,x" % (s, n), "        sta (ln%d),y" % n,
                  "        lda tq%d_%d,x" % (s, n), "        sta pd%d" % n]
        d.append("        jmp r_pnext")
        d.append("blita_%dn:" % s)
        for n in range(8):
            d += ["        lda tr%d_%d,x" % (s, n), "        sta (ln%d),y" % n]
        d.append("        jmp r_nxt")
        d.append("blitb_%d:" % s)
        d += ["        lda tf%d,x" % s, "        beq blitb_%dn" % s]
        for n in range(8):
            d += ["        lda tr%d_%d,x" % (s, n), "        ora pd%d" % n, "        sta (ln%d),y" % n,
                  "        lda tq%d_%d,x" % (s, n), "        sta pd%d" % n]
        d.append("        jmp r_pnext")
        d.append("blitb_%dn:" % s)
        for n in range(8):
            d += ["        lda tr%d_%d,x" % (s, n), "        ora pd%d" % n, "        sta (ln%d),y" % n]
        d.append("        jmp r_nxt")
        d.append("prime_%d:" % s)
        for n in range(8):
            d += ["        lda tq%d_%d,x" % (s, n), "        sta pd%d" % n]
        d += ["        lda tf%d,x" % s, "        bne @p", "        jmp r_nxt", "@p:     jmp r_pnext"]
    # occupancy rows: where each row of each page's map lives
    d.append("occlo:")
    d += ["        .byte " + ",".join("$%02X" % (o & 255) for o in OCC_ROWS[i:i + 10]) for i in range(0, 40, 10)]
    d.append("occhi:")
    d += ["        .byte " + ",".join("$%02X" % (o >> 8) for o in OCC_ROWS[i:i + 10]) for i in range(0, 40, 10)]
    d += bytes_block("logo", logo, lw)
    for lab, data in snd.items():
        d += bytes_block(lab, data)
    with open(os.path.join(outdir, "gen_data.s"), "w") as f:
        f.write("\n".join(d) + "\n")

    preview(os.path.join(outdir, "art_preview.png"), ids, tiles, sprites)
    return ids


def preview(path, ids, tiles, sprites):
    mem = bytearray(0x6000)

    def put(col, y, val, mask=0):
        if 0 <= col < 40 and 0 <= y < 192:
            a = line_addr(y) + col
            mem[a] = (mem[a] & mask) | val

    x = 0
    yrow = 0
    for name, w, h, art in TILE_OBJECTS:
        for start in (x, x + w + 1):
            for ty in range(h):
                for tx in range(w):
                    col = start + tx
                    tid = ids[name] + 2 * (ty * w + tx) + (col & 1)
                    for line in range(8):
                        put(col, yrow + ty * 8 + line, tiles[tid][line])
        x += 2 * w + 3
        if x > 30:
            x = 0
            yrow += 34
    y = 150
    cx = 2
    for name, wb, h, variants in sprites:
        v = len(name) % 7
        data, mask = variants[v]
        for ly in range(h):
            for bx in range(wb):
                put(2 * (cx // 7) + bx, y + ly, data[ly * wb + bx], mask[ly * wb + bx])
        cx += 20
        if cx > 125:
            cx = 2
            y += 14
    render(mem, 0, 4).save(path)


if __name__ == "__main__":
    generate(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build"))
    print("generated")
