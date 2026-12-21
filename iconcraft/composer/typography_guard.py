"""Chinese typography micro-mechanics, orphan/kinshoku guards, and FontVault OOXML helpers."""
from __future__ import annotations

from functools import lru_cache
import re

from ..fonts import get_vault

CJK_LINE_START_FORBIDDEN: str = "，。、；：！？》）】」』·…—～.,;:!?)]}"
CJK_LINE_END_FORBIDDEN: str = "《（【「『([{"

_CJK_CHAR_RE = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\u3000-\u303f\uff00-\uffef]")
_ASCII_NONWS_RE = re.compile(r"[\x21-\x7e]")

_CATEGORY_EA_FALLBACK: dict[str, str] = {
    "gov-official": "FangSong",
    "kai-regular": "STKaiti",
    "serif-editorial": "SimSun",
    "weibei-monument": "STXingkai",
    "calligraphy-brush": "STXingkai",
    "handwritten-sketch": "Microsoft YaHei",
    "art-poster": "Microsoft YaHei",
    "sans-modern": "Microsoft YaHei",
    "mono-data": "Microsoft YaHei",
}

_CATEGORY_LATIN_FALLBACK: dict[str, str] = {
    "mono-data": "Consolas",
    "serif-editorial": "Georgia",
    "gov-official": "Times New Roman",
    "kai-regular": "Georgia",
    "weibei-monument": "Georgia",
    "calligraphy-brush": "Georgia",
    "handwritten-sketch": "Segoe UI",
    "art-poster": "Arial",
    "sans-modern": "Arial",
}

_PREFERRED_BREAK_AFTER = frozenset("，。、；：！？—·/｜| ")
_PREFERRED_BREAK_BEFORE = frozenset("与和及或并从到在对于把将被以按")


def has_cjk(text: str) -> bool:
    """Return True if text contains CJK ideographs or fullwidth punctuation."""
    return bool(_CJK_CHAR_RE.search(str(text or "")))


def count_cjk_weighted_chars(text: str) -> float:
    """Estimate visual CJK character units (CJK=1.0, ASCII=0.55, whitespace=0.25)."""
    total = 0.0
    for ch in str(text or ""):
        if ch.isspace():
            total += 0.25
        elif _CJK_CHAR_RE.match(ch):
            total += 1.0
        elif _ASCII_NONWS_RE.match(ch):
            total += 0.55
        else:
            total += 0.75
    return round(total, 2)


def _char_unit(ch: str) -> float:
    if ch.isspace():
        return 0.25
    if _CJK_CHAR_RE.match(ch):
        return 1.0
    return 0.55


def _balance_single_line(raw: str, max_units: float) -> list[str]:
    total = count_cjk_weighted_chars(raw)
    if total <= max_units or len(raw) <= 6:
        return [raw]

    target = total / 2.0
    best_idx: int | None = None
    best_score = float("inf")

    acc = 0.0
    for idx in range(1, len(raw)):
        acc += _char_unit(raw[idx - 1])
        ch_prev = raw[idx - 1]
        ch_next = raw[idx]

        # Enforce kinshoku (never start line 2 with closing punct or end line 1 with opening punct)
        if ch_next in CJK_LINE_START_FORBIDDEN or ch_prev in CJK_LINE_END_FORBIDDEN:
            continue

        left_units = acc
        right_units = total - acc
        # Avoid 1-2 CJK char orphans on either side
        if left_units < 3.0 or right_units < 3.0:
            continue

        score = abs(left_units - target)
        if ch_prev in _PREFERRED_BREAK_AFTER:
            score -= 2.2
        elif ch_next in _PREFERRED_BREAK_BEFORE:
            score -= 0.8
        # Slight preference for top line >= bottom line (pyramid balance)
        if right_units > left_units + 2.0:
            score += 0.6

        if score < best_score:
            best_score = score
            best_idx = idx

    if best_idx is None:
        return [raw]
    left = raw[:best_idx].rstrip()
    right = raw[best_idx:].lstrip()
    if not left or not right:
        return [raw]
    return [left, right]


def balance_zh_headline(text: str, max_units: float = 16.0) -> list[str]:
    """Split a long Chinese headline into balanced lines avoiding orphans and kinshoku violations.

    Explicit newline breaks in ``text`` are always preserved; each explicit line is
    auto-balanced only when its weighted width exceeds ``max_units``.
    """
    src = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not src:
        return []
    if "\n" in src:
        out: list[str] = []
        for ln in src.splitlines():
            clean = re.sub(r"[ \t]+", " ", ln).strip()
            if clean:
                out.extend(_balance_single_line(clean, max_units))
        return out
    raw = re.sub(r"\s+", " ", src)
    return _balance_single_line(raw, max_units)


@lru_cache(maxsize=1)
def get_single_weight_font_ids() -> frozenset[str]:
    """Return FontVault IDs that carry only a single non-variable weight (faux-bold hazard)."""
    vault = get_vault()
    single: set[str] = set()
    for fid, meta in vault.fonts.items():
        weights = meta.get("weights", [])
        if not bool(meta.get("variable", False)) and len(weights) <= 1:
            single.add(fid)
    return frozenset(single)


def _extract_primary_family(font_ref: str) -> str:
    first = str(font_ref or "").split(",")[0].strip().strip("'\"")
    return first


def _lookup_font_meta(font_ref: str) -> dict | None:
    if not font_ref:
        return None
    vault = get_vault()
    for raw_part in str(font_ref).split(","):
        part = raw_part.strip().strip("'\"")
        low = part.lower()
        if part in vault.fonts:
            return vault.fonts[part]
        if low.startswith("ic-"):
            fid = low[3:]
            if fid in vault.fonts:
                return vault.fonts[fid]
        for meta in vault.fonts.values():
            if meta.get("css_family", "").lower() == low:
                return meta
    return None


def is_single_weight_font(font_ref: str) -> bool:
    """Return True if the resolved primary font in a CSS font-family stack is single-weight."""
    meta = _lookup_font_meta(font_ref)
    if meta is None:
        low = _extract_primary_family(font_ref).lower()
        return low in ("impact", "simhei", "fangsong", "stkaiti", "kaiti")
    return meta["id"] in get_single_weight_font_ids()


def ooxml_ea_fallback(font_ref: str) -> str:
    """Map a FontVault ID, IC-* CSS family, or stack to a widely available East Asian PPTX font."""
    meta = _lookup_font_meta(font_ref)
    if meta is not None:
        cat = str(meta.get("category", "sans-modern"))
        return _CATEGORY_EA_FALLBACK.get(cat, "Microsoft YaHei")
    low = str(font_ref or "").lower()
    if any(k in low for k in ("fangsong", "仿宋")):
        return "FangSong"
    if any(k in low for k in ("kaiti", "stkaiti", "wenkai", "楷")):
        return "STKaiti"
    if any(k in low for k in ("weibei", "bangshu", "xinwei", "xingshu", "mashanzheng", "魏碑", "榜书", "行书", "毛笔")):
        return "STXingkai"
    if any(k in low for k in ("simsun", "songti", "serif", "mincho", "hwmct", "宋", "明朝")):
        return "SimSun"
    return "Microsoft YaHei"


def ooxml_latin_fallback(font_ref: str) -> str:
    """Map a FontVault ID, IC-* CSS family, or stack to a clean Latin OOXML typeface."""
    meta = _lookup_font_meta(font_ref)
    if meta is not None:
        cat = str(meta.get("category", "sans-modern"))
        return _CATEGORY_LATIN_FALLBACK.get(cat, "Arial")
    first = _extract_primary_family(font_ref)
    low = first.lower()
    if any(k in low for k in ("mono", "consolas", "menlo", "courier", "jetbrains")):
        return "Consolas"
    if any(k in low for k in ("georgia", "newsreader", "times", "serif")):
        return "Georgia"
    if first and not low.startswith("ic-") and low not in ("sans-serif", "serif", "monospace", "system-ui"):
        return first
    return "Arial"


__all__ = [
    "CJK_LINE_END_FORBIDDEN",
    "CJK_LINE_START_FORBIDDEN",
    "balance_zh_headline",
    "count_cjk_weighted_chars",
    "get_single_weight_font_ids",
    "has_cjk",
    "is_single_weight_font",
    "ooxml_ea_fallback",
    "ooxml_latin_fallback",
]
