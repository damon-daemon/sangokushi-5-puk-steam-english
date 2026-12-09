"""Reuse the English of our PS1 San5 PUK translation (~/Projects/sangokushi_5_puk_translation).

The PC MESSAGE.S5 has the PS1 MESSAGE.BIN blocks 0-55 (notes/survey.md). A PC segment whose
Japanese equals a PS1 segment's (line breaks, half/full width, kana style ignored) gets that
segment's PS1 English (its own record or the PS1 translation memory); same position first,
else any PS1 segment with the same Japanese. Written into tl/msg/BB.txt (records already there
win). The rest: script/draft/BBB.json = PC Japanese + the PS1 Japanese/English of the same
entry, as a draft for translation workers.

usage: ps1tm.py import [PS1_PROJECT]     tl/msg + script/draft
       ps1tm.py stats  [PS1_PROJECT]     counts only
"""
import json, os, subprocess, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5msg, tl

PS1_DEFAULT = os.path.expanduser('~/Projects/sangokushi_5_puk_translation')

# runs inside the PS1 project's tools/ (its own msgfile/tl/text modules)
_PS1_DUMP = r'''
import json, sys
import tl, msgfile
blocks = tl.load_blocks()
tls = tl.load_tls()
jps = {b: tl.jp_block(blocks, b) for b in range(msgfile.NBLOCKS)}
tm = tl.memory(jps, tls)
out = []
for b in range(msgfile.NBLOCKS):
    for (mid, n), (_, s) in sorted(jps[b].items()):
        en = tls[b].get((mid, n))
        if en is None or en == '=':
            en = tm.get(s)
        out.append([mid, n, s, en])
json.dump(out, sys.stdout, ensure_ascii=False)
'''


def ps1_segments(root):
    """-> [(id, n, Japanese, English or None)] of the PS1 translation."""
    py = os.path.join(root, '.venv', 'bin', 'python')
    r = subprocess.run([py if os.path.exists(py) else sys.executable, '-c', _PS1_DUMP],
                       cwd=os.path.join(root, 'tools'), capture_output=True, text=True, check=True)
    return [tuple(x) for x in json.loads(r.stdout)]


def norm(s):
    s = unicodedata.normalize('NFKC', s.replace('\n', ''))
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def pc_segments():
    """-> {(id, n): Japanese} of orig/MESSAGE.S5."""
    out = {}
    for b, ents in enumerate(s5msg.load()):
        for i, e in enumerate(ents):
            n = 0
            for kind, v in s5msg.segments(e):
                if kind == 'seg':
                    out[(b * 1000 + i, n)] = s5msg.seg_str(v)
                    n += 1
    return out


def match(root):
    ps = ps1_segments(root)
    by_key = {(m, n): (norm(s), s, en) for m, n, s, en in ps}
    by_text = {}
    for m, n, s, en in ps:
        if en is not None:
            by_text.setdefault(norm(s), en)
    pc = pc_segments()
    hit, miss = {}, {}
    for k, s in pc.items():
        ns = norm(s)
        p = by_key.get(k)
        if p and p[0] == ns and p[2] is not None:
            hit[k] = p[2]
        elif ns in by_text:
            hit[k] = by_text[ns]
        else:
            miss[k] = s
    return pc, by_key, hit, miss


def run(root, write):
    pc, by_key, hit, miss = match(root)
    print('PC segments %d: PS1 English for %d, %d left' % (len(pc), len(hit), len(miss)))
    if not write:
        per = {}
        for k in miss:
            per[k[0] // 1000] = per.get(k[0] // 1000, 0) + 1
        print('left per block:', per)
        return
    added = 0
    for b in range(s5msg.NBLOCKS):
        recs = tl.parse_tl(tl.tl_path(b))
        new = {k: en for k, en in hit.items() if k[0] // 1000 == b and k not in recs}
        if new:
            recs.update(new)
            tl.write_tl(b, recs)
            added += len(new)
    os.makedirs(os.path.join(paths.SCRIPT, 'draft'), exist_ok=True)
    for b in range(s5msg.NBLOCKS):
        rows = []
        for k in sorted(k for k in miss if k[0] // 1000 == b):
            p = by_key.get(k)
            rows.append({'id': '%d.%d' % k, 'jp': miss[k],
                         'ps1_jp': p[1] if p else None, 'ps1_en': p[2] if p else None})
        with open(os.path.join(paths.SCRIPT, 'draft', 'block%02d.json' % b), 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, indent=0)
    print('%d records added to tl/msg; drafts in script/draft/' % added)


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ('import', 'stats'):
        sys.exit(__doc__)
    run(a[1] if len(a) > 1 else PS1_DEFAULT, a[0] == 'import')


if __name__ == '__main__':
    main()
