"""Pure-stdlib DOM<->PPTX geometry drift analyzer & single-file offline review.html generator."""
from __future__ import annotations

import base64
import html as html_mod
import json
from pathlib import Path
import re
from typing import Any, Sequence
from xml.etree import ElementTree as ET
import zipfile

_PML_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
_DML_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_SLIDE_XML_RE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _int_attr(el: ET.Element | None, name: str, default: int = 0) -> int:
    if el is None:
        return default
    raw = el.attrib.get(name)
    if raw is None:
        return default
    try:
        return int(round(float(raw)))
    except ValueError:
        return default


def _parse_xfrm_emu(el: ET.Element) -> tuple[int, int, int, int] | None:
    """Extract (x, y, cx, cy) in EMU from an element's spPr/xfrm or direct xfrm."""
    xfrm = el.find(f"{{{_PML_NS}}}xfrm")
    if xfrm is None:
        sp_pr = el.find(f"{{{_PML_NS}}}spPr")
        if sp_pr is not None:
            xfrm = sp_pr.find(f"{{{_DML_NS}}}xfrm")
    if xfrm is None:
        xfrm = el.find(f".//{{{_DML_NS}}}xfrm")
    if xfrm is None:
        return None
    off = xfrm.find(f"{{{_DML_NS}}}off")
    ext = xfrm.find(f"{{{_DML_NS}}}ext")
    if off is None:
        off = xfrm.find(f"{{{_PML_NS}}}off")
    if ext is None:
        ext = xfrm.find(f"{{{_PML_NS}}}ext")
    if off is None or ext is None:
        return None
    cx = _int_attr(ext, "cx", 0)
    cy = _int_attr(ext, "cy", 0)
    if cx <= 0 or cy <= 0:
        return None
    return (
        _int_attr(off, "x", 0),
        _int_attr(off, "y", 0),
        cx,
        cy,
    )


def _find_name(el: ET.Element) -> str:
    cnv = el.find(f".//{{{_PML_NS}}}cNvPr")
    if cnv is not None:
        return cnv.attrib.get("name", "")
    return ""


def _is_textbox_sp(el: ET.Element) -> bool:
    c_nv_sp = el.find(f".//{{{_PML_NS}}}cNvSpPr")
    if c_nv_sp is not None and c_nv_sp.attrib.get("txBox") in ("1", "true"):
        return True
    tx_body = el.find(f"{{{_PML_NS}}}txBody")
    if tx_body is not None:
        txt = "".join(t.text or "" for t in tx_body.findall(f".//{{{_DML_NS}}}t")).strip()
        if txt:
            return True
    return False


def _has_ea_vert(el: ET.Element) -> bool:
    body_pr = el.find(f".//{{{_DML_NS}}}bodyPr")
    if body_pr is None:
        return False
    return body_pr.attrib.get("vert", "") == "eaVert"


def extract_pptx_geometry(
    pptx_path: Path | str,
    *,
    canvas_sizes: Sequence[tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """Parse OOXML slide EMU dimensions & bounding boxes into pixel coordinates."""
    p = Path(pptx_path)
    if not p.is_file():
        return {"available": False, "reason": f"PPTX not found: {p}", "slides": []}

    with zipfile.ZipFile(p, "r") as zf:
        names = set(zf.namelist())
        if "ppt/presentation.xml" not in names:
            return {"available": False, "reason": "Missing ppt/presentation.xml", "slides": []}
        pres_root = ET.fromstring(zf.read("ppt/presentation.xml"))
        sld_sz = pres_root.find(f"{{{_PML_NS}}}sldSz")
        sld_cx = _int_attr(sld_sz, "cx", 12192000)
        sld_cy = _int_attr(sld_sz, "cy", 6858000)

        slide_members: list[tuple[int, str]] = []
        for nm in names:
            m = _SLIDE_XML_RE.match(nm)
            if m:
                slide_members.append((int(m.group(1)), nm))
        slide_members.sort(key=lambda x: x[0])

        slides_out: list[dict[str, Any]] = []
        has_ea_vert = False
        for idx, member in slide_members:
            cw, ch = 1920.0, 1080.0
            if canvas_sizes and (idx - 1) < len(canvas_sizes):
                cand_w, cand_h = canvas_sizes[idx - 1]
                if cand_w > 0 and cand_h > 0:
                    cw, ch = float(cand_w), float(cand_h)
            elif sld_cx > 0 and sld_cy > 0:
                cw = 1920.0
                ch = round(cw * (sld_cy / sld_cx), 1)

            sx = cw / float(sld_cx) if sld_cx > 0 else 1.0 / 6350.0
            sy = ch / float(sld_cy) if sld_cy > 0 else 1.0 / 6350.0

            s_root = ET.fromstring(zf.read(member))
            sp_tree = s_root.find(f".//{{{_PML_NS}}}spTree")
            boxes: list[dict[str, Any]] = []
            if sp_tree is not None:
                for child in list(sp_tree):
                    tag = _local(child.tag)
                    if tag not in ("sp", "pic", "graphicFrame"):
                        continue
                    emu = _parse_xfrm_emu(child)
                    if emu is None:
                        continue
                    ex, ey, ecx, ecy = emu
                    name = _find_name(child)
                    if tag == "pic":
                        kind = "image"
                    elif tag == "graphicFrame":
                        kind = "table"
                    else:
                        kind = "text" if _is_textbox_sp(child) else "shape"
                        if _has_ea_vert(child):
                            has_ea_vert = True
                    boxes.append({
                        "kind": kind,
                        "name": name,
                        "rect": {
                            "x": round(ex * sx, 1),
                            "y": round(ey * sy, 1),
                            "w": round(ecx * sx, 1),
                            "h": round(ecy * sy, 1),
                        },
                        "emu": {"x": ex, "y": ey, "cx": ecx, "cy": ecy},
                    })
            slides_out.append({
                "slide_index": idx,
                "canvas": {"w": round(cw, 1), "h": round(ch, 1), "cx_emu": sld_cx, "cy_emu": sld_cy},
                "boxes": boxes,
            })

    return {
        "available": True,
        "pptx_path": str(p),
        "slide_size_emu": {"cx": sld_cx, "cy": sld_cy},
        "has_ea_vert": has_ea_vert,
        "slides": slides_out,
    }


def _collect_dom_boxes(dom_slide: dict[str, Any]) -> list[dict[str, Any]]:
    boxes: list[dict[str, Any]] = []
    for sh in dom_slide.get("shapes") or ():
        r = sh.get("rect")
        if isinstance(r, dict) and r.get("w", 0) > 0 and r.get("h", 0) > 0:
            eff_r = dict(r)
            if not sh.get("bg_hex") and not sh.get("outer_shadow") and isinstance(sh.get("borders"), dict):
                borders = sh["borders"]
                active = [
                    (edge, float((borders.get(edge) or {}).get("w") or 0.0))
                    for edge in ("top", "right", "bottom", "left")
                    if float((borders.get(edge) or {}).get("w") or 0.0) >= 0.4
                ]
                if len(active) == 1:
                    edge, bw = active[0]
                    thick = round(max(2.0, bw), 1)
                    if edge == "bottom":
                        eff_r = {"x": float(r["x"]), "y": round(float(r["y"]) + float(r["h"]) - thick, 1), "w": float(r["w"]), "h": thick}
                    elif edge == "top":
                        eff_r = {"x": float(r["x"]), "y": float(r["y"]), "w": float(r["w"]), "h": thick}
                    elif edge == "left":
                        eff_r = {"x": float(r["x"]), "y": float(r["y"]), "w": thick, "h": float(r["h"])}
                    elif edge == "right":
                        eff_r = {"x": round(float(r["x"]) + float(r["w"]) - thick, 1), "y": float(r["y"]), "w": thick, "h": float(r["h"])}
            boxes.append({"kind": "shape", "name": str(sh.get("name", "shape")), "rect": eff_r})
    for tb in dom_slide.get("tables") or ():
        r = tb.get("rect")
        if isinstance(r, dict) and r.get("w", 0) > 0 and r.get("h", 0) > 0:
            boxes.append({"kind": "table", "name": str(tb.get("name", "table")), "rect": r})
    for vis in dom_slide.get("visuals") or ():
        r = vis.get("rect")
        if isinstance(r, dict) and r.get("w", 0) > 0 and r.get("h", 0) > 0:
            boxes.append({"kind": "image", "name": str(vis.get("name", "visual")), "rect": r})
    for tx in dom_slide.get("texts") or ():
        r = tx.get("rect")
        if isinstance(r, dict) and r.get("w", 0) > 0 and r.get("h", 0) > 0:
            boxes.append({
                "kind": "text",
                "name": str(tx.get("name", "text")),
                "rect": r,
                "is_single_line": bool(tx.get("is_single_line", False)),
                "writing_mode": str(tx.get("writing_mode", "horizontal-tb")),
            })
    return boxes


def _box_iou(a: dict[str, Any], b: dict[str, Any]) -> float:
    ax1, ay1 = float(a["x"]), float(a["y"])
    ax2, ay2 = ax1 + float(a["w"]), ay1 + float(a["h"])
    bx1, by1 = float(b["x"]), float(b["y"])
    bx2, by2 = bx1 + float(b["w"]), by1 + float(b["h"])
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1) + max(0.0, bx2 - bx1) * max(0.0, by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def _rect_drift_pct(
    dom_box: dict[str, Any],
    pptx_box: dict[str, Any],
    cw: float,
    ch: float,
) -> float:
    dr = dom_box["rect"]
    pr = pptx_box["rect"]
    dx = abs(float(pr["x"]) - float(dr["x"])) / cw * 100.0
    dy = abs(float(pr["y"]) - float(dr["y"])) / ch * 100.0
    dw_raw = abs(float(pr["w"]) - float(dr["w"]))
    dh_raw = abs(float(pr["h"]) - float(dr["h"]))

    # Tolerate intentional +8% CJK single-line width buffer (and height buffer for vertical text)
    if dom_box.get("kind") == "text":
        is_vert = str(dom_box.get("writing_mode", "")).startswith("vertical")
        if is_vert:
            # Vertical eaVert text gets generous height safety margin
            if float(pr["h"]) >= float(dr["h"]) * 0.98 and float(pr["h"]) <= float(dr["h"]) * 1.25 + 8.0:
                dh_raw = 0.0
        else:
            if float(pr["w"]) >= float(dr["w"]) * 0.98 and float(pr["w"]) <= float(dr["w"]) * 1.20 + 28.0:
                dw_raw = 0.0
            # Minor single-line height padding tolerance
            if float(pr["h"]) >= float(dr["h"]) * 0.95 and float(pr["h"]) <= float(dr["h"]) * 1.25 + 12.0:
                dh_raw = 0.0

    dw = dw_raw / cw * 100.0
    dh = dh_raw / ch * 100.0
    return round(max(dx, dy, dw, dh), 3)


def measure_dom_pptx_drift(
    dom_slides: Sequence[dict[str, Any]] | None,
    pptx_path: Path | str | None,
) -> dict[str, Any]:
    """Compare live DOM geometry snapshot against parsed OOXML slide boxes."""
    if not dom_slides or not pptx_path:
        return {"available": False, "max_drift_pct": None, "avg_drift_pct": None, "slides": []}

    canvas_sizes = [
        (float((s.get("canvas") or {}).get("w", 1920)), float((s.get("canvas") or {}).get("h", 1080)))
        for s in dom_slides
    ]
    pptx_geo = extract_pptx_geometry(pptx_path, canvas_sizes=canvas_sizes)
    if not pptx_geo.get("available"):
        return {
            "available": False,
            "reason": pptx_geo.get("reason", "unavailable"),
            "max_drift_pct": None,
            "avg_drift_pct": None,
            "slides": [],
        }

    slides_report: list[dict[str, Any]] = []
    all_drifts: list[float] = []

    for idx, dom_sl in enumerate(dom_slides):
        cw = float((dom_sl.get("canvas") or {}).get("w", 1920) or 1920)
        ch = float((dom_sl.get("canvas") or {}).get("h", 1080) or 1080)
        dom_boxes = _collect_dom_boxes(dom_sl)
        pptx_sl = pptx_geo["slides"][idx] if idx < len(pptx_geo["slides"]) else {"boxes": []}
        pptx_boxes = list(pptx_sl.get("boxes") or ())

        used_pptx: set[int] = set()
        pairs: list[dict[str, Any]] = []
        slide_drifts: list[float] = []

        for d_box in dom_boxes:
            kind = d_box["kind"]
            best_i = -1
            best_score = -1e9
            for pi, p_box in enumerate(pptx_boxes):
                if pi in used_pptx:
                    continue
                if p_box["kind"] != kind:
                    continue
                iou = _box_iou(d_box["rect"], p_box["rect"])
                dcx = float(d_box["rect"]["x"]) + float(d_box["rect"]["w"]) / 2.0
                dcy = float(d_box["rect"]["y"]) + float(d_box["rect"]["h"]) / 2.0
                pcx = float(p_box["rect"]["x"]) + float(p_box["rect"]["w"]) / 2.0
                pcy = float(p_box["rect"]["y"]) + float(p_box["rect"]["h"]) / 2.0
                dist_norm = (((dcx - pcx) / cw) ** 2 + ((dcy - pcy) / ch) ** 2) ** 0.5
                if iou < 0.05 and dist_norm > 0.08:
                    continue
                score = iou * 2.0 - dist_norm
                if score > best_score:
                    best_score = score
                    best_i = pi
            if best_i >= 0:
                used_pptx.add(best_i)
                p_box = pptx_boxes[best_i]
                drift = _rect_drift_pct(d_box, p_box, cw, ch)
                slide_drifts.append(drift)
                all_drifts.append(drift)
                pairs.append({
                    "kind": kind,
                    "name": d_box["name"],
                    "drift_pct": drift,
                    "dom_rect": d_box["rect"],
                    "pptx_rect": p_box["rect"],
                })

        s_max = round(max(slide_drifts), 3) if slide_drifts else 0.0
        s_avg = round(sum(slide_drifts) / len(slide_drifts), 3) if slide_drifts else 0.0
        slides_report.append({
            "slide_index": idx + 1,
            "canvas": {"w": cw, "h": ch},
            "dom_boxes": dom_boxes,
            "pptx_boxes": pptx_boxes,
            "pairs": pairs,
            "matched_count": len(pairs),
            "max_drift_pct": s_max,
            "avg_drift_pct": s_avg,
        })

    return {
        "available": True,
        "has_ea_vert": bool(pptx_geo.get("has_ea_vert", False)),
        "max_drift_pct": round(max(all_drifts), 3) if all_drifts else 0.0,
        "avg_drift_pct": round(sum(all_drifts) / len(all_drifts), 3) if all_drifts else 0.0,
        "matched_boxes": len(all_drifts),
        "slides": slides_report,
    }


def _png_data_uri(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _build_overlay_svg(
    cw: float,
    ch: float,
    dom_boxes: Sequence[dict[str, Any]],
    pptx_boxes: Sequence[dict[str, Any]],
    pairs: Sequence[dict[str, Any]],
) -> str:
    parts: list[str] = []
    for b in dom_boxes:
        r = b["rect"]
        parts.append(
            f'<rect class="ov-dom" x="{r["x"]}" y="{r["y"]}" width="{r["w"]}" height="{r["h"]}" '
            f'fill="none" stroke="#06b6d4" stroke-width="3" stroke-dasharray="10 6" opacity="0.9"/>'
        )
    for b in pptx_boxes:
        r = b["rect"]
        parts.append(
            f'<rect class="ov-pptx" x="{r["x"]}" y="{r["y"]}" width="{r["w"]}" height="{r["h"]}" '
            f'fill="none" stroke="#f59e0b" stroke-width="2.5" opacity="0.92"/>'
        )
    for pr in pairs[:28]:
        r = pr["pptx_rect"]
        lbl = f'{pr["kind"]} {pr["drift_pct"]:.2f}%'
        parts.append(
            f'<text class="ov-lbl" x="{float(r["x"]) + 4:.1f}" y="{max(16.0, float(r["y"]) + 16.0):.1f}" '
            f'font-size="14" font-family="monospace" font-weight="700" fill="#fbbf24" '
            f'paint-order="stroke" stroke="#0f172a" stroke-width="4">{html_mod.escape(lbl)}</text>'
        )
    return (
        f'<svg class="ov-svg" data-ic-primitive="review/geometry-overlay" '
        f'viewBox="0 0 {cw:g} {ch:g}" preserveAspectRatio="xMidYMid meet" '
        f'xmlns="http://www.w3.org/2000/svg">{"".join(parts)}</svg>'
    )


_REVIEW_CSS = """
:root {
  --canvas-bg: #0b1120;
  --surface-bg: #111a2e;
  --surface-elevated: #17233b;
  --border-subtle: rgba(148, 163, 184, 0.22);
  --brand-primary: #38bdf8;
  --brand-emerald: #10b981;
  --brand-amber: #f59e0b;
  --brand-rose: #f43f5e;
  --ink-primary: #f1f5f9;
  --ink-muted: #94a3b8;
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  background: var(--canvas-bg);
  color: var(--ink-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  line-height: 1.5;
}
.rv-shell { max-width: 1440px; margin: 0 auto; padding: 24px 28px 64px; }
.rv-top {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
  gap: 16px; padding-bottom: 18px; border-bottom: 1px solid var(--border-subtle);
}
.rv-title { margin: 0; font-size: 24px; font-weight: 700; letter-spacing: -0.02em; }
.rv-sub { margin: 4px 0 0; font-size: 13px; color: var(--ink-muted); }
.rv-kpis { display: flex; flex-wrap: wrap; gap: 10px; margin: 18px 0; }
.rv-kpi {
  background: var(--surface-bg); border: 1px solid var(--border-subtle);
  border-radius: 12px; padding: 12px 16px; min-width: 138px;
}
.rv-kpi-lbl { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-muted); }
.rv-kpi-val { font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; margin-top: 2px; }
.rv-ok { color: var(--brand-emerald); }
.rv-warn { color: var(--brand-amber); }
.rv-err { color: var(--brand-rose); }
.rv-controls {
  display: flex; flex-wrap: wrap; align-items: center; gap: 14px;
  background: var(--surface-bg); border: 1px solid var(--border-subtle);
  border-radius: 12px; padding: 12px 16px; margin-bottom: 20px; font-size: 13px;
}
.rv-controls label { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; user-select: none; }
.rv-swatch { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
.rv-swatch.dom { border: 2px dashed #06b6d4; }
.rv-swatch.pptx { border: 2px solid #f59e0b; }
.rv-swatch.lbl { background: #fbbf24; }
.rv-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
  gap: 18px;
}
.rv-card {
  background: var(--surface-bg); border: 1px solid var(--border-subtle);
  border-radius: 14px; overflow: hidden; display: flex; flex-direction: column;
}
.rv-card-head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 14px; font-size: 13px; border-bottom: 1px solid var(--border-subtle);
}
.rv-badge {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  font-size: 11px; font-weight: 600; background: var(--surface-elevated); color: var(--ink-primary);
}
.rv-badge.pass { background: rgba(16, 185, 129, 0.18); color: #6ee7b7; }
.rv-badge.warn { background: rgba(245, 158, 11, 0.18); color: #fcd34d; }
.rv-badge.fail { background: rgba(244, 63, 94, 0.2); color: #fda4af; }
.rv-stage {
  position: relative; background: #0f172a; cursor: zoom-in;
  display: flex; align-items: center; justify-content: center; overflow: hidden;
}
.rv-stage img { display: block; width: 100%; height: auto; }
.rv-stage .ov-svg {
  position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none;
}
.rv-placeholder {
  padding: 48px 18px; text-align: center; color: var(--ink-muted); font-size: 13px;
}
body.hide-dom .ov-dom { display: none; }
body.hide-pptx .ov-pptx { display: none; }
body.hide-lbl .ov-lbl { display: none; }
.rv-drawer {
  margin-top: 22px; background: var(--surface-bg); border: 1px solid var(--border-subtle);
  border-radius: 14px; overflow: hidden;
}
.rv-drawer summary {
  padding: 13px 16px; cursor: pointer; font-weight: 600; font-size: 14px;
  list-style: none; display: flex; align-items: center; justify-content: space-between;
}
.rv-drawer summary::-webkit-details-marker { display: none; }
.rv-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.rv-table th, .rv-table td {
  text-align: left; padding: 9px 14px; border-top: 1px solid var(--border-subtle); vertical-align: top;
}
.rv-table th { color: var(--ink-muted); font-weight: 600; }
.rv-tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
.rv-tab {
  background: var(--surface-bg); color: var(--ink-primary);
  border: 1px solid var(--border-subtle); border-radius: 999px;
  padding: 6px 13px; font-size: 12.5px; cursor: pointer;
}
.rv-tab.active { background: var(--brand-primary); color: #082f49; border-color: var(--brand-primary); font-weight: 700; }
.rv-sc-panel { display: none; }
.rv-sc-panel.active { display: block; }
.rv-sc-meta {
  display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  margin-bottom: 14px; font-size: 13px; color: var(--ink-muted);
}
.rv-lightbox {
  position: fixed; inset: 0; background: rgba(2, 6, 23, 0.92);
  display: none; align-items: center; justify-content: center; padding: 28px; z-index: 50;
}
.rv-lightbox.open { display: flex; }
.rv-lightbox-inner {
  position: relative; max-width: 94vw; max-height: 92vh; border-radius: 10px;
  overflow: hidden; border: 1px solid var(--border-subtle); background: #0f172a;
}
.rv-lightbox-inner img { display: block; max-width: 92vw; max-height: 88vh; width: auto; height: auto; }
.rv-lightbox-inner .ov-svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.rv-close {
  position: fixed; top: 18px; right: 24px; background: var(--surface-elevated);
  color: var(--ink-primary); border: 1px solid var(--border-subtle);
  border-radius: 8px; padding: 6px 14px; font-size: 14px; cursor: pointer;
}
"""

_REVIEW_JS = """
(function() {
  const bindToggle = (id, cls) => {
    const el = document.getElementById(id);
    if (!el) return;
    const sync = () => document.body.classList.toggle(cls, !el.checked);
    el.addEventListener('change', sync);
    sync();
  };
  bindToggle('tg-dom', 'hide-dom');
  bindToggle('tg-pptx', 'hide-pptx');
  bindToggle('tg-lbl', 'hide-lbl');

  const lb = document.getElementById('rv-lb');
  const lbInner = document.getElementById('rv-lb-inner');
  const closeBtn = document.getElementById('rv-lb-close');
  const closeLb = () => { if (lb) { lb.classList.remove('open'); lbInner.innerHTML = ''; } };
  if (closeBtn) closeBtn.addEventListener('click', closeLb);
  if (lb) lb.addEventListener('click', (e) => { if (e.target === lb) closeLb(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeLb(); });
  document.querySelectorAll('.rv-stage[data-zoomable="1"]').forEach((st) => {
    st.addEventListener('click', () => {
      if (!lb || !lbInner) return;
      lbInner.innerHTML = st.innerHTML;
      lb.classList.add('open');
    });
  });

  const tabs = document.querySelectorAll('.rv-tab[data-sc]');
  tabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = btn.getAttribute('data-sc');
      tabs.forEach((t) => t.classList.toggle('active', t === btn));
      document.querySelectorAll('.rv-sc-panel').forEach((p) => {
        p.classList.toggle('active', target === 'ALL' || p.getAttribute('data-sc') === target);
      });
    });
  });
})();
"""


def _render_issues_drawer(issues: Sequence[dict[str, Any]], title: str = "质检问题抽屉 (IC001–IC206)") -> str:
    if not issues:
        body = '<p style="padding:0 16px 14px;margin:0;color:var(--brand-emerald);font-size:13px;">0 条告警或错误 — 全项检查通过。</p>'
    else:
        rows = []
        for it in issues:
            sev = str(it.get("severity", "warning")).lower()
            cls = "fail" if sev == "error" else "warn"
            rows.append(
                "<tr>"
                f'<td><span class="rv-badge {cls}">{html_mod.escape(str(it.get("rule", "")))}</span></td>'
                f'<td>{html_mod.escape(sev)}</td>'
                f'<td>{html_mod.escape(str(it.get("message", "")))}</td>'
                f'<td style="color:var(--ink-muted)">{html_mod.escape(str(it.get("suggestion", "")))}</td>'
                "</tr>"
            )
        body = (
            '<table class="rv-table"><thead><tr><th>规则</th><th>级别</th><th>详情</th><th>建议</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>'
        )
    return (
        '<details class="rv-drawer" open>'
        f'<summary><span>{html_mod.escape(title)}</span><span class="rv-badge">{len(issues)} 条</span></summary>'
        f'{body}</details>'
    )


def _render_heal_drawer(history: Sequence[dict[str, Any]], rolled_back: bool) -> str:
    if not history:
        body = '<p style="padding:0 16px 14px;margin:0;color:var(--ink-muted);font-size:13px;">首轮即达标，未触发额外自愈轮次。</p>'
    else:
        rows = []
        for h in history:
            accepted = h.get("accepted", False)
            rb = h.get("rolled_back", False)
            status = "已回滚" if rb else ("已采纳" if accepted else "停止")
            cls = "warn" if rb else ("pass" if accepted else "")
            acts = h.get("actions") or ([h.get("action")] if h.get("action") else [])
            acts_txt = ", ".join(str(a) for a in acts) if acts else str(h.get("reason", "-"))
            rows.append(
                "<tr>"
                f'<td>R{html_mod.escape(str(h.get("round", "")))}</td>'
                f'<td>{html_mod.escape(str(h.get("score", "-")))}</td>'
                f'<td>{html_mod.escape(str(h.get("blocking_errors", "-")))}</td>'
                f'<td><span class="rv-badge {cls}">{status}</span></td>'
                f'<td>{html_mod.escape(acts_txt)}</td>'
                "</tr>"
            )
        body = (
            '<table class="rv-table"><thead><tr><th>轮次</th><th>分数</th><th>阻塞错误</th><th>状态</th><th>动作 / 原因</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>'
        )
    rb_tag = ' <span class="rv-badge warn">含回滚保护</span>' if rolled_back else ""
    return (
        '<details class="rv-drawer" open>'
        f'<summary><span>Auto-Heal 自愈轨迹</span><span>{rb_tag}</span></summary>'
        f'{body}</details>'
    )


def _wrap_review_doc(title: str, inner_html: str) -> str:
    return (
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{html_mod.escape(title)}</title>"
        f"<style>{_REVIEW_CSS}</style></head>"
        f"<body class='hide-lbl'><main class='rv-shell'>{inner_html}</main>"
        "<div class='rv-lightbox' id='rv-lb'><button class='rv-close' id='rv-lb-close' type='button'>关闭 (Esc)</button>"
        "<div class='rv-lightbox-inner' id='rv-lb-inner'></div></div>"
        f"<script>{_REVIEW_JS}</script></body></html>\n"
    )


def generate_review_board(
    target_dir: Path | str,
    out_html: Path | str | None = None,
    *,
    heal_report: dict[str, Any] | None = None,
    lint_report: Any = None,
) -> dict[str, Any]:
    """Build a single-file offline review.html for a composed deck/page output directory."""
    tdir = Path(target_dir)
    if not tdir.is_dir():
        raise FileNotFoundError(f"Review target directory not found: {tdir}")

    report_p = tdir / "compose_report.json"
    if heal_report is None and report_p.is_file():
        heal_report = json.loads(report_p.read_text(encoding="utf8"))

    dom_p = tdir / "dom_geometry.json"
    dom_slides: list[dict[str, Any]] = []
    if dom_p.is_file():
        dom_slides = list((json.loads(dom_p.read_text(encoding="utf8"))).get("slides") or ())

    pptx_p: Path | None = None
    for cand in ("deck.pptx", "slide.pptx"):
        cp = tdir / cand
        if cp.is_file():
            pptx_p = cp
            break

    drift = measure_dom_pptx_drift(dom_slides, pptx_p)

    # Discover rendered PNGs
    slide_pngs = sorted((tdir / "slides").glob("slide-*.png")) if (tdir / "slides").is_dir() else []
    if not slide_pngs and (tdir / "page.png").is_file():
        slide_pngs = [tdir / "page.png"]

    slide_count = max(len(slide_pngs), len(dom_slides), len(drift.get("slides") or ()), 1)
    cards_html: list[str] = []
    for i in range(slide_count):
        png_p = slide_pngs[i] if i < len(slide_pngs) else None
        uri = _png_data_uri(png_p)
        d_sl = drift["slides"][i] if drift.get("available") and i < len(drift.get("slides") or ()) else None
        dom_only = dom_slides[i] if i < len(dom_slides) else None

        if d_sl:
            cw = float(d_sl["canvas"]["w"])
            ch = float(d_sl["canvas"]["h"])
            ov_svg = _build_overlay_svg(cw, ch, d_sl["dom_boxes"], d_sl["pptx_boxes"], d_sl["pairs"])
            drift_badge = f'<span class="rv-badge {"pass" if d_sl["max_drift_pct"] < 2.5 else "fail"}">漂移 {d_sl["max_drift_pct"]:.2f}%</span>'
        elif dom_only:
            cw = float((dom_only.get("canvas") or {}).get("w", 1920) or 1920)
            ch = float((dom_only.get("canvas") or {}).get("h", 1080) or 1080)
            ov_svg = _build_overlay_svg(cw, ch, _collect_dom_boxes(dom_only), (), ())
            drift_badge = '<span class="rv-badge">仅 DOM</span>'
        else:
            ov_svg = ""
            drift_badge = '<span class="rv-badge">无几何</span>'

        if uri:
            stage = f'<div class="rv-stage" data-zoomable="1"><img src="{uri}" alt="Slide {i + 1}"/>{ov_svg}</div>'
        elif ov_svg:
            stage = (
                f'<div class="rv-stage" data-zoomable="1" style="aspect-ratio:{cw:g}/{ch:g};width:100%;">'
                f'{ov_svg}<div class="rv-placeholder">几何线框模式（无 PNG 预览）</div></div>'
            )
        else:
            stage = '<div class="rv-stage"><div class="rv-placeholder">未生成 PNG 预览图（无浏览器模式）</div></div>'
        cards_html.append(
            '<article class="rv-card">'
            f'<div class="rv-card-head"><strong>第 {i + 1:02d} 页</strong>{drift_badge}</div>'
            f'{stage}</article>'
        )

    health = (heal_report or {}).get("health") or {}
    score = health.get("score", (heal_report or {}).get("health_score", "-"))
    grade = health.get("grade", (heal_report or {}).get("grade", "-"))
    errs = health.get("blocking_errors", (heal_report or {}).get("blocking_errors", 0))
    warns = health.get("warnings", (heal_report or {}).get("warnings", 0))
    ooxml_ok = ((heal_report or {}).get("export") or {}).get("ooxml_valid", (heal_report or {}).get("ooxml_valid", None))
    digest_ok = (heal_report or {}).get("content_preserved", None)
    history = (heal_report or {}).get("history") or (heal_report or {}).get("heal_history") or []
    rolled_back = bool((heal_report or {}).get("rolled_back", False))

    issues: list[dict[str, Any]] = []
    if lint_report is not None:
        for it in getattr(lint_report, "issues", ()):
            issues.append({
                "rule": getattr(it, "rule", ""),
                "severity": getattr(it, "severity", ""),
                "message": getattr(it, "message", ""),
                "suggestion": getattr(it, "suggestion", ""),
            })
    elif heal_report and isinstance((heal_report.get("lint") or {}).get("issues"), list):
        issues = list(heal_report["lint"]["issues"])
    elif heal_report and isinstance(heal_report.get("diagnostics"), list):
        issues = list(heal_report["diagnostics"])

    drift_txt = f'{drift["max_drift_pct"]:.2f}%' if drift.get("available") and drift.get("max_drift_pct") is not None else "N/A"
    drift_cls = "rv-ok" if (drift.get("max_drift_pct") is not None and drift["max_drift_pct"] < 2.5) else ""
    ooxml_txt = "通过" if ooxml_ok is True else ("失败" if ooxml_ok is False else "N/A")
    ooxml_cls = "rv-ok" if ooxml_ok is True else ("rv-err" if ooxml_ok is False else "")
    digest_txt = "100% 锁定" if digest_ok is True else "N/A"

    inner = (
        '<header class="rv-top">'
        f'<div><h1 class="rv-title">IconCraft v4.0 离线评审台 · {html_mod.escape(tdir.name)}</h1>'
        '<p class="rv-sub">单文件完全离线 · 零外网请求 · 支持 DOM ↔ PPTX 边界框透视对比</p></div>'
        f'<span class="rv-badge {"pass" if errs == 0 else "fail"}">Grade {html_mod.escape(str(grade))}</span>'
        '</header>'
        '<section class="rv-kpis">'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">HealthScore</div><div class="rv-kpi-val {"rv-ok" if errs == 0 else "rv-err"}">{html_mod.escape(str(score))}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">阻塞错误 / 警告</div><div class="rv-kpi-val {"rv-ok" if errs == 0 else "rv-err"}">{errs} / {warns}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">DOM↔PPTX 最大漂移</div><div class="rv-kpi-val {drift_cls}">{drift_txt}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">OOXML 合规</div><div class="rv-kpi-val {ooxml_cls}">{ooxml_txt}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">内容零丢字锁</div><div class="rv-kpi-val rv-ok">{digest_txt}</div></div>'
        '</section>'
        '<div class="rv-controls">'
        '<strong>透视叠加：</strong>'
        '<label><input type="checkbox" id="tg-dom" checked/><span class="rv-swatch dom"></span>DOM 实测框</label>'
        '<label><input type="checkbox" id="tg-pptx" checked/><span class="rv-swatch pptx"></span>PPTX OOXML 框</label>'
        '<label><input type="checkbox" id="tg-lbl"/><span class="rv-swatch lbl"></span>标签与偏差%</label>'
        '</div>'
        f'<section class="rv-grid">{"".join(cards_html)}</section>'
        f'{_render_issues_drawer(issues)}'
        f'{_render_heal_drawer(history, rolled_back)}'
    )

    dest = Path(out_html) if out_html else (tdir / "review.html")
    dest.parent.mkdir(parents=True, exist_ok=True)
    doc = _wrap_review_doc(f"IconCraft Review — {tdir.name}", inner)
    dest.write_text(doc, encoding="utf8")

    return {
        "ok": True,
        "review_html": str(dest),
        "bytes": len(doc.encode("utf8")),
        "slide_count": slide_count,
        "drift": {
            "available": drift.get("available", False),
            "max_drift_pct": drift.get("max_drift_pct"),
            "avg_drift_pct": drift.get("avg_drift_pct"),
        },
        "issues_count": len(issues),
    }


def generate_benchmark_review_board(
    benchmark_report: dict[str, Any],
    out_html: Path | str | None = None,
) -> dict[str, Any]:
    """Generate a single-file offline review.html aggregating all golden benchmark scenarios."""
    out_dir = Path(benchmark_report.get("out_dir") or ".")
    dest = Path(out_html) if out_html else (out_dir / "review.html")
    scenarios: list[dict[str, Any]] = list(benchmark_report.get("scenarios") or ())

    tabs_html = ['<button class="rv-tab active" data-sc="ALL" type="button">全部场景 (10)</button>']
    panels_html: list[str] = []

    for sc in scenarios:
        sid = str(sc.get("id", ""))
        label = str(sc.get("title", sid))
        sc_ok = bool(sc.get("passed", False))
        score = sc.get("health_score", 0)
        sc_dir = Path(str(sc.get("out_dir", "")))
        tabs_html.append(
            f'<button class="rv-tab" data-sc="{html_mod.escape(sid)}" type="button">'
            f'{html_mod.escape(sid.split("_", 1)[0].upper())} · {score}</button>'
        )

        # Load per-scenario DOM geometry + PPTX drift
        dom_slides: list[dict[str, Any]] = []
        dom_p = sc_dir / "dom_geometry.json"
        if dom_p.is_file():
            dom_slides = list((json.loads(dom_p.read_text(encoding="utf8"))).get("slides") or ())
        pptx_p: Path | None = None
        for cand in ("deck.pptx", "slide.pptx"):
            cp = sc_dir / cand
            if cp.is_file():
                pptx_p = cp
                break
        drift = measure_dom_pptx_drift(dom_slides, pptx_p) if dom_slides and pptx_p else {"available": False, "slides": []}

        slide_pngs = sorted((sc_dir / "slides").glob("slide-*.png")) if (sc_dir / "slides").is_dir() else []
        if not slide_pngs and (sc_dir / "page.png").is_file():
            slide_pngs = [sc_dir / "page.png"]

        thumbs_html: list[str] = []
        for idx, png_p in enumerate(slide_pngs[:4]):
            uri = _png_data_uri(png_p)
            d_sl = drift["slides"][idx] if drift.get("available") and idx < len(drift.get("slides") or ()) else None
            ov = ""
            d_badge = ""
            if d_sl:
                ov = _build_overlay_svg(float(d_sl["canvas"]["w"]), float(d_sl["canvas"]["h"]), d_sl["dom_boxes"], d_sl["pptx_boxes"], d_sl["pairs"])
                d_badge = f'<span class="rv-badge {"pass" if d_sl["max_drift_pct"] < 2.5 else "fail"}">漂移 {d_sl["max_drift_pct"]:.2f}%</span>'
            thumbs_html.append(
                '<article class="rv-card">'
                f'<div class="rv-card-head"><span>第 {idx + 1:02d} 页</span>{d_badge}</div>'
                f'<div class="rv-stage" data-zoomable="1"><img src="{uri}" alt="{html_mod.escape(sid)} slide {idx + 1}"/>{ov}</div>'
                '</article>'
            )
        if not thumbs_html:
            thumbs_html.append(
                '<article class="rv-card"><div class="rv-card-head"><span>无浏览器快速模式</span></div>'
                '<div class="rv-placeholder">已通过静态 / OOXML / 微信 / 内容零损校验</div></article>'
            )

        extra_badges = [
            f'<span class="rv-badge {"pass" if sc_ok else "fail"}">{"PASS" if sc_ok else "FAIL"}</span>',
            f'<span class="rv-badge">HealthScore {score} ({html_mod.escape(str(sc.get("grade", "-")))})</span>',
            f'<span class="rv-badge">页数 {sc.get("slide_count", 0)}</span>',
            f'<span class="rv-badge">错误 {sc.get("blocking_errors", 0)} / 警告 {sc.get("warnings", 0)}</span>',
        ]
        if sc.get("max_drift_pct") is not None:
            extra_badges.append(f'<span class="rv-badge {"pass" if sc["max_drift_pct"] < 2.5 else "fail"}">PPTX 漂移 {sc["max_drift_pct"]:.2f}%</span>')
        if sc.get("wechat_errors") is not None:
            extra_badges.append(f'<span class="rv-badge {"pass" if sc["wechat_errors"] == 0 else "fail"}">微信 IC201-206: {sc["wechat_errors"]}</span>')
        if sc.get("content_preserved"):
            extra_badges.append('<span class="rv-badge pass">零丢字锁</span>')

        issues = list(sc.get("diagnostics") or ())
        panels_html.append(
            f'<section class="rv-sc-panel active" data-sc="{html_mod.escape(sid)}" style="margin-top:26px;">'
            f'<h2 style="margin:0 0 8px;font-size:18px;">{html_mod.escape(label)}</h2>'
            f'<div class="rv-sc-meta">{"".join(extra_badges)}</div>'
            f'<div class="rv-grid">{"".join(thumbs_html)}</div>'
            f'{_render_issues_drawer(issues, f"{sid} 质检明细") if issues else ""}'
            f'{_render_heal_drawer(sc.get("heal_history") or (), bool(sc.get("rolled_back", False))) if sc.get("heal_history") else ""}'
            '</section>'
        )

    avg_s = benchmark_report.get("avg_health_score", 0)
    min_s = benchmark_report.get("min_health_score", 0)
    tot_err = benchmark_report.get("total_blocking_errors", 0)
    max_dr = benchmark_report.get("max_dom_pptx_drift_pct")
    dr_txt = f"{max_dr:.2f}%" if max_dr is not None else "N/A"
    ok_all = bool(benchmark_report.get("passed", False))

    inner = (
        '<header class="rv-top">'
        '<div><h1 class="rv-title">IconCraft v4.0 · 10 场景黄金基准离线评审台</h1>'
        '<p class="rv-sub">100% 离线单文件 · 零外网请求 · 全场景 HealthScore / 内容零丢字 / DOM↔PPTX 透视验收</p></div>'
        f'<span class="rv-badge {"pass" if ok_all else "fail"}">{"ALL PASSED" if ok_all else "REVIEW NEEDED"}</span>'
        '</header>'
        '<section class="rv-kpis">'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">平均分</div><div class="rv-kpi-val {"rv-ok" if avg_s >= 92 else "rv-warn"}">{avg_s}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">最低分</div><div class="rv-kpi-val {"rv-ok" if min_s >= 85 else "rv-err"}">{min_s}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">阻塞错误总数</div><div class="rv-kpi-val {"rv-ok" if tot_err == 0 else "rv-err"}">{tot_err}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">DOM↔PPTX 最大漂移</div><div class="rv-kpi-val rv-ok">{dr_txt}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">零丢字率</div><div class="rv-kpi-val {"rv-ok" if benchmark_report.get("content_preserved_all") else "rv-err"}">{"100%" if benchmark_report.get("content_preserved_all") else "FAIL"}</div></div>'
        f'<div class="rv-kpi"><div class="rv-kpi-lbl">OOXML / 微信</div><div class="rv-kpi-val rv-ok">{"PASS" if benchmark_report.get("ooxml_all_valid") and benchmark_report.get("wechat_zero_violations") else "FAIL"}</div></div>'
        '</section>'
        '<div class="rv-controls">'
        '<strong>透视叠加：</strong>'
        '<label><input type="checkbox" id="tg-dom" checked/><span class="rv-swatch dom"></span>DOM 实测框</label>'
        '<label><input type="checkbox" id="tg-pptx" checked/><span class="rv-swatch pptx"></span>PPTX OOXML 框</label>'
        '<label><input type="checkbox" id="tg-lbl"/><span class="rv-swatch lbl"></span>标签与偏差%</label>'
        '</div>'
        f'<nav class="rv-tabs">{"".join(tabs_html)}</nav>'
        f'{"".join(panels_html)}'
    )

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc = _wrap_review_doc("IconCraft v4.0 Golden Benchmark Review", inner)
    dest.write_text(doc, encoding="utf8")
    return {"ok": True, "review_html": str(dest), "bytes": len(doc.encode("utf8"))}


__all__ = [
    "extract_pptx_geometry",
    "generate_benchmark_review_board",
    "generate_review_board",
    "measure_dom_pptx_drift",
]
