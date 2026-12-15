"""Unified multi-medium export entrypoint (HTML, Portable HTML, WeChat HTML, PNG, PDF, PPTX)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

from ..html_engine.browser import BrowserRenderer
from .compiler import CompiledDocument, compile_spec
from .portable import build_portable_html
from .pptx_deck import write_pptx_deck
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


def export_artifact(
    source: Path | str | dict[str, Any],
    out_dir: Path | str,
    *,
    formats: Sequence[str] = ("html", "png"),
    preset: str | None = None,
    theme: str | None = None,
    font_mode: str | None = None,
    scale: int | None = None,
    overwrite: bool = True,
) -> dict[str, Any]:
    """Compile or ingest a local spec/HTML document and export one or more offline media targets."""
    fmts = [f.strip().lower() for f in formats if f.strip()]
    unknown = [f for f in fmts if f not in VALID_EXPORT_FORMATS]
    if unknown:
        raise ValueError(
            f"Unsupported export format(s): {unknown}. Valid: {', '.join(VALID_EXPORT_FORMATS)}"
        )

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

    if "wechat-html" in fmts:
        wc_path = out_path / "wechat.html"
        wc_width = min(compiled.preset.width, 780) if compiled.preset.name == "wechat-article" else 780
        wc_html = build_wechat_html(compiled.html, theme=compiled.theme_name, max_width=wc_width)
        wc_path.write_text(wc_html, encoding="utf8")
        outputs["wechat-html"] = str(wc_path)

    need_png = "png" in fmts or "pptx" in fmts
    need_pdf = "pdf" in fmts
    png_paths: list[Path] = []

    if need_png or need_pdf:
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

    if "pptx" in fmts:
        pptx_dest = out_path / ("deck.pptx" if compiled.kind == "deck" else "slide.pptx")
        deck_slides = [
            {
                "png_path": png_p,
                "title": compiled.slide_titles[i] if i < len(compiled.slide_titles) else f"Slide {i + 1}",
                "notes": compiled.slide_notes[i] if i < len(compiled.slide_notes) else "",
            }
            for i, png_p in enumerate(png_paths)
        ]
        write_pptx_deck(deck_slides, pptx_dest, theme=compiled.theme_name, title=compiled.title)
        outputs["pptx"] = str(pptx_dest)

    return {
        "ok": len(blocked) == 0,
        "kind": compiled.kind,
        "preset": compiled.preset.name,
        "theme": compiled.theme_name,
        "font_mode": compiled.font_mode,
        "slide_count": len(slide_html_paths),
        "out_dir": str(out_path),
        "outputs": outputs,
        "blocked_requests": sorted(set(blocked)),
    }


__all__ = ["VALID_EXPORT_FORMATS", "export_artifact"]
