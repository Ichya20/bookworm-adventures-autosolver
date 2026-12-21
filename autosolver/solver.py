from __future__ import annotations

import math
from typing import Any

import numpy as np

from pak_assets import GameAssets

LETTER_WEIGHTS: dict[str, float] = {
    "A": 1.0,
    "E": 1.0,
    "I": 1.0,
    "O": 1.0,
    "U": 1.0,
    "D": 1.0,
    "G": 1.0,
    "L": 1.0,
    "N": 1.0,
    "R": 1.0,
    "S": 1.0,
    "T": 1.0,
    "B": 1.25,
    "C": 1.25,
    "F": 1.25,
    "H": 1.25,
    "M": 1.25,
    "P": 1.25,
    "V": 1.5,
    "W": 1.5,
    "Y": 1.5,
    "J": 1.75,
    "K": 1.75,
    "X": 2.0,
    "Z": 2.0,
    "Q": 2.75,
}

DAMAGE_BY_ADJ_LEN: dict[int, float] = {
    1: 0.25,
    2: 0.5,
    3: 0.5,
    4: 0.75,
    5: 1.0,
    6: 1.5,
    7: 2.0,
    8: 2.75,
    9: 3.5,
    10: 4.5,
    11: 5.5,
    12: 6.75,
    13: 8.0,
    14: 9.5,
    15: 11.0,
    16: 13.0,
}

GEM_BONUS: dict[str, tuple[float, str]] = {
    "diamond": (1.00, "Diamond (+100%, Full Heal + Potions)"),
    "crystal": (0.50, "Crystal (+50%, Purify + Shield)"),
    "ruby": (0.35, "Ruby (+35%, Burn 3t)"),
    "garnet": (0.30, "Garnet (+30%, Weaken Enemy)"),
    "sapphire": (0.25, "Sapphire (+25%, Freeze Enemy)"),
    "emerald": (0.20, "Emerald (+20%, Heal 2 Hearts)"),
    "amethyst": (0.15, "Amethyst (+15%, Poison 2t)"),
    "topaz": (0.15, "Topaz (+15%)"),
}


def _tile_priority(tile: dict[str, Any]) -> tuple[int, float, int]:
    kind = tile.get("kind", "normal")
    if kind in GEM_BONUS:
        return (0, -GEM_BONUS[kind][0], int(tile["index"]))
    if kind == "fire":
        return (1, -0.02, int(tile["index"]))
    if kind == "warped":
        return (1, -0.01, int(tile["index"]))
    if kind in ("normal", "charred"):
        return (1, 0.0, int(tile["index"]))
    if kind == "cursed":
        return (2, 0.0, int(tile["index"]))
    if kind == "plagued":
        return (2, 0.5, int(tile["index"]))
    if kind == "smashed":
        return (3, 0.0, int(tile["index"]))
    return (4, 0.0, int(tile["index"]))


def _popcount_u32(arr: np.ndarray) -> np.ndarray:
    x = arr - ((arr >> np.uint32(1)) & np.uint32(0x55555555))
    x = (x & np.uint32(0x33333333)) + ((x >> np.uint32(2)) & np.uint32(0x33333333))
    return (
        ((x + (x >> np.uint32(4))) & np.uint32(0x0F0F0F0F)) * np.uint32(0x01010101)
    ) >> np.uint32(24)


def solve_board(
    assets: GameAssets,
    tiles: list[dict[str, Any]],
    sort_by: str = "longest",
    avoid_plagued: bool = False,
    min_len: int = 3,
    query: str = "",
    limit: int = 100,
) -> dict[str, Any]:
    buckets: list[list[dict[str, Any]]] = [[] for _ in range(26)]
    wild_tiles: list[dict[str, Any]] = []
    for t in tiles:
        letter = str(t.get("letter", "")).strip().upper()
        if letter == "QU":
            letter = "Q"
        kind = str(t.get("kind", "normal")).strip().lower()
        if kind in ("empty", "locked"):
            continue
        if letter == "?" or kind == "rainbow":
            wild_tiles.append(t)
            continue
        if not letter or len(letter) != 1 or not ("A" <= letter <= "Z"):
            continue
        if avoid_plagued and kind in ("plagued", "cursed"):
            continue
        buckets[ord(letter) - 65].append(t)

    avail_char: dict[str, int] = {}
    buckets_char: dict[str, list[dict[str, Any]]] = {}
    bm1 = 0
    bm2 = 0
    bm3 = 0
    for ch_idx in range(26):
        if buckets[ch_idx]:
            buckets[ch_idx].sort(key=_tile_priority)
            ch = chr(65 + ch_idx)
            buckets_char[ch] = buckets[ch_idx]
            cnt_b = len(buckets[ch_idx])
            avail_char[ch] = cnt_b
            bit = 1 << ch_idx
            bm1 |= bit
            if cnt_b >= 2:
                bm2 |= bit
                if cnt_b >= 3:
                    bm3 |= bit

    wild_count = len(wild_tiles)
    total_usable = sum(avail_char.values()) + wild_count
    if total_usable == 0:
        return {"total_found": 0, "words": []}

    inv_bm1 = np.uint32((~bm1) & 0x3FFFFFF)
    inv_bm2 = np.uint32((~bm2) & 0x3FFFFFF)
    inv_bm3 = np.uint32((~bm3) & 0x3FFFFFF)
    miss1 = assets.word_masks & inv_bm1
    miss2 = assets.repeat_masks & inv_bm2
    miss3 = assets.triple_masks & inv_bm3
    len_ok = assets.token_lens <= np.uint8(min(16, total_usable))
    if wild_count == 0:
        cand_indices = np.flatnonzero(len_ok & (miss1 == 0) & (miss2 == 0) & (miss3 == 0))
    elif wild_count == 1:
        overlap = (miss1 & miss2) | (miss2 & miss3)
        union = miss1 | miss2 | miss3
        cand_indices = np.flatnonzero(
            len_ok & (overlap == 0) & ((union & (union - np.uint32(1))) == 0)
        )
    else:
        miss_lb = _popcount_u32(miss1) + _popcount_u32(miss2) + _popcount_u32(miss3)
        cand_indices = np.flatnonzero(len_ok & (miss_lb <= np.uint32(wild_count)))

    q_upper = query.strip().upper()
    min_len = max(3, int(min_len))

    # Precompute per-letter prefix weight sums and gem bonus sums so scoring takes O(unique letters).
    letter_weights_prefix: dict[str, list[float]] = {}
    letter_gem_prefix: dict[str, list[float]] = {}
    for ch, b_list in buckets_char.items():
        w_pref = [0.0]
        g_pref = [0.0]
        base_w = LETTER_WEIGHTS[ch]
        for tile in b_list:
            kind = str(tile.get("kind", "normal"))
            w_pref.append(w_pref[-1] + (0.0 if kind in ("smashed", "plagued") else base_w))
            g_pref.append(g_pref[-1] + (GEM_BONUS[kind][0] if kind in GEM_BONUS else 0.0))
        letter_weights_prefix[ch] = w_pref
        letter_gem_prefix[ch] = g_pref

    display_words = assets.display_words
    tokens_list = assets.tokens_list
    ceil_fn = math.ceil
    avail_get = avail_char.get

    def _score_idx(idx: int) -> tuple[float, int, str, str, int] | None:
        disp = display_words[idx]
        tokens = tokens_list[idx]
        weight_sum = 0.0
        gem_mult = 0.0
        wild_needed = 0
        for ch in set(tokens):
            cnt = tokens.count(ch)
            have = avail_get(ch, 0)
            if cnt <= have:
                weight_sum += letter_weights_prefix[ch][cnt]
                gem_mult += letter_gem_prefix[ch][cnt]
            else:
                wild_needed += cnt - have
                if wild_needed > wild_count:
                    return None
                if have:
                    weight_sum += letter_weights_prefix[ch][have]
                    gem_mult += letter_gem_prefix[ch][have]
        if wild_needed:
            weight_sum += float(wild_needed)
            gem_mult += 0.25 * float(wild_needed)
        if weight_sum <= 0.0:
            est_hearts = 0.0
            adj_len = 0
        else:
            adj_len = ceil_fn(weight_sum)
            if adj_len > 16:
                adj_len = 16
            elif adj_len < 1:
                adj_len = 1
            est_hearts = round(DAMAGE_BY_ADJ_LEN[adj_len] * (1.0 + gem_mult), 2)
        return (est_hearts, len(disp), disp, tokens, adj_len)

    scored: list[tuple[float, int, str, str, int]] = []
    if sort_by == "damage":
        for idx in cand_indices.tolist():
            disp = display_words[idx]
            if len(disp) < min_len:
                continue
            if q_upper and q_upper not in disp:
                continue
            entry = _score_idx(idx)
            if entry is not None:
                scored.append(entry)
        total_found = len(scored)
        scored.sort(key=lambda r: (-r[0], -r[1], r[2]))
    else:
        by_len: list[list[int]] = [[] for _ in range(33)]
        total_found = 0
        for idx in cand_indices.tolist():
            disp = display_words[idx]
            wlen = len(disp)
            if wlen < min_len:
                continue
            if q_upper and q_upper not in disp:
                continue
            tokens = tokens_list[idx]
            if len(tokens) >= 4 or wild_count >= 2:
                wild_needed = 0
                ok = True
                for ch in set(tokens):
                    diff = tokens.count(ch) - avail_get(ch, 0)
                    if diff > 0:
                        wild_needed += diff
                        if wild_needed > wild_count:
                            ok = False
                            break
                if not ok:
                    continue
            by_len[wlen if wlen <= 32 else 32].append(idx)
            total_found += 1

        for length in range(32, min_len - 1, -1):
            bucket = by_len[length]
            if not bucket:
                continue
            chunk = [e for idx in bucket if (e := _score_idx(idx)) is not None]
            chunk.sort(key=lambda r: (-r[0], r[2]))
            scored.extend(chunk)
            if len(scored) >= limit:
                break

    results: list[dict[str, Any]] = []
    for est_hearts, wlen, disp, tokens, adj_len in scored[:limit]:
        cursors: dict[str, int] = {}
        wild_cursor = 0
        tile_indices: list[int] = []
        gems_used: list[str] = []
        distinct_gems: set[str] = set()
        for tok in tokens:
            c = cursors.get(tok, 0)
            if c < avail_get(tok, 0):
                tile = buckets_char[tok][c]
                cursors[tok] = c + 1
                tile_indices.append(int(tile["index"]))
                kind = str(tile.get("kind", "normal"))
                if kind in GEM_BONUS:
                    gems_used.append(GEM_BONUS[kind][1])
                    distinct_gems.add(kind)
            else:
                tile = wild_tiles[wild_cursor]
                wild_cursor += 1
                tile_indices.append(int(tile["index"]))
                gems_used.append(f"Rainbow (?={'Qu' if tok == 'Q' else tok})")
        if len(distinct_gems) >= 3:
            gems_used.append("3+ Gems (Crafts Rainbow!)")
        results.append(
            {
                "word": disp,
                "tokens": tokens,
                "char_len": wlen,
                "tile_len": len(tile_indices),
                "adj_len": adj_len,
                "est_hearts": est_hearts,
                "gems_used": gems_used,
                "tile_indices": tile_indices,
            }
        )

    return {"total_found": total_found, "words": results}
