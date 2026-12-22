from __future__ import annotations

import os
from pathlib import Path
import re
from typing import Any

import numpy as np

from badge_trainer import build_luav_chunk


VOL1_HOOK_REL_PATH = Path("scripts") / "packs" / "zz_lex_vol1_rainbow.luc"
VOL1_CFG_REL_PATH = Path("scripts") / "packs" / "zz_lex_vol1_rainbow.txt"
VALID_SPAWN_MODES = ("normal", "always")

RAINBOW_BAND_RGB: tuple[tuple[int, int, int], ...] = (
    (245, 72, 66),
    (250, 158, 42),
    (245, 222, 56),
    (58, 204, 96),
    (56, 176, 248),
    (178, 86, 245),
)


def _normalize_mode(mode: str | None) -> str:
    m = str(mode or "normal").strip().lower()
    return m if m in VALID_SPAWN_MODES else "normal"


def _is_vol1_dir(cand: Path) -> bool:
    if not cand.is_dir():
        return False
    if (cand / "BookwormAdventures.exe").is_file():
        return True
    pak = cand / "main.pak"
    if pak.is_file() and pak.stat().st_size < 40_000_000:
        return True
    return False


def find_vol1_game_dir(active_exe_path: str = "") -> Path | None:
    base = Path(__file__).resolve().parent.parent
    candidates: list[Path] = []
    if active_exe_path:
        try:
            candidates.append(Path(active_exe_path).resolve().parent)
        except Exception:
            pass
    candidates.extend(
        [
            base,
            base / "Game",
            base / "Bookworm Adventures Deluxe",
            base / "Bookworm Adventures Deluxe" / "Game",
        ]
    )
    for cand in candidates:
        if _is_vol1_dir(cand):
            return cand
    return None


def make_procedural_rainbow_tile_50x50() -> np.ndarray:
    """Build the exact 50x50 procedural Rainbow tile image drawn by the Vol. 1 JeffLua hook."""
    img = np.zeros((50, 50, 3), dtype=np.uint8)
    img[:, :] = (95, 75, 45)
    for i, rgb in enumerate(RAINBOW_BAND_RGB):
        x0 = 1 + i * 8
        img[1:6, x0 : x0 + 8] = rgb
        img[44:49, x0 : x0 + 8] = RAINBOW_BAND_RGB[5 - i]
        y0 = 1 + i * 8
        img[y0 : y0 + 8, 1:6] = RAINBOW_BAND_RGB[5 - i]
        img[y0 : y0 + 8, 44:49] = rgb
    img[6:44, 6:44] = (140, 125, 165)
    img[7:43, 7:43] = (248, 248, 255)
    return img


def build_vol1_rainbow_hook_source(mode: str = "normal") -> str:
    eff_mode = _normalize_mode(mode)
    # PopCap JeffLua forbids non-local nested functions, so every def/function stays at brace depth 0.
    return (
        f'local __LEX_V1_DEFAULT_MODE = "{eff_mode}";\n'
        "function gGetStartupScriptTable()\n"
        "{\n"
        "    return {};\n"
        "}\n"
        "def __gLexV1DefaultMode = __LEX_V1_DEFAULT_MODE;\n"
        "def __gLexV1Dyn = {};\n"
        "def __gLexV1Wild = {};\n"
        'def __gLexV1TryLetters = {"Q", "Z", "X", "J", "K", "Y", "W", "V", "P", "M", "H", "F", "C", "B", "T", "S", "R", "N", "L", "G", "D", "U", "O", "I", "E", "A"};\n'
        'def __gLexV1FastLetters = {"E", "A", "R", "S", "T", "O", "I", "N", "L", "C", "U", "D", "P", "M", "H", "G"};\n'
        "def __gLexV1TileM = {};\n"
        "def __gLexV1TEM = {};\n"
        "def __gLexV1BEM = {};\n"
        "def __gLexV1St = {useLiveFile=false, rainbowImg=nil, rainbowBound=false, origBEGetAlchemy=nil, needInitialSpawn=false, needRecheck=false, waitTicks=0, tickCnt=0, spawnedEnemy=nil, spawnedStage=-1, spawnedHead=-1, spawnedBook=-1, spawnedChap=-1, origReg=nil, resolving=false, craftRainbow=false, origTileDraw=nil, origTileSel=nil, origTileSave=nil, origTileRemImm=nil, origTEValid=nil, origTEDesel=nil, origTEUnreg=nil, origTEStopped=nil, origTEUpdate=nil, origTERestore=nil, origTEAward=nil, origBESetup=nil, origBESetupComb=nil, origBENextStage=nil, origBESubmit=nil, origBECreateBonus=nil, origBEStartRound=nil, origBEScrambleDone=nil, origBEInitChap=nil, origBEIntroDone=nil, origBENextDone=nil};\n"
        "def RainbowTile = {};\n"
        "def RainbowTile_mt = {__index = RainbowTile};\n"
        "function __LexV1Call0(fn, obj)\n"
        "{\n"
        "    __gLexV1Dyn.fn = fn;\n"
        "    __gLexV1Dyn@obj:fn();\n"
        "}\n"
        "function __LexV1Call1(fn, obj, a)\n"
        "{\n"
        "    __gLexV1Dyn.fn = fn;\n"
        "    __gLexV1Dyn@obj:fn(a);\n"
        "}\n"
        "function __LexV1Call2(fn, obj, a, b)\n"
        "{\n"
        "    __gLexV1Dyn.fn = fn;\n"
        "    __gLexV1Dyn@obj:fn(a, b);\n"
        "}\n"
        "function __LexV1Call3(fn, obj, a, b, c)\n"
        "{\n"
        "    __gLexV1Dyn.fn = fn;\n"
        "    __gLexV1Dyn@obj:fn(a, b, c);\n"
        "}\n"
        "function __LexV1Call5(fn, obj, a, b, c, d, e)\n"
        "{\n"
        "    __gLexV1Dyn.fn = fn;\n"
        "    __gLexV1Dyn@obj:fn(a, b, c, d, e);\n"
        "}\n"
        "function __LexV1CallArg(fn, obj, argTbl)\n"
        "{\n"
        "    __gLexV1Dyn.fn = fn;\n"
        "    __gLexV1Dyn@obj:fn(unpack(argTbl));\n"
        "}\n"
        "function __LexV1CallValid(fn, obj, is_valid, num_tiles, argTbl)\n"
        "{\n"
        "    __gLexV1Dyn.fn = fn;\n"
        "    __gLexV1Dyn@obj:fn(is_valid, num_tiles, unpack(argTbl));\n"
        "}\n"
        "function __LexV1ReadMode()\n"
        "{\n"
        '    if (table.contains(_G, "io") && io ~= nil)\n'
        "    {\n"
        '        local f = io.open("scripts/packs/zz_lex_vol1_rainbow.txt", "rb");\n'
        "        if (f ~= nil)\n"
        "        {\n"
        '            local raw = f:read("*a");\n'
        "            f:close();\n"
        "            if (raw ~= nil)\n"
        "            {\n"
        '                if (string.find(raw, "always") ~= nil)\n'
        "                {\n"
        '                    return "always";\n'
        "                }\n"
        '                if (string.find(raw, "normal") ~= nil)\n'
        "                {\n"
        '                    return "normal";\n'
        "                }\n"
        '                return "";\n'
        "            }\n"
        "        }\n"
        "        if (__gLexV1St.useLiveFile)\n"
        "        {\n"
        '            return "";\n'
        "        }\n"
        "    }\n"
        "    return __gLexV1DefaultMode;\n"
        "}\n"
        "function __LexV1BindRainbowMeta()\n"
        "{\n"
        '    if (!__gLexV1St.rainbowBound && table.contains(_G, "Attribute") && Attribute ~= nil)\n'
        "    {\n"
        "        setmetatable(RainbowTile, {__index = Attribute});\n"
        "        __gLexV1St.rainbowBound = true;\n"
        "    }\n"
        "}\n"
        "function __LexV1EnsureTables()\n"
        "{\n"
        "    __LexV1BindRainbowMeta();\n"
        '    if (table.contains(_G, "LETTER_BONUSES") && LETTER_BONUSES ~= nil)\n'
        "    {\n"
        '        LETTER_BONUSES["?"] = 0;\n'
        "    }\n"
        '    if (table.contains(_G, "GEM_BONUS_PCT") && GEM_BONUS_PCT ~= nil)\n'
        "    {\n"
        '        if (!table.contains(GEM_BONUS_PCT, "rainbow") || GEM_BONUS_PCT["rainbow"] == nil)\n'
        "        {\n"
        '            GEM_BONUS_PCT["rainbow"] = 0.25;\n'
        "        }\n"
        "    }\n"
        '    if (table.contains(_G, "GEM_ALCHEMY_VALUES") && GEM_ALCHEMY_VALUES ~= nil && table.contains(GEM_ALCHEMY_VALUES, 2) && GEM_ALCHEMY_VALUES[2] ~= nil)\n'
        "    {\n"
        '        GEM_ALCHEMY_VALUES[2]["rainbow"] = 4;\n'
        "    }\n"
        "}\n"
        "function __LexV1CheckImgCelWidth(img)\n"
        "{\n"
        "    return (img:GetCelWidth() == 50);\n"
        "}\n"
        "function __LexV1GetRainbowImg()\n"
        "{\n"
        "    if (__gLexV1St.rainbowImg ~= nil)\n"
        "    {\n"
        "        local okImg, validImg = pcall(__LexV1CheckImgCelWidth, __gLexV1St.rainbowImg);\n"
        "        if (okImg && validImg)\n"
        "        {\n"
        "            return __gLexV1St.rainbowImg;\n"
        "        }\n"
        "        __gLexV1St.rainbowImg = nil;\n"
        "    }\n"
        '    if (!table.contains(_G, "gCApp") || gCApp == nil)\n'
        "    {\n"
        "        return nil;\n"
        "    }\n"
        '    local img = gCApp:GetImage("!__LEX_VOL1_TILE_RAINBOW");\n'
        "    img:Create(50, 50);\n"
        "    img:SetNumRows(1);\n"
        "    img:SetNumCols(1);\n"
        "    img:Clear();\n"
        "    local g = img:GetGraphics();\n"
        "    g:SetColor(95, 75, 45, 255);\n"
        "    g:FillRect(0, 0, 50, 50);\n"
        "    g:SetColor(245, 72, 66, 255);\n"
        "    g:FillRect(1, 1, 8, 5);\n"
        "    g:FillRect(41, 44, 8, 5);\n"
        "    g:FillRect(1, 41, 5, 8);\n"
        "    g:FillRect(44, 1, 5, 8);\n"
        "    g:SetColor(250, 158, 42, 255);\n"
        "    g:FillRect(9, 1, 8, 5);\n"
        "    g:FillRect(33, 44, 8, 5);\n"
        "    g:FillRect(1, 33, 5, 8);\n"
        "    g:FillRect(44, 9, 5, 8);\n"
        "    g:SetColor(245, 222, 56, 255);\n"
        "    g:FillRect(17, 1, 8, 5);\n"
        "    g:FillRect(25, 44, 8, 5);\n"
        "    g:FillRect(1, 25, 5, 8);\n"
        "    g:FillRect(44, 17, 5, 8);\n"
        "    g:SetColor(58, 204, 96, 255);\n"
        "    g:FillRect(25, 1, 8, 5);\n"
        "    g:FillRect(17, 44, 8, 5);\n"
        "    g:FillRect(1, 17, 5, 8);\n"
        "    g:FillRect(44, 25, 5, 8);\n"
        "    g:SetColor(56, 176, 248, 255);\n"
        "    g:FillRect(33, 1, 8, 5);\n"
        "    g:FillRect(9, 44, 8, 5);\n"
        "    g:FillRect(1, 9, 5, 8);\n"
        "    g:FillRect(44, 33, 5, 8);\n"
        "    g:SetColor(178, 86, 245, 255);\n"
        "    g:FillRect(41, 1, 8, 5);\n"
        "    g:FillRect(1, 44, 8, 5);\n"
        "    g:FillRect(1, 1, 5, 8);\n"
        "    g:FillRect(44, 41, 5, 8);\n"
        "    g:SetColor(140, 125, 165, 255);\n"
        "    g:FillRect(6, 6, 38, 38);\n"
        "    g:SetColor(248, 248, 255, 255);\n"
        "    g:FillRect(7, 7, 36, 36);\n"
        "    img:Palletize();\n"
        "    __gLexV1St.rainbowImg = img;\n"
        "    return img;\n"
        "}\n"
        "function RainbowTile:new(...)\n"
        "{\n"
        "    __LexV1EnsureTables();\n"
        "    local newinst = RainbowTile:Init(arg);\n"
        "    setmetatable(newinst, RainbowTile_mt);\n"
        "    return newinst;\n"
        "}\n"
        "function RainbowTile:Init(argTable)\n"
        "{\n"
        "    local t = Attribute:Init(argTable);\n"
        "    t.mIsGem = true;\n"
        '    t.mBonusType = "rainbow";\n'
        "    t.mBaseAnim = CustomAnimationClass:new();\n"
        "    local rimg = __LexV1GetRainbowImg();\n"
        "    if (rimg ~= nil)\n"
        "    {\n"
        "        t.mBaseAnim:SetImage(rimg);\n"
        "    }\n"
        "    t.mBaseAnim.mDraw = true;\n"
        "    t.mBaseAnim.mUpdate = true;\n"
        "    t.mBaseAnim.mCel = 0;\n"
        '    if (table.contains(_G, "IMAGE_TILE_CRYSTAL_MO") && IMAGE_TILE_CRYSTAL_MO ~= nil && table.contains(_G, "IMAGE_TILE_CRYSTAL_GLOW") && IMAGE_TILE_CRYSTAL_GLOW ~= nil)\n'
        "    {\n"
        "        t.mBaseAnim.mDrawFuncPtr = Tile.DefaultAnimDraw;\n"
        "        t.mBaseAnim.mUpdateFuncPtr = Tile.DefaultAnimUpdate;\n"
        "        t.mSecondaryDrawPtr = Tile.DrawGlowOverlay;\n"
        "        local mo = AnimationClass:new();\n"
        "        mo:SetImage(IMAGE_TILE_CRYSTAL_MO);\n"
        "        mo.mDelay = 6;\n"
        "        mo.mRepeat = true;\n"
        "        t.mBaseAnim.mMouseOverAnim = mo;\n"
        "        t.mBaseAnim.mGlowAlpha = 0;\n"
        "        t.mBaseAnim.mGlowR = 255;\n"
        "        t.mBaseAnim.mGlowG = 255;\n"
        "        t.mBaseAnim.mGlowB = 255;\n"
        "        t.mBaseAnim.mGlowSpeed = 2;\n"
        "        t.mBaseAnim.mGlowImg = IMAGE_TILE_CRYSTAL_GLOW;\n"
        "    }\n"
        "    else\n"
        "    {\n"
        "        t.mBaseAnim.mDrawFuncPtr = Tile.BaseAnimDraw;\n"
        "        t.mBaseAnim.mUpdateFuncPtr = Tile.BaseAnimUpdate;\n"
        "    }\n"
        "    return t;\n"
        "}\n"
        "function RainbowTile:GetImage()\n"
        "{\n"
        "    return __LexV1GetRainbowImg();\n"
        "}\n"
        "function RainbowTile:SaveData()\n"
        "{\n"
        "    return nil;\n"
        "}\n"
        "function RainbowTile:AddTooltipText(tooltip)\n"
        "{\n"
        "}\n"
        "function RainbowTile:GetArrowHintText()\n"
        "{\n"
        "    return nil;\n"
        "}\n"
        "function RainbowTile:SetupArrowHint(x, y, from_callback)\n"
        "{\n"
        "}\n"
        "function __LexV1GetGemMult(enemy, bonusType)\n"
        "{\n"
        "    return enemy:GetGemMultiplier(bonusType);\n"
        "}\n"
        "function RainbowTile:ApplyBonus(value)\n"
        "{\n"
        "    local mult = 1;\n"
        '    if (table.contains(_G, "gBattleEngine") && gBattleEngine ~= nil && table.contains(gBattleEngine, "mEnemyPtr") && gBattleEngine.mEnemyPtr ~= nil)\n'
        "    {\n"
        "        local okMult, mVal = pcall(__LexV1GetGemMult, gBattleEngine.mEnemyPtr, self.mBonusType);\n"
        "        if (okMult && mVal ~= nil)\n"
        "        {\n"
        "            mult = mVal;\n"
        "        }\n"
        "    }\n"
        "    local pct = 0.25;\n"
        '    if (table.contains(_G, "GEM_BONUS_PCT") && GEM_BONUS_PCT ~= nil && table.contains(GEM_BONUS_PCT, self.mBonusType))\n'
        "    {\n"
        "        pct = GEM_BONUS_PCT[self.mBonusType];\n"
        "    }\n"
        "    return value * pct * mult;\n"
        "}\n"
        "function RainbowTile:ApplyEffects(creature)\n"
        "{\n"
        "    return nil;\n"
        "}\n"
        "function RainbowTile:GetWordPowerBonus()\n"
        "{\n"
        "    return 1;\n"
        "}\n"
        "function __LexV1IsTutorialLocked()\n"
        "{\n"
        '    if (table.contains(_G, "gMiniGame") && gMiniGame ~= nil)\n'
        "    {\n"
        "        return true;\n"
        "    }\n"
        '    if (table.contains(_G, "IntroTutorial") && IntroTutorial ~= nil && table.contains(IntroTutorial, "mState"))\n'
        "    {\n"
        "        local st = IntroTutorial.mState;\n"
        "        if (st ~= nil && st >= 0 && st < 4)\n"
        "        {\n"
        "            return true;\n"
        "        }\n"
        "    }\n"
        "    return false;\n"
        "}\n"
        "function __LexV1PruneAndCountWilds()\n"
        "{\n"
        '    if (!table.contains(_G, "gTileTable") || gTileTable == nil)\n'
        "    {\n"
        "        __gLexV1Wild = {};\n"
        "        return 0;\n"
        "    }\n"
        "    local live = {};\n"
        "    local cnt = 0;\n"
        "    for ptr, flag in __gLexV1Wild\n"
        "    {\n"
        "        if (flag && table.contains(gTileTable, ptr))\n"
        "        {\n"
        "            local tt = gTileTable[ptr];\n"
        "            if (tt ~= nil && tt:HasAttribute(RainbowTile))\n"
        "            {\n"
        "                live[ptr] = true;\n"
        "                cnt = cnt + 1;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    __gLexV1Wild = live;\n"
        "    return cnt;\n"
        "}\n"
        "function __LexV1ResetUnselectedWilds()\n"
        "{\n"
        '    if (!table.contains(_G, "gTileTable") || gTileTable == nil)\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    for ptr, flag in __gLexV1Wild\n"
        "    {\n"
        "        if (flag && table.contains(gTileTable, ptr))\n"
        "        {\n"
        "            local tt = gTileTable[ptr];\n"
        '            if (tt ~= nil && !ptr:IsSelected() && tt.mLetter ~= "?")\n'
        "            {\n"
        '                tt:SetLetter("?");\n'
        "            }\n"
        "        }\n"
        "    }\n"
        "}\n"
        "function __LexV1CanConvert(ptr)\n"
        "{\n"
        '    if (ptr == nil || !table.contains(_G, "gTileTable") || gTileTable == nil || !table.contains(gTileTable, ptr))\n'
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    if (table.contains(__gLexV1Wild, ptr) && __gLexV1Wild[ptr])\n"
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    if (ptr:IsSelected())\n"
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    local tt = gTileTable[ptr];\n"
        "    if (tt == nil || tt:HasAttributes())\n"
        "    {\n"
        "        return false;\n"
        "    }\n"
        '    if (tt.mLetter == " " || tt.mLetter == "!" || tt.mLetter == "?")\n'
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    return true;\n"
        "}\n"
        "function __LexV1MakeRainbow(ptr, playSound)\n"
        "{\n"
        "    if (!__LexV1CanConvert(ptr))\n"
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    __LexV1EnsureTables();\n"
        "    local tt = gTileTable[ptr];\n"
        "    local prevSnd = true;\n"
        '    if (table.contains(_G, "gAllowAttributeSpawnSound"))\n'
        "    {\n"
        "        prevSnd = gAllowAttributeSpawnSound;\n"
        "        gAllowAttributeSpawnSound = playSound;\n"
        "    }\n"
        "    local prevCount = true;\n"
        '    if (table.contains(_G, "gCountGemTiles"))\n'
        "    {\n"
        "        prevCount = gCountGemTiles;\n"
        "        gCountGemTiles = false;\n"
        "    }\n"
        "    tt:AddAttribute(RainbowTile);\n"
        '    if (table.contains(_G, "gCountGemTiles"))\n'
        "    {\n"
        "        gCountGemTiles = prevCount;\n"
        "    }\n"
        '    if (table.contains(_G, "gAllowAttributeSpawnSound"))\n'
        "    {\n"
        "        gAllowAttributeSpawnSound = prevSnd;\n"
        "    }\n"
        "    __gLexV1Wild[ptr] = true;\n"
        '    tt:SetLetter("?");\n'
        "    return true;\n"
        "}\n"
        "function __LexV1SpawnFromBoard(playSound)\n"
        "{\n"
        '    if (!table.contains(_G, "gBoard") || gBoard == nil)\n'
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    local cands = {};\n"
        "    local n = 0;\n"
        "    for r = 0, 3\n"
        "    {\n"
        "        for c = 0, 3\n"
        "        {\n"
        "            local ptr = gBoard:GridGetTile(c, r);\n"
        "            if (__LexV1CanConvert(ptr))\n"
        "            {\n"
        "                cands[n] = ptr;\n"
        "                n = n + 1;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    if (n <= 0)\n"
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    local pick = cands[math.mod(sexy.NextRand(), n)];\n"
        "    return __LexV1MakeRainbow(pick, playSound);\n"
        "}\n"
        "function __LexV1SpawnFromList(listTbl, count, playSound)\n"
        "{\n"
        "    if (listTbl == nil || count == nil || count <= 0)\n"
        "    {\n"
        "        return __LexV1SpawnFromBoard(playSound);\n"
        "    }\n"
        "    local cands = {};\n"
        "    local n = 0;\n"
        "    for i = 0, count - 1\n"
        "    {\n"
        "        local ptr = listTbl[i];\n"
        "        if (__LexV1CanConvert(ptr))\n"
        "        {\n"
        "            cands[n] = ptr;\n"
        "            n = n + 1;\n"
        "        }\n"
        "    }\n"
        "    if (n <= 0)\n"
        "    {\n"
        "        return __LexV1SpawnFromBoard(playSound);\n"
        "    }\n"
        "    local pick = cands[math.mod(sexy.NextRand(), n)];\n"
        "    return __LexV1MakeRainbow(pick, playSound);\n"
        "}\n"
        "function __LexV1MaybeSpawnFromList(listTbl, count, normalChancePct, playSound)\n"
        "{\n"
        "    local mode = __LexV1ReadMode();\n"
        '    if (mode == "" || __LexV1IsTutorialLocked())\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    local curWilds = __LexV1PruneAndCountWilds();\n"
        '    if (mode == "always")\n'
        "    {\n"
        "        if (curWilds < 1)\n"
        "        {\n"
        "            __LexV1SpawnFromList(listTbl, count, playSound);\n"
        "            return;\n"
        "        }\n"
        "        if (curWilds < 3 && normalChancePct > 0)\n"
        "        {\n"
        "            local rollA = math.mod(sexy.NextRand(), 100);\n"
        "            if (rollA < normalChancePct)\n"
        "            {\n"
        "                __LexV1SpawnFromList(listTbl, count, playSound);\n"
        "            }\n"
        "        }\n"
        "        return;\n"
        "    }\n"
        "    local effChance = normalChancePct;\n"
        "    if (curWilds < 1 && effChance > 0 && effChance < 80)\n"
        "    {\n"
        "        effChance = 80;\n"
        "    }\n"
        "    if (curWilds < 3 && effChance > 0)\n"
        "    {\n"
        "        local roll = math.mod(sexy.NextRand(), 100);\n"
        "        if (roll < effChance)\n"
        "        {\n"
        "            __LexV1SpawnFromList(listTbl, count, playSound);\n"
        "        }\n"
        "    }\n"
        "}\n"
        "function __LexV1MaybeSpawn(normalChancePct, playSound)\n"
        "{\n"
        "    __LexV1MaybeSpawnFromList(nil, 0, normalChancePct, playSound);\n"
        "}\n"
        "function __LexV1BoardReadyToSpawn()\n"
        "{\n"
        '    if (!table.contains(_G, "gBoard") || gBoard == nil || !table.contains(_G, "gTileTable") || gTileTable == nil)\n'
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    local hasConv = false;\n"
        "    for r = 0, 3\n"
        "    {\n"
        "        for c = 0, 3\n"
        "        {\n"
        "            local ptr = gBoard:GridGetTile(c, r);\n"
        "            if (ptr == nil || ptr:IsSelected())\n"
        "            {\n"
        "                return false;\n"
        "            }\n"
        "            local tt = gTileTable[ptr];\n"
        '            if (tt == nil || tt.mLetter == "!" || tt.mLetter == " ")\n'
        "            {\n"
        "                return false;\n"
        "            }\n"
        '            if (table.contains(tt, "mDoneMoving") && !tt.mDoneMoving)\n'
        "            {\n"
        "                return false;\n"
        "            }\n"
        "            if (__LexV1CanConvert(ptr))\n"
        "            {\n"
        "                hasConv = true;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    return (hasConv || __LexV1PruneAndCountWilds() > 0);\n"
        "}\n"
        "function __LexV1ArmEncounterSpawn()\n"
        "{\n"
        "    __gLexV1St.needInitialSpawn = true;\n"
        "    __gLexV1St.spawnedEnemy = nil;\n"
        "    __gLexV1St.waitTicks = 15;\n"
        "}\n"
        "function __LexV1IsArenaScrolling()\n"
        "{\n"
        '    if (!table.contains(_G, "gBattleEngine") || gBattleEngine == nil)\n'
        "    {\n"
        "        return false;\n"
        "    }\n"
        '    if (!table.contains(gBattleEngine, "mArena") || gBattleEngine.mArena == nil)\n'
        "    {\n"
        "        return false;\n"
        "    }\n"
        "    local ar = gBattleEngine.mArena;\n"
        '    if (table.contains(ar, "mIsScrolling") && ar.mIsScrolling)\n'
        "    {\n"
        "        return true;\n"
        "    }\n"
        "    return false;\n"
        "}\n"
        "function __LexV1CheckEncounterSpawn()\n"
        "{\n"
        "    if (__LexV1IsTutorialLocked() || __LexV1IsArenaScrolling() || !__LexV1BoardReadyToSpawn())\n"
        "    {\n"
        "        return;\n"
        "    }\n"
        '    if (!table.contains(_G, "gBattleEngine") || gBattleEngine == nil)\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        '    if (!table.contains(gBattleEngine, "mEnemyPtr") || gBattleEngine.mEnemyPtr == nil)\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    local curEnemy = gBattleEngine.mEnemyPtr;\n"
        '    if (table.contains(curEnemy, "mState") && table.contains(_G, "CREATURE_DYING") && curEnemy.mState == CREATURE_DYING)\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    local curStage = 0;\n"
        '    if (table.contains(gBattleEngine, "mStageNum") && gBattleEngine.mStageNum ~= nil)\n'
        "    {\n"
        "        curStage = gBattleEngine.mStageNum;\n"
        "    }\n"
        "    local curHead = 0;\n"
        '    if (table.contains(curEnemy, "mHead") && curEnemy.mHead ~= nil)\n'
        "    {\n"
        "        curHead = curEnemy.mHead;\n"
        "    }\n"
        "    local curBook = 0;\n"
        "    local curChap = 0;\n"
        '    if (table.contains(_G, "gBookManager") && gBookManager ~= nil && table.contains(gBookManager, "mSelectedBook") && gBookManager.mSelectedBook ~= nil)\n'
        "    {\n"
        "        local sb = gBookManager.mSelectedBook;\n"
        '        if (table.contains(sb, "mBookNum") && sb.mBookNum ~= nil)\n'
        "        {\n"
        "            curBook = sb.mBookNum;\n"
        "        }\n"
        '        if (table.contains(sb, "mSelectedChapter") && sb.mSelectedChapter ~= nil)\n'
        "        {\n"
        "            local sc = sb.mSelectedChapter;\n"
        '            if (table.contains(sc, "mChapterNumber") && sc.mChapterNumber ~= nil)\n'
        "            {\n"
        "                curChap = sc.mChapterNumber;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    local changed = __gLexV1St.needInitialSpawn;\n"
        "    if (curEnemy ~= __gLexV1St.spawnedEnemy || curStage ~= __gLexV1St.spawnedStage || curHead ~= __gLexV1St.spawnedHead || curBook ~= __gLexV1St.spawnedBook || curChap ~= __gLexV1St.spawnedChap)\n"
        "    {\n"
        "        changed = true;\n"
        "    }\n"
        "    if (!changed)\n"
        "    {\n"
        "        return;\n"
        "    }\n"
        "    __gLexV1St.needInitialSpawn = false;\n"
        "    __gLexV1St.spawnedEnemy = curEnemy;\n"
        "    __gLexV1St.spawnedStage = curStage;\n"
        "    __gLexV1St.spawnedHead = curHead;\n"
        "    __gLexV1St.spawnedBook = curBook;\n"
        "    __gLexV1St.spawnedChap = curChap;\n"
        "    local mode = __LexV1ReadMode();\n"
        '    if (mode == "")\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    local curWilds = __LexV1PruneAndCountWilds();\n"
        "    if (curWilds < 3)\n"
        "    {\n"
        "        local playSnd = (curWilds > 0 || curStage > 1);\n"
        "        if (__LexV1SpawnFromBoard(playSnd))\n"
        "        {\n"
        '            print("[LexVol1Rainbow] Spawned Rainbow tile for new encounter");\n'
        "        }\n"
        "    }\n"
        "}\n"
        "function __LexV1TokenStr(ch)\n"
        "{\n"
        '    if (ch == "Q")\n'
        "    {\n"
        '        return "QU";\n'
        "    }\n"
        "    return ch;\n"
        "}\n"
        "function __LexV1BuildWord(pieces, num_tiles)\n"
        "{\n"
        '    local w = "";\n'
        "    for i = 0, num_tiles - 1\n"
        "    {\n"
        "        w = w .. pieces[i];\n"
        "    }\n"
        "    return w;\n"
        "}\n"
        "function __LexV1SearchWilds(pieces, num_tiles, wildPos, wildCnt, chosen)\n"
        "{\n"
        "    if (wildCnt == 1)\n"
        "    {\n"
        "        local p0 = wildPos[0];\n"
        "        for i = 0, 25\n"
        "        {\n"
        "            local ch = __gLexV1TryLetters[i];\n"
        "            pieces[p0] = __LexV1TokenStr(ch);\n"
        "            if (gBoard:ValidateWord(__LexV1BuildWord(pieces, num_tiles)))\n"
        "            {\n"
        "                chosen[0] = ch;\n"
        "                return true;\n"
        "            }\n"
        "        }\n"
        "        return false;\n"
        "    }\n"
        "    if (wildCnt == 2)\n"
        "    {\n"
        "        local p0 = wildPos[0];\n"
        "        local p1 = wildPos[1];\n"
        "        for i = 0, 25\n"
        "        {\n"
        "            local c0 = __gLexV1TryLetters[i];\n"
        "            pieces[p0] = __LexV1TokenStr(c0);\n"
        "            for j = 0, 25\n"
        "            {\n"
        "                local c1 = __gLexV1TryLetters[j];\n"
        "                pieces[p1] = __LexV1TokenStr(c1);\n"
        "                if (gBoard:ValidateWord(__LexV1BuildWord(pieces, num_tiles)))\n"
        "                {\n"
        "                    chosen[0] = c0;\n"
        "                    chosen[1] = c1;\n"
        "                    return true;\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "        return false;\n"
        "    }\n"
        "    for w = 3, wildCnt - 1\n"
        "    {\n"
        '        chosen[w] = "E";\n'
        '        pieces[wildPos[w]] = "E";\n'
        "    }\n"
        "    local q0 = wildPos[0];\n"
        "    local q1 = wildPos[1];\n"
        "    local q2 = wildPos[2];\n"
        "    for a = 0, 15\n"
        "    {\n"
        "        local ca = __gLexV1FastLetters[a];\n"
        "        pieces[q0] = ca;\n"
        "        for b = 0, 15\n"
        "        {\n"
        "            local cb = __gLexV1FastLetters[b];\n"
        "            pieces[q1] = cb;\n"
        "            for c = 0, 15\n"
        "            {\n"
        "                local cc = __gLexV1FastLetters[c];\n"
        "                pieces[q2] = cc;\n"
        "                if (gBoard:ValidateWord(__LexV1BuildWord(pieces, num_tiles)))\n"
        "                {\n"
        "                    chosen[0] = ca;\n"
        "                    chosen[1] = cb;\n"
        "                    chosen[2] = cc;\n"
        "                    return true;\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    return false;\n"
        "}\n"
        "function __LexV1DoCheckValid()\n"
        "{\n"
        "    gBoard:CheckIfWordStillValid();\n"
        "}\n"
        "function __LexV1PostTileSel(selfObj, value)\n"
        "{\n"
        '    if (!value && table.contains(selfObj, "mCObj") && selfObj.mCObj ~= nil && table.contains(__gLexV1Wild, selfObj.mCObj) && __gLexV1Wild[selfObj.mCObj] && table.contains(selfObj, "mLetter") && selfObj.mLetter ~= "?")\n'
        "    {\n"
        '        selfObj:SetLetter("?");\n'
        "    }\n"
        "}\n"
        "function __LexV1PostTileRemImm(selfObj, attribute)\n"
        "{\n"
        '    if (attribute == RainbowTile && table.contains(selfObj, "mCObj") && selfObj.mCObj ~= nil && table.contains(__gLexV1Wild, selfObj.mCObj))\n'
        "    {\n"
        "        __gLexV1Wild[selfObj.mCObj] = nil;\n"
        '        if (table.contains(selfObj, "mLetter") && selfObj.mLetter == "?")\n'
        "        {\n"
        '            selfObj:SetLetter("E");\n'
        "        }\n"
        "    }\n"
        "}\n"
        "function __LexV1PostTEUpdate()\n"
        "{\n"
        "    if (__gLexV1St.needRecheck)\n"
        "    {\n"
        "        __gLexV1St.needRecheck = false;\n"
        '        if (table.contains(_G, "gBoard") && gBoard ~= nil)\n'
        "        {\n"
        "            __gLexV1St.resolving = true;\n"
        "            pcall(__LexV1DoCheckValid);\n"
        "            __gLexV1St.resolving = false;\n"
        "        }\n"
        "    }\n"
        "    if (__gLexV1St.waitTicks > 0)\n"
        "    {\n"
        "        __gLexV1St.waitTicks = __gLexV1St.waitTicks - 1;\n"
        "        return;\n"
        "    }\n"
        "    __gLexV1St.tickCnt = __gLexV1St.tickCnt + 1;\n"
        "    if (__gLexV1St.tickCnt < 20)\n"
        "    {\n"
        "        return;\n"
        "    }\n"
        "    __gLexV1St.tickCnt = 0;\n"
        "    __LexV1EnsureTables();\n"
        "    __LexV1CheckEncounterSpawn();\n"
        '    if (__LexV1ReadMode() == "always" && !__LexV1IsTutorialLocked() && !__LexV1IsArenaScrolling())\n'
        "    {\n"
        "        if (__LexV1PruneAndCountWilds() < 1 && __LexV1BoardReadyToSpawn())\n"
        "        {\n"
        "            __LexV1SpawnFromBoard(false);\n"
        "        }\n"
        "    }\n"
        "}\n"
        "function __LexV1TryResolveWilds(is_valid, num_tiles, argTbl)\n"
        "{\n"
        "    __LexV1ResetUnselectedWilds();\n"
        '    if (num_tiles ~= nil && num_tiles >= 1 && table.contains(_G, "gTileTable") && gTileTable ~= nil && table.contains(_G, "gBoard") && gBoard ~= nil)\n'
        "    {\n"
        "        local pieces = {};\n"
        "        local wildPos = {};\n"
        "        local wildPtrs = {};\n"
        "        local wildCnt = 0;\n"
        "        for i = 0, num_tiles - 1\n"
        "        {\n"
        "            local ptr = argTbl[i];\n"
        "            local tt = gTileTable[ptr];\n"
        "            if (ptr ~= nil && table.contains(__gLexV1Wild, ptr) && __gLexV1Wild[ptr])\n"
        "            {\n"
        "                wildPos[wildCnt] = i;\n"
        "                wildPtrs[wildCnt] = tt;\n"
        "                wildCnt = wildCnt + 1;\n"
        '                pieces[i] = "";\n'
        "            }\n"
        "            else\n"
        "            {\n"
        '                if (tt ~= nil && table.contains(tt, "mLetter"))\n'
        "                {\n"
        "                    pieces[i] = __LexV1TokenStr(tt.mLetter);\n"
        "                }\n"
        "                else\n"
        "                {\n"
        '                    pieces[i] = "";\n'
        "                }\n"
        "            }\n"
        "        }\n"
        "        if (wildCnt > 0)\n"
        "        {\n"
        "            local chosen = {};\n"
        "            local found = false;\n"
        "            if (num_tiles >= 2)\n"
        "            {\n"
        "                found = __LexV1SearchWilds(pieces, num_tiles, wildPos, wildCnt, chosen);\n"
        "            }\n"
        "            local changed = false;\n"
        "            for w = 0, wildCnt - 1\n"
        "            {\n"
        "                local wt = wildPtrs[w];\n"
        '                local target = "?";\n'
        "                if (found)\n"
        "                {\n"
        "                    target = chosen[w];\n"
        "                }\n"
        '                if (wt ~= nil && table.contains(wt, "mLetter") && wt.mLetter ~= target)\n'
        "                {\n"
        "                    wt:SetLetter(target);\n"
        "                    changed = true;\n"
        "                }\n"
        "            }\n"
        "            if (changed || (found && !is_valid))\n"
        "            {\n"
        "                __gLexV1St.needRecheck = true;\n"
        "                return true;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    return false;\n"
        "}\n"
        "function __LexV1PreSubmit(selfObj)\n"
        "{\n"
        "    __LexV1EnsureTables();\n"
        "    local gemCnt = 0;\n"
        '    if (table.contains(selfObj, "mSubmittedTilePtrs") && selfObj.mSubmittedTilePtrs ~= nil && table.contains(_G, "gTileTable") && gTileTable ~= nil)\n'
        "    {\n"
        "        for k, ptr in selfObj.mSubmittedTilePtrs\n"
        "        {\n"
        '            if (k ~= "n" && ptr ~= nil && table.contains(gTileTable, ptr))\n'
        "            {\n"
        "                local tt = gTileTable[ptr];\n"
        "                if (tt ~= nil && tt:IsGem())\n"
        "                {\n"
        "                    gemCnt = gemCnt + 1;\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    if (gemCnt >= 3)\n"
        "    {\n"
        "        __gLexV1St.craftRainbow = true;\n"
        "    }\n"
        "}\n"
        "function __LexV1PostSubmit(selfObj)\n"
        "{\n"
        '    if (table.contains(selfObj, "mSubmittedTilePtrs") && selfObj.mSubmittedTilePtrs ~= nil)\n'
        "    {\n"
        "        for k, ptr in selfObj.mSubmittedTilePtrs\n"
        "        {\n"
        '            if (k ~= "n" && ptr ~= nil && table.contains(__gLexV1Wild, ptr))\n'
        "            {\n"
        "                __gLexV1Wild[ptr] = nil;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "}\n"
        "function __LexV1PostCreateBonus(argTbl)\n"
        "{\n"
        "    local mode = __LexV1ReadMode();\n"
        '    if (mode ~= "" && !__LexV1IsTutorialLocked())\n'
        "    {\n"
        "        local argCnt = 0;\n"
        '        if (argTbl ~= nil && table.contains(argTbl, "n") && argTbl.n ~= nil)\n'
        "        {\n"
        "            argCnt = argTbl.n;\n"
        "        }\n"
        "        if (__gLexV1St.craftRainbow)\n"
        "        {\n"
        "            __gLexV1St.craftRainbow = false;\n"
        "            __LexV1SpawnFromList(argTbl, argCnt, true);\n"
        "        }\n"
        "        else\n"
        "        {\n"
        "            __LexV1MaybeSpawnFromList(argTbl, argCnt, 65, true);\n"
        "        }\n"
        "    }\n"
        "    else\n"
        "    {\n"
        "        __gLexV1St.craftRainbow = false;\n"
        "    }\n"
        "}\n"
        "function __LexV1PostScramble()\n"
        "{\n"
        "    __LexV1PruneAndCountWilds();\n"
        "    __LexV1ResetUnselectedWilds();\n"
        "    if (__LexV1PruneAndCountWilds() < 1)\n"
        "    {\n"
        "        __LexV1MaybeSpawn(100, true);\n"
        "    }\n"
        "    else\n"
        "    {\n"
        "        __LexV1MaybeSpawn(75, true);\n"
        "    }\n"
        "}\n"
        "function __LexV1PostStartRound(selfObj)\n"
        "{\n"
        '    if (table.contains(selfObj, "mAttacker") && table.contains(selfObj, "mPlayerPtr") && selfObj.mAttacker ~= nil && selfObj.mAttacker == selfObj.mPlayerPtr)\n'
        "    {\n"
        "        __LexV1MaybeSpawn(55, false);\n"
        "    }\n"
        "}\n"
        "function __gLexV1TileM:Draw(g, x, y)\n"
        "{\n"
        '    local hidePips = (table.contains(self, "mLetter") && self.mLetter == "?" && table.contains(_G, "gTileEngine") && gTileEngine ~= nil && table.contains(gTileEngine, "mShowTilePips") && gTileEngine.mShowTilePips);\n'
        "    if (hidePips)\n"
        "    {\n"
        "        gTileEngine.mShowTilePips = false;\n"
        "    }\n"
        "    __LexV1Call3(__gLexV1St.origTileDraw, self, g, x, y);\n"
        "    if (hidePips)\n"
        "    {\n"
        "        gTileEngine.mShowTilePips = true;\n"
        "    }\n"
        "}\n"
        "function __gLexV1TileM:Selected(value)\n"
        "{\n"
        "    __LexV1Call1(__gLexV1St.origTileSel, self, value);\n"
        "    pcall(__LexV1PostTileSel, self, value);\n"
        "}\n"
        "function __gLexV1TileM:SaveData(grid_state, save_ailments)\n"
        "{\n"
        '    local swapWild = (table.contains(self, "mCObj") && self.mCObj ~= nil && table.contains(__gLexV1Wild, self.mCObj) && __gLexV1Wild[self.mCObj] && table.contains(self, "mLetter") && self.mLetter == "?");\n'
        "    if (swapWild)\n"
        "    {\n"
        '        self.mLetter = "E";\n'
        "    }\n"
        "    __LexV1Call2(__gLexV1St.origTileSave, self, grid_state, save_ailments);\n"
        "    if (swapWild)\n"
        "    {\n"
        '        self.mLetter = "?";\n'
        "    }\n"
        "}\n"
        "function __gLexV1TileM:RemoveAttributeImmediately(attribute)\n"
        "{\n"
        "    __LexV1Call1(__gLexV1St.origTileRemImm, self, attribute);\n"
        "    pcall(__LexV1PostTileRemImm, self, attribute);\n"
        "}\n"
        "function __gLexV1TEM:DeselectedAllTiles()\n"
        "{\n"
        "    __gLexV1St.needRecheck = false;\n"
        "    pcall(__LexV1ResetUnselectedWilds);\n"
        "    __LexV1Call0(__gLexV1St.origTEDesel, self);\n"
        "}\n"
        "function __gLexV1TEM:UnregisterTile(t)\n"
        "{\n"
        "    if (t ~= nil && table.contains(__gLexV1Wild, t))\n"
        "    {\n"
        "        __gLexV1Wild[t] = nil;\n"
        "    }\n"
        "    __LexV1Call1(__gLexV1St.origTEUnreg, self, t);\n"
        "}\n"
        "function __gLexV1TEM:TileStoppedMoving(tilePtr, all_done)\n"
        "{\n"
        "    __LexV1Call2(__gLexV1St.origTEStopped, self, tilePtr, all_done);\n"
        "}\n"
        "function __gLexV1TEM:RestoreGridState()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origTERestore, self);\n"
        "    pcall(__LexV1PruneAndCountWilds);\n"
        "    __LexV1ArmEncounterSpawn();\n"
        "}\n"
        "function __gLexV1TEM:AwardMiniGameGems()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origTEAward, self);\n"
        "    __LexV1ArmEncounterSpawn();\n"
        "}\n"
        "function __gLexV1TEM:Update()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origTEUpdate, self);\n"
        "    pcall(__LexV1PostTEUpdate);\n"
        "}\n"
        "function __gLexV1TEM:ValidWordSpelled(is_valid, num_tiles, ...)\n"
        "{\n"
        "    if (__gLexV1St.resolving)\n"
        "    {\n"
        "        __LexV1CallValid(__gLexV1St.origTEValid, self, is_valid, num_tiles, arg);\n"
        "        return;\n"
        "    }\n"
        "    local okW, handledW = pcall(__LexV1TryResolveWilds, is_valid, num_tiles, arg);\n"
        "    if (okW && handledW)\n"
        "    {\n"
        "        return;\n"
        "    }\n"
        "    __LexV1CallValid(__gLexV1St.origTEValid, self, is_valid, num_tiles, arg);\n"
        "}\n"
        "function __gLexV1BEM:Setup()\n"
        "{\n"
        "    __gLexV1Wild = {};\n"
        "    __gLexV1St.craftRainbow = false;\n"
        "    __gLexV1St.needRecheck = false;\n"
        "    __gLexV1St.spawnedStage = -1;\n"
        "    __gLexV1St.spawnedHead = -1;\n"
        "    __gLexV1St.spawnedBook = -1;\n"
        "    __gLexV1St.spawnedChap = -1;\n"
        "    __LexV1ArmEncounterSpawn();\n"
        "    pcall(__LexV1EnsureTables);\n"
        "    __LexV1Call0(__gLexV1St.origBESetup, self);\n"
        "}\n"
        "function __gLexV1BEM:SetupCombatants(enemyName, attackerIsPlayer, newPlayer, midBoss, finalBoss)\n"
        "{\n"
        "    __LexV1Call5(__gLexV1St.origBESetupComb, self, enemyName, attackerIsPlayer, newPlayer, midBoss, finalBoss);\n"
        "    pcall(__LexV1EnsureTables);\n"
        "    __LexV1ArmEncounterSpawn();\n"
        "}\n"
        "function __gLexV1BEM:SetupNextStage()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origBENextStage, self);\n"
        "    pcall(__LexV1EnsureTables);\n"
        "    __LexV1ArmEncounterSpawn();\n"
        "}\n"
        "function __gLexV1BEM:InitChapterStart(booknum, continuing_from_checkpoint)\n"
        "{\n"
        "    __LexV1Call2(__gLexV1St.origBEInitChap, self, booknum, continuing_from_checkpoint);\n"
        "    __LexV1ArmEncounterSpawn();\n"
        "}\n"
        "function __gLexV1BEM:IntroDialogComplete()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origBEIntroDone, self);\n"
        "}\n"
        "function __gLexV1BEM:NextEnemyDialogComplete()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origBENextDone, self);\n"
        "}\n"
        "function __gLexV1BEM:SubmitTiles(num_tiles, word)\n"
        "{\n"
        "    pcall(__LexV1PreSubmit, self);\n"
        "    __LexV1Call2(__gLexV1St.origBESubmit, self, num_tiles, word);\n"
        "    pcall(__LexV1PostSubmit, self);\n"
        "}\n"
        "function __gLexV1BEM:CreateBonusTiles(...)\n"
        "{\n"
        "    __LexV1CallArg(__gLexV1St.origBECreateBonus, self, arg);\n"
        "    pcall(__LexV1PostCreateBonus, arg);\n"
        "}\n"
        "function __gLexV1BEM:ScrambleComplete()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origBEScrambleDone, self);\n"
        "    pcall(__LexV1PostScramble);\n"
        "}\n"
        "function __gLexV1BEM:StartRound()\n"
        "{\n"
        "    __LexV1Call0(__gLexV1St.origBEStartRound, self);\n"
        "    pcall(__LexV1PostStartRound, self);\n"
        "}\n"
        "function __LexV1AttachTile(tbl)\n"
        "{\n"
        '    if (tbl == nil || tbl["Draw"] == __gLexV1TileM["Draw"])\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    __LexV1EnsureTables();\n"
        '    __gLexV1St.origTileDraw = tbl["Draw"];\n'
        '    __gLexV1St.origTileSel = tbl["Selected"];\n'
        '    __gLexV1St.origTileSave = tbl["SaveData"];\n'
        '    __gLexV1St.origTileRemImm = tbl["RemoveAttributeImmediately"];\n'
        "    if (__gLexV1St.origTileDraw ~= nil)\n"
        "    {\n"
        '        tbl["Draw"] = __gLexV1TileM["Draw"];\n'
        "    }\n"
        "    if (__gLexV1St.origTileSel ~= nil)\n"
        "    {\n"
        '        tbl["Selected"] = __gLexV1TileM["Selected"];\n'
        "    }\n"
        "    if (__gLexV1St.origTileSave ~= nil)\n"
        "    {\n"
        '        tbl["SaveData"] = __gLexV1TileM["SaveData"];\n'
        "    }\n"
        "    if (__gLexV1St.origTileRemImm ~= nil)\n"
        "    {\n"
        '        tbl["RemoveAttributeImmediately"] = __gLexV1TileM["RemoveAttributeImmediately"];\n'
        "    }\n"
        '    print("[LexVol1Rainbow] Attached to Tile");\n'
        "}\n"
        "function __LexV1AttachTileEngine(tbl)\n"
        "{\n"
        '    if (tbl == nil || tbl["Update"] == __gLexV1TEM["Update"])\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    __LexV1EnsureTables();\n"
        '    __gLexV1St.origTEValid = tbl["ValidWordSpelled"];\n'
        '    __gLexV1St.origTEDesel = tbl["DeselectedAllTiles"];\n'
        '    __gLexV1St.origTEUnreg = tbl["UnregisterTile"];\n'
        '    __gLexV1St.origTEStopped = tbl["TileStoppedMoving"];\n'
        '    __gLexV1St.origTEUpdate = tbl["Update"];\n'
        '    __gLexV1St.origTERestore = tbl["RestoreGridState"];\n'
        '    __gLexV1St.origTEAward = tbl["AwardMiniGameGems"];\n'
        "    if (__gLexV1St.origTEValid ~= nil)\n"
        "    {\n"
        '        tbl["ValidWordSpelled"] = __gLexV1TEM["ValidWordSpelled"];\n'
        "    }\n"
        "    if (__gLexV1St.origTEDesel ~= nil)\n"
        "    {\n"
        '        tbl["DeselectedAllTiles"] = __gLexV1TEM["DeselectedAllTiles"];\n'
        "    }\n"
        "    if (__gLexV1St.origTEUnreg ~= nil)\n"
        "    {\n"
        '        tbl["UnregisterTile"] = __gLexV1TEM["UnregisterTile"];\n'
        "    }\n"
        "    if (__gLexV1St.origTEStopped ~= nil)\n"
        "    {\n"
        '        tbl["TileStoppedMoving"] = __gLexV1TEM["TileStoppedMoving"];\n'
        "    }\n"
        "    if (__gLexV1St.origTEUpdate ~= nil)\n"
        "    {\n"
        '        tbl["Update"] = __gLexV1TEM["Update"];\n'
        "    }\n"
        "    if (__gLexV1St.origTERestore ~= nil)\n"
        "    {\n"
        '        tbl["RestoreGridState"] = __gLexV1TEM["RestoreGridState"];\n'
        "    }\n"
        "    if (__gLexV1St.origTEAward ~= nil)\n"
        "    {\n"
        '        tbl["AwardMiniGameGems"] = __gLexV1TEM["AwardMiniGameGems"];\n'
        "    }\n"
        '    print("[LexVol1Rainbow] Attached to TileEngine");\n'
        "}\n"
        "function __LexV1BEGetAlchemy(selfObj, name)\n"
        "{\n"
        '    if (name == "rainbow")\n'
        "    {\n"
        "        return 4;\n"
        "    }\n"
        "    if (__gLexV1St.origBEGetAlchemy ~= nil)\n"
        "    {\n"
        "        local res = __gLexV1St.origBEGetAlchemy(selfObj, name);\n"
        "        return res;\n"
        "    }\n"
        "    return 4;\n"
        "}\n"
        "function __LexV1AttachBattleEngine(tbl)\n"
        "{\n"
        '    if (tbl == nil || tbl["Setup"] == __gLexV1BEM["Setup"])\n'
        "    {\n"
        "        return;\n"
        "    }\n"
        "    __LexV1EnsureTables();\n"
        '    __gLexV1St.origBESetup = tbl["Setup"];\n'
        '    __gLexV1St.origBESetupComb = tbl["SetupCombatants"];\n'
        '    __gLexV1St.origBENextStage = tbl["SetupNextStage"];\n'
        '    __gLexV1St.origBESubmit = tbl["SubmitTiles"];\n'
        '    __gLexV1St.origBECreateBonus = tbl["CreateBonusTiles"];\n'
        '    __gLexV1St.origBEStartRound = tbl["StartRound"];\n'
        '    __gLexV1St.origBEScrambleDone = tbl["ScrambleComplete"];\n'
        '    __gLexV1St.origBEInitChap = tbl["InitChapterStart"];\n'
        '    __gLexV1St.origBEIntroDone = tbl["IntroDialogComplete"];\n'
        '    __gLexV1St.origBENextDone = tbl["NextEnemyDialogComplete"];\n'
        '    __gLexV1St.origBEGetAlchemy = tbl["GetAlchemyValue"];\n'
        "    if (__gLexV1St.origBESetup ~= nil)\n"
        "    {\n"
        '        tbl["Setup"] = __gLexV1BEM["Setup"];\n'
        "    }\n"
        "    if (__gLexV1St.origBESetupComb ~= nil)\n"
        "    {\n"
        '        tbl["SetupCombatants"] = __gLexV1BEM["SetupCombatants"];\n'
        "    }\n"
        "    if (__gLexV1St.origBENextStage ~= nil)\n"
        "    {\n"
        '        tbl["SetupNextStage"] = __gLexV1BEM["SetupNextStage"];\n'
        "    }\n"
        "    if (__gLexV1St.origBESubmit ~= nil)\n"
        "    {\n"
        '        tbl["SubmitTiles"] = __gLexV1BEM["SubmitTiles"];\n'
        "    }\n"
        "    if (__gLexV1St.origBECreateBonus ~= nil)\n"
        "    {\n"
        '        tbl["CreateBonusTiles"] = __gLexV1BEM["CreateBonusTiles"];\n'
        "    }\n"
        "    if (__gLexV1St.origBEStartRound ~= nil)\n"
        "    {\n"
        '        tbl["StartRound"] = __gLexV1BEM["StartRound"];\n'
        "    }\n"
        "    if (__gLexV1St.origBEScrambleDone ~= nil)\n"
        "    {\n"
        '        tbl["ScrambleComplete"] = __gLexV1BEM["ScrambleComplete"];\n'
        "    }\n"
        "    if (__gLexV1St.origBEInitChap ~= nil)\n"
        "    {\n"
        '        tbl["InitChapterStart"] = __gLexV1BEM["InitChapterStart"];\n'
        "    }\n"
        "    if (__gLexV1St.origBEIntroDone ~= nil)\n"
        "    {\n"
        '        tbl["IntroDialogComplete"] = __gLexV1BEM["IntroDialogComplete"];\n'
        "    }\n"
        "    if (__gLexV1St.origBENextDone ~= nil)\n"
        "    {\n"
        '        tbl["NextEnemyDialogComplete"] = __gLexV1BEM["NextEnemyDialogComplete"];\n'
        "    }\n"
        "    if (__gLexV1St.origBEGetAlchemy ~= nil)\n"
        "    {\n"
        '        tbl["GetAlchemyValue"] = __LexV1BEGetAlchemy;\n'
        "    }\n"
        '    print("[LexVol1Rainbow] Attached to BattleEngine");\n'
        "}\n"
        "function __LexV1RegisterLinkedClass(theClassName, theClass)\n"
        "{\n"
        "    local res = __gLexV1St.origReg(theClassName, theClass);\n"
        '    if (theClassName == "Tile")\n'
        "    {\n"
        "        __LexV1AttachTile(theClass);\n"
        "    }\n"
        '    if (theClassName == "TileEngine")\n'
        "    {\n"
        "        __LexV1AttachTileEngine(theClass);\n"
        "    }\n"
        '    if (theClassName == "BattleEngine")\n'
        "    {\n"
        "        __LexV1AttachBattleEngine(theClass);\n"
        "    }\n"
        "    return res;\n"
        "}\n"
        'if (table.contains(_G, "io") && io ~= nil)\n'
        "{\n"
        '    local probe = io.open("scripts/packs/zz_lex_vol1_rainbow.txt", "rb");\n'
        "    if (probe ~= nil)\n"
        "    {\n"
        "        probe:close();\n"
        "        __gLexV1St.useLiveFile = true;\n"
        "    }\n"
        "}\n"
        "__LexV1EnsureTables();\n"
        'if (table.contains(_G, "Tile") && Tile ~= nil)\n'
        "{\n"
        "    __LexV1AttachTile(Tile);\n"
        "}\n"
        'if (table.contains(_G, "TileEngine") && TileEngine ~= nil)\n'
        "{\n"
        "    __LexV1AttachTileEngine(TileEngine);\n"
        "}\n"
        'if (table.contains(_G, "BattleEngine") && BattleEngine ~= nil)\n'
        "{\n"
        "    __LexV1AttachBattleEngine(BattleEngine);\n"
        "}\n"
        'if (table.contains(_G, "RegisterLinkedClass") && __gLexV1St.origReg == nil)\n'
        "{\n"
        "    __gLexV1St.origReg = RegisterLinkedClass;\n"
        "    RegisterLinkedClass = __LexV1RegisterLinkedClass;\n"
        "}\n"
        'print("[LexVol1Rainbow] Vol. 1 Rainbow wildcard hook active");\n'
    )


def install_vol1_rainbow_hook(vol1_dir: Path, mode: str = "normal") -> dict[str, Any]:
    vol1_dir = Path(vol1_dir)
    eff_mode = _normalize_mode(mode)
    hook_path = vol1_dir / VOL1_HOOK_REL_PATH
    cfg_path = vol1_dir / VOL1_CFG_REL_PATH
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    src = build_vol1_rainbow_hook_source(eff_mode)
    chunk = build_luav_chunk(src, source_name=r"@scripts\packs\zz_lex_vol1_rainbow.lua")
    tmp_path = Path(str(hook_path) + ".tmp")
    tmp_path.write_bytes(chunk)
    os.replace(tmp_path, hook_path)
    tmp_cfg = Path(str(cfg_path) + ".tmp")
    tmp_cfg.write_text(eff_mode, encoding="ascii")
    os.replace(tmp_cfg, cfg_path)
    return get_vol1_rainbow_state(vol1_dir)


def remove_vol1_rainbow_hook(vol1_dir: Path) -> dict[str, Any]:
    vol1_dir = Path(vol1_dir)
    for rel in (VOL1_HOOK_REL_PATH, VOL1_CFG_REL_PATH):
        p = vol1_dir / rel
        if p.is_file():
            p.unlink()
    return get_vol1_rainbow_state(vol1_dir)


def get_vol1_rainbow_state(vol1_dir: Path | None) -> dict[str, Any]:
    if vol1_dir is None:
        return {
            "enabled": False,
            "mode": "normal",
            "hook_path": "",
            "vol1_dir": "",
        }
    hook_path = Path(vol1_dir) / VOL1_HOOK_REL_PATH
    cfg_path = Path(vol1_dir) / VOL1_CFG_REL_PATH
    if not hook_path.is_file():
        return {
            "enabled": False,
            "mode": "normal",
            "hook_path": str(hook_path),
            "vol1_dir": str(vol1_dir),
        }
    mode = "normal"
    try:
        if cfg_path.is_file():
            raw_cfg = cfg_path.read_text(encoding="ascii", errors="ignore").strip().lower()
            if raw_cfg in VALID_SPAWN_MODES:
                mode = raw_cfg
        else:
            raw = hook_path.read_bytes().decode("latin1", errors="ignore")
            m = re.search(r'__LEX_V1_DEFAULT_MODE\s*=\s*"([a-z]+)"', raw)
            if m and m.group(1) in VALID_SPAWN_MODES:
                mode = m.group(1)
    except Exception:
        pass
    return {
        "enabled": True,
        "mode": mode,
        "hook_path": str(hook_path),
        "vol1_dir": str(vol1_dir),
    }
