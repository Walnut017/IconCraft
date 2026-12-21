"""Agent-First Design System Lint Rules (IC001–IC012 static + IC101–IC104 visual browser) for IconCraft v3.0."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class LintRuleMeta:
    id: str
    name: str
    severity: str
    summary: str
    suggestion: str


STATIC_LINT_RULES: dict[str, LintRuleMeta] = {
    "IC001": LintRuleMeta(
        id="IC001",
        name="no-external-urls",
        severity="error",
        summary="Disallow http:// or https:// asset links (href, src, CSS url(), @import).",
        suggestion="Use IconCraft offline bundles via DesignRegistry.resolve_bundle() or local file:/// paths.",
    ),
    "IC002": LintRuleMeta(
        id="IC002",
        name="no-cdn-fonts",
        severity="error",
        summary="Disallow third-party CDN hosts (Google Fonts, jsDelivr, unpkg, cdnjs, iconfont).",
        suggestion="Use DesignRegistry font modes (`iconcraft catalog font-modes`) for offline @font-face CSS.",
    ),
    "IC003": LintRuleMeta(
        id="IC003",
        name="no-handcoded-complex-svg",
        severity="warning",
        summary="Flag inline SVGs with >4 geometric primitives lacking IconCraft provenance attributes.",
        suggestion="Load curated assets from Catalog, iconcraft.primitives.shapes, or iconcraft.primitives.arrows.",
    ),
    "IC004": LintRuleMeta(
        id="IC004",
        name="no-raw-hex-outside-tokens",
        severity="warning",
        summary="Warn when author HTML/CSS contains >3 hardcoded hex color literals outside token definitions.",
        suggestion="Reference var(--brand-primary), var(--surface-bg), var(--ink-primary), var(--neutral-*).",
    ),
    "IC005": LintRuleMeta(
        id="IC005",
        name="no-dirty-contrast",
        severity="error",
        summary="Fail static fg/bg color pairs violating WCAG AA contrast (<4.5 normal, <3.0 large/bold).",
        suggestion="Pair calibrated Radix scales (step 11/12 text on step 1–3 surface) or theme ink tokens.",
    ),
    "IC006": LintRuleMeta(
        id="IC006",
        name="no-inline-font-double-quote-break",
        severity="error",
        summary="Detect nested double quotes around font-family inside double-quoted HTML style attributes.",
        suggestion="Use single quotes inside style=\"...\": font-family:'IC-lxgw-wenkai',sans-serif;",
    ),
    "IC007": LintRuleMeta(
        id="IC007",
        name="no-unverified-font-family",
        severity="warning",
        summary="Warn when referencing an IC-* font family name not registered in FontVault.",
        suggestion="Verify available font families via `python3 -m iconcraft catalog fonts`.",
    ),
    "IC008": LintRuleMeta(
        id="IC008",
        name="no-arbitrary-z-index",
        severity="warning",
        summary="Warn on arbitrary magic-number z-index >= 1000 in author styles.",
        suggestion="Use Open Props physical layer scale tokens (--layer-1 through --layer-5).",
    ),
    "IC009": LintRuleMeta(
        id="IC009",
        name="no-unbounded-fixed-width",
        severity="warning",
        summary="Warn on fixed CSS width >= 1600px without a bounding max-width constraint.",
        suggestion="Add max-width: 100% or use responsive CSS Grid / container sizing.",
    ),
    "IC010": LintRuleMeta(
        id="IC010",
        name="svg-gradient-explicit-coords",
        severity="error",
        summary="Require explicit x1, y1, x2, y2 attributes on SVG <linearGradient> tags.",
        suggestion="Declare x1=\"0%\" y1=\"0%\" x2=\"100%\" y2=\"100%\" (or pixel coords) on <linearGradient>.",
    ),
    "IC011": LintRuleMeta(
        id="IC011",
        name="svg-allowlist-safety",
        severity="error",
        summary="Reject unsafe <script>, <foreignObject>, or inline on*= event handlers inside SVG markup.",
        suggestion="Strip active scripting tags and inline event handlers from SVG fragments.",
    ),
    "IC012": LintRuleMeta(
        id="IC012",
        name="require-design-tokens",
        severity="warning",
        summary="Full HTML documents must wire IconCraft design tokens (--canvas-bg, --brand-primary, or data-ic-bundle).",
        suggestion="Inject bundle.render_head() or `python3 -m iconcraft bundle --format head-html` into <head>.",
    ),
}

VISUAL_LINT_RULES: dict[str, LintRuleMeta] = {
    "IC101": LintRuleMeta(
        id="IC101",
        name="computed-contrast",
        severity="error",
        summary="Runtime Chromium WCAG AA contrast check on visible DOM text over effective alpha-composited background.",
        suggestion="Ensure resolved foreground text maintains >=4.5:1 (>=3.0:1 large/bold) over its rendered card/surface.",
    ),
    "IC102": LintRuleMeta(
        id="IC102",
        name="vertical-clip-overflow",
        severity="warning",
        summary="Runtime check for horizontal page overflow or clipped text/content inside overflow:hidden/clip containers.",
        suggestion="Increase container height, relax grid tracks, or add max-width:100% and min-width:0.",
    ),
    "IC103": LintRuleMeta(
        id="IC103",
        name="element-collision",
        severity="error",
        summary="Runtime bounding-box check rejecting non-overlay in-flow sibling blocks that overlap in rendered DOM.",
        suggestion="Fix overlapping grid tracks, negative margins, or zero-height flex wrappers.",
    ),
    "IC104": LintRuleMeta(
        id="IC104",
        name="whitespace-and-accent-budget",
        severity="warning",
        summary="Runtime check validating whitespace breathing room and 60-30-10 accent fill budget against ThemeTokens.",
        suggestion="Add padding/breathing space or swap saturated card fills for neutral surface tokens.",
    ),
    "IC105": LintRuleMeta(
        id="IC105",
        name="readable-font-floor",
        severity="error",
        summary="Runtime check enforcing canvas-proportional minimum body font size (e.g. >=18px on slide-16x9 and social-3x4).",
        suggestion="Apply calibrated canvas scale (--ic-canvas-scale) so projected/mobile body copy stays readable.",
    ),
    "IC106": LintRuleMeta(
        id="IC106",
        name="canvas-density-balance",
        severity="warning",
        summary="Runtime check flagging dead-space imbalance (>78% empty) or CJK text-wall overload on fixed non-breathing canvases.",
        suggestion="Adjust density ('compact'/'airy'), anchor vertically, or split overloaded slides via auto-pagination.",
    ),
}

LINT_RULES: dict[str, LintRuleMeta] = {**STATIC_LINT_RULES, **VISUAL_LINT_RULES}


@dataclass(frozen=True)
class LintIssue:
    rule: str
    severity: str
    file: str
    line: int
    message: str
    suggestion: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LintReport:
    ok: bool
    strict: bool
    files_checked: int
    error_count: int
    warning_count: int
    issues: list[LintIssue] = field(default_factory=list)
    browser_audit: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "ok": self.ok,
            "strict": self.strict,
            "files_checked": self.files_checked,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "issues": [i.to_dict() for i in self.issues],
        }
        if self.browser_audit is not None:
            out["browser_audit"] = self.browser_audit
        return out

    def format_text(self) -> str:
        if not self.issues:
            return f"PASS ({self.files_checked} file(s) checked, 0 errors, 0 warnings)"
        lines = [
            f"{'PASS' if self.ok else 'FAIL'} "
            f"({self.files_checked} file(s), {self.error_count} error(s), {self.warning_count} warning(s)):"
        ]
        for iss in self.issues:
            lines.append(f"  [{iss.severity.upper()}] {iss.rule} {iss.file}:{iss.line} - {iss.message}")
            if iss.suggestion:
                lines.append(f"      fix: {iss.suggestion}")
        return "\n".join(lines)


from .wechat_rules import WECHAT_LINT_RULES as _WECHAT_LINT_RULES  # noqa: E402

LINT_RULES.update(_WECHAT_LINT_RULES)

__all__ = [
    "LINT_RULES",
    "STATIC_LINT_RULES",
    "VISUAL_LINT_RULES",
    "LintIssue",
    "LintReport",
    "LintRuleMeta",
]
