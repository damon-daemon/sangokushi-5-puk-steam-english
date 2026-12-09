"""Translation files for MESSAGE.S5 (port of the PS1 project's tools/tl.py).

The unit is a segment (s5msg.segments): a chain of Japanese text runs and inline tokens,
between structural codes; the English replaces the whole segment. Most English comes from
the PS1 translation (tools/ps1tm.py import).

tl/msg/BB.txt holds the English of block BB, one record per segment (s5msg.segments):

    # comment
    @<id>            segment 0 of message <id> (= block * 1000 + index)
    @<id>.<n>        segment n
    English text, possibly over several physical lines (joined with spaces).

  \\n  forced line break     \\s  a space (edge spaces are stripped otherwise)
  =   keep the Japanese    {C26} insert block-0 word 26   {v01} print variable 01
  %s %u %lu   printf fields: same ones in the same order; no other '%'

Translation memory: a segment without English takes the English of a segment with the
same Japanese (explicit English always wins).

usage:
    tl.py show  BB [from] [to] [--todo]   Japanese segments (ids are local indexes)
    tl.py apply BB batch.txt              validate a batch, merge it into tl/msg/BB.txt
    tl.py check [BB]                      validate tl/ against orig/MESSAGE.S5
    tl.py stats
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5msg, text

TL_MSG = os.path.join(paths.TL, 'msg')
_TOK = re.compile(r'\{C(\d+)\}|\{v([0-9A-Fa-f]{2})\}')
_REC = re.compile(r'@(\d+)(?:\.(\d+))?\s*$')
_FIELD = re.compile(r'%[-0-9]*l?[sdu]')
SEG_MAX = 500           # bytes per segment (guard; the PC's limits are not known yet)
# Items the game draws left-aligned in a box as wide as the Japanese, which is centered with
# spaces (main menu): the English gets leading spaces to center it by pixel width.
CENTER = set()   # none so far: the main menu buttons center by themselves (hook/text.c)
_ADV = None


def en_px(en):
    global _ADV
    if _ADV is None:
        import pixfont
        _ADV = {c: w for c, (_, w) in pixfont.glyphs().items()}
    return sum(_ADV.get(c, 8) for c in en.replace('\\s', ' '))


def jp_px(jp):
    """Width of a Japanese segment line as the game draws it: the message reader makes
    half-width kana full-width (16 px, dakuten joined), ESC x switches are 0 wide."""
    s = re.sub(r'\{1B\}.', '', _TOK.sub('', text.readable(jp)))
    return sum(0 if c in 'ﾞﾟ' else 8 if ' ' <= c <= '~' else 16 for c in s.split('\n')[0])


def center(jp, en):
    pad = max(0, (jp_px(jp) - en_px(en)) // 2)
    return '\\s' * int(round(pad / en_px(' '))) + en


def jp_block(blocks, b):
    """{(id, n): (pieces, Japanese string)} of block b."""
    out = {}
    for i, e in enumerate(blocks[b]):
        n = 0
        for kind, v in s5msg.segments(e):
            if kind == 'seg':
                out[(b * 1000 + i, n)] = (v, s5msg.seg_str(v))
                n += 1
    return out


def tl_path(b):
    return os.path.join(TL_MSG, '%02d.txt' % b)


def parse_tl(path):
    """-> {(id, n): English or '='}"""
    out, key, buf = {}, None, []

    def flush():
        if key is not None:
            out[key] = ' '.join(x.strip() for x in buf if x.strip())
    if not os.path.exists(path):
        return out
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if ln.startswith('#'):
            continue
        m = _REC.match(ln)
        if m:
            flush()
            key, buf = (int(m.group(1)), int(m.group(2) or 0)), []
            if key in out:
                raise ValueError('%s: @%d.%d twice' % (path, *key))
        elif key is not None:
            buf.append(ln)
        elif ln.strip():
            raise ValueError('%s: text before the first @ line: %r' % (path, ln))
    flush()
    return out


def write_tl(b, recs):
    os.makedirs(TL_MSG, exist_ok=True)
    with open(tl_path(b), 'w', encoding='utf-8') as f:
        for (mid, n) in sorted(recs):
            f.write('@%d%s\n%s\n\n' % (mid, '.%d' % n if n else '', recs[(mid, n)]))


def load_tls(only=None):
    return {b: parse_tl(tl_path(b)) for b in range(s5msg.NBLOCKS) if only is None or b == only}


def encode(s):
    return s.replace('\\n', '\n').replace('\\s', ' ').encode('ascii')


def english_pieces(en):
    """English string -> segment pieces (text bytes / token bytes)."""
    out, pos = [], 0
    for m in _TOK.finditer(en):
        if m.start() > pos:
            out.append(('text', encode(en[pos:m.start()])))
        if m.group(1):
            v = int(m.group(1))
            out.append(('tok', bytes([0x01, 0x43, v & 0xFF, v >> 8])))
        else:
            out.append(('tok', bytes([0x02, int(m.group(2), 16), 0xC8])))
        pos = m.end()
    if pos < len(en) or not out:
        out.append(('text', encode(en[pos:])))
    return out


def tokens(s):
    return [m.group() for m in _TOK.finditer(s)]


def check_seg(jp, en):
    """Errors of one English segment against its Japanese string."""
    errs = []
    plain = _TOK.sub('', en)
    bad = sorted(set(c for c in plain.replace('\\n', '').replace('\\s', '')
                     if not (' ' <= c <= '~') or c in '{}\\'))
    if bad:
        errs.append('characters not allowed: %s' % ''.join(bad))
    jf = _FIELD.findall(_TOK.sub('', jp))
    if _FIELD.findall(plain) != jf:
        errs.append('printf fields %s, Japanese has %s' % (_FIELD.findall(plain), jf))
    if '%' in _FIELD.sub('', plain):
        errs.append("bare '%' (write 'percent')")
    jt = tokens(jp)
    for t in set(tokens(en)):
        if en.count(t) > jt.count(t):
            errs.append('%s used %d times, Japanese has %d' % (t, en.count(t), jt.count(t)))
    if not errs:
        n = len(s5msg.seg_bytes(english_pieces(en)))
        if n > SEG_MAX:
            errs.append('%d bytes > %d' % (n, SEG_MAX))
    return errs


def memory(jps, tls):
    """{Japanese string: English} from every explicit record."""
    tm = {}
    for b, recs in tls.items():
        for k, en in recs.items():
            if en != '=' and k in jps.get(b, {}):
                tm.setdefault(jps[b][k][1], en)
    return tm


def english_entries(blocks, tls=None):
    """Replace the translated segments in blocks (in place) -> (segment count, errors)."""
    tls = tls if tls is not None else load_tls()
    jps = {b: jp_block(blocks, b) for b in range(s5msg.NBLOCKS)}
    tm = memory(jps, tls)
    errs, done = [], 0
    for b in range(s5msg.NBLOCKS):
        recs = tls.get(b, {})
        errs += ['@%d.%d: no such segment' % k for k in recs if k not in jps[b]]
        for i, e in enumerate(blocks[b]):
            items = s5msg.segments(e)
            n, changed = 0, False
            for j, (kind, v) in enumerate(items):
                if kind != 'seg':
                    continue
                key = (b * 1000 + i, n)
                n += 1
                jp = s5msg.seg_str(v)
                en = recs.get(key)
                if en is None:
                    en = tm.get(jp)
                if en is None or en == '=':
                    continue
                es = check_seg(jp, en)
                if es:
                    errs += ['@%d.%d: %s' % (*key, x) for x in es]
                    continue
                if b * 1000 + i in CENTER:
                    en = center(jp, en)
                items[j] = ('seg', english_pieces(en))
                changed = True
                done += 1
            if changed:
                blocks[b][i] = s5msg.join_segments(items)
    return done, errs


# ---------------------------------------------------------------- commands
def joined(entry):
    """Indexes n of the segments that run straight on into segment n+1."""
    out, n, items = set(), 0, s5msg.segments(entry)
    for j, (kind, v) in enumerate(items):
        if kind != 'seg':
            continue
        if (j + 2 < len(items) and items[j + 1][0] == 'code' and items[j + 2][0] == 'seg'
                and not items[j + 1][1].startswith(b'\x05')):
            out.add(n)
        n += 1
    return out


def show(b, a=0, z=None, todo=False):
    blocks = s5msg.load()
    jps = {c: jp_block(blocks, c) for c in range(s5msg.NBLOCKS)}
    jp = jps[b]
    joins = {(b * 1000 + i, n) for i, e in enumerate(blocks[b]) for n in joined(e)}
    tls = load_tls()
    recs = tls[b]
    tm = memory(jps, tls)
    calls = set()
    for (mid, n), (pieces, s) in sorted(jp.items()):
        i = mid % 1000
        if i < a or (z is not None and i > z):
            continue
        if todo and ((mid, n) in recs or s in tm):
            continue
        cont = '  [the next segment follows directly: use \\s for edge spaces]' if (mid, n) in joins else ''
        print('@%d%s\n%s%s\n' % (mid, '.%d' % n if n else '', text.readable(s).replace('\n', '\\n'), cont))
        calls.update(int(m.group(1)) for m in _TOK.finditer(s) if m.group(1))
    if calls:
        print('# calls:')
        for c in sorted(calls):
            segs = [s for (mid, n), (_, s) in sorted(jps[0].items()) if mid == c]
            print('#   {C%d} = %s' % (c, ' | '.join(text.readable(s).replace('\n', '\\n') for s in segs)[:200]))


def apply(b, batch):
    jp = jp_block(s5msg.load(), b)
    new = parse_tl(batch)
    errs = []
    for k, en in new.items():
        if k not in jp:
            errs.append('@%d.%d: no such segment in block %d' % (*k, b))
        elif en != '=':
            errs += ['@%d.%d: %s' % (*k, x) for x in check_seg(jp[k][1], en)]
    if errs:
        sys.exit('\n'.join(errs) + '\n%d errors, nothing written' % len(errs))
    recs = parse_tl(tl_path(b))
    recs.update(new)
    write_tl(b, recs)
    print('block %d: %d records merged (%d in file)' % (b, len(new), len(recs)))


def check(only=None):
    done, errs = english_entries(s5msg.load(), load_tls(only))
    print('\n'.join(errs))
    print('%d segments translated, %d errors' % (done, len(errs)))
    return not errs


def stats():
    blocks = s5msg.load()
    tls = load_tls()
    jps = {b: jp_block(blocks, b) for b in range(s5msg.NBLOCKS)}
    tm = memory(jps, tls)
    tot = done = 0
    for b in range(s5msg.NBLOCKS):
        n = len(jps[b])
        d = sum(1 for k, (_, s) in jps[b].items() if k in tls[b] or s in tm)
        tot, done = tot + n, done + d
        if n:
            print('block %02d: %5d / %5d' % (b, d, n))
    print('total   : %5d / %5d (%.1f%%)' % (done, tot, 100.0 * done / max(tot, 1)))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == 'show':
        nums = [int(x) for x in a[2:] if not x.startswith('--')]
        show(int(a[1]), *(nums + [0, None])[:2], todo='--todo' in a)
    elif a[0] == 'apply':
        apply(int(a[1]), a[2])
    elif a[0] == 'check':
        sys.exit(0 if check(int(a[1]) if len(a) > 1 else None) else 1)
    elif a[0] == 'stats':
        stats()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
