# Romance of the Three Kingdoms V with Power Up Kit (Steam) — English Translation

A fan translation of **三國志V with パワーアップキット**, sold on Steam as *Romance of the Three
Kingdoms V with Power Up Kit* (Koei Tecmo), into English. *Sangokushi V* is the fifth *Romance of
the Three Kingdoms*: choose a ruler in 2nd–3rd century China, govern your cities, recruit and
assign officers, and conquer the land. The Steam release is the Japanese PC version with the Power
Up Kit; it has no English option.

> **This is a full machine translation.** The game's text was translated from Japanese by an AI
> model, not by a human translator, and it has not been proofread by a fluent Japanese speaker.
> Most of it is shared with our translation of the PlayStation version
> ([sangokushi-5-puk-english](https://github.com/damon-daemon/sangokushi-5-puk-english)). Expect occasional
> mistranslations, awkward phrasing and inconsistent terms. Corrections are welcome.

> **This is a beta.** All of the game's text is in English and the main screens, battles,
> duels, diplomacy and events have been played, but not every event and dialog has been seen in
> game yet. Expect some text that is squeezed, cut short or wrapped oddly.

This repository contains the English text and the tools that build the patch. It does **not**
contain the game or any of its data — you need the game on Steam.

## Screenshots

| | | |
|:-:|:-:|:-:|
| ![Title menu](docs/screenshots/01_title_menu.png) | ![Scenario](docs/screenshots/02_scenario.png) | ![Ruler select](docs/screenshots/03_ruler_select.png) |
| Title menu | Scenario select | Ruler select |
| ![Event](docs/screenshots/04_event.png) | ![City](docs/screenshots/05_city.png) | ![Command](docs/screenshots/06_command.png) |
| Event | City info | Command panel |
| ![Officer list](docs/screenshots/07_officer_list.png) | ![War](docs/screenshots/08_war.png) | ![Battle](docs/screenshots/09_battle.png) |
| Officer list | War council | Battle |
| ![Duel](docs/screenshots/10_duel.png) | | |
| Duel | | |

## What's translated

- All of the game's message text (officer dialogue, reports, events, biographies, menus that
  come from the message file)
- The program's own strings: menus, labels, lists, battle and duel screens, end conditions
- Officer, city, item and formation names and officer titles (drawn in English at run time)
- Text drawn into graphics: command buttons, the main panel, tabs, OK/Cancel, the map's city
  labels, seasons, the battle bar, the formation chart, the duel label, the info map title
- English text in a proportional pixel font, word-wrapped; message windows and speech balloons
  resize to fit the English, and buttons and list headers are centered by the English width
- Steam's launcher window (the window before the game: buttons, title, messages)
- **The opening movie is turned off** (it cannot be skipped in the original); the ending movie
  is unchanged

## Known issues

- The Koei launcher (the window before the game) turns English from the second start on: the
  patch writes the launcher's English resources the first time the game itself runs. On the very
  first start the top button (ゲーム開始) starts the game.
- The small 640x400 fallback map (used only when the game window is too low at start) is still
  Japanese. Choose 640x480 or 800x600 in the window-size question.
- Some labels are squeezed to fit narrow boxes, and many are abbreviated.
- Tested under Proton on Linux; Windows has not been tested yet.

Bug reports with a screenshot and where it happened are welcome.

## How it works

The patch is two files that go into the game folder:

- `winmm.dll` — passes every call on to Windows' own `winmm.dll` (from the system folder), and
  at start applies the translation to the game in memory: English text, the font, word wrap,
  window sizes, names, no opening movie. **San5WPK.exe is never changed** — not on disk, and its copy
  protection is left alone.
- `SAN5EN.PAK` — the changes to the game's data files (messages, graphics) as differences against the
  Steam files. On the first start the DLL checks the original files and writes the English
  copies into a folder `english\`; the game's own files stay untouched. It also writes
  `San5WPK_LauncherLOC.dll`, a resource file with the launcher's English buttons and texts that
  the launcher (a separate program) picks up by itself at its next start.

## Installing (players)

1. In Steam: right-click the game > Manage > Browse local files. This opens the game folder
   (the one with `San5WPK.exe`).
2. Copy `winmm.dll` and `SAN5EN.PAK` into the game folder.
3. **Linux / Steam Deck (Proton) only:** set the launch option, see below.
4. Start the game from Steam as usual and click the top button (ゲーム開始, Start Game) in the
   Koei launcher. From the second start on the launcher is English too.

To uninstall: delete `winmm.dll`, `SAN5EN.PAK`, `San5WPK_LauncherLOC.dll` and the `english`
folder.

### Linux and Steam Deck (Proton)

Proton uses its own built-in `winmm.dll` and ignores the one in the game folder unless told
otherwise. In Steam: right-click the game > Properties > General > **Launch Options**, and enter:

```
WINEDLLOVERRIDES="winmm=n,b" %command%
```

(`n,b` = use the game folder's `winmm.dll` first, then Proton's own. Without this line the game
starts in Japanese.)

**Sharper picture with gamescope (recommended on a desktop).** The game draws a 640x480 window,
which Proton's default scaling blurs. [gamescope](https://github.com/ValveSoftware/gamescope)
can scale it up by whole pixels, fullscreen. Use this launch option instead of the one above
(it includes it):

```
WINEDLLOVERRIDES="winmm=n,b" gamescope -w 640 -h 480 -W 2560 -H 1440 -f -S integer -- %command%
```

- `-W` / `-H` = your screen's resolution (e.g. `-W 1920 -H 1080`, `-W 3840 -H 2160`).
- `-w 640 -h 480` = the game's size: choose **640x480** in the game's window-size question at
  start (ウィンドウサイズ, the first of the two buttons). If you choose 800x600 there, use
  `-w 800 -h 600`.
- `-S integer` keeps the pixels square and sharp.

On a Steam Deck in Game Mode, gamescope already runs: the first launch option is enough.

If the game window stays black after the launcher, click into it once.

## Building from source

Requirements: Python 3.10+, clang, lld-link and llvm-dlltool (LLVM, for the DLL), and the game
installed by Steam.

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/setup.py [STEAM_FOLDER]   # checks the Steam files, copies them to orig/
.venv/bin/python tools/build.py                  # build/WINMM.DLL + build/SAN5EN.PAK
.venv/bin/python tools/install.py                # optional: install into the Steam folder (testing)
.venv/bin/python tools/install.py --restore      #           and put the original state back
.venv/bin/python tools/package.py 0.9.0          # release/Sangokushi_5_PUK_Steam_English_v0.9.0.zip
```

`tools/setup.py` checks every game file against `tools/steam_files.tsv` (size and SHA-1).
`orig/`, `build/` and `release/` are never committed.

## Repository layout

| Path | Contents |
|---|---|
| `tl/msg/` | English for the message file `MESSAGE.S5`, one file per block, by message number |
| `tl/exestr.txt`, `exestr_refs.tsv` | English for the program's own strings, by address |
| `tl/names/` | Officer, city, title, item and formation names |
| `tl/gfx.txt` | English labels drawn into the game's graphics |
| `tools/setup.py`, `build.py`, `install.py`, `package.py` | Set up from the Steam folder, build, test-install, package a release |
| `tools/tl.py`, `s5msg.py`, `ls11.py`, `text.py` | Translation files: show, check, stats; the message file (LS11 archive) |
| `tools/exestr.py`, `patchgen.py`, `names.py` | Program strings and names -> run-time patches for the DLL |
| `tools/ps1tm.py` | Reuses the English of our PS1 translation for identical Japanese text |
| `tools/pixfont.py`, `fontgen.py` | The English pixel font -> `build/font.h` |
| `tools/s5btn.py`, `s5win.py`, `s5map.py`, `s5graph.py`, `s5henv.py`, `s5fmap.py`, `s5mapanm.py`, `s5ikki.py` | Graphics labels (buttons, panel, map, seasons, battle bar, title, formation chart, duel) |
| `tools/launcher.py`, `tl/launcher.tsv` | Steam's launcher window: English resource DLL (buttons redrawn, texts) |
| `tools/s5pak.py` | Data file differences -> `SAN5EN.PAK` |
| `docs/screenshots/` | Screenshots for this page |
| `hook/` | The DLL: winmm proxy and start-up (`main.c`), font, layout and movie patches (`text.c`), word wrap and window sizing (`wrap.c`), names (`names.c`), the battle-result sentence (`sentence.c`), EXE patches (`exepatch.c`), English data files (`datafiles.c`) |

## Credits

- Translation and hacking: [damon-daemon](https://github.com/damon-daemon)
- Romance of the Three Kingdoms V with Power Up Kit © Koei Tecmo. This is an unofficial fan
  project, not affiliated with or endorsed by Koei Tecmo. Please support the official releases.

## License

The tools, documentation and English translation text in this repository are released under the
[MIT License](LICENSE). This covers only original work in this repository: the game itself and
all of its content (code, Japanese text, graphics, audio) are copyright Koei Tecmo and are not
included or licensed here.
