from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import struct
from typing import Any

import numpy as np


PAK_HEADER = b"\xc0\x4a\xc0\xba\x00\x00\x00\x00"
DICT_ENTRY_NAME = r"data\compressed.txt"
ATTRIBS_ENTRY_NAME = r"data\compressed_attribs.dat"
BACKUP_NAME = "main.pak.lex_backup"
LEDGER_REL_PATH = Path("data") / "lex_custom_words.json"

# Curated starter pack of 3-16 letter words and joined short phrases absent from PopCap's 2006 Vol. 1 dictionary.
DEFAULT_CUSTOM_WORDS: tuple[str, ...] = (
    # Indonesian everyday, battle, and slang words
    "aku",
    "ampun",
    "angin",
    "api",
    "bagus",
    "bahagia",
    "bangkit",
    "berkah",
    "bintang",
    "cahaya",
    "cantik",
    "cepat",
    "cinta",
    "curang",
    "dahsyat",
    "damai",
    "gacor",
    "galau",
    "ganteng",
    "garuda",
    "gaskeun",
    "gemoy",
    "gokil",
    "hancur",
    "hebat",
    "hoki",
    "indah",
    "jagoan",
    "jawara",
    "jiwa",
    "juara",
    "kacau",
    "kalah",
    "kampung",
    "kamu",
    "kangen",
    "kasih",
    "kawan",
    "keren",
    "kilat",
    "ksatria",
    "kuat",
    "langit",
    "legenda",
    "mabar",
    "makan",
    "malam",
    "mantap",
    "mantul",
    "menang",
    "merdeka",
    "mimpi",
    "musuh",
    "naga",
    "nusantara",
    "pagi",
    "pahlawan",
    "panas",
    "pedang",
    "pelangi",
    "perang",
    "perisai",
    "petir",
    "pintar",
    "pusaka",
    "rahasia",
    "raksasa",
    "ramah",
    "rindu",
    "sabar",
    "sahabat",
    "sakti",
    "santai",
    "santuy",
    "sayang",
    "sehat",
    "selamat",
    "semangat",
    "senang",
    "serang",
    "setia",
    "sihir",
    "sukses",
    "tangguh",
    "teman",
    "tenang",
    "terbang",
    "terima",
    "unggul",
    "wibu",
    # Joined playable short phrases (6-16 letters)
    "akucintakamu",
    "gasterus",
    "goodgame",
    "janganmenyerah",
    "letsgo",
    "mantapjiwa",
    "nevergiveup",
    "pantangmundur",
    "pastimenang",
    "pastiunggul",
    "salamdamai",
    "selamatmalam",
    "selamatpagi",
    "semangatpagi",
    "terimakasih",
    "wellplayed",
    # Modern gaming, tech, and English words
    "chatbot",
    "emoji",
    "esports",
    "glitched",
    "hashtag",
    "internet",
    "memes",
    "minecraft",
    "nerfed",
    "netflix",
    "noob",
    "noobs",
    "offline",
    "online",
    "parkour",
    "podcast",
    "pokemon",
    "respawn",
    "roblox",
    "selfie",
    "selfies",
    "smartphone",
    "speedrun",
    "tiktok",
    "vlogger",
    "webinar",
    "wifi",
    "youtube",
    "youtuber",
)


def decode_compressed_words(raw_bytes: bytes) -> list[str]:
    lines = [ln for ln in raw_bytes.decode("ascii").splitlines() if ln]
    words: list[str] = []
    word = ""
    plen = 0
    for ln in lines:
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
        words.append(word)
    return words


def encode_compressed_words(sorted_words: list[str]) -> bytes:
    if not sorted_words:
        return b""
    out: list[str] = []
    prev = ""
    cur_pl = 0
    for idx, word in enumerate(sorted_words):
        if idx == 0:
            out.append(word)
            prev = word
            cur_pl = 0
            continue
        lim = min(len(prev), len(word))
        pl = 0
        while pl < lim and prev[pl] == word[pl]:
            pl += 1
        suf = word[pl:]
        if pl == cur_pl:
            out.append(suf)
        else:
            out.append(f"{pl}{suf}")
            cur_pl = pl
        prev = word
    return ("\r\n".join(out) + "\r\n").encode("ascii")


def _validate_single_word(word: str) -> str | None:
    if len(word) < 3:
        return f"{word} (<3 letters)"
    if len(word) > 16:
        return f"{word} (>16 letters)"
    if not (word.isalpha() and word.isascii()):
        return f"{word} (A-Z only)"
    if "q" in word and word.count("q") != word.count("qu"):
        return f"{word} (Q must be QU)"
    return None


def normalize_custom_inputs(raw_input: str | list[str]) -> tuple[list[str], list[str]]:
    """Extract valid 3-16 letter A-Z words and joined phrases from user input."""
    if isinstance(raw_input, str):
        clauses = re.split(r"[\r\n,;]+", raw_input)
    else:
        clauses = []
        for item in raw_input:
            clauses.extend(re.split(r"[\r\n,;]+", str(item)))

    accepted: list[str] = []
    seen_ok: set[str] = set()
    skipped: list[str] = []
    seen_skip: set[str] = set()

    def _try_add(cand: str, record_skip: bool = True) -> None:
        if not cand or cand in seen_ok:
            return
        err = _validate_single_word(cand)
        if err is None:
            seen_ok.add(cand)
            accepted.append(cand)
        elif record_skip and err not in seen_skip:
            seen_skip.add(err)
            skipped.append(err)

    for clause in clauses:
        tokens = [t.lower() for t in re.findall(r"[A-Za-z]+", clause)]
        if not tokens:
            continue
        for tok in tokens:
            _try_add(tok, record_skip=True)
        if len(tokens) >= 2:
            joined = "".join(tokens)
            _try_add(joined, record_skip=(len(joined) <= 16))

    return accepted, skipped


def read_pak_archive(pak_path: Path) -> tuple[int, list[tuple[int, str, bytes, bytes]]]:
    raw = (np.fromfile(pak_path, dtype=np.uint8) ^ 0xF7).tobytes()
    if raw[:8] != PAK_HEADER:
        raise ValueError(f"Invalid PopCap PAK header in {pak_path}")

    pos = 8
    meta: list[tuple[int, str, int, bytes]] = []
    end_flag = 0x80
    while True:
        flag = raw[pos]
        pos += 1
        if flag & 0x80:
            end_flag = flag
            break
        nlen = raw[pos]
        pos += 1
        name = raw[pos : pos + nlen].decode("ascii")
        pos += nlen
        size = struct.unpack_from("<I", raw, pos)[0]
        filetime = raw[pos + 4 : pos + 12]
        pos += 12
        meta.append((flag, name, size, filetime))

    cur = pos
    entries: list[tuple[int, str, bytes, bytes]] = []
    for flag, name, size, filetime in meta:
        payload = raw[cur : cur + size]
        cur += size
        entries.append((flag, name, payload, filetime))

    if cur != len(raw):
        raise ValueError(f"Unexpected PAK payload size in {pak_path}: {cur} != {len(raw)}")
    return end_flag, entries


def write_pak_archive(
    pak_path: Path,
    end_flag: int,
    entries: list[tuple[int, str, bytes, bytes]],
) -> None:
    header = bytearray(PAK_HEADER)
    payloads: list[bytes] = []
    for flag, name, payload, filetime in entries:
        nb = name.encode("ascii")
        header.append(flag)
        header.append(len(nb))
        header.extend(nb)
        header.extend(struct.pack("<I", len(payload)))
        header.extend(filetime)
        payloads.append(payload)
    header.append(end_flag)

    plain = bytes(header) + b"".join(payloads)
    encoded = (np.frombuffer(plain, dtype=np.uint8) ^ 0xF7).tobytes()
    tmp_path = Path(str(pak_path) + ".tmp")
    tmp_path.write_bytes(encoded)
    os.replace(tmp_path, pak_path)


def _extract_dict_entries(
    entries: list[tuple[int, str, bytes, bytes]],
) -> tuple[bytes, bytes | None]:
    dict_bytes: bytes | None = None
    attribs_bytes: bytes | None = None
    for _, name, payload, _ in entries:
        if name == DICT_ENTRY_NAME:
            dict_bytes = payload
        elif name == ATTRIBS_ENTRY_NAME:
            attribs_bytes = payload
    if dict_bytes is None:
        raise FileNotFoundError(f"Missing {DICT_ENTRY_NAME} inside main.pak")
    return dict_bytes, attribs_bytes


def _read_ledger(game_dir: Path) -> dict[str, Any] | None:
    lp = game_dir / LEDGER_REL_PATH
    if not lp.is_file():
        return None
    try:
        data = json.loads(lp.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("custom_words"), list):
            return data
    except Exception:
        pass
    return None


def _write_ledger(
    game_dir: Path,
    custom_words: list[str],
    base_count: int,
    total_count: int,
) -> None:
    lp = game_dir / LEDGER_REL_PATH
    lp.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "custom_words": sorted(set(custom_words)),
        "added_count": len(custom_words),
        "base_word_count": int(base_count),
        "total_word_count": int(total_count),
    }
    tmp = Path(str(lp) + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    os.replace(tmp, lp)


def get_dictionary_state(game_dir: Path | None, edition: str = "vol1") -> dict[str, Any]:
    if game_dir is None or not (Path(game_dir) / "main.pak").is_file():
        return {
            "found": False,
            "edition": edition,
            "game_dir": "",
            "has_backup": False,
            "base_word_count": 0,
            "total_word_count": 0,
            "custom_count": 0,
            "custom_words": [],
        }

    gdir = Path(game_dir)
    pak_path = gdir / "main.pak"
    bak_path = gdir / BACKUP_NAME
    has_backup = bak_path.is_file()
    ledger = _read_ledger(gdir)

    if ledger is not None and has_backup:
        custom_words = [str(w).lower() for w in ledger.get("custom_words", [])]
        return {
            "found": True,
            "edition": edition,
            "game_dir": str(gdir),
            "has_backup": True,
            "base_word_count": int(ledger.get("base_word_count", 0)),
            "total_word_count": int(ledger.get("total_word_count", 0)),
            "custom_count": len(custom_words),
            "custom_words": custom_words,
        }

    _, cur_entries = read_pak_archive(pak_path)
    cur_dict_b, _ = _extract_dict_entries(cur_entries)
    cur_words = decode_compressed_words(cur_dict_b)

    if has_backup:
        _, bak_entries = read_pak_archive(bak_path)
        bak_dict_b, _ = _extract_dict_entries(bak_entries)
        bak_words = decode_compressed_words(bak_dict_b)
        custom_words = sorted(set(cur_words) - set(bak_words))
        if custom_words:
            _write_ledger(gdir, custom_words, len(bak_words), len(cur_words))
        return {
            "found": True,
            "edition": edition,
            "game_dir": str(gdir),
            "has_backup": True,
            "base_word_count": len(bak_words),
            "total_word_count": len(cur_words),
            "custom_count": len(custom_words),
            "custom_words": custom_words,
        }

    return {
        "found": True,
        "edition": edition,
        "game_dir": str(gdir),
        "has_backup": False,
        "base_word_count": len(cur_words),
        "total_word_count": len(cur_words),
        "custom_count": 0,
        "custom_words": [],
    }


def add_custom_words_to_game(
    game_dir: Path,
    words_input: str | list[str] = "",
    include_defaults: bool = False,
    edition: str = "vol1",
) -> dict[str, Any]:
    gdir = Path(game_dir)
    pak_path = gdir / "main.pak"
    if not pak_path.is_file():
        raise FileNotFoundError(f"main.pak not found in {gdir}")

    requested: list[str] = []
    skipped: list[str] = []
    if include_defaults:
        requested.extend(DEFAULT_CUSTOM_WORDS)
    if words_input:
        norm_ok, norm_skip = normalize_custom_inputs(words_input)
        requested.extend(norm_ok)
        skipped.extend(norm_skip)

    requested_set = set(requested)
    if not requested_set:
        state = get_dictionary_state(gdir, edition=edition)
        return {
            **state,
            "added_now": [],
            "already_present": [],
            "skipped": skipped,
        }

    bak_path = gdir / BACKUP_NAME
    if not bak_path.is_file():
        tmp_bak = Path(str(bak_path) + ".tmp")
        shutil.copyfile(pak_path, tmp_bak)
        os.replace(tmp_bak, bak_path)

    end_flag, base_entries = read_pak_archive(bak_path)
    base_dict_b, base_attribs_b = _extract_dict_entries(base_entries)
    base_words = decode_compressed_words(base_dict_b)
    base_set = set(base_words)

    cur_state = get_dictionary_state(gdir, edition=edition)
    existing_custom = set(cur_state["custom_words"])

    new_custom = sorted(w for w in requested_set if w not in base_set and w not in existing_custom)
    already_present = sorted(w for w in requested_set if w in base_set or w in existing_custom)
    all_custom = sorted((existing_custom | set(new_custom)) - base_set)

    if new_custom or (all_custom and cur_state["total_word_count"] == len(base_words)):
        new_attribs_b: bytes | None = None
        if base_attribs_b is not None:
            if len(base_attribs_b) != 4 * len(base_words):
                raise ValueError(
                    f"compressed_attribs.dat size mismatch ({len(base_attribs_b)} != {4 * len(base_words)})"
                )
            word_to_attr: dict[str, bytes] = {
                w: base_attribs_b[4 * i : 4 * (i + 1)] for i, w in enumerate(base_words)
            }
            zero_attr = b"\x00\x00\x00\x00"
            for cw in all_custom:
                word_to_attr[cw] = zero_attr
            merged_pairs = sorted(word_to_attr.items(), key=lambda kv: kv[0])
            merged_words = [w for w, _ in merged_pairs]
            new_attribs_b = b"".join(a for _, a in merged_pairs)
        else:
            merged_words = sorted(base_set | set(all_custom))

        new_dict_b = encode_compressed_words(merged_words)
        updated_entries: list[tuple[int, str, bytes, bytes]] = []
        for flag, name, payload, filetime in base_entries:
            if name == DICT_ENTRY_NAME:
                updated_entries.append((flag, name, new_dict_b, filetime))
            elif name == ATTRIBS_ENTRY_NAME and new_attribs_b is not None:
                updated_entries.append((flag, name, new_attribs_b, filetime))
            else:
                updated_entries.append((flag, name, payload, filetime))

        write_pak_archive(pak_path, end_flag, updated_entries)
        _write_ledger(gdir, all_custom, len(base_words), len(merged_words))
    else:
        merged_words = sorted(base_set | set(all_custom))
        if all_custom:
            _write_ledger(gdir, all_custom, len(base_words), len(merged_words))

    final_state = get_dictionary_state(gdir, edition=edition)
    return {
        **final_state,
        "added_now": new_custom,
        "already_present": already_present,
        "skipped": skipped,
    }


def restore_original_dictionary(game_dir: Path, edition: str = "vol1") -> dict[str, Any]:
    gdir = Path(game_dir)
    pak_path = gdir / "main.pak"
    bak_path = gdir / BACKUP_NAME
    if not bak_path.is_file():
        raise FileNotFoundError(f"Backup archive not found: {bak_path.name}")

    # Validate backup header before replacing main.pak.
    head = bytes(b ^ 0xF7 for b in bak_path.read_bytes()[:8])
    if head != PAK_HEADER:
        raise ValueError(f"Invalid PopCap PAK header in {bak_path.name}")

    tmp_path = Path(str(pak_path) + ".tmp")
    shutil.copyfile(bak_path, tmp_path)
    os.replace(tmp_path, pak_path)

    ledger_path = gdir / LEDGER_REL_PATH
    if ledger_path.is_file():
        ledger_path.unlink()

    return get_dictionary_state(gdir, edition=edition)
