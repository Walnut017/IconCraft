"""Unified multi-medium export entrypoint (HTML, Portable HTML, WeChat HTML, PNG, PDF, PPTX)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

from ..html_engine.browser import BrowserRenderer
from .compiler import CompiledDocument, compile_spec
from .ooxml_validator import validate_pptx
from .portable import build_portable_html
from .pptx_deck import write_editable_pptx_deck, write_pptx_deck
from .presets import CanvasPreset, get_preset
from .wechat import build_wechat_html

VALID_EXPORT_FORMATS: tuple[str, ...] = (
    "html",
    "portable-html",
    "wechat-html",
    "png",
    "pdf",
    "pptx",
)


def _collect_editable_asset_pngs(
    spec: dict[str, Any],
    out_path: Path,
    *,
    theme_name: str,
    renderer: BrowserRenderer | None,
) -> dict[tuple[int, str], bytes]:
    """Rasterize chart/diagram/shape/media blocks into crisp PNG bytes for browserless/fallback DrawingML slides."""
    from ..charts import render_chart
    from ..diagrams import (
        is_mermaid_sequence,
        mermaid_sequence_to_diagram_spec,
        mermaid_to_diagram_spec,
        normalize_diagram_spec,
        render_diagram_svg,
    )
    from ..media_vault import load_media
    from ..primitives import load_shape
    from ..tokens.system import get_theme
    from ..registry import get_registry

    is_ir = isinstance(spec.get("pages"), list)
    if is_ir:
        raw_slides = list(spec["pages"])
    elif isinstance(spec.get("slides"), list):
        raw_slides = list(spec["slides"])
    else:
        raw_slides = [spec]

    theme_obj = get_theme(theme_name)
    reg = get_registry()
    assets: dict[tuple[int, str], bytes] = {}
    tmp_dir = out_path / ".pptx_assets"

    def _svg_to_png(svg: str, tag: str, width: int = 960, height: int = 540) -> bytes | None:
        if renderer is None:
            return None
        tmp_dir.mkdir(parents=True, exist_ok=True)
        html_p = tmp_dir / f"{tag}.html"
        png_p = tmp_dir / f"{tag}.png"
        doc = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
            "html,body{margin:0;padding:0;background:transparent;display:flex;align-items:center;justify-content:center;}"
            "svg{max-width:100%;height:auto;display:block;}</style></head>"
            f"<body>{svg}</body></html>"
        )
        html_p.write_text(doc, "utf8")
        try:
            renderer.render(html_p, png_path=png_p, width=width, height=height, scale=2)
            if png_p.is_file():
                return png_p.read_bytes()
        except Exception:
            return None
        return None

    def _walk(s_idx: int, block: dict[str, Any], path_key: str) -> None:
        btype = str(block.get("type", "")).lower()
        if btype in ("grid", "row"):
            for ci, ch in enumerate(block.get("items") or block.get("blocks") or []):
                _walk(s_idx, ch, f"{path_key}.{ci}")
            return
        if btype in ("card", "magic_card") and isinstance(block.get("blocks"), list):
            for ci, ch in enumerate(block["blocks"]):
                _walk(s_idx, ch, f"{path_key}.{ci}")
            return

        tag = f"s{s_idx}_{path_key.replace('.', '_')}"
        if btype == "chart":
            svg = render_chart(str(block.get("chart") or block.get("kind") or "bar"), block, theme=theme_obj)
            png = _svg_to_png(svg, tag, width=800, height=460)
            if png:
                assets[(s_idx, path_key)] = png
        elif btype == "diagram":
            if block.get("mermaid"):
                mm = str(block["mermaid"])
                if is_mermaid_sequence(mm):
                    dspec = mermaid_sequence_to_diagram_spec(mm, title=str(block.get("title") or "Sequence"), style=theme_name)
                else:
                    dspec = mermaid_to_diagram_spec(mm, title=str(block.get("title") or "Flow"), style=theme_name)
                    if block.get("diagram_type"):
                        dspec["diagram_type"] = str(block["diagram_type"])
            elif isinstance(block.get("spec"), dict):
                dspec = dict(block["spec"])
                dspec.setdefault("style", theme_name)
            elif block.get("spec_path"):
                dspec = json.loads(Path(str(block["spec_path"])).read_text("utf8"))
                dspec.setdefault("style", theme_name)
            else:
                return
            svg, layout, _, _ = render_diagram_svg(normalize_diagram_spec(dspec), cat=reg.catalog, slot=tag)
            png = _svg_to_png(svg, tag, width=int(min(1200, max(640, layout.width))), height=int(min(760, max(360, layout.height))))
            if png:
                assets[(s_idx, path_key)] = png
        elif btype == "shape" and (block.get("shape") or block.get("ref")):
            svg = load_shape(str(block.get("shape") or block.get("ref")), primary=theme_obj.brand_primary, secondary=theme_obj.brand_secondary)
            png = _svg_to_png(svg, tag, width=800, height=320)
            if png:
                assets[(s_idx, path_key)] = png
        elif btype == "media":
            mid = str(block.get("media") or block.get("id") or block.get("ref") or "")
            if not mid:
                return
            raw, meta = load_media(mid)
            mime = meta.get("mime", "")
            if mime == "image/png":
                assets[(s_idx, path_key)] = raw
            elif mime == "image/svg+xml":
                png = _svg_to_png(raw.decode("utf8"), tag, width=800, height=450)
                if png:
                    assets[(s_idx, path_key)] = png

    for s_idx, sl in enumerate(raw_slides, 1):
        blocks = list(sl.get("blocks", ()))
        if not blocks and isinstance(sl.get("layers"), dict):
            for slot_items in (sl["layers"].get("L1_slots") or {}).values():
                if isinstance(slot_items, list):
                    blocks.extend(slot_items)
        for bi, blk in enumerate(blocks):
            _walk(s_idx, blk, str(bi))

    if tmp_dir.is_dir():
        import shutil as _shutil
        _shutil.rmtree(tmp_dir, ignore_errors=True)
    return assets


def export_artifact(
    source: Path | str | dict[str, Any],
    out_dir: Path | str,
    *,
    formats: Sequence[str] = ("html", "png"),
    preset: str | None = None,
    theme: str | None = None,
    font_mode: str | None = None,
    display_font: str | None = None,
    heading_font: str | None = None,
    body_font: str | None = None,
    art_direction: str | None = None,
    brand_ref: str | None = None,
    workspace_dir: Path | str | None = None,
    auto_paginate: bool | None = None,
    scale: int | None = None,
    pptx_mode: str = "image",
    rasterize_display_titles: bool = False,
    wechat_rasterize: bool = False,
    overwrite: bool = True,
) -> dict[str, Any]:
    """Compile or ingest a local spec/HTML document and export one or more offline media targets."""
    fmts = [f.strip().lower() for f in formats if f.strip()]
    unknown = [f for f in fmts if f not in VALID_EXPORT_FORMATS]
    if unknown:
        raise ValueError(
            f"Unsupported export format(s): {unknown}. Valid: {', '.join(VALID_EXPORT_FORMATS)}"
        )
    if pptx_mode not in ("image", "editable"):
        raise ValueError(f"Unsupported pptx_mode: {pptx_mode!r}. Use 'image' or 'editable'.")

    out_path = Path(out_dir)
    if out_path.exists() and not overwrite and any(out_path.iterdir()):
        raise ValueError(f"Output directory is not empty (pass overwrite=True): {out_path}")
    out_path.mkdir(parents=True, exist_ok=True)

    base_dir: Path | None = None
    if isinstance(source, dict):
        compiled = compile_spec(
            source,
            preset_override=preset,
            theme_override=theme,
            font_mode_override=font_mode,
            display_font_override=display_font,
            heading_font_override=heading_font,
            body_font_override=body_font,
            art_direction_override=art_direction,
            brand_ref_override=brand_ref,
            workspace_dir=workspace_dir,
            auto_paginate=auto_paginate,
        )
    else:
        src_p = Path(source)
        if not src_p.is_file():
            raise FileNotFoundError(f"Export source file not found: {src_p}")
        base_dir = src_p.parent
        if src_p.suffix.lower() == ".json":
            raw_spec = json.loads(src_p.read_text(encoding="utf8"))
            compiled = compile_spec(
                raw_spec,
                preset_override=preset,
                theme_override=theme,
                font_mode_override=font_mode,
                display_font_override=display_font,
                heading_font_override=heading_font,
                body_font_override=body_font,
                art_direction_override=art_direction,
                brand_ref_override=brand_ref,
                workspace_dir=workspace_dir or base_dir,
                auto_paginate=auto_paginate,
            )
        elif src_p.suffix.lower() in (".html", ".htm"):
            raw_html = src_p.read_text(encoding="utf8")
            chosen_preset: CanvasPreset = get_preset(preset or "doc-a4")
            chosen_theme = theme or "apple-minimal"
            compiled = CompiledDocument(
                kind="page",
                preset=chosen_preset,
                theme_name=chosen_theme,
                font_mode=font_mode or "modern-tech",
                title=src_p.stem,
                html=raw_html,
                slide_htmls=[raw_html],
                slide_titles=[src_p.stem],
                slide_notes=[""],
            )
        else:
            raise ValueError(f"Expected .json spec or .html file, got: {src_p}")

    eff_scale = scale if scale in (2, 3) else compiled.preset.default_scale
    outputs: dict[str, Any] = {}
    blocked: list[str] = []

    index_html = out_path / "index.html"
    if "html" in fmts or any(f in fmts for f in ("png", "pdf", "pptx")):
        index_html.write_text(compiled.html, encoding="utf8")
    if "html" in fmts:
        outputs["html"] = str(index_html)

    slide_html_paths: list[Path] = []
    if compiled.kind == "deck":
        slides_dir = out_path / "slides"
        slides_dir.mkdir(parents=True, exist_ok=True)
        for idx, shtml in enumerate(compiled.slide_htmls, 1):
            sp = slides_dir / f"slide-{idx:02d}.html"
            sp.write_text(shtml, encoding="utf8")
            slide_html_paths.append(sp)
        if "html" in fmts:
            outputs["slide_htmls"] = [str(p) for p in slide_html_paths]
    else:
        slide_html_paths = [index_html]

    if "portable-html" in fmts:
        port_path = out_path / "portable.html"
        port_html = build_portable_html(compiled.html, base_dir=base_dir, prune_fonts=True)
        port_path.write_text(port_html, encoding="utf8")
        outputs["portable-html"] = str(port_path)

    need_pptx_img = "pptx" in fmts and pptx_mode == "image"
    need_pptx_edit = "pptx" in fmts and pptx_mode == "editable"
    need_png = "png" in fmts or need_pptx_img
    need_pdf = "pdf" in fmts
    need_wechat_browser = "wechat-html" in fmts and wechat_rasterize
    png_paths: list[Path] = []
    editable_assets: dict[tuple[int, str], bytes] = {}
    dom_slides: list[dict[str, Any]] | None = None

    if need_png or need_pdf or need_wechat_browser or (need_pptx_edit and compiled.source_spec is not None):
        with BrowserRenderer() as renderer:
            if need_png:
                for idx, s_html_p in enumerate(slide_html_paths, 1):
                    png_dest = (
                        (out_path / "slides" / f"slide-{idx:02d}.png")
                        if compiled.kind == "deck"
                        else (out_path / "page.png")
                    )
                    rep = renderer.render(
                        s_html_p,
                        png_path=png_dest,
                        width=compiled.preset.width,
                        height=compiled.preset.height if compiled.preset.is_fixed_height else None,
                        scale=eff_scale,
                        allow_local_scripts=compiled.needs_local_scripts,
                        wait_selector=compiled.wait_selector,
                    )
                    blocked.extend(rep.get("blocked_requests", []))
                    png_paths.append(png_dest)
                if "png" in fmts:
                    outputs["png"] = [str(p) for p in png_paths] if compiled.kind == "deck" else str(png_paths[0])

            if need_pdf:
                pdf_dest = out_path / ("deck.pdf" if compiled.kind == "deck" else "document.pdf")
                pdf_h = compiled.preset.height if compiled.preset.is_fixed_height else 1754
                rep = renderer.render(
                    index_html,
                    pdf_path=pdf_dest,
                    width=compiled.preset.width,
                    height=pdf_h,
                    scale=eff_scale,
                    allow_local_scripts=compiled.needs_local_scripts,
                    wait_selector=compiled.wait_selector,
                )
                blocked.extend(rep.get("blocked_requests", []))
                outputs["pdf"] = str(pdf_dest)

            if need_pptx_edit and compiled.source_spec is not None:
                # Prefer Master DOM-Measured Parity v2 when Playwright is available
                extracted: list[dict[str, Any]] = []
                dom_ok = True
                dom_h = compiled.preset.height if compiled.preset.is_fixed_height else 1080
                for s_html_p in slide_html_paths:
                    try:
                        d_info = renderer.extract_dom_slide(
                            s_html_p,
                            width=compiled.preset.width,
                            height=dom_h,
                            scale=eff_scale,
                            allow_local_scripts=compiled.needs_local_scripts,
                            wait_selector=compiled.wait_selector,
                            rasterize_display_titles=rasterize_display_titles,
                        )
                    except Exception:
                        d_info = None
                    if d_info is None:
                        dom_ok = False
                        break
                    blocked.extend(d_info.get("blocked_requests", []))
                    extracted.append(d_info)
                if dom_ok and extracted:
                    dom_slides = extracted
                    slim_dom = []
                    for ds in extracted:
                        slim_dom.append({
                            "canvas": ds.get("canvas", {}),
                            "shapes": ds.get("shapes", []),
                            "tables": ds.get("tables", []),
                            "texts": ds.get("texts", []),
                            "visuals": [
                                {"layer": v.get("layer", "content"), "name": v.get("name", "visual"), "rect": v.get("rect", {})}
                                for v in (ds.get("visuals") or ())
                            ],
                        })
                    geom_path = out_path / "dom_geometry.json"
                    geom_path.write_text(json.dumps({"slides": slim_dom}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
                    outputs["dom_geometry"] = str(geom_path)
                else:
                    editable_assets = _collect_editable_asset_pngs(
                        compiled.ir or compiled.source_spec,
                        out_path,
                        theme_name=compiled.theme_name,
                        renderer=renderer if renderer.executable else None,
                    )

            if need_wechat_browser:
                wc_path = out_path / "wechat.html"
                wc_width = min(compiled.preset.width, 780) if compiled.preset.name == "wechat-article" else 780
                wc_html = build_wechat_html(
                    compiled.html,
                    theme=compiled.theme_name,
                    max_width=wc_width,
                    rasterize_complex=True,
                    renderer=renderer if renderer.executable else None,
                    asset_out_dir=out_path / "wechat_assets",
                )
                wc_path.write_text(wc_html, encoding="utf8")
                outputs["wechat-html"] = str(wc_path)

    if "wechat-html" in fmts and "wechat-html" not in outputs:
        wc_path = out_path / "wechat.html"
        wc_width = min(compiled.preset.width, 780) if compiled.preset.name == "wechat-article" else 780
        wc_html = build_wechat_html(compiled.html, theme=compiled.theme_name, max_width=wc_width)
        wc_path.write_text(wc_html, encoding="utf8")
        outputs["wechat-html"] = str(wc_path)

    if "pptx" in fmts:
        pptx_dest = out_path / ("deck.pptx" if compiled.kind == "deck" else "slide.pptx")
        spec_for_pptx = compiled.ir or compiled.source_spec
        if pptx_mode == "editable" and spec_for_pptx is not None:
            write_editable_pptx_deck(
                spec_for_pptx,
                pptx_dest,
                asset_pngs=editable_assets,
                dom_slides=dom_slides,
                theme=compiled.theme_name,
                title=compiled.title,
                validate=True,
            )
            outputs["pptx_engine"] = "dom-measured-v2" if dom_slides else "stdlib-fallback"
        else:
            deck_slides = [
                {
                    "png_path": png_p,
                    "title": compiled.slide_titles[i] if i < len(compiled.slide_titles) else f"Slide {i + 1}",
                    "notes": compiled.slide_notes[i] if i < len(compiled.slide_notes) else "",
                }
                for i, png_p in enumerate(png_paths)
            ]
            write_pptx_deck(deck_slides, pptx_dest, theme=compiled.theme_name, title=compiled.title, validate=True)
            outputs["pptx_engine"] = "image-snapshot"
        outputs["pptx"] = str(pptx_dest)
        outputs["pptx_mode"] = pptx_mode
        outputs["ooxml_valid"] = validate_pptx(pptx_dest).ok

    return {
        "ok": len(blocked) == 0,
        "kind": compiled.kind,
        "preset": compiled.preset.name,
        "theme": compiled.theme_name,
        "font_mode": compiled.font_mode,
        "slide_count": len(slide_html_paths),
        "pagination_log": compiled.pagination_log,
        "out_dir": str(out_path),
        "outputs": outputs,
        "blocked_requests": sorted(set(blocked)),
    }


__all__ = ["VALID_EXPORT_FORMATS", "export_artifact"]
