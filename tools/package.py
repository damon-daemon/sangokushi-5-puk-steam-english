"""Package a release: release/<Name>_v<version>.zip with winmm.dll, SAN5EN.PAK and README.txt.

usage: .venv/bin/python tools/package.py 0.9.0

Run tools/build.py first. README.txt is generated from README.md (the notice, the "What's
translated", "Known issues" and "Credits" sections, where present) plus install instructions.
No Koei files are packaged: winmm.dll is our own code, SAN5EN.PAK holds diffs against the Steam data
files (applied by the DLL in the player's game folder, after checking the originals)."""
import os, re, sys, textwrap, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, s5pak  # noqa: E402

TITLE = 'Romance of the Three Kingdoms V with Power Up Kit (Steam) - English Translation'
ZIP_NAME = 'Sangokushi_5_PUK_Steam_English'

INSTALL = r"""For the Steam release "Romance of the Three Kingdoms V with Power Up Kit"
(Japanese, app 521750). Windows, or Linux / Steam Deck with Proton.

1. In Steam: right-click the game > Manage > Browse local files. This opens the
   game folder (the one with San5WPK.exe).
2. Copy winmm.dll and SAN5EN.PAK from this zip into the game folder.
3. Linux / Steam Deck (Proton) only: set the launch option, see below.
4. Start the game from Steam as usual and click the first button
   (ゲーム開始, Start game) in the Koei launcher. On the first start the patch
   writes the translated data files into a new folder "english" inside the
   game folder; the game's own files and San5WPK.exe are not changed. From
   the second start on the launcher is English too.

If the game still shows Japanese text, check the launch option (Proton), or
the game files differ from the version the patch was made for: run Steam's
"Verify integrity of game files" and copy the two files again.

To uninstall: delete winmm.dll, SAN5EN.PAK, San5WPK_LauncherLOC.dll and the
"english" folder.

Linux / Steam Deck (Proton): Proton ignores a winmm.dll in the game folder
unless told otherwise. Steam > right-click the game > Properties > General >
Launch Options:
  WINEDLLOVERRIDES="winmm=n,b" %command%
Without it the game starts in Japanese.

For a sharper fullscreen picture on a desktop, use gamescope with integer
scaling instead (this line includes the one above):
  WINEDLLOVERRIDES="winmm=n,b" gamescope -w 640 -h 480 -W 2560 -H 1440 -f -S integer -- %command%
(-W/-H = your screen's resolution, e.g. -W 1920 -H 1080. Choose 640x480 in the
game's window-size question at start; with 800x600 use -w 800 -h 600.) On a
Steam Deck in Game Mode gamescope already runs: the first line is enough.

If the game window stays black after the launcher, click into it once."""


def section(md, name):
    m = re.search(r'^## %s\n(.*?)(?=^## |\Z)' % re.escape(name), md, re.S | re.M)
    return m.group(1).strip() if m else ''


def plain(text):
    """Markdown -> readable plain text (bold, code, links, quotes)."""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'(?<!\w)\*(.+?)\*(?!\w)', r'\1', text)
    text = re.sub(r'`([^`]*)`', r'\1', text)
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1 (\2)', text)
    return re.sub(r'^> ?', '', text, flags=re.M)


def heading(t):
    return '%s\n%s\n' % (t, '-' * len(t))


def main():
    if len(sys.argv) != 2:
        sys.exit('usage: tools/package.py VERSION   (e.g. 0.9.0)')
    version = sys.argv[1]
    dll = os.path.join(paths.BUILD, 'WINMM.DLL')
    pak = os.path.join(paths.BUILD, 'SAN5EN.PAK')
    for p in (dll, pak):
        if not os.path.exists(p):
            sys.exit('missing %s (run tools/build.py first)' % p)
    for nm, osz, ocrc, nsz, ncrc, ops in s5pak.read(pak):          # pack made against these orig/ files
        old = open(paths.orig(s5pak.source(nm)), 'rb').read()
        if len(old) != osz or s5pak.crc(old) != ocrc:
            sys.exit('SAN5EN.PAK entry %s does not match orig/ (rebuild)' % nm)
    rp = os.path.join(paths.ROOT, 'README.md')
    md = open(rp, encoding='utf-8').read() if os.path.exists(rp) else ''

    out = [TITLE, 'Version %s' % version, '=' * len(TITLE), '']
    for pat in (r'^> \*\*This is a full machine translation.*?(?=\n\n|\Z)', r'^> \*\*This is a beta.*?(?=\n\n|\Z)'):
        m = re.search(pat, md, re.S | re.M)
        if m:
            out += [textwrap.fill(' '.join(plain(m.group(0)).split()), 78), '']
    for name in ("What's translated",):
        if section(md, name):
            out += [heading(name), plain(section(md, name)), '']
    out += [heading('How to install'), INSTALL, '']
    for name in ('Known issues', 'Credits'):
        if section(md, name):
            out += [heading(name), plain(section(md, name)), '']
    readme = '\n'.join(out).replace('\n\n\n', '\n\n')

    os.makedirs(os.path.join(paths.ROOT, 'release'), exist_ok=True)
    zpath = os.path.join(paths.ROOT, 'release', '%s_v%s.zip' % (ZIP_NAME, version))
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(dll, 'winmm.dll')
        z.write(pak, 'SAN5EN.PAK')
        z.writestr('README.txt', readme.replace('\n', '\r\n'))
    print('%s (winmm.dll, SAN5EN.PAK, README.txt)' % zpath)


if __name__ == '__main__':
    main()
