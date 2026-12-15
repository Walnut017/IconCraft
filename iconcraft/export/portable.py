"""Self-contained single-file portable HTML builder with character unicode-range font subset pruning."""
from __future__ import annotations

import base64
import html as html_mod
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

_STYLE_BLOCK_RE = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.I | re.S)
_SCRIPT_SRC_RE = re.compile(
    r"<script\b([^>]*?)\bsrc\s*=\s*(['\"])([^'\"]+)\2([^>]*)>\s*</script>",
    re.I | re.S,
)
_IMG_SRC_RE = re.compile(
    r"(<img\b[^>]*?\bsrc\s*=\s*)(['\"])([^'\"]+)\2",
    re.I | re.S,
)
_FONT_FACE_RE = re.compile(r"@font-face\s*\{([^}]*)\}", re.I | re.S)
_URL_CSS_RE = re.compile(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)", re.I)


def _extract_visible_codepoints(doc_html: str) -> set[int]:
    """Collect distinct Unicode codepoints visible in document text."""
    stripped = re.sub(r"<style\b[^>]*>.*?</style>", " ", doc_html, flags=re.I | re.S)
    stripped = re.sub(r"<script\b[^>]*>.*?</script>", " ", stripped, flags=re.I | re.S)
    stripped = re.sub(r"<!--.*?-->", " ", stripped, flags=re.S)
    stripped = re.sub(r"<[^>]+>", " ", stripped)
    text = html_mod.unescape(stripped)
    cps = {ord(ch) for ch in text if not ch.isspace()}
    # Ensure basic ASCII printable range stays intact when any ASCII char is used
    if any(0x20 <= cp <= 0x7E for cp in cps) or not cps:
        cps.update(range(0x20, 0x7F))
    cps.update((0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026, 0x3001, 0x3002, 0xFF0C))
    return cps


def _parse_unicode_range(expr: str) -> list[tuple[int, int]]:
    """Parse a CSS unicode-range string like 'U+4E00-9FFF, U+30??' into (lo, hi) pairs."""
    ranges: list[tuple[int, int]] = []
    for raw in expr.split(","):
        tok = raw.strip().upper()
        if not tok:
            continue
        if tok.startswith("U+"):
            tok = tok[2:]
        if "-" in tok:
            lo_s, hi_s = tok.split("-", 1)
            try:
                ranges.append((int(lo_s, 16), int(hi_s, 16)))
            except ValueError:
                continue
        elif "?" in tok:
            try:
                lo = int(tok.replace("?", "0"), 16)
                hi = int(tok.replace("?", "F"), 16)
                ranges.append((lo, hi))
            except ValueError:
                continue
        else:
            try:
                cp = int(tok, 16)
                ranges.append((cp, cp))
            except ValueError:
                continue
    return ranges


def _ranges_hit_codepoints(ranges: list[tuple[int, int]], cps: set[int]) -> bool:
    if not ranges:
        return True
    for cp in cps:
        for lo, hi in ranges:
            if lo <= cp <= hi:
                return True
    return False


def _resolve_local_path(uri_or_path: str, base_dir: Path | None) -> Path | None:
    s = uri_or_path.strip()
    if not s or s.startswith(("data:", "http://", "https://", "blob:")):
        return None
    if s.startswith("file://"):
        parsed = urlparse(s)
        raw_path = unquote(parsed.path)
        p = Path(raw_path)
        return p if p.is_file() else None
    p = Path(s)
    if p.is_file():
        return p
    if base_dir is not None:
        cand = (base_dir / s).resolve()
        if cand.is_file():
            return cand
    return None


def _inline_css_assets(
    css_text: str,
    *,
    used_cps: set[int],
    base_dir: Path | None,
    prune_fonts: bool,
) -> str:
    """Prune unused @font-face unicode-range blocks and Base64-inline local font/asset URLs."""
    out_chunks: list[str] = []
    last = 0
    for m in _FONT_FACE_RE.finditer(css_text):
        out_chunks.append(css_text[last : m.start()])
        last = m.end()
        body = m.group(1)

        if prune_fonts:
            ur_m = re.search(r"unicode-range\s*:\s*([^;}]+)", body, re.I)
            if ur_m:
                ranges = _parse_unicode_range(ur_m.group(1))
                if ranges and not _ranges_hit_codepoints(ranges, used_cps):
                    # Prune unused slice completely
                    continue

        def _sub_url(um: re.Match[str]) -> str:
            raw_url = um.group(2)
            local = _resolve_local_path(raw_url, base_dir)
            if local is None:
                return um.group(0)
            b64 = base64.b64encode(local.read_bytes()).decode("ascii")
            mime = "font/woff2" if local.suffix.lower() == ".woff2" else (
                mimetypes.guess_type(local.name)[0] or "application/octet-stream"
            )
            return f"url('data:{mime};base64,{b64}')"

        new_body = _URL_CSS_RE.sub(_sub_url, body)
        out_chunks.append("@font-face {" + new_body + "}")

    out_chunks.append(css_text[last:])
    joined = "".join(out_chunks)

    # Also inline any non-@font-face local url(...) inside styles (e.g. svg/png background images)
    def _sub_remaining_url(um: re.Match[str]) -> str:
        raw_url = um.group(2)
        if raw_url.startswith("data:"):
            return um.group(0)
        local = _resolve_local_path(raw_url, base_dir)
        if local is None:
            return um.group(0)
        b64 = base64.b64encode(local.read_bytes()).decode("ascii")
        mime = mimetypes.guess_type(local.name)[0] or "application/octet-stream"
        return f"url('data:{mime};base64,{b64}')"

    joined = _URL_CSS_RE.sub(_sub_remaining_url, joined)
    return re.sub(r"\n{3,}", "\n\n", joined)


def build_portable_html(
    html: str,
    *,
    base_dir: Path | None = None,
    prune_fonts: bool = True,
) -> str:
    """Convert a local IconCraft HTML file/string into a zero-dependency portable single-file HTML.

    - Keeps only @font-face slices overlapping visible Unicode codepoints (when `prune_fonts=True`)
    - Base64-inlines WOFF2 fonts, local images, and local vendor scripts into data: URIs / inline JS
    - Eliminates all `file://` references so the output opens identically on any device offline
    """
    used_cps = _extract_visible_codepoints(html)

    def _replace_style(m: re.Match[str]) -> str:
        open_tag, css_body, close_tag = m.group(1), m.group(2), m.group(3)
        inlined = _inline_css_assets(
            css_body,
            used_cps=used_cps,
            base_dir=base_dir,
            prune_fonts=prune_fonts,
        )
        return f"{open_tag}{inlined}{close_tag}"

    out = _STYLE_BLOCK_RE.sub(_replace_style, html)

    def _replace_script(m: re.Match[str]) -> str:
        attrs_before, raw_src, attrs_after = m.group(1), m.group(3), m.group(4)
        local = _resolve_local_path(raw_src, base_dir)
        if local is None:
            return m.group(0)
        js_code = local.read_text(encoding="utf8").replace("</script>", "<\\/script>")
        merged_attrs = f"{attrs_before} {attrs_after}".strip()
        attr_str = f" {merged_attrs}" if merged_attrs else ""
        return f"<script{attr_str} data-ic-inlined-src=\"{html_mod.escape(local.name, quote=True)}\">\n{js_code}\n</script>"

    out = _SCRIPT_SRC_RE.sub(_replace_script, out)

    def _replace_img(m: re.Match[str]) -> str:
        prefix, quote, raw_src = m.group(1), m.group(2), m.group(3)
        local = _resolve_local_path(raw_src, base_dir)
        if local is None:
            return m.group(0)
        b64 = base64.b64encode(local.read_bytes()).decode("ascii")
        mime = mimetypes.guess_type(local.name)[0] or "image/png"
        return f"{prefix}{quote}data:{mime};base64,{b64}{quote}"

    out = _IMG_SRC_RE.sub(_replace_img, out)
    return out


__all__ = ["build_portable_html"]
