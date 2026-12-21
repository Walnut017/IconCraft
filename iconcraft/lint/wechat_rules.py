"""WeChat Official Account (公众号) 2026 static compliance lint rules (IC201–IC206)."""
from __future__ import annotations

from html.parser import HTMLParser
import re
from typing import Any

from .rules import LintIssue, LintReport, LintRuleMeta

WECHAT_LINT_RULES: dict[str, LintRuleMeta] = {
    "IC201": LintRuleMeta(
        id="IC201",
        name="wechat-no-prose-font-family",
        severity="error",
        summary="Disallow custom font-family on WeChat prose elements (prevents iOS 17+ PingFang SC tracking bugs).",
        suggestion="Remove font-family from body/prose sections; retain monospace only on <code>/<pre>.",
    ),
    "IC202": LintRuleMeta(
        id="IC202",
        name="wechat-no-absolute-position",
        severity="error",
        summary="Disallow position:absolute or position:fixed in WeChat HTML (breaks dark mode inversion).",
        suggestion="Use normal document flow or rasterize layered visuals into <img>.",
    ),
    "IC203": LintRuleMeta(
        id="IC203",
        name="wechat-no-important-or-logical-align",
        severity="error",
        summary="Disallow !important declarations and logical text-align:start/end in WeChat inline styles.",
        suggestion="Remove !important and replace start/end with left/center/right/justify.",
    ),
    "IC204": LintRuleMeta(
        id="IC204",
        name="wechat-no-fixed-wide-px",
        severity="error",
        summary="Disallow fixed pixel widths > 780px inside WeChat HTML (overflows 375px mobile viewport).",
        suggestion="Use width:100%;max-width:100%;box-sizing:border-box.",
    ),
    "IC205": LintRuleMeta(
        id="IC205",
        name="wechat-darkmode-bg-safety",
        severity="error",
        summary="Disallow data:image/ CSS background URLs and gradients directly behind text containers.",
        suggestion="Use solid safe fills on text containers and <img> for complex graphics/backdrops.",
    ),
    "IC206": LintRuleMeta(
        id="IC206",
        name="wechat-max-nesting-depth",
        severity="warning",
        summary="Warn when identical single-child wrapper nesting reaches depth >= 10 (WeChat editor truncation limit).",
        suggestion="Flatten redundant single-child wrapper tags to depth < 8.",
    ),
}

_VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})
_WIDTH_PX_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)px\s*$", re.I)


def _issue(rule_id: str, filename: str, line: int, msg: str) -> LintIssue:
    meta = WECHAT_LINT_RULES[rule_id]
    return LintIssue(
        rule=rule_id,
        severity=meta.severity,
        file=filename,
        line=line,
        message=msg,
        suggestion=meta.suggestion,
    )


class _WeChatAuditParser(HTMLParser):
    def __init__(self, filename: str) -> None:
        super().__init__(convert_charrefs=True)
        self.filename = filename
        self.issues: list[LintIssue] = []
        self.code_depth = 0
        self.svg_depth = 0
        self.tag_stack: list[tuple[str, int, int]] = []  # (tag, child_count, identical_chain_depth)

    def _check_style(self, tag: str, style: str, line: int) -> None:
        if not style:
            return
        low_style = style.lower()
        if "!important" in low_style:
            self.issues.append(_issue("IC203", self.filename, line, f"<{tag}> inline style uses '!important'."))
        if "data:image/" in low_style and "background" in low_style:
            self.issues.append(_issue("IC205", self.filename, line, f"<{tag}> uses data:image/ CSS background (stripped by WeChat)."))
        if re.search(r"(?:linear|radial|conic)-gradient\s*\(", low_style):
            self.issues.append(_issue("IC205", self.filename, line, f"<{tag}> uses CSS gradient background (unsafe in WeChat dark mode)."))

        for decl in style.split(";"):
            if ":" not in decl:
                continue
            k, v = decl.split(":", 1)
            prop = k.strip().lower()
            val = v.strip()
            val_low = val.lower()
            if prop == "font-family" and self.code_depth == 0 and tag not in ("code", "pre"):
                self.issues.append(_issue("IC201", self.filename, line, f"<{tag}> sets prose font-family ({val[:40]})."))
            elif prop == "position" and val_low in ("absolute", "fixed"):
                self.issues.append(_issue("IC202", self.filename, line, f"<{tag}> uses position:{val_low}."))
            elif prop == "text-align" and val_low in ("start", "end"):
                self.issues.append(_issue("IC203", self.filename, line, f"<{tag}> uses logical text-align:{val_low}."))
            elif prop in ("width", "min-width"):
                mw = _WIDTH_PX_RE.match(val)
                if mw and float(mw.group(1)) > 780.0:
                    self.issues.append(_issue("IC204", self.filename, line, f"<{tag}> sets fixed {prop}:{val} (> 780px)."))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        line = self.getpos()[0]
        if self.svg_depth > 0 or low == "svg":
            self.svg_depth += 1
            return

        if self.tag_stack:
            pt, pc, pd = self.tag_stack[-1]
            self.tag_stack[-1] = (pt, pc + 1, pd)
            chain = (pd + 1) if pt == low else 1
        else:
            chain = 1

        if low in ("code", "pre"):
            self.code_depth += 1

        amap = {k.lower(): (v or "") for k, v in attrs}
        self._check_style(low, amap.get("style", ""), line)

        if low not in _VOID_TAGS:
            self.tag_stack.append((low, 0, chain))
            if chain == 10:
                self.issues.append(_issue("IC206", self.filename, line, f"Identical <{low}> nesting reached depth {chain} (>= 10)."))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        if self.svg_depth > 0 or low == "svg":
            return
        line = self.getpos()[0]
        amap = {k.lower(): (v or "") for k, v in attrs}
        self._check_style(low, amap.get("style", ""), line)

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if self.svg_depth > 0:
            self.svg_depth -= 1
            return
        if low in ("code", "pre") and self.code_depth > 0:
            self.code_depth -= 1
        if low in _VOID_TAGS:
            return
        for idx in range(len(self.tag_stack) - 1, -1, -1):
            if self.tag_stack[idx][0] == low:
                del self.tag_stack[idx:]
                break


def lint_wechat_html(html_text: str, *, filename: str = "<wechat>", strict: bool = False) -> LintReport:
    """Validate WeChat Official Account HTML against 2026 compliance rules IC201–IC206."""
    parser = _WeChatAuditParser(filename)
    parser.feed(html_text or "")
    parser.close()
    errors = sum(1 for i in parser.issues if i.severity == "error")
    warnings = sum(1 for i in parser.issues if i.severity == "warning")
    ok = (errors == 0 and warnings == 0) if strict else (errors == 0)
    return LintReport(
        ok=ok,
        strict=strict,
        files_checked=1,
        error_count=errors,
        warning_count=warnings,
        issues=parser.issues,
    )


__all__ = ["WECHAT_LINT_RULES", "lint_wechat_html"]
