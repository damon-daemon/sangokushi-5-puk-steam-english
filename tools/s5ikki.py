"""IKKIHAI.S5 (duel screen graphics; format as BTNGRP: tools/s5btn.py) -> English.

The file is a 320-px-wide sheet (309,184 bytes = 1,932 rows of 160 bytes + a 64-byte tail kept
as is). The duel's status panel has one baked label, 武力 (war) at LABEL: grey checker
texture (colour 4 / transparent) with white text. It is refilled with the checker (by parity)
and redrawn with s5btn.draw (white, black shadow, centred).

tl/gfx.txt: `IKKI:WAR<TAB>English`.

  s5ikki.py build          -> build/data/IKKIHAI.S5
  s5ikki.py show OUT.png   the label, original and English (local check)"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5btn  # noqa: E402

NAME = 'IKKIHAI.S5'
W = 320
LABEL = (96, 581, 135, 597)     # x0, y0, x1, y1 inclusive: inside the label's dark frame
TEX = 4


def build_px():
    d = open(paths.orig(NAME), 'rb').read()
    h = len(d) // (W // 2)
    px = s5btn.decode(d, 0, W, h)
    en = s5btn.load_tl_all().get('IKKI:WAR')
    errs = []
    if en:
        x0, y0, x1, y1 = LABEL
        tw = s5btn.text_bits(en)[0]
        if tw > x1 - x0 - 3:
            errs.append('IKKI:WAR %r is %d px > %d' % (en, tw, x1 - x0 - 3))
        else:
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    px[y][x] = TEX if (x + y) % 2 == 0 else None
            s5btn.draw(px, en, x0, y0, x1 - x0 + 1, y1 - y0 + 1)
    return d, px, h, errs


def build():
    d, px, h, errs = build_px()
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # only the label's 8-px groups: decode drops the colour bits under the mask (the game draws
    # them: a whole-row re-encode blacked out the panel's transparent part)
    x0, y0, x1, y1 = LABEL
    assert x0 % 8 == 0 and (x1 + 1) % 8 == 0
    o = bytearray(d)
    for y in range(y0, y1 + 1):
        enc = s5btn.encode([px[y]], W, 1)
        a, b = y * W // 2 + x0 // 2, y * W // 2 + (x1 + 1) // 2
        o[a:b] = enc[x0 // 2:(x1 + 1) // 2]
    open(out, 'wb').write(bytes(o))
    print('%s: duel label English' % NAME)
    return errs


def show(path):
    from PIL import Image
    x0, y0, x1, y1 = LABEL
    im = Image.new('RGB', (2 * 60, 30), (255, 0, 255))
    o = s5btn.decode(open(paths.orig(NAME), 'rb').read(), 0, W, 1932)
    for k, px in enumerate((o, build_px()[1])):
        for y in range(y0 - 6, y1 + 6):
            for x in range(x0 - 10, x1 + 10):
                if px[y][x] is not None:
                    im.putpixel((k * 60 + x - x0 + 10 - 5, y - y0 + 6), (px[y][x] * 36,) * 3)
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
