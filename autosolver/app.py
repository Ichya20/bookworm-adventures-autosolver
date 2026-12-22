from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any
from urllib.parse import parse_qs, urlparse
import webbrowser

# Ensure sibling imports work whether run directly or imported as a module.
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from badge_trainer import (
    BADGE_CATEGORIES,
    apply_profile_badges,
    discover_vol2_profiles,
    find_vol2_game_dir,
    get_stage_hook_state,
    install_stage_hook,
    remove_stage_hook,
    restore_profile_backup,
)
from custom_dictionary import (
    add_custom_words_to_game,
    get_dictionary_state,
    restore_original_dictionary,
)
from pak_assets import GameAssets
from solver import solve_board
from vol1_attack_mod import (
    VALID_ATTACK_STYLES,
    get_vol1_attack_state,
    install_vol1_attack_hook,
    remove_vol1_attack_hook,
)
from vol1_rainbow_mod import (
    VALID_SPAWN_MODES,
    find_vol1_game_dir,
    get_vol1_rainbow_state,
    install_vol1_rainbow_hook,
    remove_vol1_rainbow_hook,
)
from vision_win32 import (
    VK_F8,
    VK_F9,
    analyze_grid_from_canvas,
    capture_arena_burst,
    capture_game_canvas,
    cleanup_hung_game_processes,
    click_word_in_game,
    dock_and_pin_solver_window,
    find_game_window,
    find_solver_window,
    is_vk_pressed,
    is_window_foreground,
    list_running_game_processes,
)


class SolverService:
    def __init__(self, assets: GameAssets) -> None:
        self.assets = assets
        self._assets_by_pak: dict[Path, GameAssets] = {assets.pak_path.resolve(): assets}
        self.lock = threading.Lock()
        self.last_viewport: dict[str, int] | None = None
        self.last_grid_box: list[int] | None = None
        self.last_payload: dict[str, Any] = {}
        self.state_version: int = 0
        self.last_sort_by: str = "longest"
        self.last_avoid_plagued: bool = False
        self.pinned: bool = True
        self.auto_watch: bool = True
        self.last_board_sig: str = ""
        self._action_epoch: int = 0
        self._pause_watch_until: float = 0.0
        self.last_client_ping: float = time.monotonic()
        self.client_connected_once: bool = False
        self.server_url: str = ""

    @staticmethod
    def _make_sig(tiles: list[dict[str, Any]]) -> str:
        return ",".join(f"{t.get('letter', '')}:{t.get('kind', '')}" for t in tiles)

    def _sync_assets_for_window(self, win: dict[str, Any] | None) -> None:
        """Hot-switch main.pak assets to match whichever Bookworm Adventures edition is running."""
        if not win:
            return
        exe_path = str(win.get("exe_path") or "").strip()
        if not exe_path:
            return
        try:
            cand = (Path(exe_path).resolve().parent / "main.pak").resolve()
            if not cand.is_file() or cand == self.assets.pak_path.resolve():
                return
            loaded = self._assets_by_pak.get(cand)
            if loaded is None:
                loaded = GameAssets(cand)
                self._assets_by_pak[cand] = loaded
            self.assets = loaded
            self.last_board_sig = ""
        except Exception:
            pass

    def capture_and_solve(
        self,
        reset_selection: bool = False,
        sort_by: str | None = None,
        avoid_plagued: bool | None = None,
        query: str = "",
        bring_to_front: bool = False,
    ) -> dict[str, Any]:
        with self.lock:
            self._action_epoch += 1
            eff_sort = sort_by if sort_by in ("longest", "damage") else self.last_sort_by
            eff_avoid = self.last_avoid_plagued if avoid_plagued is None else bool(avoid_plagued)
            self.last_sort_by = eff_sort
            self.last_avoid_plagued = eff_avoid

            win = find_game_window()
            if win is None:
                game_dirs = [d for d in (find_vol1_game_dir(), find_vol2_game_dir()) if d is not None]
                cleaned = cleanup_hung_game_processes(extra_dirs=game_dirs, min_headless_age_s=10.0)
                err_msg = (
                    "Cleared a stuck background game process. Open Bookworm Adventures now, then click Capture."
                    if cleaned.get("cleaned")
                    else "Bookworm Adventures (Vol. 1 or Vol. 2) window not found. Open the game first, or use manual input under More Options."
                )
                payload = {
                    "ok": False,
                    "game_found": False,
                    "game_title": "",
                    "game_edition": self.assets.edition,
                    "board_detected": False,
                    "pinned": self.pinned,
                    "auto_watch": self.auto_watch,
                    "raw_word_count": self.assets.raw_word_count,
                    "error": err_msg,
                    "state_version": self.state_version + 1,
                }
                self.state_version += 1
                self.last_payload = payload
                return payload

            self._sync_assets_for_window(win)

            try:
                canvas, viewport, analysis = capture_arena_burst(
                    self.assets,
                    win["hwnd"],
                    reset_selection=reset_selection,
                )
            except Exception as exc:
                payload = {
                    "ok": False,
                    "game_found": True,
                    "game_title": win["title"],
                    "game_edition": self.assets.edition,
                    "board_detected": False,
                    "pinned": self.pinned,
                    "auto_watch": self.auto_watch,
                    "raw_word_count": self.assets.raw_word_count,
                    "error": f"Failed to capture game screen: {exc}",
                    "state_version": self.state_version + 1,
                }
                self.state_version += 1
                self.last_payload = payload
                return payload

            self.last_viewport = viewport
            self.last_grid_box = analysis.get("grid_box")
            if analysis["board_detected"]:
                self.last_board_sig = self._make_sig(analysis["tiles"])
            solved = (
                solve_board(
                    self.assets,
                    analysis["tiles"],
                    sort_by=eff_sort,
                    avoid_plagued=eff_avoid,
                    query=query,
                    limit=100,
                )
                if analysis["board_detected"]
                else {"total_found": 0, "words": []}
            )

            self.state_version += 1
            payload = {
                "ok": True,
                "game_found": True,
                "game_title": win["title"],
                "game_edition": self.assets.edition,
                "pinned": self.pinned,
                "auto_watch": self.auto_watch,
                "raw_word_count": self.assets.raw_word_count,
                "state_version": self.state_version,
                **analysis,
                **solved,
            }
            if not analysis["board_detected"]:
                payload["warning"] = (
                    "Game detected, but the 4x4 letter grid is not visible. Enter a battle (not Main Menu, Map, or Pause) and click Capture."
                )
            self.last_payload = payload
            return payload

    def solve_manual(
        self,
        tiles: list[dict[str, Any]],
        sort_by: str = "longest",
        avoid_plagued: bool = False,
        query: str = "",
    ) -> dict[str, Any]:
        with self.lock:
            eff_sort = sort_by if sort_by in ("longest", "damage") else "longest"
            self.last_sort_by = eff_sort
            self.last_avoid_plagued = bool(avoid_plagued)
            win = find_game_window()
            self._sync_assets_for_window(win)
            solved = solve_board(
                self.assets,
                tiles,
                sort_by=eff_sort,
                avoid_plagued=bool(avoid_plagued),
                query=query,
                limit=100,
            )
            self.state_version += 1
            payload = {
                "ok": True,
                "game_found": win is not None,
                "game_title": win["title"] if win else "",
                "game_edition": self.assets.edition,
                "board_detected": True,
                "manual_mode": True,
                "pinned": self.pinned,
                "auto_watch": self.auto_watch,
                "raw_word_count": self.assets.raw_word_count,
                "tiles": tiles,
                "state_version": self.state_version,
                **solved,
            }
            self.last_payload = payload
            return payload

    def act_in_game(self, tile_indices: list[int], auto_attack: bool = False) -> dict[str, Any]:
        with self.lock:
            self._action_epoch += 1
            if not tile_indices:
                return {"ok": False, "error": "Tile index list is empty."}
            if self.last_viewport is None:
                win = find_game_window()
                if win is None:
                    return {"ok": False, "error": "Game window not found."}
                _, viewport = capture_game_canvas(win["hwnd"], bring_to_front=True)
                self.last_viewport = viewport
            try:
                click_word_in_game(
                    self.last_viewport,
                    tile_indices,
                    auto_attack=auto_attack,
                    grid_box=self.last_grid_box,
                    restore_topmost=self.pinned,
                )
                self._action_epoch += 1
                if auto_attack:
                    self._pause_watch_until = time.monotonic() + 0.65
                return {
                    "ok": True,
                    "message": (
                        "Word spelled and Attack clicked."
                        if auto_attack
                        else "Word tiles clicked in game window."
                    ),
                }
            except Exception as exc:
                return {"ok": False, "error": f"Failed to click in game window: {exc}"}

    def set_pinned(self, pinned: bool, reposition: bool = False) -> dict[str, Any]:
        with self.lock:
            self.pinned = bool(pinned)
            found = dock_and_pin_solver_window(
                pinned=self.pinned, reposition=bool(reposition), activate=False
            )
            return {"ok": True, "window_found": found, "pinned": self.pinned}

    def set_auto_watch(self, enabled: bool) -> dict[str, Any]:
        with self.lock:
            self.auto_watch = bool(enabled)
            return {"ok": True, "auto_watch": self.auto_watch}

    def poll_focused_game_once(self) -> bool:
        """Silently capture and cache the board only while the game has focus and tiles are opaque."""
        if not self.auto_watch or self.lock.locked() or time.monotonic() < self._pause_watch_until:
            return False

        win = find_game_window()
        if win is None or win["is_minimized"] or not is_window_foreground(win["hwnd"]):
            return False

        exe_path = str(win.get("exe_path") or "").strip()
        if exe_path:
            try:
                cand = (Path(exe_path).resolve().parent / "main.pak").resolve()
                if cand.is_file() and cand != self.assets.pak_path.resolve():
                    with self.lock:
                        self._sync_assets_for_window(win)
            except Exception:
                pass

        assets = self.assets
        epoch = self._action_epoch
        try:
            canvas, viewport = capture_game_canvas(
                win["hwnd"], bring_to_front=False, reset_selection=False
            )
        except Exception:
            return False

        analysis = analyze_grid_from_canvas(assets, canvas)
        if (
            not analysis["board_detected"]
            or analysis["usable_count"] < 8
            or analysis["mean_confidence"] < 0.78
        ):
            return False

        sig = self._make_sig(analysis["tiles"])
        if sig == self.last_board_sig:
            return False

        # Wait briefly so newly dropped Arena tiles finish settling before caching.
        time.sleep(0.08)
        if not is_window_foreground(win["hwnd"]) or self._action_epoch != epoch:
            return False
        try:
            canvas2, viewport2 = capture_game_canvas(
                win["hwnd"], bring_to_front=False, reset_selection=False
            )
            analysis2 = analyze_grid_from_canvas(assets, canvas2)
            if (
                analysis2["board_detected"]
                and analysis2["usable_count"] >= 8
                and analysis2["mean_confidence"] >= 0.78
            ):
                canvas, viewport, analysis = canvas2, viewport2, analysis2
                sig = self._make_sig(analysis["tiles"])
        except Exception:
            pass

        with self.lock:
            if not self.auto_watch or self._action_epoch != epoch or sig == self.last_board_sig:
                return False
            self._sync_assets_for_window(win)
            solved = solve_board(
                self.assets,
                analysis["tiles"],
                sort_by=self.last_sort_by,
                avoid_plagued=self.last_avoid_plagued,
                limit=100,
            )
            self.last_viewport = viewport
            self.last_grid_box = analysis.get("grid_box")
            self.last_board_sig = sig
            self.state_version += 1
            self.last_payload = {
                "ok": True,
                "game_found": True,
                "game_title": win["title"],
                "game_edition": self.assets.edition,
                "pinned": self.pinned,
                "auto_watch": self.auto_watch,
                "raw_word_count": self.assets.raw_word_count,
                "state_version": self.state_version,
                **analysis,
                **solved,
            }
            return True

    def show_window(self) -> dict[str, Any]:
        with self.lock:
            self.last_client_ping = time.monotonic()
            if find_solver_window() is not None:
                dock_and_pin_solver_window(pinned=self.pinned, reposition=True, activate=True)
                return {"ok": True, "reopened": False}
            if self.server_url:
                open_app_window(self.server_url, self)
                return {"ok": True, "reopened": True}
            return {"ok": True, "reopened": False}

    def get_state_snapshot(self, since_version: int) -> dict[str, Any]:
        win = find_game_window()
        with self.lock:
            self._sync_assets_for_window(win)
            self.last_client_ping = time.monotonic()
            self.client_connected_once = True
            if self.state_version > since_version and self.last_payload:
                snap = dict(self.last_payload)
                snap["changed"] = True
                snap["pinned"] = self.pinned
                snap["auto_watch"] = self.auto_watch
                snap["game_found"] = win is not None
                snap["game_edition"] = self.assets.edition
                snap["raw_word_count"] = self.assets.raw_word_count
                if win:
                    snap["game_title"] = win["title"]
                return snap
            return {
                "changed": False,
                "state_version": self.state_version,
                "pinned": self.pinned,
                "auto_watch": self.auto_watch,
                "game_found": win is not None,
                "game_title": win["title"] if win else "",
                "game_edition": self.assets.edition,
                "raw_word_count": self.assets.raw_word_count,
            }

    def get_badge_trainer_state(self) -> dict[str, Any]:
        win = find_game_window()
        vol2_running = bool(win and win.get("edition") == "vol2")
        vol2_dir = find_vol2_game_dir(win.get("exe_path", "") if win else "")
        return {
            "ok": True,
            "categories": BADGE_CATEGORIES,
            "profiles": discover_vol2_profiles(),
            "vol2_found": vol2_dir is not None,
            "vol2_running": vol2_running,
            "hook": get_stage_hook_state(vol2_dir),
        }

    def update_badge_trainer(self, body: dict[str, Any]) -> dict[str, Any]:
        action = str(body.get("action", "")).strip()
        win = find_game_window()
        vol2_running = bool(win and win.get("edition") == "vol2")
        vol2_dir = find_vol2_game_dir(win.get("exe_path", "") if win else "")

        with self.lock:
            if action == "set_hook":
                if vol2_dir is None:
                    return {
                        **self.get_badge_trainer_state(),
                        "ok": False,
                        "error": "Bookworm Adventures Volume 2 folder not found.",
                    }
                enabled = bool(body.get("enabled", True))
                cats = body.get("categories")
                if enabled:
                    hook_st = install_stage_hook(vol2_dir, cats if isinstance(cats, list) else None)
                    msg = (
                        f"Auto-Platinum Boss hook enabled for {len(hook_st['categories'])} categories. "
                        + (
                            "If Vol. 2 was launched before enabling the hook, restart Vol. 2 once; otherwise defeat any Boss Stage."
                            if vol2_running
                            else "Launch Vol. 2 and defeat any Boss Stage to trigger the Platinum badge popups."
                        )
                    )
                else:
                    remove_stage_hook(vol2_dir)
                    msg = "Auto-Platinum Boss hook disabled and removed."
                return {**self.get_badge_trainer_state(), "ok": True, "message": msg}

            if action in ("apply_profile", "restore_backup"):
                if vol2_running:
                    return {
                        **self.get_badge_trainer_state(),
                        "ok": False,
                        "error": (
                            "Close Bookworm Adventures Vol. 2 before editing or restoring .bwa save files directly "
                            "(Vol. 2 overwrites .bwa on exit). While playing, use Auto-Platinum After Boss: On."
                        ),
                    }
                req_path_raw = str(body.get("profile_path", "")).strip()
                known = {Path(p["path"]).resolve(): p for p in discover_vol2_profiles()}
                try:
                    req_path = Path(req_path_raw).resolve()
                except Exception:
                    req_path = Path()
                if req_path not in known:
                    return {
                        **self.get_badge_trainer_state(),
                        "ok": False,
                        "error": "Selected Vol. 2 save profile was not found.",
                    }
                try:
                    if action == "restore_backup":
                        prof = restore_profile_backup(req_path)
                        msg = f"Restored backup for profile {prof['name']}."
                    else:
                        levels = body.get("levels")
                        if not isinstance(levels, dict) or not levels:
                            return {
                                **self.get_badge_trainer_state(),
                                "ok": False,
                                "error": "No badge category updates specified.",
                            }
                        prof = apply_profile_badges(
                            req_path,
                            {str(k): int(v) for k, v in levels.items()},
                            unlock_replay=bool(body.get("unlock_replay", True)),
                        )
                        msg = (
                            f"Updated {prof['name']}.bwa ({prof['platinum_count']}/8 Platinum; "
                            "backup saved). Launch Vol. 2 to see the updated badges."
                        )
                except Exception as exc:
                    return {
                        **self.get_badge_trainer_state(),
                        "ok": False,
                        "error": f"Failed to update profile: {exc}",
                    }
                return {**self.get_badge_trainer_state(), "ok": True, "message": msg}

            return {
                **self.get_badge_trainer_state(),
                "ok": False,
                "error": f"Unknown badge trainer action: {action}",
            }

    def get_vol1_mod_state(self) -> dict[str, Any]:
        win = find_game_window()
        vol1_running = bool(win and win.get("edition") == "vol1")
        vol1_dir = find_vol1_game_dir(win.get("exe_path", "") if win else "")
        return {
            "ok": True,
            "vol1_found": vol1_dir is not None,
            "vol1_running": vol1_running,
            "hook": get_vol1_rainbow_state(vol1_dir),
            "attack_vfx": get_vol1_attack_state(vol1_dir),
        }

    def update_vol1_mod(self, body: dict[str, Any]) -> dict[str, Any]:
        action = str(body.get("action", "set_hook")).strip()
        win = find_game_window()
        vol1_running = bool(win and win.get("edition") == "vol1")
        vol1_dir = find_vol1_game_dir(win.get("exe_path", "") if win else "")

        with self.lock:
            if action not in ("set_hook", "set_attack_vfx"):
                return {
                    **self.get_vol1_mod_state(),
                    "ok": False,
                    "error": f"Unknown Vol. 1 mod action: {action}",
                }
            if vol1_dir is None:
                return {
                    **self.get_vol1_mod_state(),
                    "ok": False,
                    "error": "Bookworm Adventures Deluxe (Vol. 1) folder not found.",
                }
            if action == "set_attack_vfx":
                enabled = bool(body.get("enabled", True))
                style = str(body.get("style", "arcane")).strip().lower()
                if style not in VALID_ATTACK_STYLES:
                    style = "arcane"
                style_labels = {
                    "arcane": "Auto Gem",
                    "rainbow": "Prismatic",
                    "solar": "Solar Dragon",
                }
                was_enabled = get_vol1_attack_state(vol1_dir)["enabled"]
                if enabled:
                    st = install_vol1_attack_hook(vol1_dir, style=style)
                    lbl = style_labels.get(st["style"], "Auto Gem")
                    if vol1_running and not was_enabled:
                        hint = "Restart Vol. 1 once to load the custom attack VFX hook."
                    elif vol1_running:
                        hint = "Attack VFX style updated live for your running Vol. 1 session."
                    else:
                        hint = "Launch Vol. 1 and attack in battle to see Lex's custom VFX."
                    msg = f"Vol. 1 Custom Attack VFX enabled ({lbl}). {hint}"
                else:
                    remove_vol1_attack_hook(vol1_dir)
                    msg = (
                        "Vol. 1 Custom Attack VFX disabled and removed. "
                        + (
                            "Custom VFX paused immediately; restart Vol. 1 to unload fully."
                            if vol1_running
                            else "Vol. 1 will use standard Lex attacks on next launch."
                        )
                    )
                return {**self.get_vol1_mod_state(), "ok": True, "message": msg}
            enabled = bool(body.get("enabled", True))
            mode = str(body.get("mode", "normal")).strip().lower()
            if mode not in VALID_SPAWN_MODES:
                mode = "normal"
            was_enabled = get_vol1_rainbow_state(vol1_dir)["enabled"]
            if enabled:
                st = install_vol1_rainbow_hook(vol1_dir, mode=mode)
                mode_label = "Every Turn" if st["mode"] == "always" else "Vol. 2 + Random"
                if vol1_running and not was_enabled:
                    hint = "Restart Vol. 1 once to load the hook."
                elif vol1_running:
                    hint = "Spawn rate updated live for your running Vol. 1 session."
                else:
                    hint = "Launch Vol. 1 and enter a battle to see Rainbow (?) tiles."
                msg = f"Vol. 1 Rainbow Tiles (?) enabled ({mode_label}). {hint}"
            else:
                remove_vol1_rainbow_hook(vol1_dir)
                msg = (
                    "Vol. 1 Rainbow Tiles (?) disabled and removed. "
                    + (
                        "Spawning paused immediately; restart Vol. 1 to unload fully."
                        if vol1_running
                        else "Vol. 1 will run in standard mode on next launch."
                    )
                )
            return {**self.get_vol1_mod_state(), "ok": True, "message": msg}

    def _reload_assets_for_pak(self, pak_path: Path) -> None:
        rp = pak_path.resolve()
        if not rp.is_file():
            return
        loaded = GameAssets(rp)
        self._assets_by_pak[rp] = loaded
        if self.assets.pak_path.resolve() == rp:
            self.assets = loaded
            self.last_board_sig = ""
            self.state_version += 1

    def _is_edition_process_running(self, edition: str, target_dir: Path) -> bool:
        try:
            target_resolved = target_dir.resolve()
        except OSError:
            target_resolved = target_dir
        vol1_names = ("bookwormadventures.exe", "popcapgame1.exe")
        vol2_names = ("bookwormadventuresvol2.exe", "bookwormadventures2.exe")
        want_names = vol2_names if edition == "vol2" else vol1_names
        for proc in list_running_game_processes():
            exe_p = str(proc.get("exe_path") or "").strip()
            if exe_p:
                try:
                    if Path(exe_p).resolve().parent == target_resolved:
                        return True
                except OSError:
                    pass
            elif str(proc.get("name", "")).lower() in want_names:
                return True
        return False

    def repair_stuck_game(self) -> dict[str, Any]:
        with self.lock:
            if find_game_window() is not None:
                return {
                    "ok": True,
                    "cleaned": False,
                    "message": "Game window is already open and responsive.",
                }
            game_dirs = [d for d in (find_vol1_game_dir(), find_vol2_game_dir()) if d is not None]
            res = cleanup_hung_game_processes(extra_dirs=game_dirs, min_headless_age_s=0.5)
            if res["cleaned"]:
                pids = ", ".join(str(pid) for pid in res["killed_pids"])
                detail = f" (PID {pids})" if pids else ""
                return {
                    "ok": True,
                    **res,
                    "message": f"Cleared stuck background game state{detail}. You can open Bookworm Adventures normally now.",
                }
            return {
                "ok": True,
                **res,
                "message": "No stuck background game processes found.",
            }

    def get_custom_dictionary_state(self) -> dict[str, Any]:
        win = find_game_window()
        active_exe = win.get("exe_path", "") if win else ""
        vol1_dir = find_vol1_game_dir(active_exe if (win and win.get("edition") == "vol1") else "")
        vol2_dir = find_vol2_game_dir(active_exe if (win and win.get("edition") == "vol2") else "")
        return {
            "ok": True,
            "active_edition": self.assets.edition,
            "editions": {
                "vol1": get_dictionary_state(vol1_dir, edition="vol1"),
                "vol2": get_dictionary_state(vol2_dir, edition="vol2"),
            },
        }

    def update_custom_dictionary(self, body: dict[str, Any]) -> dict[str, Any]:
        action = str(body.get("action", "add_words")).strip()
        edition = str(body.get("edition", self.assets.edition)).strip().lower()
        if edition not in ("vol1", "vol2"):
            edition = "vol1"

        with self.lock:
            vol1_dir = find_vol1_game_dir()
            vol2_dir = find_vol2_game_dir()
            target_dir = vol2_dir if edition == "vol2" else vol1_dir
            if target_dir is None or not (target_dir / "main.pak").is_file():
                return {
                    **self.get_custom_dictionary_state(),
                    "ok": False,
                    "error": f"Could not find main.pak for {edition.upper()}.",
                }

            cleanup_hung_game_processes(extra_dirs=[target_dir], min_headless_age_s=10.0)
            if self._is_edition_process_running(edition, target_dir):
                label = "Bookworm Adventures Vol. 2" if edition == "vol2" else "Bookworm Adventures Deluxe (Vol. 1)"
                return {
                    **self.get_custom_dictionary_state(),
                    "ok": False,
                    "error": f"Close {label} before updating main.pak, then launch the game again to load the new words.",
                }

            try:
                if action == "restore_backup":
                    st = restore_original_dictionary(target_dir, edition=edition)
                    self._reload_assets_for_pak(target_dir / "main.pak")
                    msg = f"Restored original {edition.upper()} dictionary ({st['total_word_count']:,} words)."
                elif action in ("add_words", "install_defaults"):
                    include_defaults = action == "install_defaults"
                    raw_words = body.get("words", "")
                    if not include_defaults and not str(raw_words).strip():
                        return {
                            **self.get_custom_dictionary_state(),
                            "ok": False,
                            "error": "Enter at least one word or short phrase to add.",
                        }
                    res = add_custom_words_to_game(
                        target_dir,
                        words_input=raw_words,
                        include_defaults=include_defaults,
                        edition=edition,
                    )
                    self._reload_assets_for_pak(target_dir / "main.pak")
                    added_n = len(res.get("added_now", []))
                    already_n = len(res.get("already_present", []))
                    skipped = res.get("skipped", [])
                    parts = [
                        f"Added {added_n} new words to {edition.upper()} ({res['total_word_count']:,} total words)."
                    ]
                    if already_n:
                        parts.append(f"{already_n} already existed.")
                    if skipped:
                        parts.append(f"Skipped: {', '.join(skipped[:5])}.")
                    msg = " ".join(parts)
                else:
                    return {
                        **self.get_custom_dictionary_state(),
                        "ok": False,
                        "error": f"Unknown dictionary action: {action}",
                    }
            except Exception as exc:
                return {
                    **self.get_custom_dictionary_state(),
                    "ok": False,
                    "error": f"Failed to update dictionary: {exc}",
                }

            return {**self.get_custom_dictionary_state(), "ok": True, "message": msg}


def make_handler(service: SolverService, ui_html: bytes):
    class RequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, data: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            body = self.rfile.read(length)
            return json.loads(body.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(ui_html)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(ui_html)
                return

            if parsed.path == "/api/state":
                qs = parse_qs(parsed.query)
                since = int(qs.get("since", ["0"])[0])
                self._send_json(service.get_state_snapshot(since))
                return

            if parsed.path == "/api/badges":
                self._send_json(service.get_badge_trainer_state())
                return

            if parsed.path == "/api/vol1_mod":
                self._send_json(service.get_vol1_mod_state())
                return

            if parsed.path == "/api/dictionary":
                self._send_json(service.get_custom_dictionary_state())
                return

            self._send_json({"ok": False, "error": "Endpoint not found."}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json({"ok": False, "error": f"Invalid JSON: {exc}"}, HTTPStatus.BAD_REQUEST)
                return

            if parsed.path == "/api/capture":
                res = service.capture_and_solve(
                    reset_selection=bool(body.get("reset_selection", False)),
                    sort_by=body.get("sort_by"),
                    avoid_plagued=body.get("avoid_plagued"),
                    query=str(body.get("query", "")),
                )
                self._send_json(res)
                return

            if parsed.path == "/api/solve":
                tiles = body.get("tiles", [])
                res = service.solve_manual(
                    tiles=tiles,
                    sort_by=str(body.get("sort_by", "longest")),
                    avoid_plagued=bool(body.get("avoid_plagued", False)),
                    query=str(body.get("query", "")),
                )
                self._send_json(res)
                return

            if parsed.path == "/api/act":
                indices = body.get("tile_indices", [])
                auto_attack = bool(body.get("auto_attack", False))
                res = service.act_in_game(indices, auto_attack=auto_attack)
                self._send_json(res)
                return

            if parsed.path == "/api/pin":
                res = service.set_pinned(
                    pinned=bool(body.get("pinned", True)),
                    reposition=bool(body.get("reposition", False)),
                )
                self._send_json(res)
                return

            if parsed.path == "/api/autowatch":
                res = service.set_auto_watch(bool(body.get("auto_watch", True)))
                self._send_json(res)
                return

            if parsed.path == "/api/badges":
                res = service.update_badge_trainer(body)
                self._send_json(res)
                return

            if parsed.path == "/api/vol1_mod":
                res = service.update_vol1_mod(body)
                self._send_json(res)
                return

            if parsed.path == "/api/dictionary":
                res = service.update_custom_dictionary(body)
                self._send_json(res)
                return

            if parsed.path == "/api/repair_game":
                res = service.repair_stuck_game()
                self._send_json(res)
                return

            if parsed.path == "/api/show":
                res = service.show_window()
                self._send_json(res)
                return

            self._send_json({"ok": False, "error": "Endpoint not found."}, HTTPStatus.NOT_FOUND)

    return RequestHandler


def start_hotkey_thread(service: SolverService, stop_event: threading.Event) -> threading.Thread:
    def _worker() -> None:
        prev_f8 = False
        prev_f9 = False
        while not stop_event.is_set():
            f8 = is_vk_pressed(VK_F8)
            f9 = is_vk_pressed(VK_F9)
            if f8 and not prev_f8:
                service.capture_and_solve(reset_selection=False)
            elif f9 and not prev_f9:
                res = service.capture_and_solve(reset_selection=False, bring_to_front=True)
                words = res.get("words") or []
                if res.get("board_detected") and words:
                    service.act_in_game(words[0]["tile_indices"], auto_attack=True)
            prev_f8 = f8
            prev_f9 = f9
            time.sleep(0.06)

    t = threading.Thread(target=_worker, daemon=True, name="hotkey-listener")
    t.start()
    return t


def start_focus_watcher_thread(service: SolverService, stop_event: threading.Event) -> threading.Thread:
    def _worker() -> None:
        while not stop_event.is_set():
            try:
                service.poll_focused_game_once()
            except Exception:
                pass
            stop_event.wait(0.30)

    t = threading.Thread(target=_worker, daemon=True, name="arena-focus-watcher")
    t.start()
    return t


def _schedule_window_dock(service: SolverService) -> None:
    def _dock_worker() -> None:
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if dock_and_pin_solver_window(pinned=service.pinned, reposition=True, activate=True):
                return
            time.sleep(0.15)

    threading.Thread(target=_dock_worker, daemon=True, name="window-docker").start()


def open_app_window(url: str, service: SolverService | None = None) -> None:
    browser_paths = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    ]
    launched = False
    for exe in browser_paths:
        if exe.is_file():
            try:
                subprocess.Popen(
                    [str(exe), f"--app={url}", "--window-size=430,600"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                launched = True
                break
            except Exception:
                continue
    if not launched:
        webbrowser.open(url)
    if service is not None:
        _schedule_window_dock(service)


def start_lifecycle_watchdog(
    service: SolverService,
    server: ThreadingHTTPServer,
    stop_event: threading.Event,
) -> threading.Thread:
    start_ts = time.monotonic()

    def _watch() -> None:
        while not stop_event.is_set():
            time.sleep(1.2)
            now = time.monotonic()
            # Wait until first UI client connects or 15s grace elapses.
            if not service.client_connected_once and (now - start_ts) < 15.0:
                continue
            if (now - service.last_client_ping) > 4.5 and find_solver_window() is None:
                stop_event.set()
                threading.Thread(target=server.shutdown, daemon=True).start()
                return

    t = threading.Thread(target=_watch, daemon=True, name="lifecycle-watchdog")
    t.start()
    return t


def bind_server(service: SolverService, ui_html: bytes, start_port: int = 8765) -> tuple[ThreadingHTTPServer, int]:
    handler = make_handler(service, ui_html)
    for port in range(start_port, start_port + 15):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
            return srv, port
        except OSError:
            continue
    raise RuntimeError(f"Could not bind any port in range {start_port}..{start_port + 14}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lex Auto-Solver for Bookworm Adventures Deluxe")
    parser.add_argument("--port", type=int, default=8765, help="Local HTTP port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser window automatically")
    parser.add_argument("--no-hotkeys", action="store_true", help="Disable global F8/F9 hotkey listener")
    parser.add_argument(
        "--no-autowatch",
        action="store_true",
        help="Disable background focus-aware auto-capture watcher",
    )
    parser.add_argument(
        "--app-lifecycle",
        action="store_true",
        help="Shut down server automatically after UI window closes",
    )
    args = parser.parse_args(argv)

    startup_dirs = [d for d in (find_vol1_game_dir(), find_vol2_game_dir()) if d is not None]
    cleanup_hung_game_processes(extra_dirs=startup_dirs, min_headless_age_s=10.0)

    assets = GameAssets()
    ui_html = (HERE / "ui.html").read_bytes()
    service = SolverService(assets)
    server, port = bind_server(service, ui_html, start_port=args.port)
    url = f"http://127.0.0.1:{port}"
    service.server_url = url

    port_file = HERE / ".running_port"
    wrote_port_file = False
    if args.app_lifecycle or not args.no_browser:
        try:
            port_file.write_text(str(port), encoding="ascii")
            wrote_port_file = True
        except OSError:
            pass

    stop_event = threading.Event()
    if not args.no_hotkeys:
        start_hotkey_thread(service, stop_event)
    if not args.no_autowatch:
        start_focus_watcher_thread(service, stop_event)
    if args.app_lifecycle:
        start_lifecycle_watchdog(service, server, stop_event)

    if not args.no_browser:
        open_app_window(url, service)

    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        server.server_close()
        if wrote_port_file:
            try:
                if port_file.exists() and port_file.read_text(encoding="ascii").strip() == str(port):
                    port_file.unlink()
            except OSError:
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
