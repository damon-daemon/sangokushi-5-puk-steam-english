"""MESSAGE.S5: the PS1 MESSAGE.BIN message blocks inside an LS11 archive (tools/ls11.py).

56 LS11 entries = blocks 0-55 (message id = block * 1000 + index). Block = u16 n, n u16 offsets
(from the block start), then the entries; the last entry runs to the end of the block (no
padding, unlike the PS1 file). The game loads block 0 and the current block into one 16 KB
buffer (0x4dd110: block 0 at +0, the current block at +0x159e; notes/phase2_session1.md) ->
english blocks need hook/text.c's bigger buffer (MSG_BUF / MSG_SPLIT).

Grammar (from the PS1 tools/msgfile.py, same bytecode): text runs `01 22 <bytes>` up to the next
byte 00-06; `01 43 u16` (insert a block-0 entry), `01 4A u16` (message reference); `02 v C8`
print variable v. split() / segments() below are the PS1 functions unchanged.

usage: s5msg.py export          script/msg/blockNN.json = [{'id', 'jp': [segment strings]}]
       s5msg.py show ID          one entry: parts and segments
       s5msg.py check            parse + rebuild round trip of orig/MESSAGE.S5
"""
import json, os, re, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ls11, paths, text

NAME = 'MESSAGE.S5'
NBLOCKS = 56


def load(path=None):
    """-> list of blocks, each a list of entry bytes."""
    data = open(path or paths.orig(NAME), 'rb').read()
    return [parse_block(b) for b in ls11.unpack(data)]


def parse_block(data):
    n = struct.unpack_from('<H', data, 0)[0]
    offs = struct.unpack_from('<%dH' % n, data, 2)
    return [data[offs[i]:offs[i + 1] if i + 1 < n else len(data)] for i in range(n)]


def build_block(ents):
    n = len(ents)
    out = bytearray(struct.pack('<H', n) + bytes(2 * n))
    for i, e in enumerate(ents):
        if len(out) > 0xFFFF:
            raise ValueError('block offset %d > 64 KB' % len(out))
        struct.pack_into('<H', out, 2 + 2 * i, len(out))
        out += e
    return bytes(out)


def build(blocks):
    """Blocks -> MESSAGE.S5 bytes (LS11 with the clean file's dictionary; unchanged blocks keep
    their clean compressed bytes)."""
    return ls11.pack([build_block(b) for b in blocks], orig=open(paths.orig(NAME), 'rb').read())


def tok_str(b):
    """Inline token of a segment: {C<id>} insert block-0 entry, {vXX} print variable XX."""
    if b[0] == 0x01:
        return '{C%d}' % (b[2] | b[3] << 8)
    return '{v%02X}' % b[1]


def seg_str(pieces):
    return ''.join(text.decode(v) if k == 'text' else tok_str(v) for k, v in pieces)


def split(entry):
    parts, i, n = [], 0, len(entry)
    code = bytearray()
    while i < n:
        c = entry[i]
        if c == 0x01 and i + 1 < n:
            op = entry[i + 1]
            if op == 0x22:
                j = i + 2
                while j < n and entry[j] > 0x06:
                    j += 1
                code += entry[i:i + 2]
                parts.append(('code', bytes(code)))
                parts.append(('text', entry[i + 2:j]))
                code = bytearray()
                i = j
                continue
            if op in (0x43, 0x4A):
                code += entry[i:i + 4]
                i += 4
                continue
        code.append(c)
        i += 1
    if code:
        parts.append(('code', bytes(code)))
    return parts


def texts(entry):
    return [p for k, p in split(entry) if k == 'text']


# ---------------------------------------------------------------- segments
# A segment is a chain of text runs joined by inline codes only: a bare `01 22` (the
# Japanese starts a new run for every line), `01 43 a b` (insert a block-0 word) and
# `02 v C8` (print variable v: a name; S6 used 65/66). Everything else (05 ends, 04..06
# conditions, other commands) is structure and stays byte for byte. A segment is the
# unit translated as a whole: English text and the inline tokens in any order. Tokens
# at the start of the code after a segment belong to it (droppable word endings).
TOKEN = re.compile(rb'\x01\x43..|\x02.\xC8', re.S)
_LEAD = re.compile(rb'(?:\x01\x43..|\x02.\xC8)*', re.S)
_TAIL = re.compile(rb'(?:\x01\x43..|\x02.\xC8)*\x01\x22', re.S)


def _tail(code):
    """Start of the inline tail of a code part (tokens + the final 01 22), or None."""
    if not code.endswith(b'\x01\x22'):
        return None
    for i in range(len(code) - 1):
        if _TAIL.fullmatch(code, i):
            return i
    return None


def segments(entry):
    """-> list of ('code', bytes) and ('seg', [('text', bytes) | ('tok', bytes)])."""
    out, cur = [], None
    for kind, v in split(entry):
        if kind == 'text':
            if cur is None:
                cur = []
                out.append(('seg', cur))
            cur.append(('text', v))
            continue
        lead = _LEAD.match(v).end() if cur is not None else 0
        if lead and lead < len(v) and _tail(v) != 0:
            # tokens right after a segment (word endings before a variant end) join it
            cur += [('tok', m.group()) for m in TOKEN.finditer(v, 0, lead)]
            v = v[lead:]
        i = _tail(v)
        if i is None:
            out.append(('code', v))
            cur = None
            continue
        if i > 0 or cur is None:
            if i > 0:
                out.append(('code', v[:i]))
            cur = []
            out.append(('seg', cur))
        cur += [('tok', m.group()) for m in TOKEN.finditer(v, i, len(v) - 2)]
    return out


def seg_bytes(pieces):
    """Segment pieces -> bytes (every text piece starts a run with 01 22)."""
    out = bytearray()
    for kind, v in pieces:
        out += v if kind == 'tok' else b'\x01\x22' + v
    return bytes(out)


def join_segments(items):
    return b''.join(v if kind == 'code' else seg_bytes(v) for kind, v in items)


def export():
    os.makedirs(os.path.join(paths.SCRIPT, 'msg'), exist_ok=True)
    total = 0
    for b, ents in enumerate(load()):
        rows = []
        for i, e in enumerate(ents):
            segs = [seg_str(v) for k, v in segments(e) if k == 'seg']
            if segs:
                rows.append({'id': b * 1000 + i, 'jp': segs})
                total += len(segs)
        with open(os.path.join(paths.SCRIPT, 'msg', 'block%02d.json' % b), 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, indent=0)
    return total


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'export':
        print('%d segments -> script/msg/' % export())
    elif cmd == 'show':
        i = int(sys.argv[2])
        e = load()[i // 1000][i % 1000]
        for k, v in split(e):
            print(k, v.hex() if k == 'code' else text.decode(v))
        for k, v in segments(e):
            if k == 'seg':
                print('SEG', seg_str(v))
    elif cmd == 'check':
        raw = open(paths.orig(NAME), 'rb').read()
        blocks = load()
        for b, ents in enumerate(blocks):
            assert build_block(ents) == ls11.unpack(raw)[b], b
            for e in ents:
                assert b''.join(v for k, v in split(e)) == e
                assert join_segments(segments(e)) == e
        assert build(blocks) == raw, 'LS11 repack differs'
        print('ok: %d blocks, %d entries, byte-identical' % (len(blocks), sum(map(len, blocks))))
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
