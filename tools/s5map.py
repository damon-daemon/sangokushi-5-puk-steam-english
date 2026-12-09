"""MAP256.S5 (main map, 256 colours) -> English city labels.

Format: 800x592 px, 8 bpp, 16x16 tiles stored column by column (50 columns of 37 tiles; the
game reads it in 50 strips at 0x491710). Palette PAL256.S5: 4 seasons x 213 colours for the
indices 32..244, 3 bytes each in the order (B?) G B R -> RGB = (b1, b2, b0).
The 47 city names are baked into the map: white (74 and two brighter greys) with a black (244)
drop shadow. Each label is erased (its pixels refilled with terrain sampled from nearby
unmasked pixels, seeded so the build is reproducible) and the English name (tl/names/cities.txt)
is drawn centred on the old label: white with a black outline.

  s5map.py build          -> build/data/MAP256.S5
  s5map.py show OUT.png   original and English (local check)"""
import os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5btn  # noqa: E402

NAME, PAL = 'MAP256.S5', 'PAL256.S5'
W, H, TC, TR = 800, 592, 50, 37
WHITE, BLACK = 74, 244
# label boxes (x0, y0, x1, y1 inclusive, found from the white pixels) -> city id (tl/names/cities.txt)
LABELS = [
    (57, 59, 86, 72, 15), (481, 77, 510, 89, 2), (601, 85, 630, 95, 1), (409, 118, 438, 129, 3),
    (753, 108, 782, 120, 0), (580, 158, 609, 169, 4), (209, 166, 238, 177, 13),
    (106, 189, 134, 200, 14), (537, 183, 565, 193, 5), (473, 200, 486, 211, 6),
    (90, 237, 118, 248, 38), (665, 230, 694, 241, 7), (185, 244, 213, 256, 37),
    (265, 250, 294, 261, 12), (321, 244, 350, 256, 11), (377, 249, 405, 260, 10),
    (585, 245, 613, 256, 8), (426, 277, 452, 288, 18), (489, 275, 517, 288, 9),
    (617, 292, 646, 304, 17), (113, 315, 142, 328, 39), (281, 315, 310, 328, 24),
    (393, 302, 406, 314, 21), (529, 309, 542, 320, 19), (353, 325, 382, 336, 22),
    (57, 351, 86, 363, 40), (393, 359, 422, 372, 23), (457, 340, 486, 352, 20),
    (553, 340, 582, 352, 31), (682, 341, 710, 352, 16), (649, 391, 677, 403, 32),
    (105, 404, 134, 416, 42), (225, 405, 254, 416, 41), (393, 412, 422, 424, 26),
    (537, 404, 566, 416, 35), (737, 403, 750, 417, 33), (346, 436, 374, 448, 27),
    (457, 420, 486, 432, 25), (401, 475, 430, 488, 28), (544, 468, 574, 480, 46),
    (713, 469, 742, 480, 34), (25, 492, 54, 504, 43), (513, 483, 542, 496, 36),
    (345, 516, 374, 528, 30), (385, 549, 414, 560, 29), (481, 540, 510, 552, 45),
    (9, 565, 38, 577, 44),
]


def decode(d):
    px = [[0] * W for _ in range(H)]
    for c in range(TC):
        for r in range(TR):
            t = (c * TR + r) * 256
            for y in range(16):
                row = px[r * 16 + y]
                row[c * 16:c * 16 + 16] = d[t + y * 16:t + y * 16 + 16]
    return px


def encode(px):
    out = bytearray(W * H)
    for c in range(TC):
        for r in range(TR):
            t = (c * TR + r) * 256
            for y in range(16):
                out[t + y * 16:t + y * 16 + 16] = bytes(px[r * 16 + y][c * 16:c * 16 + 16])
    return bytes(out)


def palette(season=0):
    p = open(paths.orig(PAL), 'rb').read()[season * 639:(season + 1) * 639]
    pal = [(0, 0, 0)] * 256
    for i in range(213):
        b0, b1, b2 = p[i * 3:i * 3 + 3]
        pal[32 + i] = (b1, b2, b0)
    return pal


def city_names():
    out = {}
    for ln in open(os.path.join(paths.TL, 'names', 'cities.txt'), encoding='utf-8'):
        if ln[:1].isdigit() and '\t' in ln:
            i, en = ln.rstrip('\n').split('\t', 1)
            out[int(i)] = en
    return out


def build_px():
    px = decode(open(paths.orig(NAME), 'rb').read())
    pal = palette()
    bright = {i for i in range(32, 245) if sum(pal[i]) > 450}
    rnd = random.Random(5)
    names = city_names()
    for x0, y0, x1, y1, city in LABELS:
        # 1. erase: label pixels in the box (shadow reaches 2 px right / down)
        mask = {(x, y) for y in range(y0 - 1, y1 + 3) for x in range(x0 - 1, x1 + 3)
                if px[y][x] in bright or px[y][x] == BLACK}
        for x, y in sorted(mask, key=lambda p: (p[1], p[0])):
            for r in range(2, 9):
                cand = [(x + dx, y + dy) for dx in range(-r, r + 1) for dy in (-r // 2, 0, r // 2, r)
                        if (x + dx, y + dy) not in mask and 0 <= x + dx < W and 0 <= y + dy < H
                        and px[y + dy][x + dx] not in bright and px[y + dy][x + dx] != BLACK]
                if cand:
                    cx, cy = rnd.choice(cand)
                    px[y][x] = px[cy][cx]
                    break
        # 2. English, centred on the old label, white with a black outline
        en = names[city]
        tw, ink = s5btn.text_bits(en)
        ys = [p[1] for p in ink]
        ox = (x0 + x1 + 1 - tw) // 2
        oy = (y0 + y1 + 1 - (max(ys) - min(ys) + 1)) // 2 - min(ys)
        pts = {(ox + x, oy + y) for x, y in ink}
        halo = {(x + dx, y + dy) for x, y in pts for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - pts
        for x, y in halo | {(x + 1, y + 1) for x, y in pts} - pts:
            if 0 <= x < W and 0 <= y < H:
                px[y][x] = BLACK
        for x, y in pts:
            px[y][x] = WHITE
    return px


def build():
    out = os.path.join(paths.BUILD, 'data', NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(encode(build_px()))
    print('%s: %d city labels English' % (NAME, len(LABELS)))
    return []


def show(path, crop=None):
    from PIL import Image
    pal = palette()
    ims = []
    for px in (decode(open(paths.orig(NAME), 'rb').read()), build_px()):
        im = Image.new('RGB', (W, H))
        im.putdata([pal[v] for row in px for v in row])
        ims.append(im.crop(crop) if crop else im)
    w, h = ims[0].size
    out = Image.new('RGB', (w, h * 2 + 4))
    out.paste(ims[0], (0, 0))
    out.paste(ims[1], (0, h + 4))
    out.resize((out.width * 2, out.height * 2), Image.NEAREST).save(path)


def main():
    if sys.argv[1:2] == ['build']:
        build()
    elif sys.argv[1:2] == ['show']:
        show(sys.argv[2], tuple(map(int, sys.argv[3:7])) if len(sys.argv) > 6 else None)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
