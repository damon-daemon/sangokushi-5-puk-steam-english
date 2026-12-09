"""MAPANM.S5 (map animations; format as BTNGRP: tools/s5btn.py) -> English formation chart labels.

At CHART = 0x2f40 (to the end of the file) is the 160x128 radar chart of the formation window
(battle and Military > Formation): a hexagon with six labels, 機動 and 射程 with a number box after
them. The labels are drawn like the battle status bar (tools/s5henv.py: white with shadow on a
dark halo over the 3/5 texture), refilled and redrawn with s5henv.label.

tl/gfx.txt: `CHART:<key><TAB>English`, keys of BOXES.

  s5mapanm.py build          -> build/data/MAPANM.S5
  s5mapanm.py show OUT.png   original and English (local check)"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5btn, s5henv  # noqa: E402

NAME = 'MAPANM.S5'
CHART, W, H = 0x2f40, 160, 128
# key: ((x0, x1, (y0, y1)), alignment)
BOXES = {
    'MOB': ((50, 88, (1, 16)), 'right-3'), 'RNG': ((50, 88, (111, 127)), 'right-3'),   # the game's number box starts at x 86
    'ATK': ((1, 37, (30, 49)), 'center'), 'DEF': ((1, 37, (78, 97)), 'center'),
    'BOWATK': ((123, 159, (30, 49)), 'center'), 'BOWDEF': ((123, 159, (78, 97)), 'center'),
}


def build_px():
    d = open(paths.orig(NAME), 'rb').read()
    px = s5btn.decode(d, CHART, W, H)
    tl = {k[6:]: v for k, v in s5btn.load_tl_all().items() if k.startswith('CHART:')}
    errs, n = [], 0
    for k, (box, align) in BOXES.items():
        en = tl.get(k)
        if en is None:
            continue
        tw = s5btn.text_bits(en)[0] if en.strip() else 0
        if tw > box[1] - box[0] - 4:
            errs.append('CHART:%s %r is %d px > %d' % (k, en, tw, box[1] - box[0] - 4))
            continue
        s5henv.label(px, box, en, align)
        n += 1
    return d, px, errs, n


def build():
    d, px, errs, n = build_px()
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(d[:CHART] + s5btn.encode(px, W, H) + d[CHART + W * H // 2:])
    print('%s: %d chart labels English' % (NAME, n))
    return errs


def show(path):
    from PIL import Image
    im = Image.new('RGB', (2 * W + 8, H), (255, 0, 255))
    for k, px in enumerate((s5btn.decode(open(paths.orig(NAME), 'rb').read(), CHART, W, H), build_px()[1])):
        for y in range(H):
            for x in range(W):
                if px[y][x] is not None:
                    im.putpixel((k * (W + 8) + x, y), (px[y][x] * 36,) * 3)
    im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(path)


def main():
    if sys.argv[1:2] == ['build']:
        sys.exit('\n'.join(build()) or None)
    elif sys.argv[1:2] == ['show']:
        show(sys.argv[2])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
