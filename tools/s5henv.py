"""HENV.S5 (battle screen status bar pieces; format as BTNGRP: tools/s5btn.py) -> English labels.

HENV.S5 decodes as a 640 px wide sheet (96 rows). Rows 21..65 hold the two lines of the battle
status bar (attacker / defender): name box, 軍 部隊 [n] 兵士 [n] 兵糧 [n], and the date pieces
年 月 / 残り日数 [n] (the game blits the pieces to their places). Transparent holes are where the
game prints names and numbers. The labels are white (7) with a black shadow (0) on a dark blob
(1, with a 1/3 dithered rim) on the 3/5 texture. Each label box is refilled with the texture and
our English drawn left-aligned in it the same way.

tl/gfx.txt: `HENV:<key><TAB>English`, keys of BOXES.

  s5henv.py build          -> build/data/HENV.S5
  s5henv.py show OUT.png   original and English (local check)"""
import os, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5btn  # noqa: E402

NAME = 'HENV.S5'
W, H = 640, 96
WHITE, SHADOW, DARK, MID = 7, 0, 1, 3
L1, L2 = (25, 45), (45, 65)            # rows of the two lines (exclusive end; edge rows: halo only)
# key: (x0, x1 exclusive, rows): the label's area between the transparent holes
BOXES = {
    'ARMY1': (64, 88, L1), 'UNITS1': (88, 127, L1), 'TROOPS1': (152, 191, L1), 'FOOD1': (248, 287, L1),
    'ARMY2': (64, 88, L2), 'UNITS2': (88, 127, L2), 'TROOPS2': (152, 191, L2), 'FOOD2': (248, 287, L2),
    'YEAR': (545, 560, L1), 'MONTH': (577, 600, L1), 'DAYS': (515, 591, L2),
}


def label(px, box, en, align='left'):
    """refill box (x0, x1, (y0, y1)) with the 3/5 texture, draw en (left: from x0 + 3, centre,
    right: ending at x1 - 2) white with shadow on a dark halo"""
    x0, x1, (y0, y1) = box
    par = [Counter(), Counter()]
    for y in range(y0, y1):
        for x in range(x0, x1):
            if px[y][x] in (3, 5):
                par[(x + y) % 2][px[y][x]] += 1
    bg = [c.most_common(1)[0][0] for c in par]
    for y in range(y0, y1):
        for x in range(x0, x1):
            edge = y in (y0, y1 - 1)        # rows shared with the bar's border: only the halo
            if px[y][x] is not None and (not edge or px[y][x] == DARK):
                px[y][x] = bg[(x + y) % 2]
    if not en.strip():
        return
    tw, ink = s5btn.text_bits(en)
    ys = [p[1] for p in ink]
    th = max(ys) - min(ys) + 1
    ox = {'left': x0 + 3, 'center': (x0 + x1 - tw) // 2, 'right': x1 - 2 - tw, 'right-3': x1 - 5 - tw}[align]
    oy = y0 + (y1 - y0 - th) // 2 - min(ys)
    pts = {(ox + x, oy + y) for x, y in ink}
    sh = {(x + dx, y + dy) for x, y in pts for dx, dy in ((1, 1), (1, 0), (0, 1))} - pts
    body = pts | sh
    ring1 = {(x + dx, y + dy) for x, y in body for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - body
    ring2 = {(x + dx, y + dy) for x, y in ring1 | body for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - body - ring1
    for (x, y), v in [(p, MID if (p[0] + p[1]) % 2 else DARK) for p in ring2] + [(p, DARK) for p in ring1]:
        if x0 <= x < x1 and y0 < y < y1 - 1 and px[y][x] is not None:
            px[y][x] = v
    for x, y in sh:
        px[y][x] = SHADOW
    for x, y in pts:
        px[y][x] = WHITE


def build_px():
    px = s5btn.decode(open(paths.orig(NAME), 'rb').read(), 0, W, H)
    tl = {k[5:]: v for k, v in s5btn.load_tl_all().items() if k.startswith('HENV:')}
    errs, n = [], 0
    for k, box in BOXES.items():
        en = tl.get(k)
        if en is None:
            continue
        tw = s5btn.text_bits(en)[0] if en.strip() else 0
        if tw > box[1] - box[0] - 5:
            errs.append('HENV:%s %r is %d px > %d' % (k, en, tw, box[1] - box[0] - 5))
            continue
        label(px, box, en)
        n += 1
    return px, errs, n


def build():
    px, errs, n = build_px()
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(s5btn.encode(px, W, H))
    print('%s: %d labels English' % (NAME, n))
    return errs


def show(path):
    from PIL import Image
    im = Image.new('RGB', (W, 2 * 48), (255, 0, 255))
    for k, px in enumerate((s5btn.decode(open(paths.orig(NAME), 'rb').read(), 0, W, H), build_px()[0])):
        for y in range(20, 66):
            for x in range(W):
                if px[y][x] is not None:
                    im.putpixel((x, k * 48 + y - 20), (px[y][x] * 36,) * 3)
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(path)


def main():
    if sys.argv[1:2] == ['build']:
        sys.exit('\n'.join(build()) or None)
    elif sys.argv[1:2] == ['show']:
        show(sys.argv[2])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
