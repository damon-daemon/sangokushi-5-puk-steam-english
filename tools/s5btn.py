"""BTNGRP.S5 (button graphics) -> English.

Format (raw, loaded whole into the image pool 0x4dd0fc; draw 0x485ac0): images at fixed offsets,
w x h pixels stored row by row, 4 bytes per 8-pixel group: 3 colour planes (bit 7 = left
pixel; colour = p0 | p1 << 1 | p2 << 2) and a mask byte (1 = opaque). Offsets and sizes come
from the code (button constructor 0x485a00(id, x, y, w, h, image, pressed image, ...)).

  0x3680 / 0x3810   決定 button 40x20, normal / pressed       (BTN:OK)
  0x39a0 / 0x3b30   中止 button 40x20                          (BTN:CANCEL)
  0x3cc0            4 blank 32x24 button faces
  0x42c0 + i*256    96 label overlays 32x16 (i = 0..95): white text (7) with a black shadow (0)
                    on transparent; drawn over a blank face (command panel, sub-menus, lists)
  0xaf40 / 0xb040 / 0xb140   3 more label overlays: エディット, 条件 (scenario edit menus), 戦績
                    (officer card)                             (BTN:EDIT, BTN:TERMS, BTN:RECORD)

tl/gfx.txt: `BTN:<i><TAB>English` for label i, `BTN:OK` / `BTN:CANCEL` for the two buttons.
Text is drawn with our pixel font (tools/pixfont.py); a label wider than 32 px is drawn with
the letter spacing removed, and is an error if still too wide.

  s5btn.py build           -> build/data/BTNGRP.S5
  s5btn.py sheet OUT.png   all labels, original and English (local check)"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, pixfont  # noqa: E402

NAME = 'BTNGRP.S5'
GFX = os.path.join(paths.TL, 'gfx.txt')
LABELS, NLAB, LW, LH = 0x42c0, 96, 32, 16
EXTRA = {'EDIT': 0xaf40, 'TERMS': 0xb040, 'RECORD': 0xb140}
BUTTONS = {'OK': (0x3680, 0x3810), 'CANCEL': (0x39a0, 0x3b30)}
CALC, CALC_BUTTONS = 'CALC.S5', {'OK': (0x6780, 0x6910), 'CANCEL': (0x6aa0, 0x6c30)}
BW, BH = 40, 20
WHITE, SHADOW, FACE = 7, 0, 4


def decode(d, off, w, h):
    """-> rows of pixel values (None = transparent)"""
    g = (w + 7) // 8
    out = []
    for y in range(h):
        row = []
        for gg in range(g):
            p = d[off + (y * g + gg) * 4:off + (y * g + gg) * 4 + 4]
            for x in range(8):
                b = 7 - x
                v = (p[0] >> b & 1) | (p[1] >> b & 1) << 1 | (p[2] >> b & 1) << 2
                row.append(v if p[3] >> b & 1 else None)
        out.append(row[:w])
    return out


def encode(px, w, h):
    g = (w + 7) // 8
    out = bytearray()
    for y in range(h):
        for gg in range(g):
            p = [0, 0, 0, 0]
            for x in range(8):
                xx = gg * 8 + x
                v = px[y][xx] if xx < w else None
                if v is None:
                    continue
                b = 7 - x
                p[3] |= 1 << b
                for k in range(3):
                    if v >> k & 1:
                        p[k] |= 1 << b
            out += bytes(p)
    return bytes(out)


def load_tl_all():
    out = {}
    if os.path.exists(GFX):
        for ln in open(GFX, encoding='utf-8'):
            if '\t' in ln and not ln.startswith('#'):
                k, en = ln.rstrip('\n').split('\t', 1)
                out[k] = en
    return out


def load_tl():
    out = {}
    if os.path.exists(GFX):
        for ln in open(GFX, encoding='utf-8'):
            if ln.startswith('BTN:') and '\t' in ln:
                k, en = ln.rstrip('\n').split('\t', 1)
                out[k[4:]] = en
    return out


BASELINE = 11                   # pixfont: caps rows 3..11, descenders to 14


def text_bits(en):
    """-> (width, set of (x, y) ink pixels) with our font; spacing 1 or 0 to fit 32 px"""
    g = pixfont.glyphs()
    for tight in (0, 1):
        ink, x = set(), 0
        for c in en:
            rows, adv = g[c]
            for y, r in enumerate(rows):
                for xx in range(8):
                    if r >> (7 - xx) & 1:
                        ink.add((x + xx, y))
            x += adv - tight if c != ' ' else adv
        w = max((p[0] for p in ink), default=-1) + 1
        if w <= LW - 1 or tight:
            return w, ink


def draw(px, en, x0, y0, w, h, clip=None):
    """white text with the black shadow (+1, +1 and +1, 0), centred in the box (x0, y0, w, h)"""
    tw, ink = text_bits(en)
    ys = [p[1] for p in ink] or [0]
    th = min(max(ys), BASELINE) - min(ys) + 1      # centred without descenders (same
    ox = x0 + (w - tw - 1) // 2                     # baseline as their neighbours), lifted
    oy = y0 + (h - th - 1) // 2 - min(ys)           # only if a descender + shadow won't fit
    oy = min(oy, y0 + h - 2 - max(ys))
    W, H = len(px[0]), len(px)
    for dx, dy in ((1, 1), (1, 0), (0, 1)):
        for x, y in ink:
            X, Y = ox + x + dx, oy + y + dy
            if 0 <= X < W and 0 <= Y < H and (x + dx, y + dy) not in ink:
                px[Y][X] = SHADOW
    for x, y in ink:
        X, Y = ox + x, oy + y
        if 0 <= X < W and 0 <= Y < H:
            px[Y][X] = WHITE
    return tw


def label(en):
    px = [[None] * LW for _ in range(LH)]
    tw = draw(px, en, 0, 0, LW, LH)
    return encode(px, LW, LH), tw


def button(d, off, en, pressed):
    px = decode(d, off, BW, BH)
    s = 1 if pressed else 0
    x0, y0, x1, y1 = 2 + s, 2 + s, 37 + s, 16 + s    # the face inside the bevel
    for y in range(y0, y1):
        for x in range(x0, x1):
            px[y][x] = FACE
    draw(px, en, x0, y0, x1 - x0, y1 - y0)
    return encode(px, BW, BH)


def build():
    d = bytearray(open(paths.orig(NAME), 'rb').read())
    tl = load_tl()
    errs, n = [], 0
    for i in range(NLAB):
        en = tl.get(str(i))
        if not en:
            continue
        b, tw = label(en)
        if tw > LW:
            errs.append('BTN:%d %r is %d px > %d' % (i, en, tw, LW))
            continue
        d[LABELS + i * 256:LABELS + (i + 1) * 256] = b
        n += 1
    for k, a in EXTRA.items():
        en = tl.get(k)
        if not en:
            continue
        b, tw = label(en)
        if tw > LW:
            errs.append('BTN:%s %r is %d px > %d' % (k, en, tw, LW))
            continue
        d[a:a + 256] = b
        n += 1
    for k, (a, b) in BUTTONS.items():
        en = tl.get(k)
        if en:
            d[a:a + BW * BH // 2] = button(d, a, en, False)
            d[b:b + BW * BH // 2] = button(d, b, en, True)
            n += 1
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(bytes(d))
    print('%s: %d images English' % (NAME, n))
    # CALC.S5 (number pad: battle food, trade amounts) has the same 決定 / 中止 buttons,
    # byte for byte, at CALC_BUTTONS: copies of ours
    c = bytearray(open(paths.orig(CALC), 'rb').read())
    for k, (a, b) in BUTTONS.items():
        for src, dst in zip((a, b), CALC_BUTTONS[k]):
            c[dst:dst + BW * BH // 2] = d[src:src + BW * BH // 2]
    open(os.path.join(paths.BUILD, 'data', CALC), 'wb').write(bytes(c))
    return errs


def sheet(path):
    from PIL import Image
    o = open(paths.orig(NAME), 'rb').read()
    n = open(os.path.join(paths.BUILD, 'data', NAME), 'rb').read()
    pal = [(i * 36,) * 3 for i in range(8)]
    im = Image.new('RGB', (10 * 80, (NLAB + 9) // 10 * 20 + 50), (255, 0, 255))
    for i in range(NLAB):
        for k, d in enumerate((o, n)):
            px = decode(d, LABELS + i * 256, LW, LH)
            for y in range(LH):
                for x in range(LW):
                    if px[y][x] is not None:
                        im.putpixel((i % 10 * 80 + k * 36 + x, i // 10 * 20 + y), pal[px[y][x]])
    for j, (a, b) in enumerate(BUTTONS.values()):
        for k, off in enumerate((a, b)):
            px = decode(n, off, BW, BH)
            for y in range(BH):
                for x in range(BW):
                    if px[y][x] is not None:
                        im.putpixel((j * 100 + k * 46 + x, (NLAB + 9) // 10 * 20 + 10 + y), pal[px[y][x]])
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(path)


def main():
    a = sys.argv[1:]
    if a[:1] == ['build']:
        errs = build()
        for e in errs:
            print('!', e)
        sys.exit(1 if errs else 0)
    elif a[:1] == ['sheet'] and len(a) > 1:
        sheet(a[1])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
