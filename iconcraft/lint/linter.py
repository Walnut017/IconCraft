"""Static & optional headless Chromium Agent-First Design Linter for IconCraft v3.0."""
from __future__ import annotations

from importlib.util import find_spec
from pathlib import Path
import re
from typing import Any

from iconcraft.fonts.vault import get_vault
from iconcraft.tokens.color import contrast_ratio, srgb_to_hex
from iconcraft.tokens.system import RECIPES, get_theme

from .rules import LINT_RULES, LintIssue, LintReport

_SAFE_XMLNS = (
    "http://www.w3.org/2000/svg",
    "http://www.w3.org/1999/xlink",
    "http://www.w3.org/1999/xhtml",
    "http://www.w3.org/XML/1998/namespace",
)

_CDN_HOSTS = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdn.jsdelivr.net",
    "unpkg.com",
    "cdnjs.cloudflare.com",
    "use.fontawesome.com",
    "at.alicdn.com",
)

_PROVENANCE_TOKENS = (
    "data-ic-asset",
    "data-ic-shape",
    "data-ic-primitive",
    "data-ic-icon",
    "data-ic-diagram",
    "data-ic-xarrows-layer",
    "data-ic-vendor",
)

_ATTR_URL_RE = re.compile(
    r"""(?i)\b(?:src|href|poster|data|action|xlink:href)\s*=\s*(["'])\s*(https?://[^"']+)\1"""
)
_CSS_URL_RE = re.compile(
    r"""(?i)(?:url\(\s*["']?\s*(https?://[^)"']+)|@import\s+["']\s*(https?://[^"']+))"""
)
_CDN_HOST_RE = re.compile(
    r"""(?i)(?:url\(|@import|src\s*=|href\s*=)[^;\n>]{0,200}?\b(""" + "|".join(re.escape(h) for h in _CDN_HOSTS) + r""")\b"""
)
_SVG_BLOCK_RE = re.compile(r"""(?is)<svg\b([^>]*)>(.*?)</svg>""")
_SVG_SHAPES_RE = re.compile(r"""(?i)<\s*(?:path|polygon|polyline|circle|ellipse|rect|line)\b""")
_LINEAR_GRAD_RE = re.compile(r"""(?is)<linearGradient\b([^>]*)>""")
_UNSAFE_SVG_TAG_RE = re.compile(r"""(?i)<\s*(?:script|foreignObject)\b""")
_INLINE_ON_HANDLER_RE = re.compile(r"""(?i)\bon[a-z]{2,}\s*=""")

_LOCKED_STYLE_RE = re.compile(
    r"""(?is)<style\b[^>]*\bdata-ic-(?:bundle|components)\b[^>]*>.*?</style>"""
)
_ALL_STYLE_RE = re.compile(r"""(?is)<style\b([^>]*)>(.*?)</style>""")
_SCRIPT_BLOCK_RE = re.compile(r"""(?is)<script\b[^>]*>.*?</script>""")
_INLINE_STYLE_ATTR_RE = re.compile(r"""(?is)\bstyle\s*=\s*(["'])(.*?)\1""")
_CSS_BLOCK_RE = re.compile(r"""([^{}]+?)\{([^{}]*)\}""")
_HEX_RE = re.compile(r"""#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b""")
_ROOT_CSS_RE = re.compile(r"""(?is):root\s*\{[^}]*\}""")

_FONT_DOUBLE_QUOTE_RE = re.compile(r"""(?i)<[^>]*\bstyle\s*=\s*"font-family\s*:\s*"|<[^>]*\bstyle\s*=\s*"[^"]*font-family\s*:[^"]*"[A-Za-z0-9_-]""")
_IC_FONT_RE = re.compile(r"""\b(IC-[a-z0-9][a-z0-9-]*)\b""")
_ZINDEX_RE = re.compile(r"""(?i)\bz-index\s*:\s*(-?\d+)""")
_FIXED_WIDTH_RE = re.compile(r"""(?i)(?:^|[;\s])width\s*:\s*(\d+(?:\.\d+)?)px\b""")
_MAX_WIDTH_RE = re.compile(r"""(?i)\bmax-width\s*:""")

_FG_HEX_RE = re.compile(r"""(?i)(?:^|[;\s])color\s*:\s*(#[0-9a-fA-F]{3,6})\b""")
_BG_HEX_RE = re.compile(r"""(?i)(?:^|[;\s])background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})\b""")
_FSIZE_PX_RE = re.compile(r"""(?i)\bfont-size\s*:\s*(\d+(?:\.\d+)?)px""")
_FWEIGHT_RE = re.compile(r"""(?i)\bfont-weight\s*:\s*(bold|\d+)""")


def _line_at(text: str, offset: int) -> int:
    return text.count("\n", 0, max(0, offset)) + 1


def _make_issue(rule_id: str, filename: str, line: int, message: str, suggestion: str | None = None) -> LintIssue:
    meta = LINT_RULES[rule_id]
    return LintIssue(
        rule=rule_id,
        severity=meta.severity,
        file=filename,
        line=line,
        message=message,
        suggestion=suggestion or meta.suggestion,
    )


def _strip_preserving_lines(text: str, pattern: re.Pattern[str]) -> str:
    return pattern.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _is_safe_xmlns(url: str) -> bool:
    return any(url.startswith(ns) for ns in _SAFE_XMLNS)


def _registered_ic_fonts() -> set[str]:
    vault = get_vault()
    return {meta["css_family"] for meta in vault.fonts.values()}


def _check_contrast_block(decl_text: str, filename: str, line: int, issues: list[LintIssue]) -> None:
    fg_m = _FG_HEX_RE.search(decl_text)
    bg_m = _BG_HEX_RE.search(decl_text)
    if not (fg_m and bg_m):
        return
    fg = fg_m.group(1)
    bg = bg_m.group(1)
    if len(fg) not in (4, 7) or len(bg) not in (4, 7):
        return
    try:
        ratio = contrast_ratio(fg, bg)
    except ValueError:
        return

    is_large = False
    fsize = _FSIZE_PX_RE.search(decl_text)
    fweight = _FWEIGHT_RE.search(decl_text)
    if fsize and float(fsize.group(1)) >= 18.0:
        is_large = True
    if fweight:
        w = fweight.group(1).lower()
        if w == "bold" or (w.isdigit() and int(w) >= 700 and fsize and float(fsize.group(1)) >= 14.0):
            is_large = True
    threshold = 3.0 if is_large else 4.5
    if ratio < threshold:
        issues.append(
            _make_issue(
                "IC005",
                filename,
                line,
                f"Low WCAG contrast {ratio:.2f}:1 for fg={fg} on bg={bg} (requires >= {threshold:.1f}:1).",
            )
        )


def lint_svg(content: str, *, filename: str = "<memory>.svg", strict: bool = False) -> LintReport:
    """Validate an SVG document/fragment against offline, provenance, gradient & safety rules."""
    issues: list[LintIssue] = []

    # IC001: external URLs in SVG attributes / CSS url()
    for m in _ATTR_URL_RE.finditer(content):
        if not _is_safe_xmlns(m.group(2)):
            issues.append(_make_issue("IC001", filename, _line_at(content, m.start()), f"External URL in SVG attribute: {m.group(2)}"))
    for m in _CSS_URL_RE.finditer(content):
        url = m.group(1) or m.group(2) or ""
        if url and not _is_safe_xmlns(url):
            issues.append(_make_issue("IC001", filename, _line_at(content, m.start()), f"External URL in SVG style: {url}"))

    # IC002: CDN hosts
    for m in _CDN_HOST_RE.finditer(content):
        issues.append(_make_issue("IC002", filename, _line_at(content, m.start()), f"Forbidden CDN host in SVG: {m.group(1)}"))

    # IC010: linearGradient explicit coords
    for gm in _LINEAR_GRAD_RE.finditer(content):
        attrs = gm.group(1)
        missing = [a for a in ("x1", "y1", "x2", "y2") if not re.search(rf"\b{a}\s*=", attrs)]
        if missing:
            issues.append(
                _make_issue(
                    "IC010",
                    filename,
                    _line_at(content, gm.start()),
                    f"<linearGradient> missing explicit coordinate attribute(s): {', '.join(missing)}.",
                )
            )

    # IC011: SVG allowlist safety
    for m in _UNSAFE_SVG_TAG_RE.finditer(content):
        issues.append(_make_issue("IC011", filename, _line_at(content, m.start()), f"Unsafe SVG element detected: {m.group(0)}"))
    for m in _INLINE_ON_HANDLER_RE.finditer(content):
        issues.append(_make_issue("IC011", filename, _line_at(content, m.start()), f"Unsafe inline SVG event handler: {m.group(0).strip()}"))

    # IC003: handcoded complex SVG without provenance
    for sm in _SVG_BLOCK_RE.finditer(content):
        attrs, inner = sm.group(1), sm.group(2)
        has_prov = any(tok in attrs for tok in _PROVENANCE_TOKENS) or bool(re.search(r'\bclass\s*=\s*["\'][^"\']*\bsparkline\b', attrs))
        if not has_prov:
            raw_inner = re.sub(r"""(?is)<g\b[^>]*\bdata-ic-(?:asset|shape|primitive|icon)\b[^>]*>.*?</g>""", "", inner)
            shape_cnt = len(_SVG_SHAPES_RE.findall(raw_inner))
            if shape_cnt > 4:
                issues.append(
                    _make_issue(
                        "IC003",
                        filename,
                        _line_at(content, sm.start()),
                        f"Inline <svg> has {shape_cnt} primitive shapes without IconCraft provenance attribute.",
                    )
                )

    return _build_report([issues], files_checked=1, strict=strict)


def lint_html(content: str, *, filename: str = "<memory>.html", strict: bool = False) -> LintReport:
    """Validate an HTML document or fragment against all 12 Design System rules (IC001-IC012)."""
    issues: list[LintIssue] = []

    # Strip inline <script> blocks for HTML/CSS attribute checks; strip only vendor scripts when scanning <svg> blocks
    no_vendor_script = _strip_preserving_lines(
        content,
        re.compile(r"""(?is)<script\b[^>]*\bdata-ic-vendor\b[^>]*>.*?</script>"""),
    )
    no_script = _strip_preserving_lines(content, _SCRIPT_BLOCK_RE)

    # IC001: external URLs in attributes and CSS url()/@import
    for m in _ATTR_URL_RE.finditer(no_script):
        if not _is_safe_xmlns(m.group(2)):
            issues.append(_make_issue("IC001", filename, _line_at(no_script, m.start()), f"External asset URL forbidden offline: {m.group(2)}"))
    for m in _CSS_URL_RE.finditer(no_script):
        url = m.group(1) or m.group(2) or ""
        if url and not _is_safe_xmlns(url):
            issues.append(_make_issue("IC001", filename, _line_at(no_script, m.start()), f"External CSS URL forbidden offline: {url}"))

    # IC002: CDN hosts
    for m in _CDN_HOST_RE.finditer(no_script):
        issues.append(_make_issue("IC002", filename, _line_at(no_script, m.start()), f"Forbidden external CDN reference: {m.group(1)}"))

    # IC006: inline style="font-family: "..." " quote break
    for m in _FONT_DOUBLE_QUOTE_RE.finditer(no_script):
        issues.append(
            _make_issue(
                "IC006",
                filename,
                _line_at(no_script, m.start()),
                "Double-quoted font-family breaks HTML style=\"...\" attribute parsing.",
            )
        )

    # IC003, IC010, IC011 for all embedded <svg> tags (checked before generic <script> stripping)
    for sm in _SVG_BLOCK_RE.finditer(no_vendor_script):
        svg_str = sm.group(0)
        base_line = _line_at(no_vendor_script, sm.start()) - 1
        sub = lint_svg(svg_str, filename=filename, strict=strict)
        for iss in sub.issues:
            # Avoid duplicate IC001/IC002 already reported over the full HTML scan
            if iss.rule in ("IC001", "IC002"):
                continue
            issues.append(
                LintIssue(
                    rule=iss.rule,
                    severity=iss.severity,
                    file=filename,
                    line=base_line + iss.line,
                    message=iss.message,
                    suggestion=iss.suggestion,
                )
            )

    # IC007: unknown IC-* font families anywhere in author/document HTML & CSS
    known_fonts = _registered_ic_fonts()
    # Skip font declarations inside locked bundle <style data-ic-bundle> @font-face (though those are valid too)
    seen_unknown_fonts: set[str] = set()
    for fm in _IC_FONT_RE.finditer(no_script):
        fam = fm.group(1)
        if fam not in known_fonts and fam not in seen_unknown_fonts:
            seen_unknown_fonts.add(fam)
            issues.append(
                _make_issue(
                    "IC007",
                    filename,
                    _line_at(no_script, fm.start()),
                    f"Unregistered font family '{fam}' is not in FontVault.",
                )
            )

    # Examine author <style> blocks (excluding locked data-ic-bundle / data-ic-components CSS) & inline styles
    raw_hex_hits: list[tuple[int, str]] = []

    for st_m in _ALL_STYLE_RE.finditer(no_script):
        attrs, css_body = st_m.group(1), st_m.group(2)
        if re.search(r"\bdata-ic-(?:bundle|components)\b", attrs):
            continue
        style_start_line = _line_at(no_script, st_m.start(2)) - 1
        body_no_root = _strip_preserving_lines(css_body, _ROOT_CSS_RE)

        for bm in _CSS_BLOCK_RE.finditer(body_no_root):
            sel, decl = bm.group(1).strip(), bm.group(2)
            if sel.startswith("@") or ":root" in sel:
                continue
            blk_line = style_start_line + _line_at(body_no_root, bm.start())
            _check_contrast_block(decl, filename, blk_line, issues)

            zm = _ZINDEX_RE.search(decl)
            if zm and int(zm.group(1)) >= 1000:
                issues.append(
                    _make_issue("IC008", filename, blk_line, f"Arbitrary high z-index ({zm.group(1)}) in CSS rule '{sel}'.")
                )

            wm = _FIXED_WIDTH_RE.search(decl)
            if wm and float(wm.group(1)) >= 1600.0 and not _MAX_WIDTH_RE.search(decl):
                issues.append(
                    _make_issue("IC009", filename, blk_line, f"Unbounded fixed width ({wm.group(1)}px) without max-width in '{sel}'.")
                )

        for hm in _HEX_RE.finditer(body_no_root):
            raw_hex_hits.append((style_start_line + _line_at(body_no_root, hm.start()), hm.group(0)))

    # Inline style="..." attributes (outside provenance-tagged SVGs)
    no_prov_svg = _strip_preserving_lines(
        no_script,
        re.compile(r"""(?is)<svg\b[^>]*(?:data-ic-(?:asset|shape|primitive|icon|diagram|xarrows-layer)|class=["'][^"']*sparkline)[^>]*>.*?</svg>"""),
    )
    for im in _INLINE_STYLE_ATTR_RE.finditer(no_prov_svg):
        decl = im.group(2)
        line_no = _line_at(no_prov_svg, im.start())
        _check_contrast_block(decl, filename, line_no, issues)

        zm = _ZINDEX_RE.search(decl)
        if zm and int(zm.group(1)) >= 1000:
            issues.append(
                _make_issue("IC008", filename, line_no, f"Arbitrary high z-index ({zm.group(1)}) in inline style.")
            )

        wm = _FIXED_WIDTH_RE.search(decl)
        if wm and float(wm.group(1)) >= 1600.0 and not _MAX_WIDTH_RE.search(decl):
            issues.append(
                _make_issue("IC009", filename, line_no, f"Unbounded fixed width ({wm.group(1)}px) in inline style.")
            )

        for hm in _HEX_RE.finditer(decl):
            raw_hex_hits.append((line_no, hm.group(0)))

    # IC004: > 3 raw hex literals outside tokens/bundles
    if len(raw_hex_hits) > 3:
        sample = ", ".join(h for _, h in raw_hex_hits[:5])
        issues.append(
            _make_issue(
                "IC004",
                filename,
                raw_hex_hits[0][0],
                f"Found {len(raw_hex_hits)} hardcoded hex color literal(s) outside design tokens ({sample}...).",
            )
        )

    # IC012: full HTML documents should wire design tokens
    low = no_script.lower()
    is_full_doc = "<!doctype" in low or "<html" in low
    if is_full_doc and not (
        "--canvas-bg" in content or "--brand-primary" in content or "data-ic-bundle" in content
    ):
        issues.append(
            _make_issue(
                "IC012",
                filename,
                1,
                "Full HTML document is missing IconCraft design tokens (--canvas-bg / --brand-primary / data-ic-bundle).",
            )
        )

    return _build_report([issues], files_checked=1, strict=strict)


def _rgb_to_hex(rgb: list[float] | tuple[float, float, float]) -> str:
    return srgb_to_hex((
        max(0.0, min(1.0, float(rgb[0]) / 255.0)),
        max(0.0, min(1.0, float(rgb[1]) / 255.0)),
        max(0.0, min(1.0, float(rgb[2]) / 255.0)),
    ))


def _browser_audit_html(
    files: list[Path],
    *,
    theme: str | None = None,
) -> tuple[list[LintIssue], dict[str, Any]]:
    """Run headless offline Chromium runtime verification (IC001, IC-RUNTIME, IC101-IC104) on HTML files."""
    if not find_spec("playwright"):
        return [], {"skipped": True, "reason": "playwright not installed"}
    from iconcraft.html_engine.browser import detect_browser

    kind, executable = detect_browser()
    if kind == "none" or not executable:
        return [], {"skipped": True, "reason": "local chromium unavailable"}

    from playwright.sync_api import sync_playwright

    issues: list[LintIssue] = []
    results: list[dict[str, Any]] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--disable-gpu", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND"],
        )
        for html_file in files:
            raw_html = html_file.read_text(encoding="utf8")
            detected_theme = theme
            if not detected_theme:
                tm = re.search(r'<style\s+data-ic-bundle="([^"]+)"', raw_html, re.I)
                detected_theme = tm.group(1) if tm else "apple-minimal"
            if detected_theme not in RECIPES:
                detected_theme = "apple-minimal"
            t_obj = get_theme(detected_theme)

            # Respect explicit stage canvas dimensions when present (e.g. 1920x1080, 1080x1440, 1240x1754)
            vp_w, vp_h = 1440, 900
            cm_block = re.search(r"\.ic-stage-canvas\s*\{([^}]*)\}", raw_html)
            if cm_block:
                body = cm_block.group(1)
                cm = re.search(r"(?:^|[;\s])width\s*:\s*(\d+)px", body)
                hm = re.search(r"(?:^|[;\s])(?:min-)?height\s*:\s*(\d+)px", body)
                if cm:
                    cw = int(cm.group(1))
                    if hm:
                        vp_w, vp_h = cw, int(hm.group(1))
                    elif cw >= 1600:
                        vp_w, vp_h = cw, 1080
                    elif 780 <= cw <= 1440:
                        vp_w, vp_h = max(cw + 80, 1280), 960

            blocked: list[str] = []
            js_errors: list[str] = []
            page = browser.new_page(
                viewport={"width": vp_w, "height": vp_h},
                offline=True,
                java_script_enabled=True,
            )
            page.on("pageerror", lambda err: js_errors.append(str(err)))
            page.route(
                "**/*",
                lambda r: r.continue_()
                if r.request.url.startswith(("file://", "data:"))
                else (blocked.append(r.request.url), r.abort()),
            )
            page.goto(html_file.resolve().as_uri(), wait_until="load")
            metrics = page.evaluate(
                """async () => {
                    await document.fonts.ready;
                    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
                    if (window.IconCraftXArrows) window.IconCraftXArrows.renderAll();

                    const loaded = [];
                    for (const f of document.fonts) {
                        if (f.status === 'loaded') loaded.push(f.family.replace(/^['"]|['"]$/g, ''));
                    }

                    const isNonContentLayer = (el) => {
                        if (!el || el.nodeType !== 1) return false;
                        // Insurance 1: explicit L0/L2 layer contract
                        if (el.closest('[data-ic-layer="backdrop"], [data-ic-layer="overlay"]')) return true;
                        // Insurance 2: 4-signal heuristic fallback for unlabeled dirty HTML
                        if (el.getAttribute('aria-hidden') === 'true' || el.closest('[aria-hidden="true"]')) return true;
                        const prim = (el.getAttribute('data-ic-primitive') || el.getAttribute('data-ic-shape') || '');
                        if (/^(bg|frame|seal|annotation|arrow|divider)\\//i.test(prim)) return true;
                        const svgChild = el.tagName === 'SVG' ? el : el.querySelector('svg[data-ic-primitive], svg[data-ic-shape]');
                        if (svgChild) {
                            const sp = (svgChild.getAttribute('data-ic-primitive') || svgChild.getAttribute('data-ic-shape') || '');
                            if (/^(bg|frame|seal|annotation|arrow|divider)\\//i.test(sp) && !(el.innerText || '').trim()) return true;
                        }
                        let cur = el;
                        while (cur && cur.nodeType === 1 && cur !== document.body) {
                            const ccs = getComputedStyle(cur);
                            if (ccs.pointerEvents === 'none') return true;
                            const z = parseInt(ccs.zIndex, 10);
                            if (!Number.isNaN(z) && z < 0) return true;
                            cur = cur.parentElement;
                        }
                        const cs0 = getComputedStyle(el);
                        const hasText = Boolean((el.innerText || '').trim());
                        if ((cs0.position === 'absolute' || cs0.position === 'fixed') && el.querySelector('svg') && !hasText) return true;
                        if (el.tagName === 'SVG' && (cs0.position === 'absolute' || cs0.position === 'fixed') && !hasText) return true;
                        const docArea = Math.max(1, window.innerWidth * Math.max(window.innerHeight, document.documentElement.scrollHeight));
                        const er = el.getBoundingClientRect();
                        if (!hasText && (er.width * er.height) / docArea > 0.75) return true;
                        return false;
                    };

                    const parseColor = (str) => {
                        if (!str || str === 'transparent') return [0, 0, 0, 0];
                        const m = str.match(/rgba?\\(([^)]+)\\)/i);
                        if (!m) return null;
                        const p = m[1].replace(/\\//g, ',').split(',').map(x => parseFloat(x.trim()));
                        if (p.length < 3 || p.slice(0, 3).some(Number.isNaN)) return null;
                        const a = p.length >= 4 && !Number.isNaN(p[3]) ? p[3] : 1;
                        return [p[0], p[1], p[2], a];
                    };

                    const blendOver = (top, bottom) => {
                        const a = top[3];
                        if (a >= 0.999) return [top[0], top[1], top[2], 1];
                        if (a <= 0.001) return bottom;
                        return [
                            top[0] * a + bottom[0] * (1 - a),
                            top[1] * a + bottom[1] * (1 - a),
                            top[2] * a + bottom[2] * (1 - a),
                            1
                        ];
                    };

                    const effectiveBgAndGrad = (el) => {
                        const layers = [];
                        let cur = el;
                        let gradUncertain = false;
                        while (cur && cur.nodeType === 1) {
                            const cs = getComputedStyle(cur);
                            const bg = parseColor(cs.backgroundColor) || [0, 0, 0, 0];
                            const hasLinearGrad = (
                                cs.backgroundImage &&
                                cs.backgroundImage.includes('linear-gradient') &&
                                !['BODY', 'HTML'].includes(cur.tagName)
                            );
                            if (hasLinearGrad && bg[3] < 0.85) {
                                gradUncertain = true;
                            }
                            layers.push(bg);
                            if (bg[3] >= 0.995) break;
                            cur = cur.parentElement;
                        }
                        let acc = [255, 255, 255, 1];
                        for (let i = layers.length - 1; i >= 0; i--) {
                            acc = blendOver(layers[i], acc);
                        }
                        return { rgb: [acc[0], acc[1], acc[2]], gradUncertain };
                    };

                    // IC101: collect visible text samples
                    const contrastSamples = [];
                    const seenPairs = new Set();
                    if (document.body) {
                        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                        let node;
                        while ((node = walker.nextNode())) {
                            const txt = (node.nodeValue || '').trim();
                            if (!txt) continue;
                            const el = node.parentElement;
                            if (!el) continue;
                            if (el.closest('svg, script, style, noscript, template')) continue;
                            if (el.getAttribute('aria-hidden') === 'true') continue;
                            const cs = getComputedStyle(el);
                            if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) <= 0.05) continue;
                            if (el.classList.contains('ic-gradient-text') || el.classList.contains('ic-aurora-text') || el.classList.contains('ic-stamp-seal-glyph')) continue;
                            const tfc = cs.webkitTextFillColor || cs.getPropertyValue('-webkit-text-fill-color');
                            if (tfc === 'rgba(0, 0, 0, 0)' || tfc === 'transparent') continue;
                            const rect = el.getBoundingClientRect();
                            if (rect.width < 2 || rect.height < 2) continue;
                            const fg = parseColor(cs.color);
                            if (!fg || fg[3] < 0.05) continue;

                            const { rgb: bgRgb, gradUncertain } = effectiveBgAndGrad(el);
                            if (gradUncertain) continue;

                            // Alpha-composite fg over bg if translucent text
                            const fgAlpha = fg[3];
                            const fgEff = fgAlpha < 0.999 ? [
                                fg[0] * fgAlpha + bgRgb[0] * (1 - fgAlpha),
                                fg[1] * fgAlpha + bgRgb[1] * (1 - fgAlpha),
                                fg[2] * fgAlpha + bgRgb[2] * (1 - fgAlpha),
                            ] : [fg[0], fg[1], fg[2]];

                            const fontSize = parseFloat(cs.fontSize) || 14;
                            const fwNum = parseInt(cs.fontWeight, 10);
                            const isBold = cs.fontWeight === 'bold' || (!Number.isNaN(fwNum) && fwNum >= 700);
                            const key = [
                                Math.round(fgEff[0]), Math.round(fgEff[1]), Math.round(fgEff[2]),
                                Math.round(bgRgb[0]), Math.round(bgRgb[1]), Math.round(bgRgb[2]),
                                Math.round(fontSize), isBold ? 1 : 0
                            ].join(':');
                            if (seenPairs.has(key)) continue;
                            seenPairs.add(key);
                            contrastSamples.push({
                                fg: fgEff,
                                bg: bgRgb,
                                fontSize,
                                isBold,
                                text: txt.slice(0, 36),
                            });
                            if (contrastSamples.length >= 240) break;
                        }
                    }

                    // IC102: horizontal viewport overflow + vertical/horizontal clipped boxes
                    const overflow = document.documentElement.scrollWidth > window.innerWidth + 2;
                    const clipped = [];
                    const clipTags = 'main,section,article,div,p,h1,h2,h3,h4,li,td,th,aside';
                    if (document.body) {
                        for (const el of document.body.querySelectorAll(clipTags)) {
                            if (el.closest('svg') || el.getAttribute('aria-hidden') === 'true') continue;
                            if (el.classList.contains('ic-browser-bar') || el.classList.contains('ic-terminal-bar')) continue;
                            const cs = getComputedStyle(el);
                            if (cs.display === 'none' || cs.visibility === 'hidden') continue;
                            if (cs.textOverflow === 'ellipsis') continue;
                            const txt = (el.innerText || '').trim();
                            if (!txt) continue;
                            const oyClip = cs.overflowY === 'hidden' || cs.overflowY === 'clip';
                            const oxClip = cs.overflowX === 'hidden' || cs.overflowX === 'clip';
                            const diffH = oyClip ? (el.scrollHeight - el.clientHeight) : 0;
                            const diffW = oxClip ? (el.scrollWidth - el.clientWidth) : 0;
                            if ((oyClip && el.clientHeight > 6 && diffH > 6) || (oxClip && el.clientWidth > 6 && diffW > 6)) {
                                clipped.push({
                                    tag: el.tagName.toLowerCase(),
                                    cls: (el.className || '').toString().slice(0, 40),
                                    diffH: Math.round(diffH),
                                    diffW: Math.round(diffW),
                                    text: txt.slice(0, 36),
                                });
                                if (clipped.length >= 10) break;
                            }
                        }
                    }

                    // IC103: non-overlay in-flow sibling collision check
                    const collisions = [];
                    if (document.body) {
                        const containers = document.body.querySelectorAll('body,main,section,article,div,header,footer,ul,ol');
                        for (const parent of containers) {
                            if (parent.closest('svg') || isNonContentLayer(parent)) continue;
                            const kids = Array.from(parent.children).filter(ch => {
                                if (isNonContentLayer(ch)) return false;
                                if (['SCRIPT', 'STYLE', 'SVG'].includes(ch.tagName) && ch.hasAttribute('data-ic-shape')) return false;
                                if (ch.classList.contains('ic-xarrow-layer') || ch.hasAttribute('data-ic-xarrows-layer')) return false;
                                const cs = getComputedStyle(ch);
                                if (cs.display === 'none' || cs.visibility === 'hidden') return false;
                                if (cs.position === 'absolute' || cs.position === 'fixed') return false;
                                if (cs.pointerEvents === 'none') return false;
                                if (parseFloat(cs.marginTop) < -1 || parseFloat(cs.marginBottom) < -1 ||
                                    parseFloat(cs.marginLeft) < -1 || parseFloat(cs.marginRight) < -1) return false;
                                const r = ch.getBoundingClientRect();
                                return r.width > 6 && r.height > 6;
                            });
                            for (let i = 0; i < kids.length; i++) {
                                const r1 = kids[i].getBoundingClientRect();
                                for (let j = i + 1; j < kids.length; j++) {
                                    const r2 = kids[j].getBoundingClientRect();
                                    const ox = Math.min(r1.right, r2.right) - Math.max(r1.left, r2.left);
                                    const oy = Math.min(r1.bottom, r2.bottom) - Math.max(r1.top, r2.top);
                                    if (ox > 6 && oy > 6 && (ox * oy) > 100) {
                                        collisions.push({
                                            parent: parent.tagName.toLowerCase() + (parent.className ? '.' + parent.className.toString().split(' ')[0] : ''),
                                            a: kids[i].tagName.toLowerCase() + (kids[i].className ? '.' + kids[i].className.toString().split(' ')[0] : ''),
                                            b: kids[j].tagName.toLowerCase() + (kids[j].className ? '.' + kids[j].className.toString().split(' ')[0] : ''),
                                            overlapPx: [Math.round(ox), Math.round(oy)],
                                        });
                                        if (collisions.length >= 8) break;
                                    }
                                }
                                if (collisions.length >= 8) break;
                            }
                            if (collisions.length >= 8) break;
                        }
                    }

                    // IC104: whitespace ratio & accent fill budget on a deterministic 48x36 grid (L1 content ONLY)
                    let whitespaceRatio = 1.0;
                    let accentAreaRatio = 0.0;
                    if (document.body) {
                        const docW = Math.max(window.innerWidth, document.documentElement.scrollWidth, 1);
                        const docH = Math.max(window.innerHeight, document.documentElement.scrollHeight, 1);
                        const scrollY0 = window.scrollY || 0;

                        const contentSel = [
                            'svg', 'img', 'table', 'pre',
                            '.ic-card', '.ic-magic-card', '.ic-bento-card', '.ic-metric-card',
                            '.ic-alert', '.ic-callout', '.ic-terminal', '.ic-browser-frame',
                            '.ic-comparison', '.ic-timeline', '.ic-gov-redhead', '.ic-chart-frame',
                            '.ic-arch-milestone', '.ic-arch-process-step', '.ic-arch-listicle-item', '.ic-arch-compare-panel',
                            'h1', 'h2', 'h3', 'p'
                        ].join(',');

                        const contentBoxes = [];
                        for (const el of document.body.querySelectorAll(contentSel)) {
                            if (el.closest('svg') && el.tagName !== 'svg') continue;
                            if (el.classList.contains('ic-stage-canvas') || el.classList.contains('ic-stage-body') || el.classList.contains('ic-layer-content')) continue;
                            if (isNonContentLayer(el)) continue;
                            const cs = getComputedStyle(el);
                            if (cs.display === 'none' || cs.visibility === 'hidden') continue;
                            const r = el.getBoundingClientRect();
                            if (r.width < 8 || r.height < 8) continue;
                            // Skip full-viewport wrapping containers that span > 95% width AND > 80% docH
                            if (r.width > docW * 0.95 && r.height > docH * 0.80) continue;
                            contentBoxes.push([r.left, r.top + scrollY0, r.right, r.bottom + scrollY0]);
                        }

                        const accentBoxes = [];
                        for (const el of document.body.querySelectorAll('*')) {
                            if (['HTML', 'BODY'].includes(el.tagName) || el.closest('svg')) continue;
                            if (el.classList.contains('ic-stage-canvas') || el.classList.contains('ic-stage-body') || el.classList.contains('ic-layer-content')) continue;
                            if (isNonContentLayer(el)) continue;
                            const cs = getComputedStyle(el);
                            if (cs.display === 'none' || cs.visibility === 'hidden') continue;
                            const bg = parseColor(cs.backgroundColor);
                            if (!bg || bg[3] < 0.35) continue;
                            const spread = Math.max(bg[0], bg[1], bg[2]) - Math.min(bg[0], bg[1], bg[2]);
                            const bright = Math.max(bg[0], bg[1], bg[2]);
                            if (spread <= 55 || bright <= 85) continue;
                            const r = el.getBoundingClientRect();
                            if (r.width < 12 || r.height < 12) continue;
                            if (r.width > docW * 0.96 && r.height > docH * 0.90) continue;
                            accentBoxes.push([r.left, r.top + scrollY0, r.right, r.bottom + scrollY0]);
                        }

                        const gx = 48, gy = 36;
                        const totalPts = gx * gy;
                        let covered = 0;
                        let accentHits = 0;
                        for (let ix = 0; ix < gx; ix++) {
                            const px = ((ix + 0.5) / gx) * docW;
                            for (let iy = 0; iy < gy; iy++) {
                                const py = ((iy + 0.5) / gy) * docH;
                                for (let k = 0; k < contentBoxes.length; k++) {
                                    const b = contentBoxes[k];
                                    if (px >= b[0] && px <= b[2] && py >= b[1] && py <= b[3]) {
                                        covered++;
                                        break;
                                    }
                                }
                                for (let k = 0; k < accentBoxes.length; k++) {
                                    const b = accentBoxes[k];
                                    if (px >= b[0] && px <= b[2] && py >= b[1] && py <= b[3]) {
                                        accentHits++;
                                        break;
                                    }
                                }
                            }
                        }
                        whitespaceRatio = Number((1 - covered / totalPts).toFixed(3));
                        accentAreaRatio = Number((accentHits / totalPts).toFixed(3));
                    }

                    // IC105 & IC106: canvas preset/archetype metadata, min body font size, weighted CJK text load
                    const canvasEl = document.querySelector('.ic-stage-canvas');
                    const presetName = canvasEl ? (canvasEl.getAttribute('data-ic-preset') || '') : '';
                    const archetypeName = canvasEl ? (canvasEl.getAttribute('data-ic-archetype') || '') : '';
                    let minBodyFontPx = null;
                    let minBodySample = '';
                    let totalCjkWeightedChars = 0;
                    const bodyScope = canvasEl || document.body;
                    if (bodyScope) {
                        const skipFontCls = ['ic-stage-eyebrow', 'ic-stage-footer', 'ic-badge', 'ic-shiny-badge', 'ic-card-footer', 'eyebrow', 'ic-metric-label', 'ic-metric-delta', 'ic-diagram-caption', 'ic-media-caption', 'ic-arch-social-tag'];
                        const walker2 = document.createTreeWalker(bodyScope, NodeFilter.SHOW_TEXT);
                        let tn2;
                        while ((tn2 = walker2.nextNode())) {
                            const s = (tn2.nodeValue || '').trim();
                            if (!s) continue;
                            const pel = tn2.parentElement;
                            if (!pel || pel.closest('svg, script, style, noscript, template, footer, .ic-stage-footer')) continue;
                            if (isNonContentLayer(pel)) continue;
                            const pcs = getComputedStyle(pel);
                            if (pcs.display === 'none' || pcs.visibility === 'hidden') continue;
                            for (let ci = 0; ci < s.length; ci++) {
                                const code = s.charCodeAt(ci);
                                totalCjkWeightedChars += (code >= 0x2e80 && code <= 0xffef) ? 1.0 : (s[ci] === ' ' ? 0.25 : 0.55);
                            }
                            const isSkipped = skipFontCls.some(c => pel.classList.contains(c) || pel.closest('.' + c));
                            if (!isSkipped && s.length >= 2) {
                                const fsz = parseFloat(pcs.fontSize) || 0;
                                if (fsz > 0 && (minBodyFontPx === null || fsz < minBodyFontPx)) {
                                    minBodyFontPx = Math.round(fsz * 10) / 10;
                                    minBodySample = s.slice(0, 28);
                                }
                            }
                        }
                    }

                    return {
                        overflow,
                        scrollWidth: document.documentElement.scrollWidth,
                        innerWidth: window.innerWidth,
                        scrollHeight: document.documentElement.scrollHeight,
                        innerHeight: window.innerHeight,
                        loadedFonts: Array.from(new Set(loaded)),
                        contrastSamples,
                        clipped,
                        collisions,
                        whitespaceRatio,
                        accentAreaRatio,
                        presetName,
                        archetypeName,
                        minBodyFontPx,
                        minBodySample,
                        totalCjkWeightedChars: Math.round(totalCjkWeightedChars * 10) / 10,
                    };
                }"""
            )
            page.close()
            fname = str(html_file)

            if blocked:
                issues.append(
                    LintIssue(
                        rule="IC001",
                        severity="error",
                        file=fname,
                        line=1,
                        message=f"Browser attempted non-local network request(s): {', '.join(blocked[:3])}",
                        suggestion="Remove external network URLs and bundle assets locally.",
                    )
                )
            if js_errors:
                issues.append(
                    LintIssue(
                        rule="IC-RUNTIME",
                        severity="error",
                        file=fname,
                        line=1,
                        message=f"Uncaught browser JS error: {js_errors[0]}",
                        suggestion="Fix script errors before shipping.",
                    )
                )

            # Evaluate IC101 (computed WCAG contrast) in Python for exact parity with tokens.color
            contrast_failures = 0
            for sample in metrics.get("contrastSamples", ()):
                fg_hex = _rgb_to_hex(sample["fg"])
                bg_hex = _rgb_to_hex(sample["bg"])
                ratio = contrast_ratio(fg_hex, bg_hex)
                large = (sample["fontSize"] >= 24.0) or (sample["fontSize"] >= 18.66 and bool(sample["isBold"]))
                threshold = 3.0 if large else 4.5
                if ratio < threshold:
                    contrast_failures += 1
                    if contrast_failures <= 3:
                        issues.append(
                            _make_issue(
                                "IC101",
                                fname,
                                1,
                                f"Rendered contrast {ratio:.2f}:1 < {threshold:.1f}:1 ({fg_hex} on {bg_hex}) at {sample['fontSize']:.1f}px for text {sample['text']!r}.",
                            )
                        )

            # IC102: horizontal viewport overflow or vertically/horizontally clipped container
            if metrics["overflow"]:
                issues.append(
                    _make_issue(
                        "IC102",
                        fname,
                        1,
                        f"Horizontal layout overflow detected ({metrics['scrollWidth']}px > {metrics['innerWidth']}px).",
                    )
                )
            for clip in metrics.get("clipped", ())[:3]:
                issues.append(
                    _make_issue(
                        "IC102",
                        fname,
                        1,
                        f"Clipped overflow in <{clip['tag']} class='{clip['cls']}'> (+{clip['diffH']}px height, +{clip['diffW']}px width) near {clip['text']!r}.",
                    )
                )

            # IC103: element collisions
            for col in metrics.get("collisions", ())[:3]:
                issues.append(
                    _make_issue(
                        "IC103",
                        fname,
                        1,
                        f"Sibling collision inside {col['parent']}: {col['a']} overlaps {col['b']} by {col['overlapPx'][0]}x{col['overlapPx'][1]}px.",
                    )
                )

            # IC104: whitespace & 60-30-10 accent fill budget
            ws = float(metrics.get("whitespaceRatio", 1.0))
            acc = float(metrics.get("accentAreaRatio", 0.0))
            low_ws, _high_ws = t_obj.target_whitespace_range
            if len(metrics.get("contrastSamples", ())) > 0 and ws < max(0.08, low_ws - 0.16):
                issues.append(
                    _make_issue(
                        "IC104",
                        fname,
                        1,
                        f"Insufficient canvas breathing whitespace ({ws:.1%}; minimum expected >= {max(0.08, low_ws - 0.16):.0%} for theme '{detected_theme}').",
                    )
                )
            if acc > t_obj.max_accent_area_ratio + 0.08:
                issues.append(
                    _make_issue(
                        "IC104",
                        fname,
                        1,
                        f"Accent fill area {acc:.1%} exceeds theme '{detected_theme}' budget ({t_obj.max_accent_area_ratio:.0%} + 8% tolerance).",
                    )
                )

            # IC105: readable font floor per canvas preset
            preset_name = str(metrics.get("presetName") or "")
            arch_name = str(metrics.get("archetypeName") or "")
            min_f = metrics.get("minBodyFontPx")
            total_cjk = float(metrics.get("totalCjkWeightedChars") or 0.0)
            if min_f is not None:
                if preset_name:
                    from ..composer.scale import get_canvas_scale
                    sc = get_canvas_scale(preset_name)
                    if float(min_f) < sc.min_body_error_px:
                        issues.append(
                            _make_issue(
                                "IC105",
                                fname,
                                1,
                                f"Body font {min_f}px is below readable floor {sc.min_body_error_px}px for preset '{preset_name}' near {metrics.get('minBodySample', '')!r}.",
                            )
                        )
                elif float(min_f) < 11.0:
                    issues.append(
                        _make_issue(
                            "IC105",
                            fname,
                            1,
                            f"Body font {min_f}px is below minimum 11px near {metrics.get('minBodySample', '')!r}.",
                        )
                    )

            # IC106: density balance (dead-space or CJK text-wall overload on fixed non-breathing canvases)
            breathing_archs = {"hero-cover", "section-divider", "quote-manifesto", "social-card-cover", "gov-redhead-official"}
            fixed_presets = {"slide-16x9", "social-3x4", "social-1x1", "mobile-9x16", "poster-a4"}
            if preset_name in fixed_presets and arch_name not in breathing_archs:
                from ..composer.scale import get_canvas_scale
                sc = get_canvas_scale(preset_name)
                if ws > 0.78:
                    issues.append(
                        _make_issue(
                            "IC106",
                            fname,
                            1,
                            f"High dead-space ratio ({ws:.1%} > 78%) on non-breathing preset '{preset_name}' (archetype='{arch_name or 'legacy-stack'}').",
                        )
                    )
                if total_cjk > sc.max_cjk_chars:
                    issues.append(
                        _make_issue(
                            "IC106",
                            fname,
                            1,
                            f"CJK text load ({total_cjk:.0f} units) exceeds preset '{preset_name}' budget ({sc.max_cjk_chars} units); paginate or switch density.",
                        )
                    )

            results.append({
                "file": fname,
                "theme": detected_theme,
                "preset": preset_name,
                "archetype": arch_name,
                "blocked": blocked,
                "js_errors": js_errors,
                "overflow": metrics["overflow"],
                "scrollWidth": metrics["scrollWidth"],
                "innerWidth": metrics["innerWidth"],
                "loadedFonts": metrics["loadedFonts"],
                "contrastChecked": len(metrics.get("contrastSamples", ())),
                "contrastFailures": contrast_failures,
                "clipCount": len(metrics.get("clipped", ())),
                "collisionCount": len(metrics.get("collisions", ())),
                "whitespaceRatio": ws,
                "accentAreaRatio": acc,
                "minBodyFontPx": min_f,
                "totalCjkWeightedChars": total_cjk,
            })
        browser.close()

    return issues, {"skipped": False, "renderer": kind, "pages": results}


def _build_report(
    issue_lists: list[list[LintIssue]],
    *,
    files_checked: int,
    strict: bool,
    browser_audit: dict[str, Any] | None = None,
) -> LintReport:
    flat: list[LintIssue] = [iss for sub in issue_lists for iss in sub]
    errors = sum(1 for i in flat if i.severity == "error")
    warnings = sum(1 for i in flat if i.severity == "warning")
    ok = (errors == 0 and warnings == 0) if strict else (errors == 0)
    return LintReport(
        ok=ok,
        strict=strict,
        files_checked=files_checked,
        error_count=errors,
        warning_count=warnings,
        issues=flat,
        browser_audit=browser_audit,
    )


def lint_path(
    target: Path | str,
    *,
    strict: bool = False,
    browser: bool = False,
    theme: str | None = None,
    wechat: bool = False,
    ooxml: bool = False,
) -> LintReport:
    """Lint an HTML/SVG/PPTX file or directory (IC001-IC012 static, IC101-IC106 visual, IC201-IC206 WeChat, ECMA-376 OOXML)."""
    p = Path(target)
    if not p.exists():
        raise FileNotFoundError(f"Lint target not found: {p}")

    if p.is_file():
        files = [p]
    else:
        allowed_exts = {".html", ".htm", ".svg", ".pptx"} if ooxml else {".html", ".htm", ".svg"}
        files = sorted(
            f for f in p.rglob("*")
            if f.is_file() and f.suffix.lower() in allowed_exts
        )

    issue_lists: list[list[LintIssue]] = []
    html_files: list[Path] = []
    for f in files:
        suf = f.suffix.lower()
        if suf == ".pptx":
            from ..export.ooxml_validator import validate_pptx
            orep = validate_pptx(f)
            p_issues = [
                LintIssue(rule="OOXML", severity="error", file=str(f), line=1, message=e, suggestion="Regenerate via IconCraft OOXML writer.")
                for e in orep.errors
            ] + [
                LintIssue(rule="OOXML", severity="warning", file=str(f), line=1, message=w, suggestion="")
                for w in orep.warnings
            ]
            issue_lists.append(p_issues)
            continue
        text = f.read_text(encoding="utf8")
        if suf == ".svg":
            rep = lint_svg(text, filename=str(f), strict=strict)
            issue_lists.append(rep.issues)
        else:
            if wechat or 'data-ic-wechat="1"' in text:
                from .wechat_rules import lint_wechat_html
                wrep = lint_wechat_html(text, filename=str(f), strict=strict)
                issue_lists.append(wrep.issues)
            if not wechat:
                rep = lint_html(text, filename=str(f), strict=strict)
                issue_lists.append(rep.issues)
                html_files.append(f)

    browser_audit: dict[str, Any] | None = None
    if browser and html_files:
        b_issues, browser_audit = _browser_audit_html(html_files, theme=theme)
        if b_issues:
            issue_lists.append(b_issues)

    return _build_report(
        issue_lists,
        files_checked=len(files),
        strict=strict,
        browser_audit=browser_audit,
    )


__all__ = [
    "lint_html",
    "lint_path",
    "lint_svg",
]
