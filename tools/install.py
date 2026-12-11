"""Install the build into the Steam game folder (testing), or restore the original state.

  install.py [STEAM_FOLDER]            build/WINMM.DLL -> winmm.dll (proxy of the system winmm),
                                       build/SAN5EN.PAK (diffs of the changed data files: the DLL
                                       writes the patched copies to english/ at game start)
  install.py --restore [STEAM_FOLDER]  remove winmm.dll, SAN5EN.PAK, english/, TEXTLOG.TXT and put
                                       back any clean file from orig/ that differs
  install.py --log on|off [FOLDER]     create/remove TEXTLOG.TXT (the DLL's log)

Proton needs the launch option WINEDLLOVERRIDES="winmm=n,b" %command% to load our winmm.dll.
Never run while the game is running. Steam's "Verify integrity of game files" restores Koei's files
(but leaves our added files)."""
import hashlib, os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import launcher, paths  # noqa: E402

ADDED = (paths.DLL_NAME, paths.PAK_NAME, 'TEXTLOG.TXT', 'San5WPK_LauncherLOC.dll')   # the last: written by the DLL


def sha1(p):
    return hashlib.sha1(open(p, 'rb').read()).hexdigest()


def names(folder):
    return {f.lower(): f for f in os.listdir(folder)}


def install(steam):
    shutil.copyfile(os.path.join(paths.BUILD, 'WINMM.DLL'), os.path.join(steam, paths.DLL_NAME))
    print('installed', paths.DLL_NAME)
    pak = os.path.join(paths.BUILD, paths.PAK_NAME)
    if os.path.exists(pak):
        shutil.copyfile(pak, os.path.join(steam, paths.PAK_NAME))
        print('installed', paths.PAK_NAME)
    shutil.rmtree(os.path.join(steam, 'english'), ignore_errors=True)
    exe = open(paths.orig('San5WPK_Launcher.exe'), 'rb').read()      # the launcher's English resource DLL: the same
    with open(os.path.join(steam, 'San5WPK_LauncherLOC.dll'), 'wb') as f:   # bytes our DLL writes at game start
        f.write(launcher.build(exe, launcher.load_tl(os.path.join(paths.TL, 'launcher.tsv'))))
    print('installed San5WPK_LauncherLOC.dll')


def restore(steam):
    have = names(steam)
    for f in sorted(os.listdir(paths.ORIG)):
        p = os.path.join(steam, have.get(f.lower(), f))
        if not os.path.exists(p) or sha1(p) != sha1(os.path.join(paths.ORIG, f)):
            shutil.copyfile(os.path.join(paths.ORIG, f), p)
            print('restored', os.path.basename(p))
    for f in ADDED:
        if f.lower() in have:
            os.remove(os.path.join(steam, have[f.lower()]))
            print('removed', have[f.lower()])
    shutil.rmtree(os.path.join(steam, 'english'), ignore_errors=True)
    print('%s: %d files' % (steam, len(os.listdir(steam))))


def main(argv):
    if argv[:1] == ['--restore']:
        return restore(argv[1] if len(argv) > 1 else paths.STEAM_DEFAULT)
    if argv[:1] == ['--log']:
        p = os.path.join(argv[2] if len(argv) > 2 else paths.STEAM_DEFAULT, 'TEXTLOG.TXT')
        if argv[1] == 'on':
            open(p, 'ab').close()
        elif os.path.exists(p):
            os.remove(p)
        return print(p, argv[1])
    install(argv[0] if argv else paths.STEAM_DEFAULT)


if __name__ == '__main__':
    main(sys.argv[1:])
