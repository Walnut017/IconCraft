"""Zero-network deterministic Markdown / JSON / text outline parser with prompt-leak isolation."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any

_META_LINE_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(audience|tone|prompt|system[\s_-]*prompt|instructions|受众|语气|指令|提示词|风格提示)\s*[:：]\s*(.+?)\s*$",
    re.I,
)
_PROMPT_INJECT_RE = re.compile(r"(?i)(?:ignore\s+previous\s+(?:prompt|instructions)|disregard\s+above\s+instructions)")
_NOTES_COMMENT_RE = re.compile(r"<!--\s*(?:notes?|speaker[_\s-]*notes?)\s*:\s*(.*?)\s*-->", re.I | re.S)
_NOTES_LINE_RE = re.compile(r"^\s*(?:>\s*)?(?:notes?|speaker[_\s-]*notes?|备注|讲稿|演讲备注)\s*[:：]\s*(.+?)\s*$", re.I)
_FENCE_RE = re.compile(r"```([a-zA-Z0-9_-]*)\s*\n(.*?)```", re.S)
_KPI_TAG_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:KPI|指标)\s*[:：]\s*([^=＝:：]+?)\s*[=＝:：]\s*([^（(]+?)(?:\s*[（(]([^)）]+)[)）])?\s*$",
    re.I,
)
_KPI_BOLD_RE = re.compile(
    r"^\s*[-*]\s*\*\*([^*]+?)\*\*\s*[:：]\s*([+\-<>≥≤≈~]?\s*\d[\d.,]*\s*(?:%|ms|s|pt|px|倍|万|亿|k|K|M|B|项|个|条|页|分|x|X)?)\s*(?:[（(]([^)）]+)[)）])?\s*$"
)
_NUMBERED_RE = re.compile(r"^\s*(\d+)[.)、]\s*(.+?)\s*$")
_MILESTONE_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:(Q[1-4]\s*\d{0,4}|\d{4}\s*年?\s*Q[1-4]|\d{4}-\d{2}|阶段[一二三四五六七八九十\d]+|M\d+|Phase\s*\d+)\s*[:：—\-]\s*)(.+?)\s*$",
    re.I,
)
_BULLET_RE = re.compile(r"^\s*[-*+•]\s+(.+?)\s*$")
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
_QUOTE_RE = re.compile(r"^\s*>\s*(.+?)\s*$")
_ATTR_RE = re.compile(r"^\s*(?:——|—|--)\s*(.+?)\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")
_COMPARE_SPLIT_RE = re.compile(r"\s+(?:vs\.?|VS\.?|对比|相比)\s+")
_KEY_VALUE_SPLIT_RE = re.compile(r"^([^:：]{1,22})[:：]\s*(.+)$")


@dataclass
class ParsedSection:
    title: str = ""
    eyebrow: str = ""
    subtitle: str = ""
    bullets: list[str] = field(default_factory=list)
    numbered_items: list[tuple[str, str, str]] = field(default_factory=list)  # (step, title, body)
    paragraphs: list[str] = field(default_factory=list)
    kpis: list[dict[str, str]] = field(default_factory=list)
    table: dict[str, Any] | None = None
    mermaid: str | None = None
    chart: dict[str, Any] | None = None
    quote: str | None = None
    attribution: str | None = None
    compare_pairs: list[dict[str, str]] = field(default_factory=list)
    milestones: list[dict[str, str]] = field(default_factory=list)
    speaker_notes: str = ""
    raw_text: str = ""

    def has_body(self) -> bool:
        return bool(
            self.bullets or self.numbered_items or self.paragraphs or self.kpis
            or self.table or self.mermaid or self.chart or self.quote
            or self.compare_pairs or self.milestones
        )


@dataclass
class ParsedDocument:
    title: str
    subtitle: str = ""
    eyebrow: str = ""
    sections: list[ParsedSection] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    source_kind: str = "markdown"


def strip_prompt_metadata(lines: list[str]) -> tuple[list[str], dict[str, Any]]:
    """Physically isolate prompt/audience/tone directives from visible content lines."""
    clean: list[str] = []
    meta: dict[str, Any] = {}
    for ln in lines:
        m = _META_LINE_RE.match(ln)
        if m:
            raw_k = m.group(1).strip().lower()
            val = m.group(2).strip()
            key_map = {
                "受众": "audience",
                "语气": "tone",
                "指令": "instructions",
                "提示词": "prompt",
                "风格提示": "tone",
                "system prompt": "system_prompt",
                "system-prompt": "system_prompt",
                "system_prompt": "system_prompt",
            }
            norm_k = key_map.get(raw_k, raw_k)
            meta[norm_k] = val
            continue
        if _PROMPT_INJECT_RE.search(ln):
            meta.setdefault("filtered_directives", []).append(ln.strip())
            continue
        clean.append(ln)
    return clean, meta


def _split_kv(text: str) -> tuple[str, str]:
    clean = re.sub(r"\*\*(.+?)\*\*", r"\1", text.strip())
    m = _KEY_VALUE_SPLIT_RE.match(clean)
    if m and len(m.group(1).strip()) <= 20:
        return m.group(1).strip(), m.group(2).strip()
    return "", clean


def _parse_table(lines: list[str], start: int) -> tuple[dict[str, Any] | None, int]:
    if start + 1 >= len(lines):
        return None, start
    if "|" not in lines[start] or not _TABLE_SEP_RE.match(lines[start + 1]):
        return None, start

    def _cells(row_line: str) -> list[str]:
        stripped = row_line.strip()
        if stripped.startswith("|"):
            stripped = stripped[1:]
        if stripped.endswith("|"):
            stripped = stripped[:-1]
        return [c.strip() for c in stripped.split("|")]

    headers = _cells(lines[start])
    rows: list[list[str]] = []
    idx = start + 2
    while idx < len(lines) and "|" in lines[idx] and lines[idx].strip():
        rows.append(_cells(lines[idx]))
        idx += 1
    return {"headers": headers, "rows": rows}, idx


def _parse_section_block(raw_block: str, *, default_title: str = "") -> tuple[ParsedSection, dict[str, Any]]:
    sec = ParsedSection(title=default_title, raw_text=raw_block)
    block = raw_block

    # 1. Extract HTML comment speaker notes first
    notes_parts: list[str] = []
    for nm in _NOTES_COMMENT_RE.finditer(block):
        notes_parts.append(nm.group(1).strip())
    block = _NOTES_COMMENT_RE.sub("", block)

    # 2. Extract fenced code blocks (mermaid / chart)
    placeholders: dict[str, tuple[str, str]] = {}

    def _repl_fence(match: re.Match[str]) -> str:
        lang = match.group(1).strip().lower()
        body = match.group(2).strip()
        key = f"__IC_FENCE_{len(placeholders)}__"
        placeholders[key] = (lang, body)
        return f"\n{key}\n"

    block = _FENCE_RE.sub(_repl_fence, block)
    raw_lines = block.splitlines()
    lines, meta = strip_prompt_metadata(raw_lines)

    idx = 0
    quote_buf: list[str] = []
    while idx < len(lines):
        ln = lines[idx]
        s = ln.strip()
        if not s:
            idx += 1
            continue

        if s in placeholders:
            lang, body = placeholders[s]
            if lang == "mermaid":
                sec.mermaid = body
            elif lang == "chart":
                try:
                    cobj = json.loads(body)
                    if isinstance(cobj, dict):
                        sec.chart = cobj
                except json.JSONDecodeError:
                    sec.paragraphs.append(body)
            else:
                sec.paragraphs.append(body)
            idx += 1
            continue

        nm = _NOTES_LINE_RE.match(s)
        if nm:
            notes_parts.append(nm.group(1).strip())
            idx += 1
            continue

        hm = _HEADING_RE.match(s)
        if hm:
            lvl = len(hm.group(1))
            htxt = hm.group(2).strip()
            if not sec.title:
                sec.title = htxt
            elif lvl >= 2 and not sec.subtitle and not sec.has_body():
                sec.subtitle = htxt
            else:
                sec.paragraphs.append(htxt)
            idx += 1
            continue

        tbl, next_idx = _parse_table(lines, idx)
        if tbl is not None:
            sec.table = tbl
            idx = next_idx
            continue

        km = _KPI_TAG_RE.match(s)
        if km:
            sec.kpis.append({
                "label": km.group(1).strip(),
                "value": km.group(2).strip(),
                "delta": (km.group(3) or "").strip(),
            })
            idx += 1
            continue

        kbm = _KPI_BOLD_RE.match(s)
        if kbm:
            sec.kpis.append({
                "label": kbm.group(1).strip(),
                "value": kbm.group(2).strip(),
                "delta": (kbm.group(3) or "").strip(),
            })
            idx += 1
            continue

        mm = _MILESTONE_RE.match(s)
        if mm:
            label = mm.group(1).strip()
            rest = mm.group(2).strip()
            mt, mb = _split_kv(rest)
            sec.milestones.append({"date": label, "title": mt or rest, "body": mb if mt else ""})
            idx += 1
            continue

        num_m = _NUMBERED_RE.match(s)
        if num_m:
            step = f"{int(num_m.group(1)):02d}"
            rest = num_m.group(2).strip()
            nt, nb = _split_kv(rest)
            sec.numbered_items.append((step, nt or rest, nb if nt else ""))
            idx += 1
            continue

        qm = _QUOTE_RE.match(s)
        if qm:
            qtxt = qm.group(1).strip()
            am = _ATTR_RE.match(qtxt)
            if am and (quote_buf or sec.quote):
                sec.attribution = am.group(1).strip()
            else:
                quote_buf.append(qtxt)
            idx += 1
            continue

        if quote_buf and _ATTR_RE.match(s):
            sec.attribution = _ATTR_RE.match(s).group(1).strip()  # type: ignore[union-attr]
            idx += 1
            continue

        bm = _BULLET_RE.match(s)
        if bm:
            sec.bullets.append(bm.group(1).strip())
            idx += 1
            continue

        sec.paragraphs.append(s)
        idx += 1

    if quote_buf:
        sec.quote = " ".join(quote_buf)

    # Detect A vs B comparison cue from title (only if no table/mermaid/kpi already dominates)
    if sec.title and _COMPARE_SPLIT_RE.search(sec.title) and len(sec.bullets) >= 2 and not sec.table:
        parts = _COMPARE_SPLIT_RE.split(sec.title, maxsplit=1)
        mid = len(sec.bullets) // 2
        sec.compare_pairs = [
            {"title": parts[0].strip(), "bullets": list(sec.bullets[:mid])},  # type: ignore[dict-item]
            {"title": parts[1].strip(), "bullets": list(sec.bullets[mid:])},  # type: ignore[dict-item]
        ]

    sec.speaker_notes = "\n".join(p for p in notes_parts if p).strip()
    return sec, meta


def _parse_markdown(text: str) -> ParsedDocument:
    src = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    all_meta: dict[str, Any] = {}

    # Check if explicit slide dividers (---) are present outside fenced blocks
    def _has_slide_dividers(t: str) -> bool:
        in_fence = False
        for ln in t.splitlines():
            st = ln.strip()
            if st.startswith("```"):
                in_fence = not in_fence
            elif not in_fence and re.fullmatch(r"-{3,}", st):
                return True
        return False

    chunks: list[str] = []
    if _has_slide_dividers(src):
        cur: list[str] = []
        in_fence = False
        for ln in src.splitlines():
            st = ln.strip()
            if st.startswith("```"):
                in_fence = not in_fence
                cur.append(ln)
            elif not in_fence and re.fullmatch(r"-{3,}", st):
                joined = "\n".join(cur).strip()
                if joined:
                    chunks.append(joined)
                cur = []
            else:
                cur.append(ln)
        tail = "\n".join(cur).strip()
        if tail:
            chunks.append(tail)
    else:
        # Split on # / ## headings outside fences
        cur = []
        in_fence = False
        for ln in src.splitlines():
            st = ln.strip()
            if st.startswith("```"):
                in_fence = not in_fence
                cur.append(ln)
            elif not in_fence and re.match(r"^#{1,2}\s+", st) and cur:
                joined = "\n".join(cur).strip()
                if joined:
                    chunks.append(joined)
                cur = [ln]
            else:
                cur.append(ln)
        tail = "\n".join(cur).strip()
        if tail:
            chunks.append(tail)

    sections: list[ParsedSection] = []
    for ch in chunks:
        sec, meta = _parse_section_block(ch)
        all_meta.update(meta)
        if sec.title or sec.has_body() or sec.speaker_notes:
            sections.append(sec)

    if not sections:
        sections.append(ParsedSection(title="IconCraft 演示文稿"))

    doc_title = sections[0].title or "IconCraft 演示文稿"
    doc_sub = sections[0].subtitle or ""
    doc_eye = sections[0].eyebrow or ""
    return ParsedDocument(
        title=doc_title,
        subtitle=doc_sub,
        eyebrow=doc_eye,
        sections=sections,
        metadata=all_meta,
        source_kind="markdown",
    )


def parse_outline(source: str | dict[str, Any] | Path) -> ParsedDocument:
    """Parse Markdown, JSON outline/spec, plain text, or file Path into ParsedDocument."""
    if isinstance(source, Path):
        raw = source.read_text(encoding="utf8")
        if source.suffix.lower() == ".json":
            return parse_outline(json.loads(raw))
        return _parse_markdown(raw)

    if isinstance(source, dict):
        meta = dict(source.get("metadata") or {})
        for k in ("audience", "tone", "prompt", "instructions"):
            if k in source and k not in meta:
                meta[k] = source[k]
        sections: list[ParsedSection] = []
        for s in (source.get("sections") or source.get("slides") or source.get("pages") or ()):
            if not isinstance(s, dict):
                continue
            hdr = s.get("header") if isinstance(s.get("header"), dict) else {}
            sec = ParsedSection(
                title=str(s.get("title") or hdr.get("title") or ""),
                eyebrow=str(s.get("eyebrow") or hdr.get("eyebrow") or ""),
                subtitle=str(s.get("subtitle") or hdr.get("subtitle") or ""),
                bullets=[str(b) for b in (s.get("bullets") or ())],
                paragraphs=[str(p) for p in (s.get("paragraphs") or ())],
                kpis=[dict(k) for k in (s.get("kpis") or ()) if isinstance(k, dict)],
                table=dict(s["table"]) if isinstance(s.get("table"), dict) else None,
                mermaid=str(s["mermaid"]) if s.get("mermaid") else None,
                chart=dict(s["chart"]) if isinstance(s.get("chart"), dict) else None,
                quote=str(s["quote"]) if s.get("quote") else None,
                attribution=str(s["attribution"]) if s.get("attribution") else None,
                speaker_notes=str(s.get("speaker_notes") or s.get("notes") or ""),
            )
            sections.append(sec)
        if not sections:
            sections.append(ParsedSection(title=str(source.get("title") or "IconCraft")))
        return ParsedDocument(
            title=str(source.get("title") or sections[0].title or "IconCraft"),
            subtitle=str(source.get("subtitle") or ""),
            eyebrow=str(source.get("eyebrow") or ""),
            sections=sections,
            metadata=meta,
            source_kind="dict",
        )

    text = str(source or "").strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return parse_outline(obj)
        except json.JSONDecodeError:
            pass
    return _parse_markdown(text)


__all__ = [
    "ParsedDocument",
    "ParsedSection",
    "parse_outline",
    "strip_prompt_metadata",
]
