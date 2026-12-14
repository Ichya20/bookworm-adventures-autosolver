# Lex Auto-Solver

Windows desktop companion and word solver for *Bookworm Adventures Deluxe*. It captures the live 4x4 letter grid from the running game window, searches the official 167,624-word dictionary inside your local `main.pak`, and clicks the tile sequence (and Attack button) in-game.

## How it works

- Reads `data\compressed.txt` and `fonts\CooperBlack24` directly from your local `main.pak` archive (XOR `0xF7`) at startup in about 0.5 seconds, so no external OCR tool like Tesseract is needed and no copyrighted PopCap files are redistributed.
- Captures the game client area through Win32 `PrintWindow` (trimming the black right/bottom padding created on 125% and 150% DPI-scaled Windows displays), falls back to screen `BitBlt` when needed, and verifies alignment with the golden pillars flanking `X=301..501, Y=309..509` in `ui_bottom2.jpg`.
- Matches each 50x50 tile cell against the 26 `CooperBlack24` glyph masks extracted from `main.pak`, treating the `Q` tile as `Qu` to match the game binary, and detects `normal`, `empty`, `locked`, `smashed`, `plagued`, `charred`, and gem tiles (`Amethyst` through `Diamond`).
- Filters all 167,607 playable words in roughly 25 to 30 ms using 26-bit NumPy bitmasks, sorting results by letter length (`Longest`) or by PopCap's adjusted word-length heart formula plus cumulative gem multipliers (`Strongest`).
- Opens as a narrow Always-on-Top panel docked beside the game window with `Capture (F8)`, `Spell`, and `Attack (F9)` side by side at the top, plus global `F8` and `F9` hotkeys while playing.

## Requirements

- Windows 10 or 11 (x64)
- A local installation of *Bookworm Adventures Deluxe* containing `main.pak`
- Python 3.10+ with `pyw.exe` (included in the standard Windows Python installer) and the packages listed in `requirements.txt`
- Microsoft Edge or Google Chrome (used to host the compact `--app` window)

## Setup and usage

1. Clone or download this repository and place `autosolver/`, `LexAutoSolver.exe`, `Start_AutoSolver.bat`, and `requirements.txt` inside your `Bookworm Adventures Deluxe` folder next to `BookwormAdventures.exe` and `main.pak`.
2. Install the Python dependencies once:

```powershell
py -m pip install -r requirements.txt
```

3. Launch *Bookworm Adventures Deluxe* (windowed mode is recommended) and enter a battle so the 4x4 letter grid is visible.
4. Double-click `LexAutoSolver.exe`. It launches directly without opening a `cmd.exe` console window and closes its local Python server automatically when you close the UI window.
5. Click `Capture (F8)` (or press `F8` in-game) to read all 16 tiles. Click any word in the list to preview its `1..N` tile path on the board, then click `Spell` or `Attack (F9)` (or press `F9` in-game to capture and attack with the #1 word directly).

Use `Pin: On` in the header to keep the panel floating above the game window, and open `More Options` at the bottom for `Reset Selection & Capture`, `Avoid plagued tiles`, manual 16-letter input, and the 4x4 capture preview.

## Arena mode

In Arena timed mode, the game automatically pauses and fades the 4x4 letter tiles to transparent whenever its window loses focus. Lex Auto-Solver handles this in two ways:

- `Auto: On` runs a focus-aware background watcher in `app.py` that reads the board only while *Bookworm Adventures Deluxe* is the foreground window and the tiles are settled and opaque. Moving focus to the solver pauses Arena as usual, while your solved word list stays locked in place instead of being overwritten.
- Clicking `Capture (F8)` while Arena is paused automatically restores focus to the game window, waits roughly 0.26 seconds for the fade-in animation to finish, and captures the clearest frame in a short burst. Clicking `Spell` or `Attack (F9)` also waits for the unpause fade-in before clicking the tile path and sending `Attack` plus `Enter`.

For the fastest Arena loop, keep `Pin: On` and `Auto: On` enabled so each new board appears in the floating panel as soon as tiles land, or press `F9` directly in-game without switching windows.

## Project structure

| Path | Role |
| --- | --- |
| `LexAutoSolver.exe` | Windowless .NET GUI launcher (`Subsystem = 2`) that starts `autosolver/app.py` via `pyw.exe` and re-focuses an existing window if already running |
| `Start_AutoSolver.bat` | Shortcut wrapper that launches `LexAutoSolver.exe` |
| `autosolver/pak_assets.py` | XOR `0xF7` reader for `main.pak`, prefix decompressor for `data\compressed.txt`, and `CooperBlack24` glyph/pillar extractor |
| `autosolver/vision_win32.py` | DPI-aware Win32 capture (`PrintWindow` + `BitBlt`), golden-pillar grid locator, tile/gem recognizer, `Always-on-Top` docking, and `SendInput` auto-clicker |
| `autosolver/solver.py` | 26-bit NumPy bitmask word filter and PopCap adjusted word-length heart damage calculator |
| `autosolver/app.py` | Local HTTP server (`127.0.0.1:8765`), global `F8`/`F9` hotkey thread, and `--app-lifecycle` auto-shutdown watchdog |
| `autosolver/ui.html` | Compact single-column companion interface with Light/Dark themes, interactive tile editor modal, and manual board input |
| `autosolver/launcher.cs` | C# source for `LexAutoSolver.exe` (recompilable with Windows `.NET Framework` `csc.exe /target:winexe`) |
| `autosolver/self_test.py` | Automated test suite for `main.pak` loading, 208-tile glyph benchmark, solver ranking, HTTP endpoints, and 125% DPI capture trimming |

## Running tests

From your `Bookworm Adventures Deluxe` directory (where `main.pak` is located):

```powershell
py autosolver\self_test.py
```

The suite checks `main.pak` decompression (167,624 words), 208/208 synthetic `CooperBlack24` glyph matches across 8 tile backgrounds, solver speed and gem priority, all local HTTP endpoints (including `/api/autowatch`), GUI subsystem verification on `LexAutoSolver.exe`, 125% DPI padding trimming, and Arena focus-loss fade preservation.

## Disclaimer

This is an unofficial companion tool built for single-player offline play. No PopCap Games executables, DLLs, or `main.pak` assets are included in this repository.
