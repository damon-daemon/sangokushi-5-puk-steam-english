"""GRAPH.S5 (format as BTNGRP: tools/s5btn.py) -> English season marks.

GRAPH.S5 holds the throne-room officer sprites and, at 0x3000 + season * 0x80, the season mark
of the main panel: 16x16, a kanji (white 7, black shadow 0) on a coloured background (one colour
or a checkerboard of two) with a border on the top row and the left column. Our 3-letter
abbreviation is drawn with the small font below (the normal one is too wide for 16 px):
white with the black shadow (+1, +1), centred.

tl/gfx.txt: `SEASON:<0-3><TAB>English` (0 spring .. 3 winter), `GRAPH:YEAR` / `GRAPH:MONTH` (年 月 of the
turn display, normal font), `BTN:OFFICERS` (the 将 toggle of the main
panel that opens the city's officer list: BTNGRP.S5, 20x20); letters of MINI only.

  s5graph.py build           -> build/data/GRAPH.S5
  s5graph.py show OUT.png    original and English (local check)"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5btn  # noqa: E402

NAME = 'GRAPH.S5'
SEASONS, SW = 0x3000, 16
OVERLAYS = {'YEAR': 0x3a70, 'MONTH': 0x3af0}   # 年 月 after the turn's year / month: 16x16, transparent
OFF_TOGGLE = (0x30c0, 0x31b0)     # BTNGRP.S5: 将 toggle 20x20 (24 wide), normal / pressed
WHITE, SHADOW = 7, 0
# 9-row cells: capitals rows 0-6, x-height rows 2-6, descenders rows 7-8
MINI = {
    'S': ['.###', '#...', '#...', '.##.', '...#', '...#', '###.', '....', '....'],
    'A': ['.##.', '#..#', '#..#', '####', '#..#', '#..#', '#..#', '....', '....'],
    'W': ['#...#', '#...#', '#...#', '#.#.#', '#.#.#', '#.#.#', '.#.#.', '.....', '.....'],
    'p': ['....', '....', '###.', '#..#', '#..#', '#..#', '###.', '#...', '#...'],
    'r': ['...', '...', '#.#', '##.', '#..', '#..', '#..', '...', '...'],
    'u': ['...', '...', '#.#', '#.#', '#.#', '#.#', '.##', '...', '...'],
    'm': ['.....', '.....', '##.#.', '#.#.#', '#.#.#', '#.#.#', '#.#.#', '.....', '.....'],
    't': ['...', '.#.', '###', '.#.', '.#.', '.#.', '..#', '...', '...'],
    'i': ['.', '#', '.', '#', '#', '#', '#', '.', '.'],
    'n': ['....', '....', '###.', '#..#', '#..#', '#..#', '#..#', '....', '....'],
    'O': ['.##.', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.', '.....', '.....'],
    'f': ['.##', '#..', '###', '#..', '#..', '#..', '#..', '...', '...'],
}


def mini_bits(en):
    ink, x = set(), 0
    for c in en:
        g = MINI[c]
        for y, row in enumerate(g):
            for xx, ch in enumerate(row):
                if ch == '#':
                    ink.add((x + xx, y))
        x += len(g[0]) + 1
    return x - 1, ink


def mini_label(px, box, en, edges=()):
    """erase the kanji in box (x0, y0, x1, y1 exclusive: its background is one colour or a
    checkerboard of two, found by parity) and draw en centred; edges = columns outside the box
    the kanji touch: refilled with their usual pattern by row parity"""
    from collections import Counter
    x0, y0, x1, y1 = box
    par = [Counter(), Counter()]
    for y in range(y0, y1):
        for x in range(x0, x1):
            if px[y][x] not in (WHITE, SHADOW, None):
                par[(x + y) % 2][px[y][x]] += 1
    bg = [c.most_common(1)[0][0] for c in par]
    for y in range(y0, y1):
        for x in range(x0, x1):
            px[y][x] = bg[(x + y) % 2]
    for x in edges:
        col = [Counter(px[y][x] for y in range(y0, y1) if y % 2 == p) for p in (0, 1)]
        for y in range(y0, y1):
            px[y][x] = col[y % 2].most_common(1)[0][0]
    tw, ink = mini_bits(en)
    ys = [p[1] for p in ink]
    th = max(ys) - min(ys) + 1
    ox = x0 + (x1 - x0 - tw) // 2
    oy = y0 + (y1 - y0 - th) // 2 - min(ys)
    for x, y in ink:
        if (x + 1, y + 1) not in ink:
            px[oy + y + 1][ox + x + 1] = SHADOW
    for x, y in ink:
        px[oy + y][ox + x] = WHITE


def check(key, en, width):
    bad = [c for c in en if c not in MINI]
    if bad or mini_bits(en)[0] > width:
        return ['%s %r: letters %r not in s5graph.MINI or wider than %d px' % (key, en, bad, width)]
    return []


def build():
    d = bytearray(open(paths.orig(NAME), 'rb').read())
    tl = s5btn.load_tl_all()
    errs, n = [], 0
    for s in range(4):
        en = tl.get('SEASON:%d' % s)
        if en is None or check('SEASON:%d' % s, en, 14):
            errs += check('SEASON:%d' % s, en, 14) if en else []
            continue
        off = SEASONS + s * 0x80
        px = s5btn.decode(d, off, SW, SW)
        mini_label(px, (1, 1, 15, 15), en, edges=(0, 15))
        d[off:off + 0x80] = s5btn.encode(px, SW, SW)
        n += 1
    for k, off in OVERLAYS.items():     # normal font, white with the black shadow
        en = tl.get('GRAPH:' + k)
        if en is None:
            continue
        tw = s5btn.text_bits(en)[0]
        if tw > 15:
            errs.append('GRAPH:%s %r is %d px > 15' % (k, en, tw))
            continue
        px = [[None] * SW for _ in range(SW)]
        s5btn.draw(px, en, 0, 0, SW, SW)
        d[off:off + 0x80] = s5btn.encode(px, SW, SW)
        n += 1
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(bytes(d))
    print('%s: %d images English' % (NAME, n))
    # BTNGRP.S5 as written by s5btn / s5win: the officer-list toggle (将) next to the city name
    en = tl.get('BTN:OFFICERS')
    if en is not None and not check('BTN:OFFICERS', en, 14):
        bf = os.path.join(paths.BUILD, 'data', s5btn.NAME)
        b = bytearray(open(bf, 'rb').read())
        for off, box in ((OFF_TOGGLE[0], (2, 2, 17, 17)), (OFF_TOGGLE[1], (3, 3, 18, 18))):
            px = s5btn.decode(b, off, 24, 20)
            mini_label(px, box, en)
            b[off:off + 240] = s5btn.encode(px, 24, 20)
        open(bf, 'wb').write(bytes(b))
    elif en is not None:
        errs += check('BTN:OFFICERS', en, 14)
    return errs


def show(path):
    from PIL import Image
    im = Image.new('RGB', (4 * 20, 40), (255, 0, 255))
    for k, f in enumerate((paths.orig(NAME), os.path.join(paths.BUILD, 'data', NAME))):
        d = open(f, 'rb').read()
        for s in range(4):
            px = s5btn.decode(d, SEASONS + s * 0x80, SW, SW)
            for y in range(SW):
                for x in range(SW):
                    if px[y][x] is not None:
                        im.putpixel((s * 20 + x, k * 20 + y), (px[y][x] * 36,) * 3)
    im.resize((im.width * 6, im.height * 6), Image.NEAREST).save(path)


def main():
    if sys.argv[1:2] == ['build']:
        sys.exit('\n'.join(build()) or None)
    elif sys.argv[1:2] == ['show']:
        show(sys.argv[2])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
