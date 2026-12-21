"""Chromium DOM geometry & transparent visual-slice extractor for Master PPTX Parity v2."""
from __future__ import annotations

from typing import Any


_DOM_EXTRACT_JS = r"""async ({ canvasSelector, rasterizeDisplayTitles }) => {
    await document.fonts.ready;
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));

    const canvas = document.querySelector(canvasSelector) || document.querySelector('main') || document.body;
    const cr = canvas.getBoundingClientRect();
    const cw = Math.max(1, Math.round(cr.width));
    const ch = Math.max(1, Math.round(cr.height));
    const ccs = getComputedStyle(canvas);

    const parseRgba = (str) => {
        if (!str || str === 'transparent') return null;
        const m = str.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+([\d.]+))?\s*\)/i);
        if (!m) return null;
        return [parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]), m[4] === undefined ? 1.0 : parseFloat(m[4])];
    };
    const rgbToHex = (rgba) => {
        if (!rgba) return null;
        const h = (n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, '0').toUpperCase();
        return h(rgba[0]) + h(rgba[1]) + h(rgba[2]);
    };
    const parseOuterShadow = (bs) => {
        if (!bs || bs === 'none') return null;
        // Take first non-inset outer shadow layer
        const parts = bs.split(/,(?![^(]*\))/);
        for (const raw of parts) {
            const s = raw.trim();
            if (/\binset\b/i.test(s)) continue;
            const cm = s.match(/rgba?\([^)]+\)/i);
            const cleaned = cm ? s.replace(cm[0], ' ') : s;
            const nums = cleaned.match(/(-?[\d.]+)px/g);
            if (!nums || nums.length < 2) continue;
            const rgba = cm ? parseRgba(cm[0]) : [0, 0, 0, 0.25];
            return {
                ox: parseFloat(nums[0]),
                oy: parseFloat(nums[1]),
                blur: nums.length >= 3 ? parseFloat(nums[2]) : 0,
                color_hex: rgbToHex(rgba) || '0F172A',
                alpha: rgba ? rgba[3] : 0.2,
                inset: false,
            };
        }
        return null;
    };
    const relRect = (r) => ({
        x: Math.round((r.left - cr.left) * 10) / 10,
        y: Math.round((r.top - cr.top) * 10) / 10,
        w: Math.round(r.width * 10) / 10,
        h: Math.round(r.height * 10) / 10,
    });
    const isHidden = (el) => {
        const cs = getComputedStyle(el);
        return cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') <= 0.02;
    };
    const inNonEditableLayer = (el) => Boolean(el.closest('[data-ic-layer="backdrop"], [data-ic-layer="overlay"]'));
    const parseLineHeight = (cs) => {
        const fs = parseFloat(cs.fontSize) || 16;
        if (!cs.lineHeight || cs.lineHeight === 'normal') return fs * 1.25;
        const v = parseFloat(cs.lineHeight);
        return Number.isFinite(v) && v > 0 ? v : fs * 1.25;
    };
    const parseWeight = (fw) => {
        if (fw === 'bold') return 700;
        if (fw === 'normal') return 400;
        const n = parseInt(fw, 10);
        return Number.isFinite(n) ? n : 400;
    };

    // Canvas background (fallback to body if transparent)
    let bgRgba = parseRgba(ccs.backgroundColor);
    if (!bgRgba || bgRgba[3] < 0.05) {
        bgRgba = parseRgba(getComputedStyle(document.body).backgroundColor) || [255, 255, 255, 1];
    }

    // 1. Tag visual capture targets with deterministic data-ic-shot-id
    document.querySelectorAll('[data-ic-shot-id]').forEach(el => el.removeAttribute('data-ic-shot-id'));
    const visuals = [];
    let shotSeq = 0;
    const addVisual = (el, layer, name) => {
        if (isHidden(el)) return;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return;
        // Skip elements completely outside canvas
        if (r.right <= cr.left + 1 || r.left >= cr.right - 1 || r.bottom <= cr.top + 1 || r.top >= cr.bottom - 1) return;
        const sid = `icshot_${shotSeq++}`;
        el.setAttribute('data-ic-shot-id', sid);
        visuals.push({
            shot_id: sid,
            layer,
            name,
            rect: relRect(r),
        });
    };

    const rasterizedTitleSet = new Set();
    if (rasterizeDisplayTitles) {
        for (const el of canvas.querySelectorAll('.ic-arch-hero-title, .ic-arch-vertical-title, .ic-arch-social-hook')) {
            rasterizedTitleSet.add(el);
            addVisual(el, 'content', 'display-title');
        }
    }

    for (const el of canvas.querySelectorAll('[data-ic-layer="backdrop"] svg, [data-ic-layer="backdrop"] img')) {
        addVisual(el, 'backdrop', el.getAttribute('data-ic-primitive') || 'backdrop');
    }
    for (const el of canvas.querySelectorAll('.ic-chart-frame > svg, .ic-diagram-frame > svg, .ic-media-frame > img, .ic-shape-slot > svg, .ic-inline-icon > svg')) {
        if (inNonEditableLayer(el)) continue;
        addVisual(el, 'content', el.getAttribute('data-ic-primitive') || el.tagName.toLowerCase());
    }
    for (const el of canvas.querySelectorAll('[data-ic-layer="overlay"] svg, [data-ic-layer="overlay"] img')) {
        addVisual(el, 'overlay', el.getAttribute('data-ic-primitive') || 'overlay');
    }

    // 2. Decoupled container shapes (backgrounds, borders, outer shadows)
    const shapes = [];
    for (const el of canvas.querySelectorAll('article, section, div, header, footer, aside, span.ic-badge, span.ic-shiny-badge, .ic-arch-listicle-idx, .ic-step-num, .ic-arch-milestone-dot')) {
        if (el === canvas) continue;
        if (inNonEditableLayer(el)) continue;
        if (el.closest('svg, table, .ic-chart-frame, .ic-diagram-frame, .ic-node-wrap > svg')) continue;
        if (el.classList.contains('ic-layer-content') || el.classList.contains('ic-node-wrap')) continue;
        if (isHidden(el)) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 4 || r.height < 4) continue;
        const cs = getComputedStyle(el);
        const bg = parseRgba(cs.backgroundColor);
        const hasBg = bg && bg[3] > 0.03;
        const bt = parseFloat(cs.borderTopWidth) || 0;
        const br = parseFloat(cs.borderRightWidth) || 0;
        const bb = parseFloat(cs.borderBottomWidth) || 0;
        const bl = parseFloat(cs.borderLeftWidth) || 0;
        const hasBorder = (bt >= 0.4 && (parseRgba(cs.borderTopColor)?.[3] ?? 0) > 0.03) ||
                          (br >= 0.4 && (parseRgba(cs.borderRightColor)?.[3] ?? 0) > 0.03) ||
                          (bb >= 0.4 && (parseRgba(cs.borderBottomColor)?.[3] ?? 0) > 0.03) ||
                          (bl >= 0.4 && (parseRgba(cs.borderLeftColor)?.[3] ?? 0) > 0.03);
        const outerShadow = parseOuterShadow(cs.boxShadow);
        if (!hasBg && !hasBorder && !outerShadow) continue;
        // Skip transparent layout grid wrappers
        if (el.classList.contains('ic-stage-header') && !hasBg && !outerShadow) {
            // Keep bottom border rule cleanly!
        }
        shapes.push({
            name: (el.getAttribute('data-ic-node') || (el.className || '').toString().split(' ')[0] || el.tagName.toLowerCase()).slice(0, 48),
            rect: relRect(r),
            bg_hex: hasBg ? rgbToHex(bg) : null,
            bg_alpha: hasBg ? bg[3] : 0.0,
            border_radius_px: parseFloat(cs.borderTopLeftRadius) || 0,
            borders: {
                top: { w: bt, color: bt >= 0.4 ? rgbToHex(parseRgba(cs.borderTopColor)) : '' },
                right: { w: br, color: br >= 0.4 ? rgbToHex(parseRgba(cs.borderRightColor)) : '' },
                bottom: { w: bb, color: bb >= 0.4 ? rgbToHex(parseRgba(cs.borderBottomColor)) : '' },
                left: { w: bl, color: bl >= 0.4 ? rgbToHex(parseRgba(cs.borderLeftColor)) : '' },
            },
            outer_shadow: outerShadow,
        });
    }

    // 3. Native tables with exact DOM column widths & row heights
    const tables = [];
    for (const tbl of canvas.querySelectorAll('table')) {
        if (inNonEditableLayer(tbl) || isHidden(tbl)) continue;
        const tr = tbl.getBoundingClientRect();
        if (tr.width < 10 || tr.height < 10) continue;
        const rowEls = Array.from(tbl.querySelectorAll('tr')).filter(x => !isHidden(x));
        if (!rowEls.length) continue;
        const firstCells = Array.from(rowEls[0].querySelectorAll('th, td'));
        const colWidths = firstCells.map(c => Math.round(c.getBoundingClientRect().width * 10) / 10);
        const rowHeights = rowEls.map(rw => Math.round(rw.getBoundingClientRect().height * 10) / 10);
        const rowsData = rowEls.map(rw =>
            Array.from(rw.querySelectorAll('th, td')).map(c => {
                const ccs = getComputedStyle(c);
                const cbg = parseRgba(ccs.backgroundColor);
                const cfg = parseRgba(ccs.color);
                return {
                    text: (c.innerText || '').trim(),
                    is_header: c.tagName === 'TH',
                    fill_hex: (cbg && cbg[3] > 0.05) ? rgbToHex(cbg) : null,
                    color_hex: cfg ? rgbToHex(cfg) : null,
                    bold: c.tagName === 'TH' || parseWeight(ccs.fontWeight) >= 600,
                    align: ccs.textAlign || 'left',
                    font_size_px: parseFloat(ccs.fontSize) || 18,
                };
            })
        );
        tables.push({
            rect: relRect(tr),
            col_widths_px: colWidths,
            row_heights_px: rowHeights,
            rows: rowsData,
        });
    }

    // 4. Decoupled leaf text boxes with Range.getClientRects() line counting + rich inline runs
    const textSelector = [
        'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li', 'blockquote', 'figcaption',
        '.ic-badge', '.ic-shiny-badge',
        '.ic-metric-label', '.ic-metric-value', '.ic-metric-delta', '.ic-metric-caption',
        '.ic-card-footer', '.ic-stage-footer > span',
        '.ic-alert-title', '.ic-callout-title', '.ic-step-title', '.ic-step-num',
        '.eyebrow', '.ic-arch-chapter-num', '.ic-arch-step-num', '.ic-arch-listicle-idx',
        '.ic-arch-social-tag', '.ic-arch-gov-issuer', '.ic-arch-gov-docno',
        '.ic-arch-gov-signoff', '.ic-arch-gov-star', '.ic-terminal-title', '.ic-terminal pre',
    ].join(',');

    const candidateTextEls = Array.from(canvas.querySelectorAll(textSelector));
    const candidateSet = new Set(candidateTextEls);
    const hasNestedTextCandidate = (el) => {
        for (const desc of el.querySelectorAll(textSelector)) {
            if (desc !== el && candidateSet.has(desc)) return true;
        }
        return false;
    };

    const collectRuns = (el, baseCs) => {
        const runs = [];
        const baseColor = rgbToHex(parseRgba(baseCs.color)) || '0F172A';
        const baseSize = parseFloat(baseCs.fontSize) || 16;
        const baseWeight = parseWeight(baseCs.fontWeight);
        const walk = (node, style) => {
            if (node.nodeType === Node.TEXT_NODE) {
                const val = node.nodeValue || '';
                if (!val) return;
                runs.push({
                    text: val,
                    bold: style.weight >= 600,
                    italic: style.italic,
                    underline: style.underline,
                    color_hex: style.color,
                    font_size_px: style.size,
                    font_family: style.family,
                });
            } else if (node.nodeType === Node.ELEMENT_NODE) {
                if (node.tagName === 'BR') {
                    runs.push({ text: '\n', bold: false, italic: false, underline: false, color_hex: style.color, font_size_px: style.size, font_family: style.family });
                    return;
                }
                if (['SVG', 'SCRIPT', 'STYLE'].includes(node.tagName)) return;
                if (node.classList?.contains('ic-inline-icon')) return;
                const ncs = getComputedStyle(node);
                if (ncs.display === 'none' || ncs.visibility === 'hidden') return;
                const nStyle = {
                    weight: parseWeight(ncs.fontWeight),
                    italic: ncs.fontStyle === 'italic',
                    underline: (ncs.textDecorationLine || ncs.textDecoration || '').includes('underline'),
                    color: rgbToHex(parseRgba(ncs.color)) || style.color,
                    size: parseFloat(ncs.fontSize) || style.size,
                    family: ncs.fontFamily || style.family,
                };
                for (const ch of node.childNodes) walk(ch, nStyle);
            }
        };
        walk(el, {
            weight: baseWeight,
            italic: baseCs.fontStyle === 'italic',
            underline: (baseCs.textDecorationLine || baseCs.textDecoration || '').includes('underline'),
            color: baseColor,
            size: baseSize,
            family: baseCs.fontFamily || '',
        });
        // Trim outer whitespace on first/last runs
        if (runs.length) {
            runs[0].text = runs[0].text.replace(/^\s+/, '');
            runs[runs.length - 1].text = runs[runs.length - 1].text.replace(/\s+$/, '');
        }
        return runs.filter(rn => rn.text.length > 0);
    };

    const texts = [];
    for (const el of candidateTextEls) {
        if (inNonEditableLayer(el) || isHidden(el)) continue;
        if (el.closest('svg, table')) continue;
        if (rasterizedTitleSet.has(el)) continue;
        if (hasNestedTextCandidate(el)) continue;
        if (el.classList.contains('ic-arch-quote-mark')) continue;
        const rawTxt = (el.innerText || '').trim();
        if (!rawTxt) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) continue;
        const cs = getComputedStyle(el);
        const lh = parseLineHeight(cs);

        // Count visual lines via Range.getClientRects on non-empty text nodes
        const lineTops = [];
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        let tn;
        while ((tn = walker.nextNode())) {
            if (!tn.nodeValue || !tn.nodeValue.trim()) continue;
            if (tn.parentElement && tn.parentElement.closest('svg, .ic-inline-icon')) continue;
            const range = document.createRange();
            range.selectNodeContents(tn);
            for (const gr of range.getClientRects()) {
                if (gr.width < 1 || gr.height < 1) continue;
                const mid = (cs.writingMode || '').startsWith('vertical') ? gr.left + gr.width / 2 : gr.top + gr.height / 2;
                if (!lineTops.some(prev => Math.abs(prev - mid) < Math.max(4, lh * 0.4))) {
                    lineTops.push(mid);
                }
            }
        }
        const isSingleLine = lineTops.length <= 1 && !rawTxt.includes('\n');

        // Measure inner text box rect (subtracting element padding if box itself had padding)
        const pl = parseFloat(cs.paddingLeft) || 0;
        const pr = parseFloat(cs.paddingRight) || 0;
        const pt = parseFloat(cs.paddingTop) || 0;
        const pb = parseFloat(cs.paddingBottom) || 0;
        const innerR = {
            x: Math.round((r.left - cr.left + pl) * 10) / 10,
            y: Math.round((r.top - cr.top + pt) * 10) / 10,
            w: Math.max(4, Math.round((r.width - pl - pr) * 10) / 10),
            h: Math.max(4, Math.round((r.height - pt - pb) * 10) / 10),
        };
        const isCenteredBadge = el.classList.contains('ic-badge') || el.classList.contains('ic-shiny-badge') ||
            el.classList.contains('ic-arch-listicle-idx') || el.classList.contains('ic-step-num');
        const effectiveRect = isCenteredBadge ? relRect(r) : innerR;

        texts.push({
            node_id: el.getAttribute('data-ic-node') || (el.closest('[data-ic-node]')?.getAttribute('data-ic-node') || ''),
            name: (el.className || el.tagName).toString().split(' ')[0].slice(0, 40),
            text: rawTxt,
            rect: effectiveRect,
            font_size_px: parseFloat(cs.fontSize) || 16,
            font_weight: parseWeight(cs.fontWeight),
            font_style: cs.fontStyle || 'normal',
            font_family: cs.fontFamily || '',
            color_hex: rgbToHex(parseRgba(cs.color)) || '0F172A',
            text_align: isCenteredBadge ? 'center' : (cs.textAlign || 'left'),
            line_height_px: lh,
            writing_mode: cs.writingMode || 'horizontal-tb',
            is_single_line: isSingleLine,
            is_centered_badge: isCenteredBadge,
            runs: collectRuns(el, cs),
        });
    }

    return {
        canvas: { w: cw, h: ch, bg_hex: rgbToHex(bgRgba) || 'FFFFFF' },
        shapes,
        tables,
        texts,
        visuals,
    };
}"""


def extract_slide_dom_geometry(
    page: Any,
    *,
    canvas_selector: str = ".ic-stage-canvas",
    rasterize_display_titles: bool = False,
) -> dict[str, Any]:
    """Extract live Chromium DOM boxes, fonts, line metrics, tables, and transparent visual PNG slices."""
    data = page.evaluate(
        _DOM_EXTRACT_JS,
        {
            "canvasSelector": canvas_selector,
            "rasterizeDisplayTitles": bool(rasterize_display_titles),
        },
    )
    visuals_out: list[dict[str, Any]] = []
    for vis in data.get("visuals", ()):
        sid = vis.get("shot_id")
        if not sid:
            continue
        loc = page.locator(f'[data-ic-shot-id="{sid}"]').first
        try:
            png_bytes = loc.screenshot(type="png", omit_background=True, timeout=10000)
        except Exception:
            png_bytes = None
        if png_bytes:
            visuals_out.append({
                "layer": vis.get("layer", "content"),
                "name": vis.get("name", "visual"),
                "rect": vis["rect"],
                "png_bytes": png_bytes,
            })
    data["visuals"] = visuals_out
    return data


__all__ = ["extract_slide_dom_geometry"]
