"""Build the English patch into build/ (tools/setup.py first).

  1. hook: build/font.h (tools/fontgen.py), build/patches.h (EXE strings; tools/patchgen.py), build/dict.h
     (names; tools/names.py),
     hook/build.sh -> build/WINMM.DLL
  2. data files in build/data/: MESSAGE.S5 (tl/msg, tools/tl.py), BTNGRP.S5 / MAINWIN.S5
     (tl/gfx.txt, tools/s5btn.py, s5win.py), MAP256.S5 (city labels, tools/s5map.py), GRAPH.S5 (seasons, tools/s5graph.py), HENV.S5 (battle bar, tools/s5henv.py), CALC.S5 (s5btn.py), FMAP.S5 (title, tools/s5fmap.py), MAPANM.S5 (formation chart, tools/s5mapanm.py), IKKIHAI.S5 (duel label, tools/s5ikki.py); the ones that differ from orig/ as
     diffs -> build/SAN5EN.PAK (tools/s5pak.py; the DLL applies them in the game)

usage: .venv/bin/python tools/build.py      then tools/install.py to test in the Steam folder"""
import os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fontgen, launcher, names, paths, patchgen, s5btn, s5fmap, s5graph, s5henv, s5ikki, s5map, s5mapanm, s5win, s5msg, s5pak, tl  # noqa: E402


def main():
    os.makedirs(os.path.join(paths.BUILD, 'data'), exist_ok=True)
    fontgen.main()
    patchgen.main()
    names.write()
    subprocess.run([os.path.join(paths.HOOK, 'build.sh')], check=True)
    messages()
    errs = s5btn.build() + s5win.build() + s5map.build() + s5graph.build() + s5henv.build() + s5fmap.build() + s5mapanm.build() + s5ikki.build()
    if errs:
        sys.exit('tl/gfx.txt errors:\n' + '\n'.join(errs))
    pack()


def messages():
    blocks = s5msg.load()
    n, errs = tl.english_entries(blocks)
    if errs:
        sys.exit('tl/msg errors:\n' + '\n'.join(errs))
    for b, ents in enumerate(blocks):
        size = len(s5msg.build_block(ents))
        limit = 0x8000 if b == 0 else 0x20000 - 0x8000     # hook/text.c MSG_SPLIT, MSG_BUF
        if size > limit:
            sys.exit('MESSAGE block %d: %d bytes > %d' % (b, size, limit))
    open(os.path.join(paths.BUILD, 'data', s5msg.NAME), 'wb').write(s5msg.build(blocks))
    print('MESSAGE.S5: %d English segments' % n)


def pack():
    data = os.path.join(paths.BUILD, 'data')
    files = []
    for f in sorted(os.listdir(data)):
        new = open(os.path.join(data, f), 'rb').read()
        if new != open(paths.orig(f), 'rb').read():
            files.append((f, new))
    exe = open(paths.orig(s5pak.source(s5pak.LAUNCHER)), 'rb').read()     # Steam's launcher: English resource DLL
    files.append((s5pak.LAUNCHER, launcher.build(exe, launcher.load_tl(os.path.join(paths.TL, 'launcher.tsv')))))
    print('%s: %d changed data files' % (paths.PAK_NAME, len(files)))
    s5pak.make(os.path.join(paths.BUILD, paths.PAK_NAME), files)


if __name__ == '__main__':
    main()
