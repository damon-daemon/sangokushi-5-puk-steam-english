"""San5WPK.exe program strings (Shift-JIS/cp932 in .rdata/.data, referenced from the code or pointer
tables) -> English. Ported from the VII project.

San5WPK.exe is never changed on disk: our winmm.dll applies the strings at run time (build/patches.h,
tools/patchgen.py). Its .text is SteamStub-encrypted, so finding the references needs the decrypted
analysis image (dump/, local only); the result is committed as addresses only:

  tl/exestr_refs.tsv   VA<TAB>slot<TAB>flags<TAB>ref,ref,...   (survey output; ref = VA:kind)
  tl/exestr.txt        VA<TAB>English   (our translation; no Koei text in the repo)
  script/exestr.txt    VA<TAB>Japanese<TAB>English<TAB># refs   (local working copy, git-ignored)

Survey: a string = NUL-terminated cp932 with at least one double-byte character, in .rdata or .data, starting after a NUL or at a
4-byte boundary, with a reference: an imm32 of push / mov r32 / mov r/m32 / lea, or the address of a load (mov r, [abs]) in .text, or an
aligned pointer word in .rdata/.data. (A 2-character string of one ASCII byte other than space + one double-byte character is table noise.) A
reference into the middle of a string is flagged MID: that string can only change in place.
slot = the string's bytes up to the next one (NUL and padding to 4 bytes included).

English: empty line or missing = keep the Japanese unless another string with the same Japanese has
English (translation memory); "-" = keep the Japanese on purpose (names the hook translates at draw
time, sentinels, file names). "\\n" = newline. printf conversions must match the Japanese.

  exestr.py survey [DECRYPTED.EXE]  (local) write tl/exestr_refs.tsv from the analysis image
  exestr.py export                  write/merge script/exestr.txt (Japanese from orig/, English from tl/)
  exestr.py save                    script/exestr.txt English column -> tl/exestr.txt
  exestr.py ps1 [PS1_PROJECT]       fill empty English in script/exestr.txt from our PS1 San5 PUK
                                    translation (tl/progstr + script/progstr.json, by Japanese)
  exestr.py todo [N]                unique Japanese strings without English
  exestr.py stats
"""
import bisect, collections, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
ROOT = paths.ROOT
DUMP = os.path.join(ROOT, 'dump', 'SAN5WPK.dec.exe')
REFS = os.path.join(paths.TL, 'exestr_refs.tsv')
TL = os.path.join(paths.TL, 'exestr.txt')
WORK = os.path.join(paths.SCRIPT, 'exestr.txt')
BASE = 0x400000
GOOD = re.compile(rb'^(?:[\x81-\x84\x88-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|[\x09\x0a\x0d\x20-\x7e\xa1-\xdf])+$')
FMT = re.compile(r'%[-+ #0]*\d*(?:\.\d+)?[hl]?[diouxXcsfeEgGp%]')


def convs(s):
    return [re.sub(r'^%[-+ #0]*\d*(?:\.\d+)?', '%', c) for c in FMT.findall(s)]


class Exe:
    """Sections of San5WPK.exe by name: (va, file offset, raw size); file bytes in .raw"""
    def __init__(self, path=None):
        import pefile
        self.path = path or paths.exe()
        self.pe = pefile.PE(self.path, fast_load=True)
        self.raw = bytes(open(self.path, 'rb').read())
        self.sec = {s.Name.rstrip(b'\0').decode(): s for s in self.pe.sections}

    def span(self, name):
        s = self.sec[name]
        return s.VirtualAddress + BASE, s.PointerToRawData, min(s.SizeOfRawData, s.Misc_VirtualSize)

    def data(self):
        """(va, bytes) of .rdata..end of .data's raw part (contiguous in San5WPK.exe)"""
        rva, roff, _ = self.span('.rdata')
        dva, doff, dlen = self.span('.data')
        assert doff - roff == dva - rva
        return rva, self.raw[roff:doff + dlen]


def cstr(dva, data, va):
    """the Japanese string starting at va, or None"""
    o = va - dva
    if not 0 <= o < len(data) or (o and data[o - 1] and va % 4):    # start: after a NUL or aligned
        return None
    e = data.find(b'\0', o)
    if e < 0:
        return None
    s = data[o:e]
    if not GOOD.match(s):
        return None
    try:
        t = s.decode('cp932')
    except UnicodeDecodeError:
        return None
    if not re.search(r'[\u3000-\u9fff\uff01-\uff5e]', t):
        return None
    if len(t) == 2 and re.search(r"[\x21-\x7e]", t):     # " X" (space + kanji) is a real string
        return None
    return t


def slot_len(dva, data, va, n):
    """bytes from va up to the next string: n + NUL + zero padding up to a 4-byte boundary"""
    o = va - dva
    e = o + n + 1
    while e < len(data) and data[e] == 0 and (dva + e) % 4:
        e += 1
    return e - o


def imm_kind(tb, i):
    """kind of the instruction whose imm32/disp32 operand is at tb[i:i+4] (None = not an address)"""
    p = tb[i - 1]
    if p == 0x68:
        return 'push'
    if 0xb8 <= p <= 0xbf:
        return 'mov'
    if i >= 2 and tb[i - 2] == 0x8d and (p & 0xc7) == 5:
        return 'lea'
    # loads from an absolute address (inlined strcpy of a short literal: mov eax, [str];
    # mov ecx, [str+4] ...): the later loads are mid references, so the string stays in place
    if p == 0xa1 or (i >= 2 and tb[i - 2] in (0x8b, 0x8a) and (p & 0xc7) == 5):
        return 'load'
    # C7 /0 imm32: the immediate is the last operand
    for back, ok in ((1, lambda m: m & 0xc0 == 0 and m & 7 not in (4, 5)),
                     (2, lambda m: m & 0xc0 == 0x40 and m & 7 != 4),
                     (3, lambda m: m & 0xc7 == 0x44),
                     (5, lambda m: m & 0xc0 == 0x80 and m & 7 != 4),
                     (6, lambda m: m & 0xc7 in (0x84, 0x05))):
        a = i - back - 1
        if a >= 0 and tb[a] == 0xc7 and ok(tb[a + 1]) and tb[a + 1] & 0x38 == 0:
            return 'movm'
    return None


def survey(path=DUMP):
    """-> ({va: Japanese}, {va: [(ref va, kind)]}, {va: slot}, set of va with mid refs)"""
    exe = Exe(path)
    dva, data = exe.data()
    dlen = len(data)
    tva, toff, tlen = exe.span('.text')
    tb = exe.raw[toff:toff + tlen]
    lo, hi = (dva >> 16) & 0xff, ((dva + dlen - 1) >> 16) & 0xff
    cand = []                                   # (word va, target, kind)
    for m in re.finditer(rb'[%s-%s]\x00' % (re.escape(bytes([lo])), re.escape(bytes([hi]))), tb):
        i = m.start() - 2
        if i < 1:
            continue
        w = struct.unpack_from('<I', tb, i)[0]
        if not dva <= w < dva + dlen:
            continue
        k = imm_kind(tb, i)
        if k:
            cand.append((tva + i, w, k))
    for n in ('.rdata', '.data'):
        v, o, ln = exe.span(n)
        b = exe.raw[o:o + ln]
        for i in range(0, ln - 3, 4):
            w = struct.unpack_from('<I', b, i)[0]
            if dva <= w < dva + dlen:
                cand.append((v + i, w, 'ptr'))
    strs, refs = {}, collections.defaultdict(list)
    for at, w, k in cand:
        if w not in strs:
            t = cstr(dva, data, w)
            if t is None:
                continue
            strs[w] = t
        refs[w].append((at, k))
    starts = sorted(strs)
    ends = [va + len(strs[va].encode('cp932')) for va in starts]
    # a string referenced only by loads inside an earlier string is the tail of an inlined copy
    for j in range(len(starts) - 1, 0, -1):
        va = starts[j]
        k = j - 1
        while k >= 0 and ends[k] < va:
            k -= 1
        if k >= 0 and starts[k] < va <= ends[k] and all(kd == 'load' for _, kd in refs[va]):
            del strs[va], refs[va]
    starts = sorted(strs)
    slot = {va: slot_len(dva, data, va, len(strs[va].encode('cp932'))) for va in starts}
    for va in starts:          # an inlined copy moves exactly the string + NUL: no padding
        if any(kd == 'load' for _, kd in refs[va]):
            slot[va] = len(strs[va].encode('cp932')) + 1
    ends = [va + len(strs[va].encode('cp932')) for va in starts]
    mid = set()
    for at, w, k in cand:
        j = bisect.bisect_right(starts, w) - 1
        if j >= 0 and starts[j] < w < ends[j]:
            mid.add(starts[j])
    return strs, dict(refs), slot, mid


def write_refs(path=DUMP):
    strs, refs, slot, mid = survey(path)
    with open(REFS, 'w') as f:
        f.write('# San5WPK.exe strings (tools/exestr.py survey): VA<TAB>slot<TAB>flags<TAB>refs (VA:kind)\n')
        for va in sorted(strs):
            f.write('%x\t%d\t%s\t%s\n' % (va, slot[va], 'MID' if va in mid else '-',
                                          ','.join('%x:%s' % r for r in sorted(refs[va]))))
    print('%d strings, %d unique, %d MID -> %s' % (len(strs), len(set(strs.values())), len(mid), REFS))


def load_refs():
    """-> {va: (slot, mid, [(ref va, kind)])}"""
    out = {}
    for ln in open(REFS):
        if ln.startswith('#'):
            continue
        va, slot, fl, rs = ln.rstrip('\n').split('\t')
        out[int(va, 16)] = (int(slot), fl == 'MID',
                            [(int(a, 16), k) for a, k in (r.split(':') for r in rs.split(',') if r)])
    return out


def japanese():
    """-> {va: Japanese} for the surveyed strings, read from orig/SAN5WPK.EXE (.data is not encrypted)"""
    dva, data = Exe().data()
    out = {}
    for va in load_refs():
        t = cstr(dva, data, va)
        if t is None:
            sys.exit('%x: no string in orig/%s: wrong EXE or survey' % (va, paths.EXE_NAME))
        out[va] = t
    return out


# --- tl files ------------------------------------------------------------------------------

def esc(s):
    return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r').replace('\x7f', '\\x7f')


def unesc(s):
    """\\n \\t \\r, \\xHH (e.g. \\x7f: the hook's figure-width blank, hook/wrap.c), \\\\"""
    return re.sub(r'\\(x[0-9a-fA-F]{2}|.)', lambda m: chr(int(m.group(1)[1:], 16)) if len(m.group(1)) == 3
                  else {'n': '\n', 't': '\t', 'r': '\r'}.get(m.group(1), m.group(1)), s)


def load_tl(path=TL):
    """-> {va: English} (escapes resolved)"""
    out = {}
    if os.path.exists(path):
        for ln in open(path, encoding='utf-8'):
            ln = ln.rstrip('\n')
            if ln and not ln.startswith('#'):
                f = ln.split('\t')
                out[int(f[0], 16)] = unesc(f[1]) if len(f) > 1 else ''
    return out


def resolve(jp, tl):
    """-> {va: English} for every string that gets English (translation memory by Japanese)"""
    mem = {}
    for va in sorted(tl):
        if tl[va] and va in jp:
            mem.setdefault(jp[va], tl[va])
    out = {}
    for va in jp:
        en = tl.get(va) or mem.get(jp[va], '')
        if en and en != '-':
            out[va] = en
    return out


def check_fmt(jp, en):
    return convs(jp) == convs(en)


def export():
    jp, refs, tl = japanese(), load_refs(), load_tl()
    old = {}
    if os.path.exists(WORK):                    # unsaved English in the working copy wins
        for ln in open(WORK, encoding='utf-8'):
            f = ln.rstrip('\n').split('\t')
            if not ln.startswith('#') and len(f) >= 3 and f[2]:
                old[int(f[0], 16)] = unesc(f[2])
    os.makedirs(paths.SCRIPT, exist_ok=True)
    with open(WORK, 'w', encoding='utf-8') as f:
        f.write('# San5WPK.exe strings (exestr.py export; save -> tl/exestr.txt). VA<TAB>Japanese<TAB>English'
                '  (empty = same as another line with this Japanese; "-" = keep Japanese)\n')
        for va in sorted(jp):
            slot, mid, rs = refs[va]
            info = ' '.join(sorted(set(k for _, k in rs))) + (' MID' if mid else '')
            f.write('%x\t%s\t%s\t# %d %s slot %d\n' % (va, esc(jp[va]), esc(old.get(va, tl.get(va, ''))),
                                                      len(rs), info, slot))
    print('%d strings, %d unique -> %s' % (len(jp), len(set(jp.values())), WORK))


def save():
    jp = japanese()
    out, bad = [], 0
    for ln in open(WORK, encoding='utf-8'):
        f = ln.rstrip('\n').split('\t')
        if ln.startswith('#') or len(f) < 3 or not f[2]:
            continue
        va, en = int(f[0], 16), unesc(f[2])
        if en != '-' and not check_fmt(jp[va], en):
            print('! %x printf conversions differ: %s -> %s' % (va, esc(jp[va]), f[2]))
            bad += 1
        out.append('%x\t%s\n' % (va, esc(en)))
    with open(TL, 'w', encoding='utf-8') as f:
        f.write('# San5WPK.exe strings: VA<TAB>English (tools/exestr.py; "-" = keep the original)\n')
        f.writelines(out)
    print('%d lines -> %s, %d printf errors' % (len(out), TL, bad))


PS1_DEFAULT = os.path.expanduser('~/Projects/sangokushi_5_puk_translation')


def _norm(s):
    import unicodedata
    s = unicodedata.normalize('NFKC', s.replace('\n', '').replace(' ', '').replace('\u3000', ''))
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def ps1_memory(root=PS1_DEFAULT):
    """-> {normalised Japanese: English (escaped, padding stripped)} from the PS1 project"""
    import json
    rows = json.load(open(os.path.join(root, 'script', 'progstr.json'), encoding='utf-8'))
    en = {}
    d = os.path.join(root, 'tl', 'progstr')
    for fn in sorted(os.listdir(d)):
        for ln in open(os.path.join(d, fn), encoding='utf-8'):
            if not ln.startswith('#') and '\t' in ln:
                k, e = ln.rstrip('\n').split('\t', 1)
                if e and e != '-' and not e.startswith('{'):
                    en[k] = e.strip(' ')
    mem = {}
    for r in rows:
        e = en.get(r['key'])
        if e:
            mem.setdefault(_norm(r['jp']), e)
    return mem


def ps1(root=PS1_DEFAULT):
    mem = ps1_memory(root)
    out, n = [], 0
    for ln in open(WORK, encoding='utf-8'):
        f = ln.rstrip('\n').split('\t')
        if not ln.startswith('#') and len(f) >= 3 and not f[2]:
            e = mem.get(_norm(unesc(f[1])))
            if e:
                f[2] = e
                n += 1
                ln = '\t'.join(f) + '\n'
        out.append(ln)
    open(WORK, 'w', encoding='utf-8').writelines(out)
    print('%d strings got PS1 English -> %s' % (n, WORK))


def todo(n=None):
    jp, tl = japanese(), load_tl()
    have = set(jp[va] for va in resolve(jp, tl)) | set(jp[va] for va, en in tl.items() if en == '-' and va in jp)
    seen = []
    for va in sorted(jp):
        if jp[va] not in have and jp[va] not in seen:
            seen.append(jp[va])
    for s in seen[:n]:
        print(esc(s))
    print('%d unique without English' % len(seen), file=sys.stderr)


def stats():
    jp, tl = japanese(), load_tl()
    en = resolve(jp, tl)
    keep = sum(1 for va in jp if va not in en and tl.get(va) == '-')
    print('%d strings: %d English, %d kept Japanese ("-"), %d untranslated'
          % (len(jp), len(en), keep, len(jp) - len(en) - keep))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == 'survey':
        write_refs(*a[1:])
    elif a[0] == 'export':
        export()
    elif a[0] == 'save':
        save()
    elif a[0] == 'ps1':
        ps1(*a[1:])
    elif a[0] == 'todo':
        todo(int(a[1]) if len(a) > 1 else None)
    elif a[0] == 'stats':
        stats()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
