from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
from pathlib import Path
import time
from typing import Any

import cv2
import numpy as np

from pak_assets import GameAssets

# Enable Per-Monitor DPI awareness so screen rects and mouse coordinates match 1:1 on scaled displays.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32

PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
GAME_EXE_NAMES = (
    "bookwormadventures.exe",
    "popcapgame1.exe",
    "bookwormadventuresvol2.exe",
    "bookwormadventures2.exe",
)
LUA_HANG_MARKERS = (
    "Program in waiting",
    "Lua Exection Error",
    "Execution Stopped",
)
SW_RESTORE = 9
SRCCOPY = 0x00CC0020
BI_RGB = 0
DIB_RGB_COLORS = 0
PW_CLIENTONLY = 0x00000001
PW_RENDERFULLCONTENT = 0x00000002

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
KEYEVENTF_KEYUP = 0x0002

VK_RETURN = 0x0D
VK_F8 = 0x77
VK_F9 = 0x78

HWND_TOPMOST = ctypes.c_void_p(-1)
HWND_NOTOPMOST = ctypes.c_void_p(-2)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SPI_GETWORKAREA = 0x0030
LOGPIXELSX = 88


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ULONG_PTR),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", INPUT_UNION)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetClientRect.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
user32.SystemParametersInfoW.restype = wintypes.BOOL
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(POINT)]
user32.ClientToScreen.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.PrintWindow.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.BitBlt.argtypes = [
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HDC,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.DWORD,
]
gdi32.BitBlt.restype = wintypes.BOOL
gdi32.GetDIBits.argtypes = [
    wintypes.HDC,
    wintypes.HBITMAP,
    wintypes.UINT,
    wintypes.UINT,
    ctypes.c_void_p,
    ctypes.POINTER(BITMAPINFO),
    wintypes.UINT,
]
gdi32.GetDIBits.restype = ctypes.c_int
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL
gdi32.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
gdi32.GetDeviceCaps.restype = ctypes.c_int

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel32.TerminateProcess.restype = wintypes.BOOL
kernel32.GetProcessTimes.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME),
]
kernel32.GetProcessTimes.restype = wintypes.BOOL
kernel32.GetSystemTimeAsFileTime.argtypes = [ctypes.POINTER(FILETIME)]
kernel32.GetSystemTimeAsFileTime.restype = None
kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32FirstW.restype = wintypes.BOOL
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.restype = wintypes.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL


def is_vk_pressed(vk_code: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk_code) & 0x8000)


def _filetime_to_u64(ft: FILETIME) -> int:
    return (int(ft.dwHighDateTime) << 32) | int(ft.dwLowDateTime)


def _query_pid_info(pid: int) -> tuple[str, float]:
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return "", 0.0
    try:
        exe_path = ""
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            exe_path = buf.value
        age_s = 0.0
        c_ft, e_ft, k_ft, u_ft = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        if kernel32.GetProcessTimes(
            handle,
            ctypes.byref(c_ft),
            ctypes.byref(e_ft),
            ctypes.byref(k_ft),
            ctypes.byref(u_ft),
        ):
            now_ft = FILETIME()
            kernel32.GetSystemTimeAsFileTime(ctypes.byref(now_ft))
            delta_100ns = max(0, _filetime_to_u64(now_ft) - _filetime_to_u64(c_ft))
            age_s = delta_100ns / 10_000_000.0
        return exe_path, age_s
    finally:
        kernel32.CloseHandle(handle)


def _visible_window_pids() -> set[int]:
    pids: set[int] = set()

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            pids.add(int(pid.value))
        return True

    user32.EnumWindows(WNDENUMPROC(_cb), 0)
    return pids


def list_running_game_processes() -> list[dict[str, Any]]:
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or int(snap) == INVALID_HANDLE_VALUE:
        return []
    vis_pids = _visible_window_pids()
    found: list[dict[str, Any]] = []
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if kernel32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                name_l = entry.szExeFile.lower()
                if name_l in GAME_EXE_NAMES:
                    pid = int(entry.th32ProcessID)
                    exe_path, age_s = _query_pid_info(pid)
                    found.append(
                        {
                            "pid": pid,
                            "name": entry.szExeFile,
                            "exe_path": exe_path,
                            "age_seconds": round(age_s, 2),
                            "has_window": pid in vis_pids,
                        }
                    )
                if not kernel32.Process32NextW(snap, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snap)
    return found


def _lua_log_has_hang_marker(log_path: Path) -> bool:
    if not log_path.is_file():
        return False
    try:
        txt = log_path.read_text(encoding="latin1", errors="ignore")
    except OSError:
        return False
    return any(marker in txt for marker in LUA_HANG_MARKERS)


def cleanup_hung_game_processes(
    extra_dirs: list[Path] | None = None,
    min_headless_age_s: float = 10.0,
) -> dict[str, Any]:
    """Terminate headless hung Bookworm Adventures / popcapgame1 processes blocking launch."""
    if find_game_window() is not None:
        return {"cleaned": False, "killed_pids": [], "cleaned_logs": []}

    procs = list_running_game_processes()
    if any(p["has_window"] for p in procs):
        return {"cleaned": False, "killed_pids": [], "cleaned_logs": []}

    cand_dirs: set[Path] = set()
    for d in extra_dirs or []:
        if d is not None:
            cand_dirs.add(Path(d))
    for p in procs:
        if p["exe_path"]:
            try:
                cand_dirs.add(Path(p["exe_path"]).resolve().parent)
            except OSError:
                pass

    hang_dirs: set[Path] = set()
    for d in cand_dirs:
        if _lua_log_has_hang_marker(d / "lua.log"):
            hang_dirs.add(d)

    killed: list[int] = []
    for p in procs:
        p_dir = None
        if p["exe_path"]:
            try:
                p_dir = Path(p["exe_path"]).resolve().parent
            except OSError:
                p_dir = None
        should_kill = (p_dir in hang_dirs) or (float(p["age_seconds"]) >= float(min_headless_age_s))
        if not should_kill:
            continue
        handle = kernel32.OpenProcess(PROCESS_TERMINATE, False, int(p["pid"]))
        if not handle:
            continue
        try:
            if kernel32.TerminateProcess(handle, 1):
                killed.append(int(p["pid"]))
        finally:
            kernel32.CloseHandle(handle)

    if killed:
        time.sleep(0.25)

    cleaned_logs: list[str] = []
    if killed or not procs:
        for d in hang_dirs:
            lp = d / "lua.log"
            try:
                if lp.is_file():
                    lp.unlink()
                    cleaned_logs.append(str(lp))
            except OSError:
                pass

    return {
        "cleaned": bool(killed or cleaned_logs),
        "killed_pids": killed,
        "cleaned_logs": cleaned_logs,
    }


def _get_process_image_path(hwnd: int) -> str:
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
    finally:
        kernel32.CloseHandle(handle)
    return ""


def _get_process_basename(hwnd: int) -> str:
    path = _get_process_image_path(hwnd)
    return path.rsplit("\\", 1)[-1].lower() if path else ""


def _get_window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value.strip()


def _is_game_window_match(title: str, proc_name: str) -> bool:
    title_l = title.lower()
    proc_l = proc_name.lower()
    if "auto-solver" in title_l or "fatal error" in title_l:
        return False
    if proc_l in GAME_EXE_NAMES:
        return True
    if proc_l:
        return ("bookworm" in proc_l or proc_l.startswith("popcapgame")) and (
            "solver" not in proc_l and "trainer" not in proc_l
        )
    return "bookworm adventures" in title_l and "file explorer" not in title_l


def find_game_window() -> dict[str, Any] | None:
    found: list[dict[str, Any]] = []

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        title = _get_window_title(hwnd)
        title_l = title.lower()
        exe_path = _get_process_image_path(hwnd)
        proc_name = exe_path.rsplit("\\", 1)[-1].lower() if exe_path else ""
        is_match = _is_game_window_match(title, proc_name)
        if not is_match:
            return True

        iconic = bool(user32.IsIconic(hwnd))
        rect = RECT()
        user32.GetClientRect(hwnd, ctypes.byref(rect))
        cw = rect.right - rect.left
        ch = rect.bottom - rect.top
        if iconic or (cw >= 400 and ch >= 300):
            edition = (
                "vol2"
                if (
                    "vol. 2" in title_l
                    or "volume 2" in title_l
                    or "vol2" in proc_name
                    or "adventures2" in proc_name
                )
                else "vol1"
            )
            fallback_title = (
                "Bookworm Adventures Vol. 2" if edition == "vol2" else "Bookworm Adventures Deluxe"
            )
            found.append(
                {
                    "hwnd": int(hwnd),
                    "title": title or proc_name or fallback_title,
                    "is_minimized": iconic,
                    "client_w": int(cw),
                    "client_h": int(ch),
                    "exe_path": exe_path,
                    "edition": edition,
                }
            )
            return False
        return True

    user32.EnumWindows(WNDENUMPROC(_cb), 0)
    return found[0] if found else None


def is_window_foreground(hwnd: int) -> bool:
    fg = user32.GetForegroundWindow()
    return bool(fg and int(fg) == int(hwnd))


def _send_mouse_flag(flags: int) -> None:
    inp = INPUT(
        type=INPUT_MOUSE,
        union=INPUT_UNION(
            mi=MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=flags, time=0, dwExtraInfo=0)
        ),
    )
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def _send_enter_key() -> None:
    down = INPUT(
        type=INPUT_KEYBOARD,
        union=INPUT_UNION(ki=KEYBDINPUT(wVk=VK_RETURN, wScan=0, dwFlags=0, time=0, dwExtraInfo=0)),
    )
    up = INPUT(
        type=INPUT_KEYBOARD,
        union=INPUT_UNION(
            ki=KEYBDINPUT(wVk=VK_RETURN, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
        ),
    )
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(0.015)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def _mouse_click(x: int, y: int, right: bool = False, hold_s: float = 0.025) -> None:
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.015)
    down = MOUSEEVENTF_RIGHTDOWN if right else MOUSEEVENTF_LEFTDOWN
    up = MOUSEEVENTF_RIGHTUP if right else MOUSEEVENTF_LEFTUP
    _send_mouse_flag(down)
    time.sleep(hold_s)
    _send_mouse_flag(up)


def _extract_dib_rgb(mem_dc: int, hbmp: int, width: int, height: int) -> np.ndarray:
    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = width
    bmi.bmiHeader.biHeight = -height
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = BI_RGB

    buf = (ctypes.c_ubyte * (width * height * 4))()
    rows = gdi32.GetDIBits(mem_dc, hbmp, 0, height, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
    if rows == 0:
        raise RuntimeError("GetDIBits returned 0 rows")
    bgra = np.frombuffer(buf, dtype=np.uint8).reshape((height, width, 4))
    return bgra[:, :, 2::-1].copy()


def trim_printwindow_dpi_padding(img: np.ndarray, cw: int, ch: int) -> np.ndarray:
    """Trim black right/bottom padding produced when PrintWindow captures a DPI-unaware window on scaled displays."""
    nonblack = img.max(axis=2) > 2
    if not nonblack.any():
        return img
    ys, xs = np.where(nonblack)
    ren_w = int(xs.max()) + 1
    ren_h = int(ys.max()) + 1
    if (
        ren_w >= 400
        and ren_h >= 300
        and (ren_w < cw - 12 or ren_h < ch - 12)
        and int(xs.min()) <= 8
        and int(ys.min()) <= 8
    ):
        right_black = ren_w >= cw or float(img[:, ren_w:].mean()) < 2.0
        bottom_black = ren_h >= ch or float(img[ren_h:, :].mean()) < 2.0
        sx_ratio = cw / float(ren_w)
        sy_ratio = ch / float(ren_h)
        if right_black and bottom_black and abs(sx_ratio - sy_ratio) <= 0.12:
            return img[:ren_h, :ren_w].copy()
    return img


def _capture_via_print_window(hwnd: int, cw: int, ch: int) -> np.ndarray | None:
    wnd_dc = user32.GetDC(hwnd)
    if not wnd_dc:
        return None
    mem_dc = 0
    hbmp = 0
    old_obj = 0
    try:
        mem_dc = gdi32.CreateCompatibleDC(wnd_dc)
        hbmp = gdi32.CreateCompatibleBitmap(wnd_dc, cw, ch)
        old_obj = gdi32.SelectObject(mem_dc, hbmp)

        for flags in (PW_CLIENTONLY | PW_RENDERFULLCONTENT, PW_CLIENTONLY):
            ok = user32.PrintWindow(hwnd, mem_dc, flags)
            if ok:
                img = _extract_dib_rgb(mem_dc, hbmp, cw, ch)
                if float(img.mean()) > 8.0 and float(img.std()) > 5.0:
                    return trim_printwindow_dpi_padding(img, cw, ch)
        return None
    finally:
        if old_obj and mem_dc:
            gdi32.SelectObject(mem_dc, old_obj)
        if hbmp:
            gdi32.DeleteObject(hbmp)
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(hwnd, wnd_dc)


def _capture_via_screen_bitblt(sx: int, sy: int, cw: int, ch: int) -> np.ndarray:
    scr_dc = user32.GetDC(0)
    if not scr_dc:
        raise RuntimeError("Failed to acquire screen DC")
    mem_dc = 0
    hbmp = 0
    old_obj = 0
    try:
        mem_dc = gdi32.CreateCompatibleDC(scr_dc)
        hbmp = gdi32.CreateCompatibleBitmap(scr_dc, cw, ch)
        old_obj = gdi32.SelectObject(mem_dc, hbmp)
        ok = gdi32.BitBlt(mem_dc, 0, 0, cw, ch, scr_dc, sx, sy, SRCCOPY)
        if not ok:
            raise RuntimeError("BitBlt screen capture failed")
        return _extract_dib_rgb(mem_dc, hbmp, cw, ch)
    finally:
        if old_obj and mem_dc:
            gdi32.SelectObject(mem_dc, old_obj)
        if hbmp:
            gdi32.DeleteObject(hbmp)
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, scr_dc)


def capture_game_canvas(
    hwnd: int,
    bring_to_front: bool = False,
    reset_selection: bool = False,
) -> tuple[np.ndarray, dict[str, int]]:
    if not user32.IsWindow(hwnd):
        raise RuntimeError("Game window handle is no longer valid")

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.20)
        bring_to_front = True

    if bring_to_front or reset_selection:
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.10)

    rect = RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    cw = rect.right - rect.left
    ch = rect.bottom - rect.top
    if cw < 200 or ch < 200:
        raise RuntimeError(f"Game client area too small ({cw}x{ch})")

    pt = POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    sx, sy = int(pt.x), int(pt.y)

    if reset_selection:
        rx = sx + int(round(cw * 0.5))
        ry = sy + int(round((409.0 / 600.0) * ch))
        _mouse_click(rx, ry, right=True)
        time.sleep(0.16)

    img: np.ndarray | None = None
    if not bring_to_front and not reset_selection:
        img = _capture_via_print_window(hwnd, cw, ch)

    if img is None:
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.12)
        img = _capture_via_screen_bitblt(sx, sy, cw, ch)

    # Detect 4:3 pillarboxing on widescreen fullscreen displays.
    img_h, img_w = img.shape[:2]
    vp_x, vp_y, vp_w, vp_h = 0, 0, cw, ch
    if img_w / float(img_h) > 1.45:
        strip = max(4, int(img_w * 0.07))
        left_mean = float(img[:, :strip].mean())
        right_mean = float(img[:, img_w - strip :].mean())
        if left_mean < 15.0 and right_mean < 15.0:
            crop_w = min(img_w, int(round(img_h * 4.0 / 3.0)))
            crop_x = (img_w - crop_w) // 2
            img = img[:, crop_x : crop_x + crop_w]
            scale_x = cw / float(img_w)
            vp_x = int(round(crop_x * scale_x))
            vp_w = int(round(crop_w * scale_x))

    if img.shape[1] != 800 or img.shape[0] != 600:
        interp = cv2.INTER_AREA if img.shape[1] >= 800 else cv2.INTER_LINEAR
        canvas = cv2.resize(img, (800, 600), interpolation=interp)
    else:
        canvas = img
    viewport = {
        "hwnd": int(hwnd),
        "screen_x": sx + vp_x,
        "screen_y": sy + vp_y,
        "vp_w": int(vp_w),
        "vp_h": int(vp_h),
    }
    return canvas, viewport


def classify_tile_kind(
    assets: GameAssets,
    cell_rgb: np.ndarray,
    glyph_alpha: np.ndarray | None = None,
    match_xy: tuple[int, int] | None = None,
) -> str:
    # Mask out the matched letter ink and white halo so background RGB is uncontaminated.
    bg_mask = np.ones((50, 50), dtype=bool)
    bg_mask[:8, :] = False
    bg_mask[38:, :] = False
    bg_mask[:, :8] = False
    bg_mask[:, 42:] = False

    if glyph_alpha is not None and match_xy is not None:
        mx, my = match_xy
        gh, gw = glyph_alpha.shape
        x0, y0 = 2 + mx, 2 + my
        x1, y1 = min(50, x0 + gw), min(50, y0 + gh)
        if x1 > x0 and y1 > y0:
            sub_a = glyph_alpha[: y1 - y0, : x1 - x0]
            bg_mask[y0:y1, x0:x1] &= sub_a < 0.12

    pixels = cell_rgb[bg_mask]
    if len(pixels) < 25:
        patch = cell_rgb[6:38, 6:44].reshape(-1, 3)
        gray_p = patch.mean(axis=1)
        pixels = patch[gray_p > 55]
        if len(pixels) < 15:
            pixels = patch

    med = np.median(pixels, axis=0).astype(np.float32)
    mr, mg, mb = float(med[0]), float(med[1]), float(med[2])

    top_b = np.median(cell_rgb[2:7, 8:42].reshape(-1, 3), axis=0).astype(np.float32)
    br, bg, bb = float(top_b[0]), float(top_b[1]), float(top_b[2])

    # Vol. 2 special non-gem tiles distinguished by interior + top-border RGB.
    if mr >= 185.0 and mg >= 75.0 and mb <= 35.0 and bb <= 35.0:
        return "fire"
    if mr >= 195.0 and mg >= 180.0 and br >= 210.0 and bg >= 205.0 and bb <= 112.0 and (bg - bb) >= 115.0:
        return "warped"
    if 195.0 <= mr <= 246.0 and 120.0 <= mg <= 192.0 and 65.0 <= mb <= 118.0 and br >= 215.0 and bb >= 110.0 and (br - bg) >= 40.0:
        return "cursed"

    # Fast path for standard cream tile_basic (allows slight in-game vignette darkening).
    if 195.0 <= mr <= 248.0 and 182.0 <= mg <= 235.0 and 120.0 <= mb <= 175.0 and (mr - mb) >= 45.0:
        return "normal"

    best_kind = "normal"
    best_dist = 1e9
    for kind, ref in assets.tile_bg_refs.items():
        if kind == "charred" and max(mr, mg, mb) > 105.0:
            continue
        diff = med - ref
        dist = float(np.sqrt(np.dot(diff, diff)))
        if dist < best_dist:
            best_dist = dist
            best_kind = kind

    return best_kind


def recognize_tile_50x50(assets: GameAssets, cell_rgb: np.ndarray) -> tuple[str, str, float]:
    gray = cell_rgb.mean(axis=2).astype(np.float32)
    center_gray = gray[10:40, 10:40]

    # Empty grid hole (lifted tile or empty slot).
    if float(center_gray.mean()) < 42.0 and float(center_gray.std()) < 24.0:
        return "", "empty", 1.0

    # Locked tile padlock overlay.
    lock_score = float(cv2.matchTemplate(gray, assets.locked_tmpl, cv2.TM_CCOEFF_NORMED)[0, 0])
    if lock_score > 0.60:
        return "", "locked", round(lock_score, 3)

    bg_est = float(np.percentile(gray[6:40, 6:44], 70))
    roi = gray[2:46, 2:48]

    best_glyph = None
    best_sc = -1e9
    best_loc = (0, 0)
    for g in assets.glyphs:
        synth = bg_est * (1.0 - g.t_alpha) + g.t_gray * g.t_alpha
        res = cv2.matchTemplate(roi, synth, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val > best_sc:
            best_sc = float(max_val)
            best_glyph = g
            best_loc = (int(max_loc[0]), int(max_loc[1]))

    ink_ratio = float((gray[8:38, 6:44] < 75.0).mean())
    if best_glyph is None or ink_ratio < 0.03 or float(center_gray.std()) < 14.0 or best_sc < 0.42:
        return "", "empty", round(max(0.0, best_sc), 3)

    if best_glyph.letter == "?":
        return "?", "rainbow", round(best_sc, 3)

    kind = classify_tile_kind(assets, cell_rgb, best_glyph.t_alpha, best_loc)
    return best_glyph.letter, kind, round(best_sc, 3)


def locate_grid_box_800(
    assets: GameAssets, canvas_rgb: np.ndarray
) -> tuple[int, int, int, int, float]:
    """Locate the 4x4 grid box inside an 800x600 canvas via left/right golden frame pillars."""
    ch, cw = canvas_rgb.shape[:2]
    gray = canvas_rgb.mean(axis=2).astype(np.float32)
    lp = assets.left_pillar_tmpl
    rp = assets.right_pillar_tmpl

    # Fast 1:1 local check around standard (301, 309, 200, 200).
    if cw >= 550 and ch >= 535:
        roi = gray[285:535, 250:550]
        res_l = cv2.matchTemplate(roi, lp, cv2.TM_CCOEFF_NORMED)
        res_r = cv2.matchTemplate(roi, rp, cv2.TM_CCOEFF_NORMED)
        dx = 229
        if res_r.shape[1] > dx:
            combined = 0.5 * (res_l[:, : res_r.shape[1] - dx] + res_r[:, dx:])
            _, maxv, _, maxloc = cv2.minMaxLoc(combined)
            if float(maxv) >= 0.62:
                gx = max(0, min(cw - 200, 250 + int(maxloc[0]) + 29))
                gy = max(0, min(ch - 200, 285 + int(maxloc[1]) - 10))
                return gx, gy, 200, 200, float(maxv)

    # Multi-scale fallback for shifted/scaled or untrimmed captures.
    best_v = -1.0
    best_s = 1.0
    best_loc = (0, 0)
    for s in np.linspace(0.55, 1.30, 31):
        pw = max(5, int(round(29 * s)))
        ph = max(20, int(round(185 * s)))
        dx = int(round(229 * s))
        if ph >= ch or pw + dx >= cw:
            continue
        lp_s = cv2.resize(lp, (pw, ph))
        rp_s = cv2.resize(rp, (pw, ph))
        res_l = cv2.matchTemplate(gray, lp_s, cv2.TM_CCOEFF_NORMED)
        res_r = cv2.matchTemplate(gray, rp_s, cv2.TM_CCOEFF_NORMED)
        if res_r.shape[1] <= dx:
            continue
        combined = np.minimum(res_l[:, : res_r.shape[1] - dx], res_r[:, dx:])
        _, maxv, _, maxloc = cv2.minMaxLoc(combined)
        if float(maxv) > best_v:
            best_v = float(maxv)
            best_s = float(s)
            best_loc = (int(maxloc[0]), int(maxloc[1]))

    if best_v >= 0.58:
        gw = max(40, min(cw, int(round(200 * best_s))))
        gh = max(40, min(ch, int(round(200 * best_s))))
        gx = max(0, min(cw - gw, best_loc[0] + int(round(29 * best_s))))
        gy = max(0, min(ch - gh, best_loc[1] - int(round(10 * best_s))))
        return gx, gy, gw, gh, best_v

    return 301, 309, 200, 200, 0.0


def analyze_grid_from_canvas(assets: GameAssets, canvas_rgb: np.ndarray) -> dict[str, Any]:
    gx, gy, gw, gh, pillar_score = locate_grid_box_800(assets, canvas_rgb)
    raw_grid = canvas_rgb[gy : gy + gh, gx : gx + gw]
    if (gw, gh) != (200, 200):
        interp = cv2.INTER_CUBIC if gw < 200 else cv2.INTER_AREA
        grid_rgb = cv2.resize(raw_grid, (200, 200), interpolation=interp)
    else:
        grid_rgb = raw_grid

    tiles: list[dict[str, Any]] = []
    for row in range(4):
        for col in range(4):
            cell = grid_rgb[row * 50 : (row + 1) * 50, col * 50 : (col + 1) * 50]
            letter, kind, conf = recognize_tile_50x50(assets, cell)
            tiles.append(
                {
                    "index": row * 4 + col,
                    "row": row,
                    "col": col,
                    "letter": letter,
                    "kind": kind,
                    "confidence": conf,
                }
            )

    usable = [t for t in tiles if t["letter"]]
    mean_conf = (
        sum(float(t["confidence"]) for t in usable) / len(usable) if usable else 0.0
    )
    board_detected = len(usable) >= 4 and mean_conf >= 0.52

    ok, enc = cv2.imencode(".png", cv2.cvtColor(grid_rgb, cv2.COLOR_RGB2BGR))
    grid_png_b64 = base64.b64encode(enc.tobytes()).decode("ascii") if ok else ""

    return {
        "tiles": tiles,
        "board_detected": board_detected,
        "usable_count": len(usable),
        "mean_confidence": round(mean_conf, 3),
        "grid_png_b64": grid_png_b64,
        "grid_box": [gx, gy, gw, gh],
        "pillar_score": round(pillar_score, 3),
    }


def get_window_dpi(hwnd: int) -> int:
    try:
        fn = user32.GetDpiForWindow
        fn.argtypes = [wintypes.HWND]
        fn.restype = wintypes.UINT
        dpi = int(fn(hwnd))
        if dpi > 0:
            return dpi
    except Exception:
        pass
    scr_dc = user32.GetDC(0)
    if scr_dc:
        try:
            dpi = int(gdi32.GetDeviceCaps(scr_dc, LOGPIXELSX))
            if dpi > 0:
                return dpi
        finally:
            user32.ReleaseDC(0, scr_dc)
    return 96


def _get_window_class(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, buf, 128)
    return buf.value.strip()


def find_solver_window() -> int | None:
    found: list[int] = []

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        title = _get_window_title(hwnd)
        if title.startswith("Lex Auto-Solver") and _get_window_class(hwnd) != "ConsoleWindowClass":
            found.append(int(hwnd))
            return False
        return True

    user32.EnumWindows(WNDENUMPROC(_cb), 0)
    return found[0] if found else None


def dock_and_pin_solver_window(
    pinned: bool = True,
    reposition: bool = True,
    activate: bool = False,
) -> bool:
    shwnd = find_solver_window()
    if not shwnd:
        return False

    if user32.IsIconic(shwnd):
        user32.ShowWindow(shwnd, SW_RESTORE)

    insert_after = HWND_TOPMOST if pinned else HWND_NOTOPMOST
    if not reposition:
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW | (0 if activate else SWP_NOACTIVATE)
        user32.SetWindowPos(shwnd, insert_after, 0, 0, 0, 0, flags)
        if activate:
            user32.SetForegroundWindow(shwnd)
        return True

    wa = RECT(0, 0, 1920, 1020)
    user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(wa), 0)
    wa_w = max(400, wa.right - wa.left)
    wa_h = max(400, wa.bottom - wa.top)

    scale = get_window_dpi(shwnd) / 96.0
    tw = min(wa_w - 16, int(round(420 * scale)))
    th = min(wa_h - 16, int(round(590 * scale)))

    gwin = find_game_window()
    if gwin and not gwin["is_minimized"]:
        grc = RECT()
        user32.GetWindowRect(gwin["hwnd"], ctypes.byref(grc))
        if grc.right + tw <= wa.right + 12:
            tx = max(wa.left, min(wa.right - tw, grc.right - 4))
            ty = max(wa.top + 4, min(wa.bottom - th - 4, grc.top))
        elif grc.left - tw >= wa.left - 12:
            tx = max(wa.left, grc.left - tw + 4)
            ty = max(wa.top + 4, min(wa.bottom - th - 4, grc.top))
        else:
            tx = wa.right - tw - 8
            ty = wa.top + 12
    else:
        tx = wa.right - tw - 12
        ty = wa.top + 18

    flags = SWP_SHOWWINDOW | (0 if activate else SWP_NOACTIVATE)
    user32.SetWindowPos(shwnd, insert_after, int(tx), int(ty), int(tw), int(th), flags)
    if activate:
        user32.SetForegroundWindow(shwnd)
    return True


def capture_arena_burst(
    assets: GameAssets,
    hwnd: int,
    reset_selection: bool = False,
) -> tuple[np.ndarray, dict[str, int], dict[str, Any]]:
    """Capture the 4x4 board, auto-restoring focus in Arena mode if tiles faded on focus loss."""
    best: tuple[np.ndarray, dict[str, int], dict[str, Any]] | None = None
    best_rank = (-1, -1.0)

    if not reset_selection:
        canvas, viewport = capture_game_canvas(hwnd, bring_to_front=False, reset_selection=False)
        analysis = analyze_grid_from_canvas(assets, canvas)
        best = (canvas, viewport, analysis)
        best_rank = (int(analysis["usable_count"]), float(analysis["mean_confidence"]))
        if (
            analysis["board_detected"]
            and analysis["usable_count"] >= 8
            and analysis["mean_confidence"] >= 0.76
        ):
            return best

    # Restore focus so Arena mode's Board::GotFocus unpauses and fades tiles back in (~17 frames).
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.20)

    user32.SetForegroundWindow(hwnd)
    time.sleep(0.26)

    if reset_selection:
        canvas, viewport = capture_game_canvas(hwnd, bring_to_front=True, reset_selection=True)
        analysis = analyze_grid_from_canvas(assets, canvas)
        best = (canvas, viewport, analysis)
        best_rank = (int(analysis["usable_count"]), float(analysis["mean_confidence"]))
        if (
            analysis["board_detected"]
            and analysis["usable_count"] >= 14
            and analysis["mean_confidence"] >= 0.85
        ):
            return best

    for attempt in range(5):
        c_try, vp_try = capture_game_canvas(hwnd, bring_to_front=False, reset_selection=False)
        a_try = analyze_grid_from_canvas(assets, c_try)
        rank = (int(a_try["usable_count"]), float(a_try["mean_confidence"]))
        if best is None or rank > best_rank:
            best = (c_try, vp_try, a_try)
            best_rank = rank
        if a_try["board_detected"] and a_try["usable_count"] >= 14 and a_try["mean_confidence"] >= 0.85:
            break
        if attempt < 4:
            time.sleep(0.09)

    assert best is not None
    return best


def click_word_in_game(
    viewport: dict[str, int],
    tile_indices: list[int],
    auto_attack: bool = False,
    grid_box: list[int] | tuple[int, int, int, int] | None = None,
    restore_topmost: bool = True,
) -> None:
    hwnd = int(viewport["hwnd"])
    if not user32.IsWindow(hwnd):
        raise RuntimeError("Game window was closed.")

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
        time.sleep(0.20)

    was_focused = is_window_foreground(hwnd)

    # Temporarily drop Always-on-Top on solver window so clicks always land on the game even if overlapped.
    shwnd = find_solver_window()
    if shwnd:
        user32.SetWindowPos(
            shwnd,
            HWND_NOTOPMOST,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
        )

    try:
        user32.SetForegroundWindow(hwnd)
        # Wait longer when regaining focus so Arena mode finishes its ~17-frame unpause fade-in.
        time.sleep(0.06 if was_focused else 0.32)

        gx_box, gy_box, gw_box, gh_box = (
            grid_box if grid_box and len(grid_box) == 4 else (301, 309, 200, 200)
        )

        def to_screen(x800: float, y600: float) -> tuple[int, int]:
            sx = int(round(viewport["screen_x"] + (x800 / 800.0) * viewport["vp_w"]))
            sy = int(round(viewport["screen_y"] + (y600 / 600.0) * viewport["vp_h"]))
            return sx, sy

        # Right-click grid center to return any previously selected tiles to the 4x4 grid.
        cx, cy = to_screen(gx_box + 0.5 * gw_box, gy_box + 0.5 * gh_box)
        _mouse_click(cx, cy, right=True, hold_s=0.020)
        time.sleep(0.08)

        for idx in tile_indices:
            row, col = divmod(int(idx), 4)
            tx, ty = to_screen(
                gx_box + (col + 0.5) * (gw_box / 4.0),
                gy_box + (row + 0.5) * (gh_box / 4.0),
            )
            _mouse_click(tx, ty, right=False, hold_s=0.020)
            time.sleep(0.038)

        if auto_attack:
            time.sleep(0.07)
            ax, ay = to_screen(
                gx_box + 0.5 * gw_box,
                min(592.0, gy_box + (259.0 / 200.0) * gh_box),
            )
            _mouse_click(ax, ay, right=False, hold_s=0.025)
            time.sleep(0.02)
            _send_enter_key()
    finally:
        if restore_topmost and shwnd and user32.IsWindow(shwnd):
            user32.SetWindowPos(
                shwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
