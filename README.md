# Lex Auto-Solver

Windows desktop companion and word solver for *Bookworm Adventures Deluxe* (Volume 1) and *Bookworm Adventures Volume 2*. It captures the live 4x4 letter grid from either running game window, reads the official word dictionary directly from your local `main.pak` (167,624 words in Vol. 1 or 191,743 words in Vol. 2), and clicks the tile sequence and Attack button in-game.

## How it works

- Detects both `BookwormAdventures.exe` (Vol. 1) and `BookwormAdventuresVol2.exe` (Vol. 2) automatically. When you switch between Vol. 1 and Vol. 2, the solver checks the active game executable's folder and hot-switches to that edition's `main.pak` so every suggested word matches the running game's dictionary.
- Reads `data\compressed.txt` and `fonts\CooperBlack24` directly from your local `main.pak` archive (XOR `0xF7`) at startup in about 0.3 to 0.6 seconds, so no external OCR tool like Tesseract is needed and no copyrighted PopCap files are redistributed.
- Captures the game client area through Win32 `PrintWindow` (trimming the black right/bottom padding created on 125% and 150% DPI-scaled Windows displays), falls back to screen `BitBlt` when needed, and verifies alignment with the golden pillars flanking `X=301..501, Y=309..509` in `ui_bottom2.jpg`.
- Matches each 50x50 tile cell against all 27 `CooperBlack24` glyph masks (`A-Z` plus `?` for Volume 2 Rainbow wildcards), treating the `Q` tile as `Qu` to match the game binary, and detects `normal`, `empty`, `locked`, `smashed`, `plagued`, `charred`, gem tiles (`Amethyst` through `Diamond`), and Volume 2 `Rainbow (?)`, `Cursed`, `Warped`, and `Fire` tiles.
- Filters all playable words using vectorized 3-tier NumPy bitmasks (about 15 to 35 ms even with Rainbow `?` wildcards), sorting results by letter length (`Longest`) or by PopCap's adjusted word-length heart formula plus cumulative gem multipliers (`Strongest`), and flags words that combine 3 or more distinct gems to craft a Rainbow tile.
- Opens as a narrow Always-on-Top panel docked beside the game window with `Capture (F8)`, `Spell`, and `Attack (F9)` side by side at the top, plus global `F8` and `F9` hotkeys while playing.

## Requirements

- Windows 10 or 11 (x64)
- A local installation of *Bookworm Adventures Deluxe* (Volume 1) and/or *Bookworm Adventures Volume 2* containing `main.pak`
- Python 3.10+ with `pyw.exe` (included in the standard Windows Python installer) and the packages listed in `requirements.txt`
- Microsoft Edge or Google Chrome (used to host the compact `--app` window)

## Setup and usage

1. Clone or download this repository and place `autosolver/`, `LexAutoSolver.exe`, `Start_AutoSolver.bat`, and `requirements.txt` inside either your *Bookworm Adventures Deluxe* folder or your *Bookworm Adventures Volume 2* folder (next to `main.pak` or above `Game\main.pak`). One installation can serve both games if both are installed on the same PC.
2. Install the Python dependencies once:

```powershell
py -m pip install -r requirements.txt
```

3. Launch *Bookworm Adventures Deluxe* or *Bookworm Adventures Volume 2* (windowed mode is recommended) and enter a battle so the 4x4 letter grid is visible.
4. Double-click `LexAutoSolver.exe`. It launches directly without opening a `cmd.exe` console window and closes its local Python server automatically when you close the UI window.
5. Click `Capture (F8)` (or press `F8` in-game) to read all 16 tiles. Click any word in the list to preview its `1..N` tile path on the board, then click `Spell` or `Attack (F9)` (or press `F9` in-game to capture and attack with the #1 word directly).

Use `Pin: On` in the header to keep the panel floating above the game window, and open `More Options` at the bottom for `Reset Selection & Capture`, `Repair Stuck Game` (which also runs automatically on startup if a headless `popcapgame1.exe` process is blocking launch), `Avoid plagued & cursed tiles`, manual 16-tile input (`?` for Rainbow wildcard), and the 4x4 capture preview.

## Arena mode

In Arena timed mode (Vol. 1 and Vol. 2), the game automatically pauses and fades the 4x4 letter tiles to transparent whenever its window loses focus. Lex Auto-Solver handles this in two ways:

- `Auto: On` runs a focus-aware background watcher in `app.py` that reads the board only while *Bookworm Adventures Deluxe* is the foreground window and the tiles are settled and opaque. Moving focus to the solver pauses Arena as usual, while your solved word list stays locked in place instead of being overwritten.
- Clicking `Capture (F8)` while Arena is paused automatically restores focus to the game window, waits roughly 0.26 seconds for the fade-in animation to finish, and captures the clearest frame in a short burst. Clicking `Spell` or `Attack (F9)` also waits for the unpause fade-in before clicking the tile path and sending `Attack` plus `Enter`.

For the fastest Arena loop, keep `Pin: On` and `Auto: On` enabled so each new board appears in the floating panel as soon as tiles land, or press `F9` directly in-game without switching windows.

## Volume 1 Rainbow wildcard mod

Open `Vol. 1 Rainbow Tiles (?)` in the companion window to bring *Bookworm Adventures Volume 2*'s Rainbow (`?`) wildcard tile mechanic (+25% gem bonus damage, matches any letter `A-Z` or `Qu`) into *Bookworm Adventures Deluxe* (Volume 1):

- Toggle `Rainbow Tiles (?): On` to install a lightweight PopCap script hook (`scripts\packs\zz_lex_vol1_rainbow.luc`) and live spawn config (`scripts\packs\zz_lex_vol1_rainbow.txt`) inside your Volume 1 directory. A new Rainbow (`?`) tile spawns automatically for every new enemy, stage, multi-phase Boss head, book transition, and Arena wave (up to 3 `?` tiles on the board), combining 3 or more Gem tiles in one word crafts a `?` tile on the replacement drop, and existing gems or ailments are never overwritten.
- Switch between `Vol. 2 + Random` (guaranteed new `?` spawn on every new enemy, stage, boss phase, book switch, and empty-board Scramble, 3+ Gem crafting, plus boosted 55% to 80% replacement and round spawns up to 3 `?` tiles) and `Every Turn` (always keeps at least one `?` wildcard tile on the 4x4 grid plus boosted multi-wildcard spawns). Mode changes take effect live even while Volume 1 is already running.
- Turning the toggle off deletes the hook files cleanly. Mid-battle saves remain safe to load even after disabling the mod.

## Volume 1 custom Lex attack VFX mod

Open `Vol. 1 Custom Attack VFX` in the companion window to upgrade Lex's attack presentation in *Bookworm Adventures Deluxe* (Volume 1) without altering authentic damage numbers:

- Toggle `Attack VFX: On` to install a procedural PopCap script hook (`scripts\packs\zz_lex_vol1_attack.luc`) and live style config (`scripts\packs\zz_lex_vol1_attack.txt`) inside your Volume 1 directory.
- Renders counter-rotating dual arcane magic seals behind Lex, launches glowing spelled-word letter runes across the arena, slices enemies with glowing crescent cross-slashes, and scales into orbital pillars, shockwave rings, supernova star bursts, and a full-stage hyper-beam on stronger or gem-infused words.
- Switch live between `Auto Gem` (adapts colors to Diamond, Crystal, Ruby, Emerald, Amethyst, and Rainbow tiles), `Prismatic` (6-color rainbow overdrive on every attack), and `Solar` (gold-crimson dragon fire). Turning the toggle off removes the hook files cleanly.

## Custom dictionary words

Open `Custom Dictionary Words` in the companion window to add new 3 to 16 letter words or short phrases directly into your local Volume 1 or Volume 2 `main.pak` (`data\compressed.txt`, plus `data\compressed_attribs.dat` in Volume 2) and hot-reload the solver word list:

- Enter single words or short phrases separated by commas or new lines (for example, `mantap, terima kasih, minecraft`). Multi-word phrases automatically add both the individual words and the joined word without spaces when 3 to 16 letters long (with `Q` followed by `U` to match the `Qu` tile).
- Click `Add Starter Pack` to add a curated pack of modern English, gaming, and Indonesian words and short phrases missing from PopCap's original 2006 word list.
- On the first write, the unmodified archive is copied automatically to `main.pak.lex_backup`. Click `Restore Original` anytime while the game is closed to restore the original `main.pak` byte for byte.

## Volume 2 Platinum badge trainer

Open `Vol. 2 Platinum Badges` in the companion window to manage all 8 *Bookworm Adventures Volume 2* Adventure Replay badge categories (`Thesaurus`, `Gem`, `Beatdown`, `Sniper`, `Rainbow`, `Ninja`, `Bonus`, and `Alliterator`) either per category or all at once:

- Toggle `Auto-Platinum After Boss: On` to install a lightweight PopCap script hook (`scripts\packs\zz_lex_badge_trainer.luc`) inside your Volume 2 directory. Defeating any Boss Stage in Volume 2 displays the in-game Platinum badge award popup one by one for every checked category and saves Platinum (`level 3`) to your active profile. Turning the toggle off deletes the hook file cleanly.
- Use the per-category `Plat` buttons, `Platinum Selected`, or `All 8 Platinum` to patch your Volume 2 `.bwa` save profile directly while the game is closed. A `.bwa.bak` backup is saved automatically on first edit and can be restored anytime with `Restore Backup`.

## Project structure

| Path | Role |
| --- | --- |
| `LexAutoSolver.exe` | Windowless .NET GUI launcher (`Subsystem = 2`) that starts `autosolver/app.py` via `pyw.exe` and re-focuses an existing window if already running |
| `Start_AutoSolver.bat` | Shortcut wrapper that launches `LexAutoSolver.exe` |
| `autosolver/pak_assets.py` | Multi-edition XOR `0xF7` reader for Vol. 1/Vol. 2 `main.pak`, prefix decompressor for `data\compressed.txt`, 3-tier bitmask builder, and 27-glyph `CooperBlack24` extractor |
| `autosolver/custom_dictionary.py` | Byte-exact PopCap `main.pak` and prefix-compressed dictionary patcher/restorer for Vol. 1 and Vol. 2 (with `main.pak.lex_backup` safety backup and word/phrase normalizer) |
| `autosolver/vision_win32.py` | Vol. 1/Vol. 2 window detector, headless hung-process recovery, DPI-aware Win32 capture (`PrintWindow` + `BitBlt`), golden-pillar grid locator, tile/gem/Vol. 2 recognizer, `Always-on-Top` docking, and `SendInput` auto-clicker |
| `autosolver/solver.py` | Vectorized 3-mask NumPy word filter (including Rainbow `?` wildcards with +25% gem bonus), PopCap heart damage calculator, and 3-gem Rainbow crafting detector |
| `autosolver/vol1_attack_mod.py` | PopCap `LuaV` runtime hook generator that adds procedural multi-phase custom Lex attack VFX (magic seals, flying word runes, crescent slashes, orbital pillars, shockwaves, and hyper-beam) to Volume 1 |
| `autosolver/vol1_rainbow_mod.py` | PopCap `LuaV` runtime hook generator that adds Volume 2 Rainbow (`?`) wildcard tiles (3+ Gem crafting and random/every-turn battle spawns) to Volume 1 |
| `autosolver/badge_trainer.py` | Byte-exact Vol. 2 `.bwa` profile parser/editor (with backup/restore) and PopCap `LuaV` Boss Stage Auto-Platinum popup hook generator |
| `autosolver/app.py` | Local HTTP server (`127.0.0.1:8765`), automatic Vol. 1/Vol. 2 `main.pak` hot-switcher, focus-aware Arena watcher, `/api/vol1_mod`, `/api/dictionary`, `/api/repair_game`, and `/api/badges` endpoints, global `F8`/`F9` hotkeys, and `--app-lifecycle` watchdog |
| `autosolver/ui.html` | Compact single-column companion interface with Light/Dark themes, interactive tile editor modal (including Rainbow `?`, Cursed, Warped, Fire), manual board input, Vol. 1 Rainbow Tiles panel, Custom Dictionary Words panel, and Vol. 2 Platinum Badges trainer panel |
| `autosolver/launcher.cs` | C# source for `LexAutoSolver.exe` (recompilable with Windows `.NET Framework` `csc.exe /target:winexe`) |
| `autosolver/self_test.py` | Automated 11-suite test harness covering `main.pak` loading, 208-tile glyph benchmark, solver ranking, HTTP endpoints, 125% DPI trimming, Arena fade preservation, Vol. 2 wildcards, the Platinum badge trainer, the Vol. 1 Rainbow wildcard mod, custom dictionary patching/restoration, and the Vol. 1 Custom Attack VFX mod |

## Running tests

From your *Bookworm Adventures Deluxe* or *Bookworm Adventures Volume 2* directory (where `main.pak` or `Game\main.pak` is located):

```powershell
py autosolver\self_test.py
```

The suite checks `main.pak` decompression (167,624+ words for Vol. 1 or 191,743+ words for Vol. 2), 208/208 synthetic `CooperBlack24` glyph matches across 8 tile backgrounds, solver speed and gem priority, all local HTTP endpoints (including `/api/autowatch`, `/api/badges`, `/api/vol1_mod`, `/api/dictionary`, and `/api/repair_game`), GUI subsystem verification on `LexAutoSolver.exe`, 125% DPI padding trimming, Arena focus-loss fade preservation, Vol. 2 Rainbow (`?`) wildcard and special-tile handling, byte-exact `.bwa` + `LuaV` Platinum badge trainer round-trips, Vol. 1 Rainbow (`?`) procedural OCR and `LuaV` hook verification, and byte-exact custom dictionary patching and restoration.

## Disclaimer

This is an unofficial companion tool built for single-player offline play. No PopCap Games executables, DLLs, or `main.pak` assets are included in this repository.
