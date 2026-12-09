"""Project folders and case-insensitive access to the clean Steam files.

orig/   clean copies of the Steam files (tools/setup.py makes it; git-ignored), upper-cased
        (San5WPK.exe -> orig/SAN5WPK.EXE, PRE_END.s5 -> orig/PRE_END.S5).
script/ generated working text (Japanese + English; git-ignored).
build/  build output (git-ignored).  tl/ our own English."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG = os.path.join(ROOT, 'orig')
BUILD = os.path.join(ROOT, 'build')
SCRIPT = os.path.join(ROOT, 'script')
TL = os.path.join(ROOT, 'tl')
HOOK = os.path.join(ROOT, 'hook')
EXE_NAME = 'SAN5WPK.EXE'
PAK_NAME = 'SAN5EN.PAK'
DLL_NAME = 'winmm.dll'
STEAM_DEFAULT = os.path.expanduser('~/.local/share/Steam/steamapps/common/San5WPK')

_index = None


def orig(name):
    """Path of a clean file in orig/ by name, case-insensitive."""
    global _index
    if _index is None:
        _index = {f.lower(): f for f in os.listdir(ORIG)} if os.path.isdir(ORIG) else {}
    f = _index.get(name.lower())
    if f is None:
        raise FileNotFoundError('orig/%s missing: run tools/setup.py first' % name)
    return os.path.join(ORIG, f)


def exe():
    return orig(EXE_NAME)
