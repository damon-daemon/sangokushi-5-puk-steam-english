"""MAINWIN.S5 (main panel, 272x304, format as BTNGRP: tools/s5btn.py) -> English labels.

The panel labels are baked into the image. Each one is erased (box filled with the panel's
texture or the button face) and our English is drawn centred in the box: white (7) with the
black shadow, plus a halo of 2 on the textured panel and the tabs (as the original).

tl/gfx.txt: `WIN:<key><TAB>English` with the keys of BOXES below.

  s5win.py build           -> build/data/MAINWIN.S5
  s5win.py show OUT.png    original and English side by side (local check)"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5btn  # noqa: E402

NAME = 'MAINWIN.S5'
W, H = 272, 304
TEX, TAB, ROOM = 'tex', 'tab', 'room'
# key: (x0, y0, x1, y1) erase box (exclusive end), fill style
BOXES = {
    'YEAR': (104, 8, 120, 24, TEX), 'MONTH': (132, 8, 152, 24, TEX),
    'RULER': (76, 32, 117, 48, TEX), 'ADVISOR': (76, 52, 117, 68, TEX),
    'GOLD': (76, 71, 117, 89, TEX), 'FOOD': (76, 91, 117, 108, TEX),
    'SELL': (188, 33, 230, 50, TEX), 'BUY': (188, 52, 230, 67, TEX),
    'OFFICERS': (182, 72, 238, 87, TEX), 'CITIES': (182, 92, 246, 107, TEX),
    'DIPLOMACY': (19, 199, 54, 215, ROOM), 'PLOTS': (12, 233, 46, 247, ROOM),
    'SPECIAL': (3, 263, 38, 279, ROOM), 'MILITARY': (215, 199, 258, 215, ROOM),
    'PERSONNEL': (223, 233, 263, 247, ROOM), 'DOMESTIC': (231, 263, 267, 279, ROOM),
}
# the same buttons as separate images in BTNGRP.S5 (redrawn over the panel): 26 images 40x24 at
# i * 480, normal / pressed pairs (pressed: text 1 px lower) in this order
BTN_IMAGES = ['TAB0', 'TAB1', 'TAB2', 'TAB4', 'TAB5', 'TAB3', 'TAB6',
              'DIPLOMACY', 'MILITARY', 'PLOTS', 'PERSONNEL', 'SPECIAL', 'DOMESTIC']
for i in range(7):    # the 7 tabs: face x = 12 + 36 i .. 43 + 36 i
    BOXES['TAB%d' % i] = (12 + 36 * i, 123, 44 + 36 * i, 140, TAB)


def fill(px, box):
    x0, y0, x1, y1, st = box
    for y in range(y0, y1):
        for x in range(x0, x1):
            if st == TEX:
                px[y][x] = 1 if (x + y) % 2 else 3
            elif st == ROOM:
                px[y][x] = 5 if (x + y) % 2 else 4
            else:
                px[y][x] = 3


def text(px, box, en):
    x0, y0, x1, y1, st = box
    tw, ink = s5btn.text_bits(en)
    ys = [p[1] for p in ink] or [0]
    th = max(ys) - min(ys) + 1
    ox = x0 + (x1 - x0 - tw - 1) // 2
    oy = y0 + (y1 - y0 - th - 1) // 2 - min(ys)
    pts = {(ox + x, oy + y) for x, y in ink}
    sh = {(x + dx, y + dy) for x, y in pts for dx, dy in ((1, 1), (1, 0), (0, 1))} - pts
    if st != ROOM:
        body = pts | sh
        halo = {(x + dx, y + dy) for x, y in body for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - body
        for x, y in halo:
            if x0 <= x < x1 and y0 <= y < y1:
                px[y][x] = 2
    for x, y in sh:
        px[y][x] = s5btn.SHADOW
    for x, y in pts:
        px[y][x] = s5btn.WHITE
    return tw


def build():
    d = open(paths.orig(NAME), 'rb').read()
    px = s5btn.decode(d, 0, W, H)
    tl = {k[4:]: v for k, v in s5btn.load_tl_all().items() if k.startswith('WIN:')}
    errs, n = [], 0
    for k, box in BOXES.items():
        en = tl.get(k)
        if en is None:
            continue
        tw = s5btn.text_bits(en)[0]
        if tw > box[2] - box[0] - 1:
            errs.append('WIN:%s %r is %d px > %d' % (k, en, tw, box[2] - box[0] - 1))
            continue
        fill(px, box)
        if en.strip():
            text(px, box, en)
        n += 1
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(s5btn.encode(px, W, H))
    print('%s: %d labels English' % (NAME, n))
    # BTNGRP.S5 as written by s5btn.build()
    bf = os.path.join(paths.BUILD, 'data', s5btn.NAME)
    b = bytearray(open(bf, 'rb').read())
    for j, k in enumerate(BTN_IMAGES):
        en = tl.get(k)
        if en is None or k not in BOXES or BOXES[k][2] - BOXES[k][0] - 1 < s5btn.text_bits(en)[0]:
            continue
        st = BOXES[k][4]
        for pressed in (0, 1):
            off = (2 * j + pressed) * 480
            img = s5btn.decode(b, off, 40, 24)
            box = (2, 4 + pressed, 34, 20 + pressed, st)
            fill(img, box)
            if en.strip():
                text(img, box, en)
            b[off:off + 480] = s5btn.encode(img, 40, 24)
    open(bf, 'wb').write(bytes(b))
    return errs


def show(path):
    from PIL import Image
    im = Image.new('RGB', (W * 2 + 8, H), (255, 0, 255))
    for k, f in enumerate((paths.orig(NAME), os.path.join(paths.BUILD, 'data', NAME))):
        px = s5btn.decode(open(f, 'rb').read(), 0, W, H)
        for y in range(H):
            for x in range(W):
                if px[y][x] is not None:
                    im.putpixel((k * (W + 8) + x, y), (px[y][x] * 36,) * 3)
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(path)


def main():
    a = sys.argv[1:]
    if a[:1] == ['build']:
        errs = build()
        for e in errs:
            print('!', e)
        sys.exit(1 if errs else 0)
    elif a[:1] == ['show'] and len(a) > 1:
        show(a[1])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
