from __future__ import annotations

import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import urllib.request

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from pak_assets import GameAssets
from solver import solve_board
from vision_win32 import (
    _is_game_window_match,
    analyze_grid_from_canvas,
    locate_grid_box_800,
    recognize_tile_50x50,
    trim_printwindow_dpi_padding,
)


def render_synthetic_tile(
    assets: GameAssets,
    bg_kind: str,
    letter: str,
    shift_x: int = 2,
    shift_y: int = 2,
    with_pips: bool = True,
) -> np.ndarray:
    tile = assets.tile_bg_images[bg_kind].copy()
    g = assets.glyph_map[letter]
    dx0 = max(0, min(50 - g.raw_mk.shape[1], (50 - g.width) // 2 + g.ox + shift_x))
    dy0 = shift_y
    rh, rw = g.raw_mk.shape
    x1, y1 = min(50, dx0 + rw), min(50, dy0 + rh)
    alpha = g.raw_mk[: y1 - dy0, : x1 - dx0, None].astype(np.float32) / 255.0
    tile[dy0:y1, dx0:x1] = (
        tile[dy0:y1, dx0:x1] * (1.0 - alpha) + g.raw_fg[: y1 - dy0, : x1 - dx0] * alpha
    ).astype(np.uint8)

    if with_pips:
        p_a = assets.pips_mk[:, :11, None].astype(np.float32) / 255.0
        for px in (24, 30, 36):
            tile[37:48, px : px + 11] = (
                tile[37:48, px : px + 11] * (1.0 - p_a) + assets.pips_fg[:, :11] * p_a
            ).astype(np.uint8)
    return tile


def test_1_pak_and_dictionary() -> GameAssets:
    t0 = time.perf_counter()
    assets = GameAssets()
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.5, f"main.pak load took {elapsed:.3f}s (expected < 1.5s)"
    assert assets.raw_word_count >= 167624, (
        f"Unexpected main.pak word count: {assets.raw_word_count}"
    )
    assert len(assets.glyphs) == 27 and "?" in assets.glyph_map, (
        f"Expected 27 glyphs (A-Z + ?), got {len(assets.glyphs)}"
    )

    by_word = dict(zip(assets.display_words, assets.tokens_list))
    must_words = ("QUEEN", "QUARTZ", "AARDVARK", "ABACIST" if assets.edition == "vol2" else "ZYZZYVA")
    for must_have in must_words:
        assert must_have in by_word, f"Missing expected word {must_have}"
    assert "QAT" not in by_word and "QI" not in by_word, "Non-QU Q words must be excluded"
    assert by_word["QUEEN"] == "QEEN" and len("QUEEN") == 5

    print(
        f"[TEST 1] PASS - main.pak ({assets.edition}) loaded in {elapsed*1000:.0f} ms, "
        f"{assets.raw_word_count} raw words ({len(assets.display_words)} playable), 27 glyphs (A-Z + ?)."
    )
    return assets


def test_2_recognizer_benchmark(assets: GameAssets) -> None:
    bgs = ["normal", "sapphire", "ruby", "diamond", "emerald", "plagued", "charred", "topaz"]
    correct = 0
    total = 0
    mismatches: list[str] = []

    for bg_kind in bgs:
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            cell = render_synthetic_tile(assets, bg_kind, ch, shift_x=2, shift_y=2, with_pips=True)
            pred_ch, _, score = recognize_tile_50x50(assets, cell)
            total += 1
            if pred_ch == ch:
                correct += 1
            else:
                mismatches.append(f"{bg_kind}/{ch} -> {pred_ch} ({score})")

    assert correct == 208 and total == 208, (
        f"Glyph accuracy {correct}/{total} < 100%: {mismatches[:10]}"
    )

    # Special states: locked and empty.
    locked_ch, locked_kind, _ = recognize_tile_50x50(assets, assets.locked_rgb)
    assert locked_ch == "" and locked_kind == "locked", f"Locked tile failed: {(locked_ch, locked_kind)}"

    empty_cell = np.full((50, 50, 3), [16, 12, 4], dtype=np.uint8)
    empty_ch, empty_kind, _ = recognize_tile_50x50(assets, empty_cell)
    assert empty_ch == "" and empty_kind == "empty", f"Empty cell failed: {(empty_ch, empty_kind)}"

    # Tile background kind classification across key gem/ailment types.
    kind_checks = ["normal", "diamond", "sapphire", "ruby", "emerald", "amethyst", "plagued", "smashed"]
    for expected_kind in kind_checks:
        cell = render_synthetic_tile(assets, expected_kind, "E", shift_x=0, shift_y=0, with_pips=False)
        pred_ch, pred_kind, _ = recognize_tile_50x50(assets, cell)
        assert pred_ch == "E" and pred_kind == expected_kind, (
            f"Kind mismatch for {expected_kind}: got letter={pred_ch}, kind={pred_kind}"
        )

    print(
        f"[TEST 2] PASS - CooperBlack24 benchmark {correct}/{total} (100.0%), "
        f"locked/empty & {len(kind_checks)} gem/ailment kinds verified."
    )


def test_3_solver_speed_and_ranking(assets: GameAssets) -> None:
    letters = list("QUARTZEENSINGLED")
    tiles = []
    for i, ch in enumerate(letters):
        kind = "normal"
        if i == 6:
            kind = "diamond"  # First E is Diamond (+100%)
        elif i == 7:
            kind = "smashed"  # Second E is Smashed (0 weight)
        tiles.append(
            {
                "index": i,
                "row": i // 4,
                "col": i % 4,
                "letter": ch,
                "kind": kind,
                "confidence": 1.0,
            }
        )

    t0 = time.perf_counter()
    res_long = solve_board(assets, tiles, sort_by="longest", limit=50)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    assert dt_ms < 50.0, f"Solve took {dt_ms:.2f} ms (expected < 50 ms)"
    assert res_long["total_found"] > 100, f"Too few words found: {res_long['total_found']}"

    lens = [w["char_len"] for w in res_long["words"]]
    assert lens == sorted(lens, reverse=True), "Longest sort is not descending by char_len"

    # Verify QUEEN specifically picks Diamond E (index 6) and normal E (index 14), skipping Smashed E (index 7).
    res_queen = solve_board(assets, tiles, sort_by="damage", query="QUEEN", limit=50)
    queen = next((w for w in res_queen["words"] if w["word"] == "QUEEN"), None)
    assert queen is not None, "QUEEN was not found"
    assert queen["char_len"] == 5 and queen["tile_len"] == 4
    assert 6 in queen["tile_indices"] and 7 not in queen["tile_indices"], (
        f"QUEEN should pick diamond E (6) over smashed E (7): {queen['tile_indices']}"
    )

    res_dmg = solve_board(assets, tiles, sort_by="damage", limit=50)
    dmgs = [w["est_hearts"] for w in res_dmg["words"]]
    assert dmgs == sorted(dmgs, reverse=True), "Damage sort is not descending by est_hearts"

    print(
        f"[TEST 3] PASS - Solved {res_long['total_found']} words in {dt_ms:.2f} ms; "
        f"top longest={res_long['words'][0]['word']} ({res_long['words'][0]['char_len']} chars), "
        f"top damage={res_dmg['words'][0]['word']} ({res_dmg['words'][0]['est_hearts']} hearts)."
    )


def test_4_http_api_and_ui() -> None:
    port = 18765
    proc = subprocess.Popen(
        [
            sys.executable,
            str(HERE / "app.py"),
            "--port",
            str(port),
            "--no-browser",
            "--no-hotkeys",
            "--no-autowatch",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        ready = False
        for _ in range(40):
            try:
                with urllib.request.urlopen(base + "/", timeout=1.0) as resp:
                    if resp.status == 200:
                        ready = True
                        html = resp.read().decode("utf-8")
                        break
            except Exception:
                time.sleep(0.1)
        assert ready, "Local HTTP server did not start within 4s"
        assert '<html lang="en"' in html
        assert "<main" in html and "<h1>" in html
        assert 'id="vol1AttackToggleBtn"' in html
        assert "\u2014" not in html, "Em dash (U+2014) found in ui.html!"

        # Check GET /api/state
        with urllib.request.urlopen(base + "/api/state?since=0", timeout=2.0) as resp:
            assert resp.status == 200
            st = json.loads(resp.read().decode("utf-8"))
            assert st["raw_word_count"] >= 167624
            assert st["game_edition"] in ("vol1", "vol2")
            assert st["auto_watch"] is True

        # Check POST /api/autowatch toggle (False -> True)
        for target_watch in (False, True):
            aw_req = urllib.request.Request(
                base + "/api/autowatch",
                data=json.dumps({"auto_watch": target_watch}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(aw_req, timeout=2.0) as resp:
                assert resp.status == 200
                aw_res = json.loads(resp.read().decode("utf-8"))
                assert aw_res["ok"] is True and aw_res["auto_watch"] is target_watch

        # Check POST /api/solve
        manual_tiles = [
            {"index": i, "row": i // 4, "col": i % 4, "letter": ch, "kind": "normal", "confidence": 1.0}
            for i, ch in enumerate("QUARTZEENSINGLED")
        ]
        req = urllib.request.Request(
            base + "/api/solve",
            data=json.dumps({"tiles": manual_tiles, "sort_by": "longest"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            assert resp.status == 200
            solved = json.loads(resp.read().decode("utf-8"))
            assert solved["ok"] is True
            assert solved["total_found"] > 100
            assert len(solved["words"][0]["tile_indices"]) >= 3

        # Check POST /api/capture handles both live game and no-game states gracefully.
        assert _is_game_window_match("Bookworm Adventures Deluxe - File Explorer", "explorer.exe") is False
        assert _is_game_window_match("Bookworm Adventures Deluxe 1.0", "popcapgame1.exe") is True
        assert _is_game_window_match("Bookworm Adventures Volume 2", "BookwormAdventuresVol2.exe") is True
        cap_req = urllib.request.Request(
            base + "/api/capture",
            data=json.dumps({"reset_selection": False, "sort_by": "longest"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(cap_req, timeout=4.0) as resp:
            assert resp.status == 200
            cap = json.loads(resp.read().decode("utf-8"))
            assert "game_found" in cap and "state_version" in cap

        # Check POST /api/pin and POST /api/show.
        pin_req = urllib.request.Request(
            base + "/api/pin",
            data=json.dumps({"pinned": True, "reposition": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(pin_req, timeout=2.0) as resp:
            assert resp.status == 200
            pin_res = json.loads(resp.read().decode("utf-8"))
            assert pin_res["ok"] is True and pin_res["pinned"] is True

        show_req = urllib.request.Request(base + "/api/show", data=b"", method="POST")
        with urllib.request.urlopen(show_req, timeout=2.0) as resp:
            assert resp.status == 200
            show_res = json.loads(resp.read().decode("utf-8"))
            assert show_res["ok"] is True

        # Check GET /api/badges and GET /api/vol1_mod
        with urllib.request.urlopen(base + "/api/badges", timeout=2.0) as resp:
            assert resp.status == 200
            bdg = json.loads(resp.read().decode("utf-8"))
            assert bdg["ok"] is True and len(bdg["categories"]) == 8

        with urllib.request.urlopen(base + "/api/vol1_mod", timeout=2.0) as resp:
            assert resp.status == 200
            v1m = json.loads(resp.read().decode("utf-8"))
            assert v1m["ok"] is True and "hook" in v1m and "vol1_found" in v1m
            assert "attack_vfx" in v1m and "style" in v1m["attack_vfx"]

        with urllib.request.urlopen(base + "/api/dictionary", timeout=3.0) as resp:
            assert resp.status == 200
            dct = json.loads(resp.read().decode("utf-8"))
            assert dct["ok"] is True and "editions" in dct

        rep_req = urllib.request.Request(
            base + "/api/repair_game",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(rep_req, timeout=2.0) as resp:
            assert resp.status == 200
            rep = json.loads(resp.read().decode("utf-8"))
            assert rep["ok"] is True and "message" in rep

        # Verify LexAutoSolver.exe exists and is compiled as IMAGE_SUBSYSTEM_WINDOWS_GUI (2).
        exe_path = HERE.parent / "LexAutoSolver.exe"
        assert exe_path.is_file(), f"Missing {exe_path}"
        exe_bytes = exe_path.read_bytes()
        pe_off = struct.unpack_from("<I", exe_bytes, 0x3C)[0]
        magic = struct.unpack_from("<H", exe_bytes, pe_off + 24)[0]
        subsystem_off = pe_off + 24 + (68 if magic in (0x10B, 0x20B) else 68)
        subsystem = struct.unpack_from("<H", exe_bytes, subsystem_off)[0]
        assert subsystem == 2, f"Expected Windows GUI subsystem (2), got {subsystem}"

        # Verify zero em dashes (U+2014) and zero leftover Indonesian UI tokens across all source files.
        id_tokens = (
            "Tangkap",
            "Serang",
            "Semat:",
            "Pantau:",
            "Terpanjang",
            "Terkuat",
            "Jendela ",
            "Gagal ",
            "Beracun",
            "Kosong",
            "Simpan &",
            "Opsi Tambahan",
            "Hati)",
        )
        for fname in (
            "ui.html",
            "app.py",
            "badge_trainer.py",
            "custom_dictionary.py",
            "vol1_rainbow_mod.py",
            "pak_assets.py",
            "solver.py",
            "vision_win32.py",
            "launcher.cs",
        ):
            txt = (HERE / fname).read_text(encoding="utf-8")
            assert "\u2014" not in txt, f"Em dash (U+2014) found in {fname}"
            for tok in id_tokens:
                assert tok not in txt, f"Leftover Indonesian token {tok!r} found in {fname}"

        print(
            f"[TEST 4] PASS - HTTP API 200 OK (/api/state, /api/autowatch, /api/solve, /api/capture, /api/pin, /api/show), "
            f"LexAutoSolver.exe GUI subsystem={subsystem}, full English, 0 em-dashes, game_found={cap['game_found']}."
        )
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()


def test_5_windowed_dpi_and_real_screenshot(assets: GameAssets) -> None:
    expected = "AGSNNEOPIFFIPOUI"
    canvas_800 = np.full((600, 800, 3), [35, 90, 140], dtype=np.uint8)
    canvas_800[309:600, 0:800] = assets.ui_bottom2_rgb
    for i, ch in enumerate(expected):
        r, c = divmod(i, 4)
        cell = render_synthetic_tile(assets, "normal", ch, shift_x=0, shift_y=0, with_pips=True)
        canvas_800[309 + r * 50 : 309 + (r + 1) * 50, 301 + c * 50 : 301 + (c + 1) * 50] = cell

    # 1. Simulate 125% DPI PrintWindow buffer (800x600 rendered inside top-left of 1000x750 black bitmap).
    padded = np.zeros((750, 1000, 3), dtype=np.uint8)
    padded[:600, :800] = canvas_800
    trimmed = trim_printwindow_dpi_padding(padded, 1000, 750)
    assert trimmed.shape == (600, 800, 3), f"Expected trimmed (600, 800, 3), got {trimmed.shape}"

    res_trimmed = analyze_grid_from_canvas(assets, trimmed)
    got_trimmed = "".join(t["letter"] or "_" for t in res_trimmed["tiles"])
    assert res_trimmed["board_detected"] is True
    assert got_trimmed == expected, f"Trimmed board mismatch: {got_trimmed} != {expected}"
    assert all(t["kind"] == "normal" for t in res_trimmed["tiles"])

    # 2. Simulate untrimmed shifted/shrunk fallback (resize 1000x750 directly to 800x600 without trim).
    shrunk = cv2.resize(padded, (800, 600), interpolation=cv2.INTER_AREA)
    res_fallback = analyze_grid_from_canvas(assets, shrunk)
    got_fallback = "".join(t["letter"] or "_" for t in res_fallback["tiles"])
    assert res_fallback["board_detected"] is True
    assert got_fallback == expected, f"Untrimmed fallback mismatch: {got_fallback} != {expected}"
    assert res_fallback["pillar_score"] >= 0.58

    # 3. Verify on an optional captured desktop screenshot if LEX_TEST_SCREENSHOT is set.
    env_shot = os.environ.get("LEX_TEST_SCREENSHOT", "").strip()
    real_shot_path = Path(env_shot) if env_shot else None
    real_note = "skipped (set LEX_TEST_SCREENSHOT to test custom capture)"
    if real_shot_path and real_shot_path.is_file():
        shot = np.array(Image.open(real_shot_path).convert("RGB"))
        gx, gy, gw, gh, psc = locate_grid_box_800(assets, shot)
        assert psc >= 0.58, f"Pillar locator failed on real desktop screenshot: score={psc}"
        grid_200 = cv2.resize(shot[gy : gy + gh, gx : gx + gw], (200, 200), interpolation=cv2.INTER_CUBIC)
        got_real = ""
        for r in range(4):
            for c in range(4):
                ch, kind, _ = recognize_tile_50x50(assets, grid_200[r * 50 : (r + 1) * 50, c * 50 : (c + 1) * 50])
                assert kind == "normal", f"Real screenshot tile ({r},{c}) got kind={kind}"
                got_real += ch or "_"
        assert got_real == expected, f"Real screenshot mismatch: {got_real} != {expected}"
        real_note = f"16/16 verified (pillar={psc:.2f})"

    print(
        f"[TEST 5] PASS - 125% DPI PrintWindow trim (600x800), untrimmed pillar fallback "
        f"(box={res_fallback['grid_box']}, score={res_fallback['pillar_score']}), real screenshot: {real_note}."
    )


def test_6_arena_focus_fade_preservation(assets: GameAssets) -> None:
    import app as app_mod

    # Simulate Arena mode focus-loss fade (10% tile alpha over dark empty slots).
    faded_canvas = np.full((600, 800, 3), [35, 90, 140], dtype=np.uint8)
    faded_canvas[309:600, 0:800] = assets.ui_bottom2_rgb
    dark_slot = np.full((50, 50, 3), [16, 12, 4], dtype=np.float32)
    for i, ch in enumerate("QUARTZEENSINGLED"):
        r, c = divmod(i, 4)
        cell = render_synthetic_tile(assets, "normal", ch, shift_x=0, shift_y=0, with_pips=True).astype(
            np.float32
        )
        blended = (0.10 * cell + 0.90 * dark_slot).astype(np.uint8)
        faded_canvas[309 + r * 50 : 309 + (r + 1) * 50, 301 + c * 50 : 301 + (c + 1) * 50] = blended

    res_faded = analyze_grid_from_canvas(assets, faded_canvas)
    assert res_faded["board_detected"] is False or res_faded["mean_confidence"] < 0.78, (
        f"Faded Arena board should be rejected: detected={res_faded['board_detected']}, "
        f"conf={res_faded['mean_confidence']}"
    )

    service = app_mod.SolverService(assets)
    manual_tiles = [
        {"index": i, "row": i // 4, "col": i % 4, "letter": ch, "kind": "normal", "confidence": 1.0}
        for i, ch in enumerate("QUARTZEENSINGLED")
    ]
    solved = service.solve_manual(manual_tiles, sort_by="longest")
    assert solved["words"], "Manual solve must produce cached words before testing preservation"
    before_ver = service.state_version
    before_top = solved["words"][0]["word"]

    orig_find = app_mod.find_game_window
    orig_fg = app_mod.is_window_foreground
    orig_cap = app_mod.capture_game_canvas
    try:
        # Case A: Game unfocused (Arena paused) must skip without touching cached words.
        app_mod.find_game_window = lambda: {
            "hwnd": 12345,
            "title": "Bookworm Adventures Deluxe 1.0",
            "is_minimized": False,
        }
        app_mod.is_window_foreground = lambda _hwnd: False
        assert service.poll_focused_game_once() is False
        assert service.state_version == before_ver
        assert service.last_payload["words"][0]["word"] == before_top

        # Case B: Mid-fade frame while regaining focus must also be ignored.
        app_mod.is_window_foreground = lambda _hwnd: True
        app_mod.capture_game_canvas = lambda _hwnd, bring_to_front=False, reset_selection=False: (
            faded_canvas,
            {"hwnd": 12345, "screen_x": 0, "screen_y": 0, "vp_w": 800, "vp_h": 600},
        )
        assert service.poll_focused_game_once() is False
        assert service.state_version == before_ver
        assert service.last_payload["words"][0]["word"] == before_top
    finally:
        app_mod.find_game_window = orig_find
        app_mod.is_window_foreground = orig_fg
        app_mod.capture_game_canvas = orig_cap

    print(
        f"[TEST 6] PASS - Arena 10% alpha fade rejected (detected={res_faded['board_detected']}, "
        f"conf={res_faded['mean_confidence']}), cached board ({before_top}) preserved across focus loss."
    )


def _render_glyph_on_bg(
    assets: GameAssets,
    bg_rgb: np.ndarray,
    letter: str,
    shift_x: int = 2,
    shift_y: int = 2,
    with_pips: bool = True,
) -> np.ndarray:
    tile = bg_rgb.copy()
    g = assets.glyph_map[letter]
    dx0 = max(0, min(50 - g.raw_mk.shape[1], (50 - g.width) // 2 + g.ox + shift_x))
    dy0 = shift_y
    rh, rw = g.raw_mk.shape
    x1, y1 = min(50, dx0 + rw), min(50, dy0 + rh)
    alpha = g.raw_mk[: y1 - dy0, : x1 - dx0, None].astype(np.float32) / 255.0
    tile[dy0:y1, dx0:x1] = (
        tile[dy0:y1, dx0:x1] * (1.0 - alpha) + g.raw_fg[: y1 - dy0, : x1 - dx0] * alpha
    ).astype(np.uint8)
    if with_pips:
        p_a = assets.pips_mk[:, :11, None].astype(np.float32) / 255.0
        for px in (24, 30, 36):
            tile[37:48, px : px + 11] = (
                tile[37:48, px : px + 11] * (1.0 - p_a) + assets.pips_fg[:, :11] * p_a
            ).astype(np.uint8)
    return tile


def test_7_vol2_wildcards_and_tiles(assets: GameAssets) -> None:
    # 1. Verify Rainbow (?), Cursed, Warped, and Fire Vol. 2 tile recognition.
    def make_bg(kind: str, body_rgb: list[int], border_rgb: list[int]) -> np.ndarray:
        if kind in assets.tile_bg_images:
            return assets.tile_bg_images[kind].copy()
        arr = np.full((50, 50, 3), body_rgb, dtype=np.uint8)
        arr[:8, :] = border_rgb
        arr[42:, :] = border_rgb
        return arr

    rainbow_cell = _render_glyph_on_bg(
        assets, make_bg("rainbow", [250, 250, 255], [255, 100, 80]), "?", with_pips=False
    )
    rch, rkind, rsc = recognize_tile_50x50(assets, rainbow_cell)
    assert rch == "?" and rkind == "rainbow", f"Rainbow tile mismatch: {(rch, rkind, rsc)}"

    for expected_kind, body_rgb, border_rgb in (
        ("cursed", [229, 151, 87], [255, 187, 142]),
        ("warped", [226, 212, 124], [250, 248, 80]),
        ("fire", [225, 125, 1], [255, 252, 0]),
    ):
        bg = make_bg(expected_kind, body_rgb, border_rgb)
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            cell = _render_glyph_on_bg(assets, bg, ch, with_pips=True)
            p_ch, p_kind, _ = recognize_tile_50x50(assets, cell)
            assert p_ch == ch and p_kind == expected_kind, (
                f"Vol. 2 {expected_kind}/{ch} mismatch: got {(p_ch, p_kind)}"
            )

    # 2. Verify fast 1-wildcard Rainbow (?) solver speed and exact tile placement.
    wild_board = list("QUART?EENSINGLED")
    tiles = [
        {
            "index": i,
            "row": i // 4,
            "col": i % 4,
            "letter": ch,
            "kind": "rainbow" if ch == "?" else "normal",
            "confidence": 1.0,
        }
        for i, ch in enumerate(wild_board)
    ]
    t0 = time.perf_counter()
    res_wild = solve_board(assets, tiles, sort_by="longest", limit=50)
    wild_ms = (time.perf_counter() - t0) * 1000.0
    assert wild_ms < 55.0, f"Wildcard solve took {wild_ms:.2f} ms (expected < 55 ms)"
    assert res_wild["total_found"] > 500

    res_qz = solve_board(assets, tiles, sort_by="longest", query="QUARTZ", limit=10)
    quartz = next((w for w in res_qz["words"] if w["word"] == "QUARTZ"), None)
    assert quartz is not None, "QUARTZ should be solvable using Rainbow (?) for missing Z"
    assert quartz["tile_indices"][-1] == 5, f"Rainbow tile (5) must fill Z slot: {quartz['tile_indices']}"
    assert "Rainbow (?=Z)" in quartz["gems_used"], f"Missing Rainbow annotation: {quartz['gems_used']}"

    # 3. Verify Rainbow (?) substituting for Qu tile, 3-gem Rainbow craft notice, and Cursed avoidance.
    gem_tiles = [
        {"index": 0, "row": 0, "col": 0, "letter": "?", "kind": "rainbow", "confidence": 1.0},
        {"index": 1, "row": 0, "col": 1, "letter": "E", "kind": "diamond", "confidence": 1.0},
        {"index": 2, "row": 0, "col": 2, "letter": "E", "kind": "ruby", "confidence": 1.0},
        {"index": 3, "row": 0, "col": 3, "letter": "N", "kind": "emerald", "confidence": 1.0},
        {"index": 4, "row": 1, "col": 0, "letter": "T", "kind": "cursed", "confidence": 1.0},
    ]
    res_q = solve_board(assets, gem_tiles, sort_by="damage", query="QUEEN", limit=5)
    queen = next((w for w in res_q["words"] if w["word"] == "QUEEN"), None)
    assert queen is not None and queen["tile_indices"][0] == 0
    assert "Rainbow (?=Qu)" in queen["gems_used"]
    assert "3+ Gems (Crafts Rainbow!)" in queen["gems_used"]

    res_no_curse = solve_board(assets, gem_tiles, avoid_plagued=True, query="TEEN", limit=5)
    assert all(4 not in w["tile_indices"] for w in res_no_curse["words"]), (
        "avoid_plagued=True must exclude Cursed tile (4)"
    )

    print(
        f"[TEST 7] PASS - Vol. 2 Rainbow (?)/Cursed/Warped/Fire recognized, "
        f"wildcard solve ({res_wild['total_found']} words) in {wild_ms:.2f} ms, 3-gem craft & Cursed filter verified."
    )


def test_8_vol2_platinum_badge_trainer() -> None:
    import re
    import tempfile

    import badge_trainer as bt

    # 1. Synthetic BWA round-trip covering all 6 binary tags (int, float_str, bool, str, table, nil).
    sample_items = [
        ("AdventureComplete", ("bool", 0)),
        ("BadgeBeatdown", ("int", 0)),
        ("BadgeThesaurus", ("int", 2)),
        ("SampleTable", ("table", [
            (("int_k", 0), ("table", [
                (("str_k", b"mLetter"), ("str", b"Q")),
                (("str_k", b"mAttributes"), ("table", [(("int_k", 1), ("nil", None))])),
            ])),
            (("int_k", 1), ("str", b"Rainbow")),
        ])),
        ("XPPercent", ("float_str", b"0.250000")),
    ]
    raw_syn = bt.encode_bwa_items(sample_items)
    assert bt.encode_bwa_items(bt.parse_bwa_bytes(raw_syn)) == raw_syn, "Synthetic BWA round-trip failed"

    # 2. Read-only byte-exact round-trip check on any discovered real Vol. 2 .bwa profile.
    real_checked = 0
    for prof in bt.discover_vol2_profiles():
        real_raw = Path(prof["path"]).read_bytes()
        assert bt.encode_bwa_items(bt.parse_bwa_bytes(real_raw)) == real_raw, (
            f"Real BWA round-trip mismatch on {prof['name']}"
        )
        real_checked += 1

    # 3. Profile per-category Platinum apply, All-8 Platinum apply, backup, and restore in temp dir.
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        bwa_file = tmp / "Tester.bwa"
        bwa_file.write_bytes(raw_syn)

        p1 = bt.apply_profile_badges(bwa_file, {"Rainbow": 3})
        assert p1["badges"]["Rainbow"]["level"] == 3 and p1["badges"]["Rainbow"]["level_name"] == "Platinum"
        assert p1["badges"]["Thesaurus"]["level"] == 2  # untouched
        assert p1["adventure_complete"] is True
        assert p1["has_backup"] is True
        parsed_keys = [k for k, _ in bt.parse_bwa_bytes(bwa_file.read_bytes())]
        assert parsed_keys == sorted(parsed_keys), "BWA top-level keys must stay ASCII-sorted"

        p_all = bt.apply_profile_badges(bwa_file, {c["id"]: 3 for c in bt.BADGE_CATEGORIES})
        assert p_all["platinum_count"] == 8
        kv_all = dict(bt.parse_bwa_bytes(bwa_file.read_bytes()))
        assert kv_all["Obliterates"][1] >= 20
        assert kv_all["TotalOneWordKills"][1] >= 50
        assert kv_all["TotalBonusWords"][1] >= 50

        bt.restore_profile_backup(bwa_file)
        assert bwa_file.read_bytes() == raw_syn, "Backup restore must match original bytes exactly"

        # 4. Boss Stage Auto-Platinum LuaV hook lifecycle, flat JeffLua syntax, and binary chunk verification.
        st_on = bt.install_stage_hook(tmp, ["Thesaurus", "Rainbow"])
        assert st_on["enabled"] is True and st_on["categories"] == ["Thesaurus", "Rainbow"]
        cfg_file = tmp / bt.HOOK_CFG_REL_PATH
        assert cfg_file.is_file() and cfg_file.read_text(encoding="ascii") == ",Thesaurus,Rainbow,"
        hook_bytes = Path(st_on["hook_path"]).read_bytes()
        assert hook_bytes.startswith(bt.LUAV_HEADER), "Invalid LuaV header in stage hook"
        hook_src = bt.build_stage_hook_source(["Thesaurus", "Rainbow"])
        assert re.search(r"\b(then|end|elseif)\b", hook_src) is None, (
            "JeffLua must not use Lua then/end/elseif keywords"
        )
        assert "#" not in hook_src and "*self.mBadges > 0" in hook_src, (
            "JeffLua must use *tbl length operator rather than #"
        )
        assert "EnemiesLeft() == 0" not in hook_src and "!self:EnemiesLeft()" in hook_src, (
            "BattleEngine:EnemiesLeft() returns boolean false on Boss Stages"
        )
        assert ", 1, true)" not in hook_src, (
            "JeffLua string.find is 0-indexed and must not start at index 1"
        )
        assert "return __LexCall" not in hook_src and "= __LexCall" not in hook_src and "return r;" not in hook_src, (
            "Void C++ LuaClass callbacks must not capture or return nil (causes Invalid return type in LuaClassRet)"
        )
        assert "prof:" not in hook_src and "profile:" not in hook_src, (
            "Vol. 2 profile.* C functions are static dot-called functions, not colon methods (colon crashes at 0x0047B496)"
        )
        assert (
            'prof.Set("AdventureComplete", true)' in hook_src
            and "prof.Set(item.k, 3)" in hook_src
            and "prof.Save()" in hook_src
        ), "Vol. 2 badge hook must call prof.Set and prof.Save with dot syntax"
        # Every function/def declaration must be at brace depth 0 (JeffLua forbids non-local nested functions).
        depth = 0
        for line_no, raw_line in enumerate(hook_src.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith(("function ", "def ")):
                assert depth == 0, f"Nested declaration at line {line_no} (depth={depth}): {stripped}"
            in_str = False
            for ch in raw_line:
                if ch == '"':
                    in_str = not in_str
                elif not in_str:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
        assert depth == 0, f"Unbalanced braces in JeffLua hook (final depth={depth})"
        for required_tok in (
            "gGetStartupScriptTable",
            "def __gLexAllBadges",
            "RegisterLinkedClass = __LexRegisterLinkedClass",
            "function __gLexMethods:Setup()",
            "function __gLexMethods:EndBattle(winner, loser)",
            "function __gLexMethods:FinishBadgeEffect()",
            "SetupBadgeEffect",
            "__gLexDynCall@obj:fn",
            'print("[LexBadgeTrainer] Boss Platinum hook active")',
        ):
            assert required_tok in hook_src, f"Missing required JeffLua hook symbol: {required_tok}"

        # Parse the generated LuaV 5.0.2 binary chunk and verify exact byte layout.
        p = len(bt.LUAV_HEADER)
        sl = struct.unpack_from("<I", hook_bytes, p)[0]
        p += 4 + sl + 12
        nlines = struct.unpack_from("<I", hook_bytes, p)[0]
        p += 4 + 4 * nlines
        nloc, nup = struct.unpack_from("<II", hook_bytes, p)
        assert nloc == 0 and nup == 0
        p += 8
        nk = struct.unpack_from("<I", hook_bytes, p)[0]
        assert nk == 3
        p += 4
        parsed_consts: list[str] = []
        for _ in range(nk):
            tag = hook_bytes[p]
            assert tag == 5
            cl = struct.unpack_from("<I", hook_bytes, p + 1)[0]
            parsed_consts.append(hook_bytes[p + 5 : p + 5 + cl].rstrip(b"\x00").decode("latin1"))
            p += 5 + cl
        assert parsed_consts == ["pcall", "loadstring", hook_src]
        np_child = struct.unpack_from("<I", hook_bytes, p)[0]
        assert np_child == 0
        p += 4
        ncode = struct.unpack_from("<I", hook_bytes, p)[0]
        assert ncode == 6
        p += 4
        vm_code = struct.unpack_from("<6I", hook_bytes, p)
        assert vm_code[-1] == 0x0000801D
        p += 4 * ncode
        assert p == len(hook_bytes), f"Unexpected trailing bytes in LuaV chunk: {p} != {len(hook_bytes)}"

        st_off = bt.remove_stage_hook(tmp)
        assert st_off["enabled"] is False
        assert not Path(st_on["hook_path"]).exists() and not cfg_file.exists()

    print(
        f"[TEST 8] PASS - Vol. 2 BWA round-trip (synthetic + {real_checked} local profile), "
        f"per-category/all-8 Platinum + backup restore, and Boss Stage LuaV hook verified."
    )


def test_9_vol1_rainbow_wildcard_mod(assets: GameAssets) -> None:
    import re
    import tempfile

    import badge_trainer as bt
    import vol1_rainbow_mod as v1

    # 1. Verify procedural 50x50 Vol. 1 Rainbow tile + '?' glyph is recognized as ("?", "rainbow") >= 0.80.
    proc_bg = v1.make_procedural_rainbow_tile_50x50()
    proc_cell = _render_glyph_on_bg(assets, proc_bg, "?", shift_x=2, shift_y=2, with_pips=False)
    rch, rkind, rsc = recognize_tile_50x50(assets, proc_cell)
    assert rch == "?" and rkind == "rainbow" and rsc >= 0.80, (
        f"Procedural Vol. 1 Rainbow tile OCR failed: {(rch, rkind, rsc)}"
    )

    # 2. Verify Rainbow wildcard (+25% gem bonus) yields higher est_hearts than plain 1.0-weight letter equivalent.
    plain_tiles = [
        {"index": i, "row": i // 4, "col": i % 4, "letter": ch, "kind": "normal", "confidence": 1.0}
        for i, ch in enumerate("QUARTZEENSINGLED")
    ]
    wild_tiles = [
        {
            "index": i,
            "row": i // 4,
            "col": i % 4,
            "letter": "?" if i == 2 else ch,
            "kind": "rainbow" if i == 2 else "normal",
            "confidence": 1.0,
        }
        for i, ch in enumerate("QUARTZEENSINGLED")
    ]
    plain_q = next(w for w in solve_board(assets, plain_tiles, query="QUARTZ", limit=10)["words"] if w["word"] == "QUARTZ")
    wild_q = next(w for w in solve_board(assets, wild_tiles, query="QUARTZ", limit=10)["words"] if w["word"] == "QUARTZ")
    assert wild_q["est_hearts"] > plain_q["est_hearts"], (
        f"Rainbow wildcard should add +25% bonus damage: wild={wild_q['est_hearts']} vs plain={plain_q['est_hearts']}"
    )

    # 3. Verify install / mode-switch / remove lifecycle, flat JeffLua brace depth, and LuaV chunk structure.
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        st_norm = v1.install_vol1_rainbow_hook(tmp, mode="normal")
        assert st_norm["enabled"] is True and st_norm["mode"] == "normal"
        cfg_file = tmp / v1.VOL1_CFG_REL_PATH
        assert cfg_file.is_file() and cfg_file.read_text(encoding="ascii") == "normal"

        st_always = v1.install_vol1_rainbow_hook(tmp, mode="always")
        assert st_always["enabled"] is True and st_always["mode"] == "always"
        assert cfg_file.read_text(encoding="ascii") == "always"

        hook_bytes = Path(st_always["hook_path"]).read_bytes()
        assert hook_bytes.startswith(bt.LUAV_HEADER), "Invalid LuaV header in Vol. 1 Rainbow hook"
        hook_src = v1.build_vol1_rainbow_hook_source("always")
        assert re.search(r"\b(then|end|elseif)\b", hook_src) is None, (
            "JeffLua must not use Lua then/end/elseif keywords"
        )
        assert "#" not in hook_src, "JeffLua must not use Lua # length operator"
        assert ", 1, true)" not in hook_src, "JeffLua string.find is 0-indexed"
        assert "return __LexV1Call" not in hook_src and "= __LexV1Call" not in hook_src and "return r;" not in hook_src, (
            "Void C++ LuaClass callbacks must not capture or return nil (causes Invalid return type in LuaClassRet)"
        )
        assert "ORIGINAL_LETTER_BONUSES" not in hook_src and "ORIGINAL_GEM_BONUS_PCT" not in hook_src, (
            "Do not mutate setprot-locked ORIGINAL_* tables"
        )
        assert ":GetWidth(" not in hook_src and ":GetCelWidth()" in hook_src, (
            "Vol. 1 Image Lua binding exposes GetCelWidth(), not GetWidth()"
        )
        assert "pcall(" in hook_src, "Vol. 1 Rainbow hook must guard runtime callbacks with pcall"
        assert "common.Append(GEM_ALCHEMY_VALUES" not in hook_src, (
            "Do not append to GEM_ALCHEMY_VALUES (Lua 5.0 array length stays 7 and crashes BattleEngine.lua:3247)"
        )

        depth = 0
        for line_no, raw_line in enumerate(hook_src.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith(("function ", "def ")):
                assert depth == 0, f"Nested declaration at line {line_no} (depth={depth}): {stripped}"
            in_str = False
            for ch in raw_line:
                if ch == '"':
                    in_str = not in_str
                elif not in_str:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
        assert depth == 0, f"Unbalanced braces in Vol. 1 Rainbow hook (final depth={depth})"

        # Enforce pure void returns (no `return <expr>;`) inside all C++ callback wrappers and __LexV1Call* helpers.
        cur_fn = ""
        fn_depth = 0
        for line_no, raw_line in enumerate(hook_src.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith("function "):
                cur_fn = stripped
                fn_depth = 0
            in_str = False
            for ch in raw_line:
                if ch == '"':
                    in_str = not in_str
                elif not in_str:
                    if ch == "{":
                        fn_depth += 1
                    elif ch == "}":
                        fn_depth -= 1
            if cur_fn.startswith(
                (
                    "function __LexV1Call",
                    "function __gLexV1TileM:",
                    "function __gLexV1TEM:",
                    "function __gLexV1BEM:",
                )
            ):
                if re.match(r"^return\s+\S", stripped):
                    raise AssertionError(
                        f"Non-void return inside void callback {cur_fn} at line {line_no}: {stripped}"
                    )
            if fn_depth == 0 and "}" in stripped:
                cur_fn = ""

        for required_tok in (
            "gGetStartupScriptTable",
            'LETTER_BONUSES["?"] = 0',
            'GEM_BONUS_PCT["rainbow"] = 0.25',
            'GEM_ALCHEMY_VALUES[2]["rainbow"] = 4',
            "function __LexV1BEGetAlchemy(selfObj, name)",
            "function RainbowTile:new(...)",
            "function RainbowTile:Init(argTable)",
            "function RainbowTile:SaveData()",
            "function RainbowTile:SetupArrowHint(x, y, from_callback)",
            "gCountGemTiles = false",
            "function __LexV1BoardReadyToSpawn()",
            "function __LexV1SpawnFromList(",
            "function __LexV1ArmEncounterSpawn()",
            "function __LexV1IsArenaScrolling()",
            "function __LexV1CheckEncounterSpawn()",
            "curEnemy ~= __gLexV1St.spawnedEnemy",
            "curBook ~= __gLexV1St.spawnedBook",
            '[LexVol1Rainbow] Spawned Rainbow tile for new encounter',
            "curWilds < 3",
            "gBoard:GridGetTile(",
            "function __gLexV1TEM:RestoreGridState()",
            "function __gLexV1TEM:AwardMiniGameGems()",
            "function __gLexV1TEM:Update()",
            "function __gLexV1TEM:ValidWordSpelled(is_valid, num_tiles, ...)",
            "gBoard:ValidateWord(",
            "gBoard:CheckIfWordStillValid()",
            "function __gLexV1BEM:SetupNextStage()",
            "function __gLexV1BEM:SubmitTiles(num_tiles, word)",
            "function __gLexV1BEM:CreateBonusTiles(...)",
            "RegisterLinkedClass = __LexV1RegisterLinkedClass",
            'print("[LexVol1Rainbow] Vol. 1 Rainbow wildcard hook active")',
        ):
            assert required_tok in hook_src, f"Missing required Vol. 1 Rainbow symbol: {required_tok}"

        # Parse the generated LuaV 5.0.2 binary chunk and verify zero trailing bytes.
        p = len(bt.LUAV_HEADER)
        sl = struct.unpack_from("<I", hook_bytes, p)[0]
        p += 4 + sl + 12
        nlines = struct.unpack_from("<I", hook_bytes, p)[0]
        p += 4 + 4 * nlines
        nloc, nup = struct.unpack_from("<II", hook_bytes, p)
        assert nloc == 0 and nup == 0
        p += 8
        nk = struct.unpack_from("<I", hook_bytes, p)[0]
        assert nk == 3
        p += 4
        parsed_consts: list[str] = []
        for _ in range(nk):
            assert hook_bytes[p] == 5
            cl = struct.unpack_from("<I", hook_bytes, p + 1)[0]
            parsed_consts.append(hook_bytes[p + 5 : p + 5 + cl].rstrip(b"\x00").decode("latin1"))
            p += 5 + cl
        assert parsed_consts == ["pcall", "loadstring", hook_src]
        assert struct.unpack_from("<I", hook_bytes, p)[0] == 0
        p += 4
        ncode = struct.unpack_from("<I", hook_bytes, p)[0]
        assert ncode == 6
        p += 4 + 4 * ncode
        assert p == len(hook_bytes), f"Unexpected trailing bytes in Vol. 1 LuaV chunk: {p} != {len(hook_bytes)}"

        st_off = v1.remove_vol1_rainbow_hook(tmp)
        assert st_off["enabled"] is False
        assert not Path(st_always["hook_path"]).exists() and not cfg_file.exists()

    print(
        f"[TEST 9] PASS - Vol. 1 Rainbow (?) procedural OCR ({rsc:.3f}), +25% bonus scoring "
        f"({wild_q['est_hearts']} vs {plain_q['est_hearts']}), and flat JeffLua LuaV hook verified."
    )


def test_10_custom_dictionary(assets: GameAssets) -> None:
    import tempfile

    import custom_dictionary as cd

    # 1. Verify word and phrase normalization rules (3-16 A-Z letters, Q=QU, phrase splitting + joining).
    ok_words, skipped = cd.normalize_custom_inputs(
        "terima kasih, minecraft, qat, hi, abcdefghijklmnopq, aku cinta kamu"
    )
    assert "terima" in ok_words and "kasih" in ok_words and "terimakasih" in ok_words
    assert "minecraft" in ok_words and "akucintakamu" in ok_words
    assert "qat" not in ok_words and "hi" not in ok_words and "abcdefghijklmnopq" not in ok_words
    assert len(skipped) >= 3, f"Expected invalid tokens in skipped: {skipped}"

    # 2. Verify byte-exact prefix encoder/decoder round-trip on the active game's dictionary.
    _, active_entries = cd.read_pak_archive(assets.pak_path)
    orig_dict_b = next(payload for _, name, payload, _ in active_entries if name == cd.DICT_ENTRY_NAME)
    decoded = cd.decode_compressed_words(orig_dict_b)
    assert cd.encode_compressed_words(decoded) == orig_dict_b, "compressed.txt round-trip mismatch"

    # 3. Verify synthetic Vol. 1 and Vol. 2 (with compressed_attribs.dat) patch, solve, and byte-exact restore.
    with tempfile.TemporaryDirectory() as tmpdir:
        base_words = ["aah", "aahed", "queen", "quartz"]
        base_dict_b = cd.encode_compressed_words(base_words)
        base_attribs_b = b"".join(struct.pack("<I", i + 1) for i in range(len(base_words)))
        ft = b"\x00" * 8
        required_keep = {
            name: payload
            for _, name, payload, _ in active_entries
            if name != cd.DICT_ENTRY_NAME and name != cd.ATTRIBS_ENTRY_NAME
        }

        for edition, with_attribs in (("vol1", False), ("vol2", True)):
            gdir = Path(tmpdir) / edition
            gdir.mkdir(parents=True, exist_ok=True)
            entries: list[tuple[int, str, bytes, bytes]] = [(0, cd.DICT_ENTRY_NAME, base_dict_b, ft)]
            if with_attribs:
                entries.append((0, cd.ATTRIBS_ENTRY_NAME, base_attribs_b, ft))
            for name, payload in required_keep.items():
                if name.startswith(("fonts\\", "images\\")):
                    entries.append((0, name, payload, ft))
            pak_p = gdir / "main.pak"
            cd.write_pak_archive(pak_p, 0x80, entries)
            orig_pak_bytes = pak_p.read_bytes()

            res = cd.add_custom_words_to_game(
                gdir,
                words_input="terima kasih, minecraft",
                include_defaults=False,
                edition=edition,
            )
            assert res["has_backup"] is True
            assert res["custom_count"] == 4
            assert res["total_word_count"] == len(base_words) + 4

            if with_attribs:
                _, patched_entries = cd.read_pak_archive(pak_p)
                p_dict = next(p for _, n, p, _ in patched_entries if n == cd.DICT_ENTRY_NAME)
                p_attr = next(p for _, n, p, _ in patched_entries if n == cd.ATTRIBS_ENTRY_NAME)
                p_words = cd.decode_compressed_words(p_dict)
                assert len(p_attr) == 4 * len(p_words), "Vol. 2 compressed_attribs.dat alignment mismatch"
                # Original word 'queen' must retain its original uint32 attribute (3); custom 'minecraft' gets 0.
                q_idx = p_words.index("queen")
                m_idx = p_words.index("minecraft")
                assert struct.unpack_from("<I", p_attr, 4 * q_idx)[0] == 3
                assert struct.unpack_from("<I", p_attr, 4 * m_idx)[0] == 0

            patched_assets = GameAssets(pak_p)
            board = [
                {"index": i, "row": i // 4, "col": i % 4, "letter": ch, "kind": "normal", "confidence": 1.0}
                for i, ch in enumerate("TERIMAKASIHMCFTN")
            ]
            solved = solve_board(patched_assets, board, sort_by="longest", limit=20)
            found_words = {w["word"] for w in solved["words"]}
            assert "TERIMAKASIH" in found_words, f"Custom phrase TERIMAKASIH not solved: {found_words}"

            restored = cd.restore_original_dictionary(gdir, edition=edition)
            assert restored["custom_count"] == 0
            assert pak_p.read_bytes() == orig_pak_bytes, f"{edition} restore did not match original bytes"

    print(
        f"[TEST 10] PASS - Custom dictionary normalization, byte-exact compressed.txt ({len(decoded)} words), "
        f"Vol. 1/Vol. 2 main.pak patching + solve ('TERIMAKASIH') + exact backup restore verified."
    )


def test_11_vol1_custom_attack_mod() -> None:
    import re
    import tempfile

    import badge_trainer as bt
    import vol1_attack_mod as va

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        st0 = va.get_vol1_attack_state(tmp)
        assert st0["enabled"] is False and st0["style"] == "arcane"

        for style in ("arcane", "rainbow", "solar"):
            st = va.install_vol1_attack_hook(tmp, style=style)
            assert st["enabled"] is True and st["style"] == style
            cfg_file = tmp / va.VOL1_ATK_CFG_REL_PATH
            assert cfg_file.is_file() and cfg_file.read_text(encoding="ascii").strip() == style

        st_arcane = va.install_vol1_attack_hook(tmp, style="arcane")
        hook_bytes = Path(st_arcane["hook_path"]).read_bytes()
        assert hook_bytes.startswith(bt.LUAV_HEADER)

        hook_src = va.build_vol1_attack_hook_source("arcane")
        assert re.search(r"\b(then|end|elseif)\b", hook_src) is None, "JeffLua must use C-style braces"
        assert "#" not in hook_src, "JeffLua must not use Lua # length operator"
        assert ", 1, true)" not in hook_src, "JeffLua string.find is 0-indexed"
        assert ":GetWidth(" not in hook_src and ":GetCelWidth()" in hook_src, (
            "Vol. 1 Image Lua binding exposes GetCelWidth(), not GetWidth()"
        )
        assert "DrawLine(" not in hook_src, "Avoid unverified DrawLine() calls in Vol. 1 Graphics"
        assert "GetWordValue" not in hook_src, "Never wrap TileEngine:GetWordValue (critical CLASSCALL damage path)"
        assert "pcall(" in hook_src, "Vol. 1 Attack VFX hook must guard runtime callbacks with pcall"

        depth = 0
        for line_no, raw_line in enumerate(hook_src.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith(("function ", "def ")):
                assert depth == 0, f"Nested declaration at line {line_no} (depth={depth}): {stripped}"
            in_str = False
            for ch in raw_line:
                if ch == '"':
                    in_str = not in_str
                elif not in_str:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
        assert depth == 0, f"Unbalanced braces in Vol. 1 Attack VFX hook (final depth={depth})"

        # Enforce pure void returns inside C++ callback wrappers and __LexAtkCall* helpers.
        cur_fn = ""
        fn_depth = 0
        for line_no, raw_line in enumerate(hook_src.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith("function "):
                cur_fn = stripped
                fn_depth = 0
            in_str = False
            for ch in raw_line:
                if ch == '"':
                    in_str = not in_str
                elif not in_str:
                    if ch == "{":
                        fn_depth += 1
                    elif ch == "}":
                        fn_depth -= 1
            if cur_fn.startswith(("function __LexAtkCall", "function __gLexAtkBEM:", "function __gLexAtkLDAM:")):
                if re.match(r"^return\s+\S", stripped):
                    raise AssertionError(
                        f"Non-void return inside void callback {cur_fn} at line {line_no}: {stripped}"
                    )
            if fn_depth == 0 and "}" in stripped:
                cur_fn = ""

        for required_tok in (
            "gGetStartupScriptTable",
            "!__LEX_ATK_ORB",
            "!__LEX_ATK_RING",
            "!__LEX_ATK_STAR",
            "!__LEX_ATK_SLASH",
            "DrawCreaturesLowerLayer",
            "DrawCreaturesTopLayer",
            "LexDefaultAttack",
            "mShakeMax",
            "RegisterLinkedClass = __LexAtkRegisterLinkedClass",
            "[LexVol1Attack] Vol. 1 Custom Attack VFX hook active",
        ):
            assert required_tok in hook_src, f"Missing required Vol. 1 Attack VFX symbol: {required_tok}"

        # Parse generated LuaV 5.0.2 binary chunk and verify exact layout and zero trailing bytes.
        p = len(bt.LUAV_HEADER)
        sl = struct.unpack_from("<I", hook_bytes, p)[0]
        p += 4 + sl + 12
        nlines = struct.unpack_from("<I", hook_bytes, p)[0]
        p += 4 + 4 * nlines
        nloc, nup = struct.unpack_from("<II", hook_bytes, p)
        assert nloc == 0 and nup == 0
        p += 8
        nk = struct.unpack_from("<I", hook_bytes, p)[0]
        assert nk == 3
        p += 4
        parsed_consts: list[str] = []
        for _ in range(nk):
            assert hook_bytes[p] == 5
            cl = struct.unpack_from("<I", hook_bytes, p + 1)[0]
            parsed_consts.append(hook_bytes[p + 5 : p + 5 + cl].rstrip(b"\x00").decode("latin1"))
            p += 5 + cl
        assert parsed_consts == ["pcall", "loadstring", hook_src]
        assert struct.unpack_from("<I", hook_bytes, p)[0] == 0
        p += 4
        ncode = struct.unpack_from("<I", hook_bytes, p)[0]
        assert ncode == 6
        p += 4 + 4 * ncode
        assert p == len(hook_bytes), f"Unexpected trailing bytes in Vol. 1 Attack LuaV chunk: {p} != {len(hook_bytes)}"

        st_off = va.remove_vol1_attack_hook(tmp)
        assert st_off["enabled"] is False
        assert not Path(st_arcane["hook_path"]).exists()
        assert not (tmp / va.VOL1_ATK_CFG_REL_PATH).exists()

    print(
        "[TEST 11] PASS - Vol. 1 Custom Attack VFX styles (arcane/rainbow/solar), flat JeffLua LuaV chunk, "
        "void callback hygiene, and install/remove lifecycle verified."
    )


def main() -> int:
    assets = test_1_pak_and_dictionary()
    test_2_recognizer_benchmark(assets)
    test_3_solver_speed_and_ranking(assets)
    test_4_http_api_and_ui()
    test_5_windowed_dpi_and_real_screenshot(assets)
    test_6_arena_focus_fade_preservation(assets)
    test_7_vol2_wildcards_and_tiles(assets)
    test_8_vol2_platinum_badge_trainer()
    test_9_vol1_rainbow_wildcard_mod(assets)
    test_10_custom_dictionary(assets)
    test_11_vol1_custom_attack_mod()
    print("ALL TESTS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
