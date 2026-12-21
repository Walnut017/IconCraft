"""Bounded deterministic auto-heal engine (<=2 rounds) with strict monotonic rollback & zero-loss lock."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any, Callable, Sequence

from ..composer import (
    DocumentIR,
    assess_page_budget,
    content_digest,
    normalize_to_ir,
    solve_document_pagination,
)
from ..export import export_artifact, validate_pptx
from ..lint import lint_path, lint_wechat_html
from .director import plan_document

_INLINE_TINY_FONT_RE = re.compile(r"font-size\s*:\s*([0-9.]+)\s*px\s*;?", re.I)
_INLINE_COLOR_RE = re.compile(r"(?:^|(?<=;))\s*(?:color|background(?:-color)?)\s*:\s*[^;\"']+;?", re.I)
_EXT_URL_ATTR_RE = re.compile(r"""((?:src|href)\s*=\s*["'])https?://[^"']+(["'])""", re.I)
_EXT_CSS_URL_RE = re.compile(r"""url\(\s*["']?https?://[^"')]+["']?\s*\)""", re.I)


def ir_state_hash(ir: DocumentIR) -> str:
    """Deterministic SHA-256 fingerprint of an entire DocumentIR state."""
    raw = json.dumps(ir.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf8")
    return hashlib.sha256(raw).hexdigest()


def compute_health_score(
    lint_report: Any,
    *,
    ooxml_ok: bool = True,
    wechat_report: Any = None,
    budgets: Sequence[Any] = (),
    target_score: float = 92.0,
) -> dict[str, Any]:
    """Compute a bounded 0-100 HealthScore from static/browser lint, WeChat 2026, OOXML, and budgets."""
    score = 100.0
    errors = int(getattr(lint_report, "error_count", 0)) if lint_report else 0
    warnings = int(getattr(lint_report, "warning_count", 0)) if lint_report else 0

    if wechat_report is not None:
        errors += int(getattr(wechat_report, "error_count", 0))
        warnings += int(getattr(wechat_report, "warning_count", 0))

    if not ooxml_ok:
        errors += 1
        score -= 20.0

    lint_err_count = int(getattr(lint_report, "error_count", 0)) if lint_report else 0
    wc_err_count = int(getattr(wechat_report, "error_count", 0)) if wechat_report else 0
    score -= (lint_err_count + wc_err_count) * 18.0
    score -= warnings * 6.0

    overloaded = sum(
        1 for b in budgets
        if not getattr(b, "is_fluid", False)
        and (bool(getattr(b, "needs_split", False)) or getattr(b, "load_ratio", 0.0) > 1.35)
    )
    score -= overloaded * 5.0
    score = round(max(0.0, min(100.0, score)), 1)

    if score >= 95 and errors == 0:
        grade = "A+"
    elif score >= 92 and errors == 0:
        grade = "A"
    elif score >= 82 and errors == 0:
        grade = "B"
    elif score >= 70:
        grade = "C"
    else:
        grade = "D"

    return {
        "score": score,
        "blocking_errors": errors,
        "warnings": warnings,
        "overloaded_pages": overloaded,
        "passed": score >= target_score and errors == 0,
        "grade": grade,
    }


def _strip_tiny_inline_font(html_str: str) -> str:
    def _repl(m: re.Match[str]) -> str:
        val = float(m.group(1))
        return "" if val < 20.0 else m.group(0)
    return _INLINE_TINY_FONT_RE.sub(_repl, html_str)


def _walk_html_fields(items: list[dict[str, Any]], fn: Callable[[str], str]) -> bool:
    changed = False
    for node in items:
        if not isinstance(node, dict):
            continue
        for hk in ("html", "body_html"):
            if hk in node and isinstance(node[hk], str):
                updated = fn(node[hk])
                if updated != node[hk]:
                    node[hk] = updated
                    changed = True
        for ck in ("items", "blocks"):
            sub = node.get(ck)
            if isinstance(sub, list) and _walk_html_fields(sub, fn):
                changed = True
    return changed


def _apply_heal_playbook(
    ir: DocumentIR,
    issues: Sequence[Any],
    *,
    round_idx: int,
) -> tuple[DocumentIR, list[str]]:
    """Apply deterministic, zero-loss repair actions derived from lint/budget diagnostics."""
    before_digest = content_digest(ir)
    cand = copy.deepcopy(ir)
    actions: list[str] = []

    rules = {str(getattr(i, "rule", "")) for i in issues}
    msgs = " ".join(str(getattr(i, "message", "")) for i in issues).lower()
    budgets = [assess_page_budget(p, cand.canvas_preset) for p in cand.pages]
    has_overload = any(b.needs_split for b in budgets)

    # 1. Text wall / overflow / clip / low whitespace -> paginate first, then compact density
    if has_overload or "IC106" in rules or "IC102" in rules or "IC104" in rules:
        if has_overload or "text load" in msgs or "overflow" in msgs or "clip" in msgs:
            split_ir, pag_log = solve_document_pagination(cand, auto_paginate=True)
            if len(split_ir.pages) > len(cand.pages):
                cand = split_ir
                actions.append(f"auto_paginate:{len(ir.pages)}->{len(cand.pages)}")
            elif pag_log:
                cand = split_ir
                actions.append("density_compact_from_budget")
        if "dead-space" in msgs:
            for p in cand.pages:
                if p.density != "airy":
                    p.density = "airy"
                    actions.append(f"density_airy:{p.page_id}")
        elif round_idx >= 1 and not any(a.startswith("auto_paginate") for a in actions):
            if "IC102" in rules or "IC104" in rules:
                for p in cand.pages:
                    if p.density != "compact":
                        p.density = "compact"
                        actions.append(f"density_compact:{p.page_id}")

    # 2. Tiny body font (IC105) -> restore balanced density & strip inline tiny px sizes
    if "IC105" in rules:
        for p in cand.pages:
            if p.density == "compact":
                p.density = "balanced"
                actions.append(f"restore_balanced_font:{p.page_id}")
            for sl in p.l1_slots.values():
                if isinstance(sl, list) and _walk_html_fields(sl, _strip_tiny_inline_font):
                    actions.append(f"strip_tiny_inline_font:{p.page_id}")

    # 3. External URL (IC001 / IC002) -> sanitize raw html blocks
    if "IC001" in rules or "IC002" in rules:
        def _strip_ext(s: str) -> str:
            s2 = _EXT_URL_ATTR_RE.sub(r"\1\2", s)
            return _EXT_CSS_URL_RE.sub("none", s2)
        for p in cand.pages:
            for sl in p.l1_slots.values():
                if isinstance(sl, list) and _walk_html_fields(sl, _strip_ext):
                    actions.append(f"strip_external_urls:{p.page_id}")

    # 4. Contrast failure (IC101 / IC005) -> strip inline color/background overrides in raw HTML
    if "IC101" in rules or "IC005" in rules:
        def _strip_inline_colors(s: str) -> str:
            return _INLINE_COLOR_RE.sub("", s)
        for p in cand.pages:
            for sl in p.l1_slots.values():
                if isinstance(sl, list) and _walk_html_fields(sl, _strip_inline_colors):
                    actions.append(f"strip_inline_colors:{p.page_id}")

    # Enforce strict zero-loss content preservation invariant
    if content_digest(cand) != before_digest:
        return copy.deepcopy(ir), []
    return cand, actions


def _promote_dir(src_dir: Path, dst_dir: Path) -> None:
    if dst_dir.exists():
        shutil.rmtree(dst_dir, ignore_errors=True)
    shutil.copytree(src_dir, dst_dir)


def _rewrite_paths_to_out(outputs: dict[str, Any], src_dir: Path, dst_dir: Path) -> dict[str, Any]:
    src_s = str(src_dir.resolve())
    dst_s = str(dst_dir.resolve())

    def _rw(v: Any) -> Any:
        if isinstance(v, str) and v.startswith(src_s):
            return dst_s + v[len(src_s):]
        if isinstance(v, list):
            return [_rw(x) for x in v]
        return v

    return {k: _rw(v) for k, v in outputs.items()}


def compose_and_heal(
    source: str | dict[str, Any] | Path,
    out_dir: Path | str,
    *,
    formats: Sequence[str] = ("html", "png"),
    intent: str | None = None,
    preset: str | None = None,
    art_direction: str | None = None,
    theme: str | None = None,
    font_mode: str | None = None,
    brand_ref: str | None = None,
    pptx_mode: str = "editable",
    auto_paginate: bool = True,
    max_heal_rounds: int = 2,
    target_score: float = 92.0,
    browser_lint: bool = True,
    rasterize_display_titles: bool = False,
    wechat_rasterize: bool = False,
    workspace_dir: Path | str | None = None,
    _eval_hook: Callable[[int, DocumentIR, dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Plan (if needed), export, lint, and bounded-heal (<=2 rounds) with strict monotonic rollback."""
    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)
    eff_rounds = max(0, min(2, int(max_heal_rounds)))
    fmts = tuple(f.strip().lower() for f in formats if f.strip())

    # Step 0: Plan from Markdown/outline or normalize raw IR/PageSpec/DeckSpec
    is_ir_or_spec_dict = isinstance(source, dict) and (
        source.get("schema_version") == "4.0"
        or isinstance(source.get("pages"), list)
        or isinstance(source.get("slides"), list)
        or isinstance(source.get("blocks"), list)
    )
    if isinstance(source, Path) and source.suffix.lower() == ".json":
        loaded = json.loads(source.read_text(encoding="utf8"))
        plan_info = None
        if isinstance(loaded, dict) and (loaded.get("schema_version") == "4.0" or isinstance(loaded.get("pages"), list) or isinstance(loaded.get("slides"), list) or isinstance(loaded.get("blocks"), list)):
            ir = normalize_to_ir(
                loaded,
                preset_override=preset,
                theme_override=theme,
                font_mode_override=font_mode,
                art_direction_override=art_direction,
            )
            if brand_ref:
                from .brand import BrandKit as _BrandKit
                ir.brand_ref = brand_ref.brand_id if isinstance(brand_ref, _BrandKit) else str(brand_ref)
            if auto_paginate:
                ir, _ = solve_document_pagination(ir, auto_paginate=True)
        else:
            plan_info = plan_document(
                loaded,
                intent=intent, preset=preset, art_direction=art_direction,
                theme=theme, font_mode=font_mode, brand_ref=brand_ref,
                auto_paginate=auto_paginate, workspace_dir=workspace_dir,
            )
            ir = normalize_to_ir(plan_info["ir"])
    elif is_ir_or_spec_dict:
        plan_info = None
        ir = normalize_to_ir(
            source,  # type: ignore[arg-type]
            preset_override=preset,
            theme_override=theme,
            font_mode_override=font_mode,
            art_direction_override=art_direction,
        )
        if brand_ref:
            from .brand import BrandKit as _BrandKit
            ir.brand_ref = brand_ref.brand_id if isinstance(brand_ref, _BrandKit) else str(brand_ref)
        if auto_paginate:
            ir, _ = solve_document_pagination(ir, auto_paginate=True)
    else:
        plan_info = plan_document(
            source,
            intent=intent, preset=preset, art_direction=art_direction,
            theme=theme, font_mode=font_mode, brand_ref=brand_ref,
            auto_paginate=auto_paginate, workspace_dir=workspace_dir,
        )
        ir = normalize_to_ir(plan_info["ir"])

    initial_digest = content_digest(ir)
    seen_hashes: set[str] = {ir_state_hash(ir)}

    def _evaluate(cand_ir: DocumentIR, stage_dir: Path, round_no: int) -> dict[str, Any]:
        exp = export_artifact(
            cand_ir.to_dict(),
            stage_dir,
            formats=fmts,
            brand_ref=brand_ref or cand_ir.brand_ref,
            workspace_dir=workspace_dir,
            auto_paginate=False,
            pptx_mode=pptx_mode,
            rasterize_display_titles=rasterize_display_titles,
            wechat_rasterize=wechat_rasterize,
            overwrite=True,
        )
        html_targets: list[Path] = []
        if "slide_htmls" in exp["outputs"]:
            html_targets = [Path(p) for p in exp["outputs"]["slide_htmls"]]
        elif "html" in exp["outputs"]:
            html_targets = [Path(exp["outputs"]["html"])]

        all_issues: list[Any] = []
        err_total = 0
        warn_total = 0
        for ht in html_targets:
            rep = lint_path(ht, strict=True, browser=browser_lint, theme=exp["theme"])
            all_issues.extend(rep.issues)
            err_total += rep.error_count
            warn_total += rep.warning_count

        class _AggRep:
            error_count = err_total
            warning_count = warn_total

        wc_rep = None
        if "wechat-html" in exp["outputs"]:
            wc_text = Path(exp["outputs"]["wechat-html"]).read_text(encoding="utf8")
            wc_rep = lint_wechat_html(wc_text, filename=str(exp["outputs"]["wechat-html"]), strict=True)
            all_issues.extend(wc_rep.issues)

        ooxml_ok = True
        if "pptx" in exp["outputs"]:
            ooxml_ok = validate_pptx(exp["outputs"]["pptx"]).ok

        budgets = [assess_page_budget(p, cand_ir.canvas_preset) for p in cand_ir.pages]
        hs = compute_health_score(
            _AggRep(),
            ooxml_ok=ooxml_ok,
            wechat_report=wc_rep,
            budgets=budgets,
            target_score=target_score,
        )
        if _eval_hook is not None:
            hs = _eval_hook(round_no, cand_ir, hs)

        return {
            "export": exp,
            "health": hs,
            "issues": all_issues,
            "ooxml_ok": ooxml_ok,
        }

    # Round 0 baseline rendered into out_path
    best_ir = copy.deepcopy(ir)
    best = _evaluate(best_ir, out_path, 0)
    history: list[dict[str, Any]] = [{
        "round": 0,
        "action": "initial_compose",
        "score": best["health"]["score"],
        "blocking_errors": best["health"]["blocking_errors"],
        "warnings": best["health"]["warnings"],
        "accepted": True,
        "rolled_back": False,
    }]
    rounds_run = 0
    rolled_back = False

    with tempfile.TemporaryDirectory(prefix="ic_heal_") as tmp_root:
        for r_idx in range(1, eff_rounds + 1):
            if best["health"]["passed"] and best["health"].get("overloaded_pages", 0) == 0:
                break
            cand_ir, actions = _apply_heal_playbook(best_ir, best["issues"], round_idx=r_idx)
            if not actions:
                history.append({"round": r_idx, "action": "stopped_no_playbook_match", "accepted": False, "rolled_back": False})
                break
            if content_digest(cand_ir) != initial_digest:
                history.append({"round": r_idx, "action": "blocked_content_digest_mismatch", "accepted": False, "rolled_back": True})
                rolled_back = True
                break
            c_hash = ir_state_hash(cand_ir)
            if c_hash in seen_hashes:
                history.append({"round": r_idx, "action": "stopped_cycle_or_noop", "accepted": False, "rolled_back": False})
                break
            seen_hashes.add(c_hash)
            rounds_run = r_idx

            cand_dir = Path(tmp_root) / f"round_{r_idx}"
            cand_eval = _evaluate(cand_ir, cand_dir, r_idx)

            cur_b = best["health"]["blocking_errors"]
            cur_s = best["health"]["score"]
            new_b = cand_eval["health"]["blocking_errors"]
            new_s = cand_eval["health"]["score"]
            strictly_better = (new_b < cur_b) or (new_b == cur_b and new_s > cur_s)

            if strictly_better:
                _promote_dir(cand_dir, out_path)
                cand_eval["export"]["outputs"] = _rewrite_paths_to_out(cand_eval["export"]["outputs"], cand_dir, out_path)
                best_ir = cand_ir
                best = cand_eval
                history.append({
                    "round": r_idx,
                    "actions": actions,
                    "score": new_s,
                    "blocking_errors": new_b,
                    "warnings": cand_eval["health"]["warnings"],
                    "accepted": True,
                    "rolled_back": False,
                })
            else:
                rolled_back = True
                history.append({
                    "round": r_idx,
                    "actions": actions,
                    "score": new_s,
                    "blocking_errors": new_b,
                    "warnings": cand_eval["health"]["warnings"],
                    "accepted": False,
                    "rolled_back": True,
                    "reason": f"Candidate ({new_s}, errs={new_b}) did not strictly improve baseline ({cur_s}, errs={cur_b}).",
                })
                break

    final_digest = content_digest(best_ir)
    if final_digest != initial_digest:
        raise RuntimeError(f"Auto-Heal violated content_digest invariant: {initial_digest[:12]} != {final_digest[:12]}")

    ir_file = out_path / "ir.json"
    ir_file.write_text(json.dumps(best_ir.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf8")

    outputs = dict(best["export"]["outputs"])
    raw_png = outputs.get("png")
    preview_images = [raw_png] if isinstance(raw_png, str) else list(raw_png or ())
    diagnostics_full = [
        {
            "rule": str(getattr(i, "rule", "")),
            "severity": str(getattr(i, "severity", "")),
            "message": str(getattr(i, "message", "")),
            "suggestion": str(getattr(i, "suggestion", "")),
            "file": str(getattr(i, "file", "")),
            "line": int(getattr(i, "line", 0) or 0),
        }
        for i in best["issues"]
    ]
    diagnostics = [
        {"rule": d["rule"], "severity": d["severity"], "message": d["message"]}
        for d in diagnostics_full[:12]
    ]

    report_payload = {
        "ok": bool(best["export"]["ok"]) and best["health"]["blocking_errors"] == 0,
        "health": dict(best["health"]),
        "health_score": best["health"]["score"],
        "grade": best["health"]["grade"],
        "passed_target": best["health"]["passed"],
        "blocking_errors": best["health"]["blocking_errors"],
        "warnings": best["health"]["warnings"],
        "rounds_run": rounds_run,
        "best_round": max((h["round"] for h in history if h.get("accepted")), default=0),
        "rolled_back": rolled_back,
        "history": history,
        "content_preserved": True,
        "content_digest_before": initial_digest,
        "content_digest_after": final_digest,
        "lint": {
            "error_count": int(best["health"].get("blocking_errors", 0)),
            "warning_count": int(best["health"].get("warnings", 0)),
            "issues": diagnostics_full,
        },
        "export": {
            "ok": bool(best["export"]["ok"]),
            "preset": best["export"]["preset"],
            "theme": best["export"]["theme"],
            "font_mode": best["export"]["font_mode"],
            "slide_count": best["export"]["slide_count"],
            "ooxml_valid": best["ooxml_ok"],
            "outputs": outputs,
            "blocked_requests": best["export"]["blocked_requests"],
        },
    }
    report_file = out_path / "compose_report.json"
    report_file.write_text(json.dumps(report_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf8")

    return {
        "ok": bool(best["export"]["ok"]) and best["health"]["blocking_errors"] == 0,
        "health_score": best["health"]["score"],
        "grade": best["health"]["grade"],
        "passed_target": best["health"]["passed"],
        "blocking_errors": best["health"]["blocking_errors"],
        "warnings": best["health"]["warnings"],
        "rounds_run": rounds_run,
        "rolled_back": rolled_back,
        "content_preserved": True,
        "content_digest": final_digest,
        "preset": best["export"]["preset"],
        "theme": best["export"]["theme"],
        "font_mode": best["export"]["font_mode"],
        "slide_count": best["export"]["slide_count"],
        "ooxml_valid": best["ooxml_ok"],
        "out_dir": str(out_path),
        "ir_path": str(ir_file),
        "report_path": str(report_file),
        "outputs": outputs,
        "preview_images": preview_images,
        "blocked_requests": best["export"]["blocked_requests"],
        "heal_history": history,
        "diagnostics": diagnostics,
        "ir": best_ir.to_dict(),
    }


__all__ = ["compose_and_heal", "compute_health_score", "ir_state_hash"]
