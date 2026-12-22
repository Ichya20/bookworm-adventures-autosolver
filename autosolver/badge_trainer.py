from __future__ import annotations

import os
from pathlib import Path
import re
import struct
from typing import Any


BADGE_LEVEL_NAMES: dict[int, str] = {
    -1: "None",
    0: "Bronze",
    1: "Silver",
    2: "Gold",
    3: "Platinum",
}

BADGE_CATEGORIES: list[dict[str, str]] = [
    {
        "id": "Thesaurus",
        "name": "Thesaurus",
        "profile_key": "BadgeThesaurus",
        "big_img": "IMAGE_BADGE_THESAURUS_BIG",
        "tt_img": "IMAGE_BADGE_THESAURUS_TT",
        "goal": "12+ letter word",
    },
    {
        "id": "Gem",
        "name": "Gem",
        "profile_key": "BadgeGem",
        "big_img": "IMAGE_BADGE_GEM_BIG",
        "tt_img": "IMAGE_BADGE_GEM_TT",
        "goal": "50 Diamond tiles",
    },
    {
        "id": "Beatdown",
        "name": "Beatdown",
        "profile_key": "BadgeBeatdown",
        "big_img": "IMAGE_BADGE_BEATDOWN_BIG",
        "tt_img": "IMAGE_BADGE_BEATDOWN_TT",
        "goal": "20 Obliterates",
    },
    {
        "id": "Sniper",
        "name": "Sniper",
        "profile_key": "BadgeSniper",
        "big_img": "IMAGE_BADGE_SNIPER_BIG",
        "tt_img": "IMAGE_BADGE_SNIPER_TT",
        "goal": "50 One-word kills",
    },
    {
        "id": "Rainbow",
        "name": "Rainbow",
        "profile_key": "BadgeRainbow",
        "big_img": "IMAGE_BADGE_RAINBOW_BIG",
        "tt_img": "IMAGE_BADGE_RAINBOW_TT",
        "goal": "20 Rainbow words (8+ letters)",
    },
    {
        "id": "Ninja",
        "name": "Ninja",
        "profile_key": "BadgeNinja",
        "big_img": "IMAGE_BADGE_NINJA_BIG",
        "tt_img": "IMAGE_BADGE_NINJA_TT",
        "goal": "20 Bleed / status kills",
    },
    {
        "id": "Bonus",
        "name": "Bonus",
        "profile_key": "BadgeBonus",
        "big_img": "IMAGE_BADGE_BONUS_BIG",
        "tt_img": "IMAGE_BADGE_BONUS_TT",
        "goal": "50 Bonus words",
    },
    {
        "id": "Alliterator",
        "name": "Alliterator",
        "profile_key": "BadgeAlliterator",
        "big_img": "IMAGE_BADGE_ALLITERATOR_BIG",
        "tt_img": "IMAGE_BADGE_ALLITERATOR_TT",
        "goal": "12 same-initial words in a row",
    },
]

BADGE_BY_ID: dict[str, dict[str, str]] = {c["id"]: c for c in BADGE_CATEGORIES}
HOOK_REL_PATH = Path("scripts") / "packs" / "zz_lex_badge_trainer.luc"
HOOK_CFG_REL_PATH = Path("scripts") / "packs" / "zz_lex_badge_trainer.txt"
LUAV_HEADER = b"\x1bLuaV\x01\x01\x04\x04\x04\x06\x08\t\t\x08" + struct.pack(
    "<d", 3.14159265358979323846e7
)


def _parse_bwa_val(buf: bytes, pos: int) -> tuple[tuple[str, Any], int]:
    tag = struct.unpack_from("<I", buf, pos)[0]
    pos += 4
    if tag == 0:
        return ("int", struct.unpack_from("<i", buf, pos)[0]), pos + 4
    if tag == 1:
        n = struct.unpack_from("<H", buf, pos)[0]
        pos += 2
        return ("float_str", buf[pos : pos + n]), pos + n
    if tag == 2:
        return ("bool", int(buf[pos])), pos + 1
    if tag == 3:
        n = struct.unpack_from("<H", buf, pos)[0]
        pos += 2
        return ("str", buf[pos : pos + n]), pos + n
    if tag == 4:
        entries: list[tuple[tuple[str, Any], tuple[str, Any]]] = []
        while True:
            has_more = buf[pos]
            key_type = buf[pos + 1]
            pos += 2
            if key_type == 0:
                k: tuple[str, Any] = ("int_k", struct.unpack_from("<i", buf, pos)[0])
                pos += 4
            elif key_type == 1:
                kn = struct.unpack_from("<H", buf, pos)[0]
                pos += 2
                k = ("str_k", buf[pos : pos + kn])
                pos += kn
            else:
                raise ValueError(f"Unknown BWA table key_type {key_type} at offset {pos - 2}")
            v, pos = _parse_bwa_val(buf, pos)
            entries.append((k, v))
            if has_more == 0:
                break
        return ("table", entries), pos
    if tag == 5:
        return ("nil", None), pos
    raise ValueError(f"Unknown BWA value tag {tag} at offset {pos - 4}")


def parse_bwa_bytes(buf: bytes) -> list[tuple[str, tuple[str, Any]]]:
    pos = 0
    total = len(buf)
    items: list[tuple[str, tuple[str, Any]]] = []
    while pos < total:
        kn = struct.unpack_from("<H", buf, pos)[0]
        pos += 2
        key = buf[pos : pos + kn].decode("latin1")
        pos += kn
        val, pos = _parse_bwa_val(buf, pos)
        items.append((key, val))
    return items


def _encode_bwa_val(val: tuple[str, Any], chunks: list[bytes]) -> None:
    kind, data = val
    if kind == "int":
        chunks.append(struct.pack("<Ii", 0, int(data)))
    elif kind == "float_str":
        raw = data if isinstance(data, (bytes, bytearray)) else str(data).encode("ascii")
        chunks.append(struct.pack("<IH", 1, len(raw)))
        chunks.append(bytes(raw))
    elif kind == "bool":
        chunks.append(struct.pack("<IB", 2, 1 if data else 0))
    elif kind == "str":
        raw = data if isinstance(data, (bytes, bytearray)) else str(data).encode("latin1")
        chunks.append(struct.pack("<IH", 3, len(raw)))
        chunks.append(bytes(raw))
    elif kind == "table":
        chunks.append(struct.pack("<I", 4))
        last_i = len(data) - 1
        for i, (tk, tv) in enumerate(data):
            has_more = 1 if i < last_i else 0
            if tk[0] == "int_k":
                chunks.append(struct.pack("<BBi", has_more, 0, int(tk[1])))
            else:
                kb = tk[1] if isinstance(tk[1], (bytes, bytearray)) else str(tk[1]).encode("latin1")
                chunks.append(struct.pack("<BBH", has_more, 1, len(kb)))
                chunks.append(bytes(kb))
            _encode_bwa_val(tv, chunks)
    elif kind == "nil":
        chunks.append(struct.pack("<I", 5))
    else:
        raise ValueError(f"Unsupported BWA value kind: {kind}")


def encode_bwa_items(items: list[tuple[str, tuple[str, Any]]]) -> bytes:
    chunks: list[bytes] = []
    for key, val in items:
        kb = key.encode("latin1")
        chunks.append(struct.pack("<H", len(kb)))
        chunks.append(kb)
        _encode_bwa_val(val, chunks)
    return b"".join(chunks)


def read_profile_summary(profile_path: Path, variant: str = "") -> dict[str, Any]:
    items = parse_bwa_bytes(profile_path.read_bytes())
    kv = dict(items)
    badges: dict[str, dict[str, Any]] = {}
    plat_count = 0
    for cat in BADGE_CATEGORIES:
        raw_val = kv.get(cat["profile_key"])
        lvl = int(raw_val[1]) if (raw_val and raw_val[0] == "int") else -1
        if lvl < -1:
            lvl = -1
        elif lvl > 3:
            lvl = 3
        if lvl == 3:
            plat_count += 1
        badges[cat["id"]] = {
            "level": lvl,
            "level_name": BADGE_LEVEL_NAMES.get(lvl, "None"),
        }
    adv = kv.get("AdventureComplete")
    adv_complete = bool(adv and adv[0] == "bool" and adv[1])
    bak_path = Path(str(profile_path) + ".bak")
    return {
        "name": profile_path.stem,
        "variant": variant or profile_path.parent.parent.parent.name,
        "path": str(profile_path),
        "has_backup": bak_path.is_file(),
        "adventure_complete": adv_complete,
        "platinum_count": plat_count,
        "badges": badges,
    }


def discover_vol2_profiles() -> list[dict[str, Any]]:
    progdata = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
    localapp = os.environ.get("LOCALAPPDATA", "")
    roots: list[tuple[str, Path]] = [
        ("iWin", progdata / "iWin" / "BWAVol2" / "users"),
        ("AtomShockwave", progdata / "AtomShockwave" / "BWAVol2" / "users"),
        ("PopCap", progdata / "PopCap Games" / "BWAVol2" / "users"),
        ("PopCap", progdata / "PopCap Games" / "Bookworm Adventures Vol. 2" / "users"),
    ]
    if localapp:
        vs = Path(localapp) / "VirtualStore" / "ProgramData"
        roots.extend(
            [
                ("iWin", vs / "iWin" / "BWAVol2" / "users"),
                ("AtomShockwave", vs / "AtomShockwave" / "BWAVol2" / "users"),
                ("PopCap", vs / "PopCap Games" / "BWAVol2" / "users"),
                ("PopCap", vs / "PopCap Games" / "Bookworm Adventures Vol. 2" / "users"),
            ]
        )

    seen: set[Path] = set()
    profiles: list[dict[str, Any]] = []
    for variant, folder in roots:
        if not folder.is_dir():
            continue
        for bwa_file in sorted(folder.glob("*.bwa")):
            rp = bwa_file.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            try:
                profiles.append(read_profile_summary(rp, variant=variant))
            except Exception:
                continue
    return profiles


def apply_profile_badges(
    profile_path: Path,
    levels_by_id: dict[str, int],
    unlock_replay: bool = True,
) -> dict[str, Any]:
    profile_path = Path(profile_path)
    orig_bytes = profile_path.read_bytes()
    items = parse_bwa_bytes(orig_bytes)
    kv = dict(items)

    bak_path = Path(str(profile_path) + ".bak")
    if not bak_path.exists():
        bak_path.write_bytes(orig_bytes)

    any_platinum = False
    for cat_id, raw_lvl in levels_by_id.items():
        cat = BADGE_BY_ID.get(cat_id)
        if cat is None:
            continue
        lvl = int(raw_lvl)
        key = cat["profile_key"]
        if lvl < 0:
            kv.pop(key, None)
        else:
            clamped = min(3, max(0, lvl))
            kv[key] = ("int", clamped)
            if clamped == 3:
                any_platinum = True

    def bump_int(stat_key: str, minimum: int) -> None:
        cur = kv.get(stat_key)
        cur_val = int(cur[1]) if (cur and cur[0] == "int") else 0
        if cur_val < minimum:
            kv[stat_key] = ("int", minimum)

    if any_platinum:
        if unlock_replay:
            kv["AdventureComplete"] = ("bool", 1)
        if kv.get("BadgeBeatdown") == ("int", 3):
            bump_int("Overkills", 5)
            bump_int("Crushes", 10)
            bump_int("Destroys", 15)
            bump_int("Obliterates", 20)
        if kv.get("BadgeSniper") == ("int", 3):
            bump_int("TotalThreeWordKills", 10)
            bump_int("TotalTwoWordKills", 20)
            bump_int("TotalOneWordKills", 50)
        if kv.get("BadgeBonus") == ("int", 3):
            bump_int("TotalBonusWords", 50)

    sorted_items = sorted(kv.items(), key=lambda pair: pair[0])
    new_bytes = encode_bwa_items(sorted_items)

    tmp_path = Path(str(profile_path) + ".tmp")
    tmp_path.write_bytes(new_bytes)
    os.replace(tmp_path, profile_path)
    return read_profile_summary(profile_path)


def restore_profile_backup(profile_path: Path) -> dict[str, Any]:
    profile_path = Path(profile_path)
    bak_path = Path(str(profile_path) + ".bak")
    if not bak_path.is_file():
        raise FileNotFoundError(f"Backup file not found: {bak_path.name}")
    raw = bak_path.read_bytes()
    # Validate before restoring so we never overwrite with damaged bytes.
    parse_bwa_bytes(raw)
    tmp_path = Path(str(profile_path) + ".tmp")
    tmp_path.write_bytes(raw)
    os.replace(tmp_path, profile_path)
    return read_profile_summary(profile_path)


def _is_vol2_dir(cand: Path) -> bool:
    if not cand.is_dir():
        return False
    if (cand / "BookwormAdventuresVol2.exe").is_file():
        return True
    pak = cand / "main.pak"
    if pak.is_file() and pak.stat().st_size >= 40_000_000:
        return True
    return False


def find_vol2_game_dir(active_exe_path: str = "") -> Path | None:
    base = Path(__file__).resolve().parent.parent
    candidates: list[Path] = []
    if active_exe_path:
        try:
            candidates.append(Path(active_exe_path).resolve().parent)
        except Exception:
            pass
    candidates.extend(
        [
            base / "Bookworm Adventures Volume 2",
            base / "Bookworm Adventures Volume 2" / "Game",
            base,
            base / "Game",
        ]
    )
    for cand in candidates:
        if _is_vol2_dir(cand):
            return cand
    return None


def _normalize_selected_categories(category_ids: list[str] | None = None) -> list[str]:
    if category_ids is None:
        return [c["id"] for c in BADGE_CATEGORIES]
    selected = [cid for cid in category_ids if cid in BADGE_BY_ID]
    return selected if selected else [c["id"] for c in BADGE_CATEGORIES]


def build_stage_hook_source(category_ids: list[str] | None = None) -> str:
    selected = _normalize_selected_categories(category_ids)
    all_rows = [
        f'{{k="{c["profile_key"]}", n="{c["name"]}", b="{c["big_img"]}", t="{c["tt_img"]}"}}'
        for c in BADGE_CATEGORIES
    ]
    all_table_lit = ", ".join(all_rows)
    marker = ",".join(selected)

    # PopCap JeffLua forbids non-local nested functions, so every def/function stays top-level.
    return (
        f'local __LEX_PLATINUM_CATS = "{marker}";\n'
        "function gGetStartupScriptTable()\n"
        "{\n"
        "    return {};\n"
        "}\n"
        "def __gLexAllBadges = {" + all_table_lit + "};\n"
        'def __gLexDefaultCats = "," .. __LEX_PLATINUM_CATS .. ",";\n'
        "def __gLexDynCall = {};\n"
        "def __gLexMethods = {};\n"
        "def __gLexSt = {attached=false, useLiveFile=false, origReg=nil, origSetup=nil, origEnd=nil, origFinish=nil, deferBoss=false, inDeferred=false, pendingWinner=nil, pendingLoser=nil};\n"
        "function __LexReadActiveCats()\n"
        "{\n"
        '    if (table.contains(_G, "io") && io ~= nil)\n'
        "    {\n"
        '        local f = io.open("scripts/packs/zz_lex_badge_trainer.txt", "rb");\n'
        "        if (f ~= nil)\n"
        "        {\n"
        '            local raw = f:read("*a");\n'
        "            f:close();\n"
        "            if (raw ~= nil)\n"
        "            {\n"
        "                return raw;\n"
        "            }\n"
        "        }\n"
        "        if (__gLexSt.useLiveFile)\n"
        "        {\n"
        '            return "";\n'
        "        }\n"
        "    }\n"
        "    return __gLexDefaultCats;\n"
        "}\n"
        "function __LexCall0(fn, obj)\n"
        "{\n"
        "    __gLexDynCall.fn = fn;\n"
        "    __gLexDynCall@obj:fn();\n"
        "}\n"
        "function __LexCall2(fn, obj, a, b)\n"
        "{\n"
        "    __gLexDynCall.fn = fn;\n"
        "    __gLexDynCall@obj:fn(a, b);\n"
        "}\n"
        "function __gLexMethods:Setup()\n"
        "{\n"
        "    __gLexSt.deferBoss = false;\n"
        "    __gLexSt.inDeferred = false;\n"
        "    __gLexSt.pendingWinner = nil;\n"
        "    __gLexSt.pendingLoser = nil;\n"
        "    __LexCall0(__gLexSt.origSetup, self);\n"
        "}\n"
        "function __LexBumpProfileStat(profTbl, statKey, minVal)\n"
        "{\n"
        "    if (profTbl == nil)\n"
        "    {\n"
        "        return;\n"
        "    }\n"
        "    local cur = 0;\n"
        "    if (profTbl.KeyExists(statKey))\n"
        "    {\n"
        "        local v = profTbl.Get(statKey);\n"
        "        if (v ~= nil)\n"
        "        {\n"
        "            cur = v;\n"
        "        }\n"
        "    }\n"
        "    if (cur < minVal)\n"
        "    {\n"
        "        profTbl.Set(statKey, minVal);\n"
        "    }\n"
        "}\n"
        "function __LexTryBossBadges(selfObj, winner, loser)\n"
        "{\n"
        "    local activeCats = __LexReadActiveCats();\n"
        '    if (activeCats == "")\n'
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    local prof = nil;\n"
        '    if (table.contains(_G, "profile"))\n'
        "    {\n"
        "        prof = profile;\n"
        "    }\n"
        "    local cmn = nil;\n"
        '    if (table.contains(_G, "common"))\n'
        "    {\n"
        "        cmn = common;\n"
        "    }\n"
        "    if (prof ~= nil)\n"
        "    {\n"
        '        prof.Set("AdventureComplete", true);\n'
        "    }\n"
        '    local hasBadges = (table.contains(selfObj, "mBadges") && selfObj.mBadges ~= nil);\n'
        "    for idx, item in __gLexAllBadges\n"
        "    {\n"
        '        if (string.find(activeCats, "," .. item.n .. ",") ~= nil)\n'
        "        {\n"
        "            if (prof ~= nil)\n"
        "            {\n"
        "                prof.Set(item.k, 3);\n"
        '                if (item.n == "Beatdown")\n'
        "                {\n"
        '                    __LexBumpProfileStat(prof, "Overkills", 5);\n'
        '                    __LexBumpProfileStat(prof, "Crushes", 10);\n'
        '                    __LexBumpProfileStat(prof, "Destroys", 15);\n'
        '                    __LexBumpProfileStat(prof, "Obliterates", 20);\n'
        "                }\n"
        '                if (item.n == "Sniper")\n'
        "                {\n"
        '                    __LexBumpProfileStat(prof, "TotalThreeWordKills", 10);\n'
        '                    __LexBumpProfileStat(prof, "TotalTwoWordKills", 20);\n'
        '                    __LexBumpProfileStat(prof, "TotalOneWordKills", 50);\n'
        "                }\n"
        '                if (item.n == "Bonus")\n'
        "                {\n"
        '                    __LexBumpProfileStat(prof, "TotalBonusWords", 50);\n'
        "                }\n"
        "            }\n"
        "            local updated = false;\n"
        "            if (hasBadges)\n"
        "            {\n"
        "                for bk, bv in selfObj.mBadges\n"
        "                {\n"
        '                    if (bv ~= nil && table.contains(bv, "mName") && bv.mName == item.n)\n'
        "                    {\n"
        "                        bv.mLevel = 3;\n"
        '                        bv.mNextDesc = "";\n'
        "                        updated = true;\n"
        "                    }\n"
        "                }\n"
        "            }\n"
        "            if (!updated && hasBadges && cmn ~= nil && table.contains(_G, item.b) && table.contains(_G, item.t))\n"
        "            {\n"
        "                local bigImg = _G[item.b];\n"
        "                local ttImg = _G[item.t];\n"
        "                if (bigImg ~= nil && ttImg ~= nil)\n"
        "                {\n"
        '                    cmn.Append(selfObj.mBadges, {mImage=bigImg, mTitle=ttImg, mName=item.n, mLevel=3, mNextDesc=""});\n'
        "                }\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    if (prof ~= nil)\n"
        "    {\n"
        "        prof.Save();\n"
        "    }\n"
        '    local hasUiImgs = (table.contains(_G, "IMAGE_BADGE_SCROLL") && IMAGE_BADGE_SCROLL ~= nil && table.contains(_G, "IMAGE_BADGE_COMPLETE") && IMAGE_BADGE_COMPLETE ~= nil);\n'
        '    local interrupted = (table.contains(selfObj, "mInterruptState") && selfObj.mInterruptState);\n'
        "    if (hasBadges && hasUiImgs && *selfObj.mBadges > 0 && !interrupted)\n"
        "    {\n"
        "        __gLexSt.deferBoss = true;\n"
        "        __gLexSt.pendingWinner = winner;\n"
        "        __gLexSt.pendingLoser = loser;\n"
        "        selfObj:SetupBadgeEffect();\n"
        "        return true;\n"
        "    }\n"
        "    return false;\n"
        "}\n"
        "function __gLexMethods:EndBattle(winner, loser)\n"
        "{\n"
        "    local timed = false;\n"
        '    if (table.contains(_G, "gTimedMode"))\n'
        "    {\n"
        "        timed = gTimedMode;\n"
        "    }\n"
        '    if (!timed && !__gLexSt.deferBoss && !__gLexSt.inDeferred && winner ~= nil && table.contains(self, "mPlayerPtr") && winner == self.mPlayerPtr && !self:EnemiesLeft())\n'
        "    {\n"
        "        local okB, deferred = pcall(__LexTryBossBadges, self, winner, loser);\n"
        "        if (okB && deferred)\n"
        "        {\n"
        "            return;\n"
        "        }\n"
        "    }\n"
        "    __LexCall2(__gLexSt.origEnd, self, winner, loser);\n"
        "}\n"
        "function __gLexMethods:FinishBadgeEffect()\n"
        "{\n"
        "    __LexCall0(__gLexSt.origFinish, self);\n"
        "    if (__gLexSt.deferBoss)\n"
        "    {\n"
        '        local interrupted = (table.contains(self, "mInterruptState") && self.mInterruptState);\n'
        '        if (table.contains(self, "mBadges") && self.mBadges ~= nil && *self.mBadges > 0 && !interrupted)\n'
        "        {\n"
        "            self:SetupBadgeEffect();\n"
        "        }\n"
        "        else\n"
        "        {\n"
        "            __gLexSt.deferBoss = false;\n"
        "            __gLexSt.inDeferred = true;\n"
        "            local w = __gLexSt.pendingWinner;\n"
        "            local l = __gLexSt.pendingLoser;\n"
        "            __gLexSt.pendingWinner = nil;\n"
        "            __gLexSt.pendingLoser = nil;\n"
        "            __LexCall2(__gLexSt.origEnd, self, w, l);\n"
        "            __gLexSt.inDeferred = false;\n"
        "        }\n"
        "    }\n"
        "}\n"
        "function __LexAttachBattleEngine(beTbl)\n"
        "{\n"
        "    if (__gLexSt.attached || beTbl == nil)\n"
        "    {\n"
        "        return;\n"
        "    }\n"
        "    __gLexSt.attached = true;\n"
        '    __gLexSt.origSetup = beTbl["Setup"];\n'
        '    __gLexSt.origEnd = beTbl["EndBattle"];\n'
        '    __gLexSt.origFinish = beTbl["FinishBadgeEffect"];\n'
        "    if (__gLexSt.origSetup ~= nil)\n"
        "    {\n"
        '        beTbl["Setup"] = __gLexMethods["Setup"];\n'
        "    }\n"
        "    if (__gLexSt.origEnd ~= nil && __gLexSt.origFinish ~= nil)\n"
        "    {\n"
        '        beTbl["EndBattle"] = __gLexMethods["EndBattle"];\n'
        '        beTbl["FinishBadgeEffect"] = __gLexMethods["FinishBadgeEffect"];\n'
        "    }\n"
        '    print("[LexBadgeTrainer] Attached to BattleEngine");\n'
        "}\n"
        "function __LexRegisterLinkedClass(theClassName, theClass)\n"
        "{\n"
        "    local res = __gLexSt.origReg(theClassName, theClass);\n"
        '    if (theClassName == "BattleEngine")\n'
        "    {\n"
        "        __LexAttachBattleEngine(theClass);\n"
        "    }\n"
        "    return res;\n"
        "}\n"
        'if (table.contains(_G, "io") && io ~= nil)\n'
        "{\n"
        '    local probe = io.open("scripts/packs/zz_lex_badge_trainer.txt", "rb");\n'
        "    if (probe ~= nil)\n"
        "    {\n"
        "        probe:close();\n"
        "        __gLexSt.useLiveFile = true;\n"
        "    }\n"
        "}\n"
        'if (table.contains(_G, "BattleEngine") && BattleEngine ~= nil)\n'
        "{\n"
        "    __LexAttachBattleEngine(BattleEngine);\n"
        "}\n"
        'if (!__gLexSt.attached && table.contains(_G, "RegisterLinkedClass") && __gLexSt.origReg == nil)\n'
        "{\n"
        "    __gLexSt.origReg = RegisterLinkedClass;\n"
        "    RegisterLinkedClass = __LexRegisterLinkedClass;\n"
        "}\n"
        'print("[LexBadgeTrainer] Boss Platinum hook active");\n'
    )


def build_luav_chunk(
    jefflua_code: str,
    source_name: str = r"@scripts\packs\zz_lex_badge_trainer.lua",
) -> bytes:
    """Wrap JeffLua source code into a valid PopCap LuaV 5.0.2 chunk via pcall(loadstring(code))."""
    src_b = source_name.encode("ascii") + b"\x00"
    consts = [b"pcall\x00", b"loadstring\x00", jefflua_code.encode("latin1") + b"\x00"]
    # 6 Lua 5.0.2 VM instructions:
    #   GETGLOBAL R0, K0 ("pcall")
    #   GETGLOBAL R1, K1 ("loadstring")
    #   LOADK     R2, K2 (jefflua_code)
    #   CALL      R1, 2, 2  -> R1 = loadstring(jefflua_code)
    #   CALL      R0, 2, 1  -> pcall(R1)
    #   RETURN    R0, 1
    code = [
        0x00000005,
        0x01000045,
        0x02000081,
        0x0101009B,
        0x0001005B,
        0x0000801D,
    ]
    out: list[bytes] = [
        LUAV_HEADER,
        struct.pack("<I", len(src_b)),
        src_b,
        struct.pack("<IIBBBB", 0, 0, 0, 0, 0, 4),  # lineDefined, lastLine, nups, nparams, vararg, maxstack
        struct.pack("<I", len(code)),
        struct.pack(f"<{len(code)}I", *([1] * len(code))),  # lineinfo
        struct.pack("<II", 0, 0),  # nlocvars=0, nupvalues=0
        struct.pack("<I", len(consts)),
    ]
    for cb in consts:
        out.append(struct.pack("<BI", 5, len(cb)))
        out.append(cb)
    out.append(struct.pack("<I", 0))  # np_child=0
    out.append(struct.pack("<I", len(code)))
    out.append(struct.pack(f"<{len(code)}I", *code))
    return b"".join(out)


def install_stage_hook(vol2_dir: Path, category_ids: list[str] | None = None) -> dict[str, Any]:
    vol2_dir = Path(vol2_dir)
    selected = _normalize_selected_categories(category_ids)
    hook_path = vol2_dir / HOOK_REL_PATH
    cfg_path = vol2_dir / HOOK_CFG_REL_PATH
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    src = build_stage_hook_source(selected)
    chunk = build_luav_chunk(src)
    tmp_path = Path(str(hook_path) + ".tmp")
    tmp_path.write_bytes(chunk)
    os.replace(tmp_path, hook_path)
    tmp_cfg = Path(str(cfg_path) + ".tmp")
    tmp_cfg.write_text("," + ",".join(selected) + ",", encoding="ascii")
    os.replace(tmp_cfg, cfg_path)
    return get_stage_hook_state(vol2_dir)


def remove_stage_hook(vol2_dir: Path) -> dict[str, Any]:
    vol2_dir = Path(vol2_dir)
    for rel in (HOOK_REL_PATH, HOOK_CFG_REL_PATH):
        p = vol2_dir / rel
        if p.is_file():
            p.unlink()
    return get_stage_hook_state(vol2_dir)


def get_stage_hook_state(vol2_dir: Path | None) -> dict[str, Any]:
    all_ids = [c["id"] for c in BADGE_CATEGORIES]
    if vol2_dir is None:
        return {
            "enabled": False,
            "categories": all_ids,
            "hook_path": "",
            "vol2_dir": "",
        }
    hook_path = Path(vol2_dir) / HOOK_REL_PATH
    cfg_path = Path(vol2_dir) / HOOK_CFG_REL_PATH
    if not hook_path.is_file():
        return {
            "enabled": False,
            "categories": all_ids,
            "hook_path": str(hook_path),
            "vol2_dir": str(vol2_dir),
        }
    selected = list(all_ids)
    try:
        if cfg_path.is_file():
            cfg_txt = cfg_path.read_text(encoding="ascii", errors="ignore")
            parsed_cfg = [x for x in cfg_txt.strip().split(",") if x in BADGE_BY_ID]
            if parsed_cfg:
                selected = parsed_cfg
        else:
            raw = hook_path.read_bytes().decode("latin1", errors="ignore")
            m = re.search(r'__LEX_PLATINUM_CATS\s*=\s*"([A-Za-z,]+)"', raw)
            if m:
                parsed = [x for x in m.group(1).split(",") if x in BADGE_BY_ID]
                if parsed:
                    selected = parsed
    except Exception:
        pass
    return {
        "enabled": True,
        "categories": selected,
        "hook_path": str(hook_path),
        "vol2_dir": str(vol2_dir),
    }
