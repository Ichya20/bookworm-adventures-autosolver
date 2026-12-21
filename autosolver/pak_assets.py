from __future__ import annotations

import io
import re
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image


TILE_REF_FILES = {
    "normal": r"images\tiles\tile_basic.jpg",
    "smashed": r"images\tiles\tile_smashed.jpg",
    "plagued": r"images\tiles\tile_plagued.jpg",
    "charred": r"images\tiles\tile_charred.gif",
    "amethyst": r"images\tiles\tile_amethyst.gif",
    "emerald": r"images\tiles\tile_emerald.gif",
    "sapphire": r"images\tiles\tile_saphire.gif",
    "garnet": r"images\tiles\tile_garnet.gif",
    "ruby": r"images\tiles\tile_ruby.gif",
    "crystal": r"images\tiles\tile_crystal.gif",
    "diamond": r"images\tiles\tile_diamond.gif",
    "topaz": r"images\tiles\tile_topaz.gif",
}

OPTIONAL_TILE_FILES = {
    "rainbow": r"images\tiles\tile_rainbow.gif",
    "cursed": r"images\tiles\tile_cursed.jpg",
    "warped": r"images\tiles\tile_warped.jpg",
    "fire": r"images\tiles\tile_fire.jpg",
}

REQUIRED_PAK_FILES = {
    r"data\compressed.txt",
    r"fonts\CooperBlack24.txt",
    r"fonts\CooperBlack24.gif",
    r"fonts\CooperBlack24_.gif",
    r"images\board\ui_bottom2.jpg",
    r"images\tiles\overlay_locked.jpg",
    r"images\tiles\pips.jpg",
    r"images\tiles\pips_.gif",
    *TILE_REF_FILES.values(),
}

EXTRACT_PAK_FILES = REQUIRED_PAK_FILES | set(OPTIONAL_TILE_FILES.values())


@dataclass(slots=True)
class GlyphTemplate:
    letter: str
    t_gray: np.ndarray
    t_alpha: np.ndarray
    raw_fg: np.ndarray
    raw_mk: np.ndarray
    width: int
    ox: int
    oy: int


def resolve_default_pak_path() -> Path:
    base = Path(__file__).resolve().parent.parent
    candidates = [
        base / "main.pak",
        base / "Game" / "main.pak",
        Path.cwd() / "main.pak",
        Path.cwd() / "Game" / "main.pak",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return base / "main.pak"


def parse_pak(pak_source: Path | bytes | bytearray | memoryview) -> dict[str, bytes]:
    if isinstance(pak_source, (bytes, bytearray, memoryview)):
        raw = (np.frombuffer(pak_source, dtype=np.uint8) ^ 0xF7).tobytes()
        label = "<memory>"
    else:
        raw = (np.fromfile(pak_source, dtype=np.uint8) ^ 0xF7).tobytes()
        label = str(pak_source)
    if raw[:8] != b"\xc0\x4a\xc0\xba\x00\x00\x00\x00":
        raise ValueError(f"Invalid PopCap PAK header in {label}")

    pos = 8
    entries: list[tuple[str, int]] = []
    while True:
        flag = raw[pos]
        pos += 1
        if flag & 0x80:
            break
        nlen = raw[pos]
        pos += 1
        name = raw[pos : pos + nlen].decode("ascii")
        pos += nlen
        size = struct.unpack_from("<I", raw, pos)[0]
        pos += 12
        entries.append((name, size))

    extracted: dict[str, bytes] = {}
    cur = pos
    for name, size in entries:
        if name in EXTRACT_PAK_FILES:
            extracted[name] = raw[cur : cur + size]
        cur += size

    missing = REQUIRED_PAK_FILES.difference(extracted.keys())
    if missing:
        raise FileNotFoundError(f"Missing required assets in main.pak: {sorted(missing)}")
    return extracted


def load_dictionary(
    compressed_bytes: bytes,
) -> tuple[int, list[str], list[str], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    lines = compressed_bytes.decode("ascii").upper().splitlines()
    raw_count = 0
    word = ""
    plen = 0
    bit_u = {chr(65 + i): (1 << i) for i in range(26)}

    display_words: list[str] = []
    tokens_list: list[str] = []
    masks1: list[int] = []
    masks2: list[int] = []
    masks3: list[int] = []
    tok_lens: list[int] = []
    app_w = display_words.append
    app_t = tokens_list.append
    app_m1 = masks1.append
    app_m2 = masks2.append
    app_m3 = masks3.append
    app_tl = tok_lens.append

    for ln in lines:
        if not ln:
            continue
        raw_count += 1
        c0 = ln[0]
        if c0 <= "9":
            if len(ln) > 1 and ln[1] <= "9":
                plen = int(ln[:2])
                word = word[:plen] + ln[2:]
            else:
                plen = ord(c0) - 48
                word = word[:plen] + ln[1:]
        else:
            word = word[:plen] + ln

        if len(word) < 3:
            continue
        if "Q" in word:
            if word.count("Q") != word.count("QU"):
                continue
            tokens = word.replace("QU", "Q")
        else:
            tokens = word

        tlen = len(tokens)
        if tlen > 16:
            continue

        m1 = 0
        m2 = 0
        m3 = 0
        for ch in set(tokens):
            cnt = tokens.count(ch)
            bit = bit_u[ch]
            m1 |= bit
            if cnt >= 2:
                m2 |= bit
                if cnt >= 3:
                    m3 |= bit

        app_w(word)
        app_t(tokens)
        app_m1(m1)
        app_m2(m2)
        app_m3(m3)
        app_tl(tlen)

    return (
        raw_count,
        display_words,
        tokens_list,
        np.array(masks1, dtype=np.uint32),
        np.array(masks2, dtype=np.uint32),
        np.array(masks3, dtype=np.uint32),
        np.array(tok_lens, dtype=np.uint8),
    )


def load_glyph_templates(pak_files: dict[str, bytes]) -> list[GlyphTemplate]:
    txt = pak_files[r"fonts\CooperBlack24.txt"].decode("latin1")
    char_block = txt.split("Define CharList")[1].split("Define WidthList")[0]
    chars = [m.group(1) or m.group(2) for m in re.finditer(r"'([^'])'|\"([^\"]+)\"", char_block)]
    widths = [
        int(x)
        for x in re.findall(
            r"-?\d+", txt.split("Define WidthList")[1].split("Define RectList")[0]
        )
    ]
    rects_raw = [
        int(x)
        for x in re.findall(
            r"-?\d+", txt.split("Define RectList")[1].split("Define OffsetList")[0]
        )
    ]
    rects = [
        (rects_raw[i], rects_raw[i + 1], rects_raw[i + 2], rects_raw[i + 3])
        for i in range(0, len(rects_raw), 4)
    ]
    offs_raw = [
        int(x)
        for x in re.findall(
            r"-?\d+", txt.split("Define OffsetList")[1].split("Define KerningPairs")[0]
        )
    ]
    offs = [(offs_raw[i], offs_raw[i + 1]) for i in range(0, len(offs_raw), 2)]

    fg_all = np.array(
        Image.open(io.BytesIO(pak_files[r"fonts\CooperBlack24.gif"])).convert("RGB")
    )
    mk_all = np.array(
        Image.open(io.BytesIO(pak_files[r"fonts\CooperBlack24_.gif"])).convert("L")
    )

    target_indices = list(range(26))
    if "?" in chars:
        target_indices.append(chars.index("?"))

    templates: list[GlyphTemplate] = []
    for idx in target_indices:
        ch = chars[idx]
        rx, ry, rw, rh = rects[idx]
        ox, oy = offs[idx]
        w = widths[idx]
        g_fg = fg_all[ry : ry + rh, rx : rx + rw].copy()
        g_mk = mk_all[ry : ry + rh, rx : rx + rw].copy()

        ys, xs = np.where(g_mk > 160)
        y0, y1 = max(0, int(ys.min()) - 3), min(rh, int(ys.max()) + 4)
        x0, x1 = max(0, int(xs.min()) - 6), min(rw, int(xs.max()) + 7)
        crop_fg = g_fg[y0:y1, x0:x1]
        crop_mk = g_mk[y0:y1, x0:x1]

        # Pad narrow glyphs like I/J/? with alpha=0 margins so they do not match stems of T/H/L.
        if crop_mk.shape[1] < 24:
            extra = 24 - crop_mk.shape[1]
            el = extra // 2
            er = extra - el
            crop_mk = np.pad(crop_mk, ((0, 0), (el, er)), constant_values=0)
            crop_fg = np.pad(crop_fg, ((0, 0), (el, er), (0, 0)), constant_values=0)

        templates.append(
            GlyphTemplate(
                letter=ch,
                t_gray=crop_fg.mean(axis=2).astype(np.float32),
                t_alpha=crop_mk.astype(np.float32) / 255.0,
                raw_fg=g_fg,
                raw_mk=g_mk,
                width=w,
                ox=ox,
                oy=oy,
            )
        )
    return templates


class GameAssets:
    def __init__(
        self,
        pak_path: Path | None = None,
        pak_bytes: bytes | None = None,
    ) -> None:
        if pak_bytes is not None:
            self.pak_path = Path(pak_path) if pak_path is not None else Path("<memory>/main.pak")
            pak_files = parse_pak(pak_bytes)
        else:
            self.pak_path = Path(pak_path) if pak_path is not None else resolve_default_pak_path()
            pak_files = parse_pak(self.pak_path)

        (
            self.raw_word_count,
            self.display_words,
            self.tokens_list,
            self.word_masks,
            self.repeat_masks,
            self.triple_masks,
            self.token_lens,
        ) = load_dictionary(pak_files[r"data\compressed.txt"])
        self.edition = (
            "vol2"
            if (r"images\tiles\tile_rainbow.gif" in pak_files or self.raw_word_count >= 185000)
            else "vol1"
        )
        self.glyphs = load_glyph_templates(pak_files)
        self.glyph_map = {g.letter: g for g in self.glyphs}

        locked_rgb = np.array(
            Image.open(io.BytesIO(pak_files[r"images\tiles\overlay_locked.jpg"])).convert("RGB")
        )[:50, :50]
        self.locked_rgb = locked_rgb
        self.locked_tmpl = locked_rgb.mean(axis=2).astype(np.float32)

        self.pips_fg = np.array(
            Image.open(io.BytesIO(pak_files[r"images\tiles\pips.jpg"])).convert("RGB")
        )
        self.pips_mk = np.array(
            Image.open(io.BytesIO(pak_files[r"images\tiles\pips_.gif"])).convert("L")
        )

        self.tile_bg_images: dict[str, np.ndarray] = {}
        self.tile_bg_refs: dict[str, np.ndarray] = {}
        for kind, rel in TILE_REF_FILES.items():
            img = np.array(Image.open(io.BytesIO(pak_files[rel])).convert("RGB"))[:50, :50]
            self.tile_bg_images[kind] = img
            patch = img[8:38, 8:42].reshape(-1, 3)
            self.tile_bg_refs[kind] = np.median(patch, axis=0).astype(np.float32)

        for kind, rel in OPTIONAL_TILE_FILES.items():
            if rel in pak_files:
                img = np.array(Image.open(io.BytesIO(pak_files[rel])).convert("RGB"))[:50, :50]
                self.tile_bg_images[kind] = img

        ui_b2 = np.array(
            Image.open(io.BytesIO(pak_files[r"images\board\ui_bottom2.jpg"])).convert("RGB")
        )
        self.ui_bottom2_rgb = ui_b2
        self.left_pillar_tmpl = ui_b2[10:195, 272:301].mean(axis=2).astype(np.float32)
        self.right_pillar_tmpl = ui_b2[10:195, 501:530].mean(axis=2).astype(np.float32)
