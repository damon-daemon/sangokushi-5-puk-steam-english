"""FMAP.S5 (small map of the realm: ruler selection, Info; 360x360, format as BTNGRP: tools/s5btn.py)
-> English title.

The vertical title 大三国時代勢力分布図 (black ink on the dithered sea, right edge above the red
seal) is erased (its pixels refilled with the sea's two colours by parity) and the English drawn
in black, rotated 90 degrees clockwise (reads top to bottom, like a book spine), centred on the
old title's column.

tl/gfx.txt: `FMAP:TITLE<TAB>English`

  s5fmap.py build          -> build/data/FMAP.S5
  s5fmap.py show OUT.png   original and English (local check)"""
import os, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5btn  # noqa: E402

NAME = 'FMAP.S5'
W = H = 360
INK = 0
TITLE = (328, 208, 348, 315)        # x0, y0, x1, y1 (exclusive) of the Japanese title
SPAN = (194, 315)                   # rows the English may use (sea above the title, seal below)


def build_px():
    px = s5btn.decode(open(paths.orig(NAME), 'rb').read(), 0, W, H)
    en = s5btn.load_tl_all().get('FMAP:TITLE')
    if en is None:
        return px, []
    x0, y0, x1, y1 = TITLE
    par = [Counter(), Counter()]
    for y in range(y0, y1):
        for x in range(x0, x1):
            if px[y][x] != INK:
                par[(x + y) % 2][px[y][x]] += 1
    bg = [c.most_common(1)[0][0] for c in par]
    for y in range(y0, y1):
        for x in range(x0, x1):
            if px[y][x] == INK:
                px[y][x] = bg[(x + y) % 2]
    if not en.strip():
        return px, []
    tw, ink = s5btn.text_bits(en)
    if tw > SPAN[1] - SPAN[0]:
        return px, ['FMAP:TITLE %r is %d px > %d' % (en, tw, SPAN[1] - SPAN[0])]
    ys = [p[1] for p in ink]
    top, bot = min(ys), max(ys)
    cx = (x0 + x1) // 2
    oy = SPAN[0] + (SPAN[1] - SPAN[0] - tw) // 2
    for x, y in ink:                # clockwise: text x -> screen y, text row -> screen x (mirrored)
        px[oy + x][cx + (bot + top) // 2 - y] = INK
    return px, []


def build():
    px, errs = build_px()
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(s5btn.encode(px, W, H))
    print('%s: title English' % NAME)
    return errs


def show(path):
    from PIL import Image
    im = Image.new('RGB', (2 * W + 8, H), (255, 0, 255))
    for k, px in enumerate((s5btn.decode(open(paths.orig(NAME), 'rb').read(), 0, W, H), build_px()[0])):
        for y in range(H):
            for x in range(W):
                if px[y][x] is not None:
                    im.putpixel((k * (W + 8) + x, y), (px[y][x] * 36,) * 3)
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
