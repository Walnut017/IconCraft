"""Compile ThemeTokens into a clean, modern, zero-overflow editorial CSS design system."""
from html import escape

from ..tokens.serialize import css

BASE = """
*, *::before, *::after {
  box-sizing: border-box;
}

html, body {
  margin: 0;
  padding: 0;
  background: var(--canvas-bg);
  color: var(--ink-primary);
  font-family: var(--font-body);
  font-size: var(--type-scale-body, 14.5px);
  line-height: var(--lh-3, 1.62);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-rendering: optimizeLegibility;
}

h1, h2, h3, h4, p, ul, ol {
  margin: 0;
}

h1, h2, h3, h4 {
  font-family: var(--font-display);
  color: var(--ink-primary);
  line-height: var(--lh-1, 1.16);
  letter-spacing: var(--tracking-display, -0.025em);
  overflow-wrap: anywhere;
  word-break: break-word;
}

h1 {
  font-size: clamp(32px, 3.6vw, 48px);
  font-weight: 760;
}

h2 {
  font-family: var(--font-heading, var(--font-display));
  font-size: clamp(22px, 2.2vw, 28px);
  font-weight: 700;
}

h3 {
  font-family: var(--font-heading, var(--font-display));
  font-size: 18px;
  font-weight: 680;
}

p, li {
  color: var(--ink-secondary);
  overflow-wrap: anywhere;
  word-break: break-word;
}

small, .eyebrow {
  font-size: var(--type-scale-caption, 12px);
  letter-spacing: var(--tracking-eyebrow, 0.08em);
  font-weight: 700;
  text-transform: uppercase;
  color: var(--ink-muted-on-canvas, var(--ink-muted));
}

.ic-heading {
  font-family: var(--font-heading, var(--font-display));
}

.ic-accent-font {
  font-family: var(--font-accent, var(--font-display));
}

.ic-vertical {
  writing-mode: vertical-rl;
  text-orientation: upright;
  letter-spacing: 0.12em;
  line-height: 1.35;
}

.mono, .metric {
  font-family: var(--font-mono-num);
  font-variant-numeric: tabular-nums;
}

.metric {
  font-size: var(--type-scale-metric, 42px);
  font-weight: 760;
  line-height: 1.05;
  letter-spacing: -0.03em;
  color: var(--ink-primary);
}

.metric-unit {
  font-size: 0.44em;
  font-weight: 600;
  color: var(--ink-secondary);
  margin-left: var(--space-1, 4px);
}

.page {
  position: relative;
  padding: var(--space-8, 48px) var(--space-9, 64px);
  max-width: 1440px;
  margin: 0 auto;
  min-width: 0;
}

.page.scene-wechat {
  max-width: 780px;
  padding: var(--space-7, 32px) var(--space-6, 28px);
}

.page.scene-ppt {
  max-width: 1440px;
  padding: var(--space-8, 48px) var(--space-9, 64px);
}

.page.mode-transparent {
  background: transparent;
}

.mesh {
  background:
    radial-gradient(ellipse 52% 40% at 8% 4%, color-mix(in srgb, var(--ambient-glow-colors-0) 9%, transparent), transparent 62%),
    radial-gradient(ellipse 46% 38% at 92% 18%, color-mix(in srgb, var(--ambient-glow-colors-1) 8%, transparent), transparent 60%),
    radial-gradient(ellipse 38% 36% at 54% 96%, color-mix(in srgb, var(--ambient-glow-colors-2) 6%, transparent), transparent 64%),
    var(--canvas-bg);
}

.dot-grid {
  background-image:
    radial-gradient(color-mix(in srgb, var(--ink-primary) 10%, transparent) 1px, transparent 1px);
  background-size: 22px 22px;
}

.surface {
  background: var(--surface-bg);
  border: var(--border-size-1, 1px) solid var(--border-hairline);
  box-shadow: var(--shadow-card);
  border-radius: var(--radius-card);
  min-width: 0;
}

.surface-elevated {
  background: var(--surface-elevated);
  border: var(--border-size-1, 1px) solid var(--border-hairline);
  box-shadow: inset 0 1px 0 var(--border-highlight-top), var(--shadow-card);
  border-radius: var(--radius-card);
  min-width: 0;
}

.no-elevation .surface,
.no-elevation .surface-elevated,
.no-elevation .textbox {
  box-shadow: none;
}

.glass {
  background: var(--surface-glass);
  backdrop-filter: blur(20px) saturate(155%);
  -webkit-backdrop-filter: blur(20px) saturate(155%);
  border: var(--border-size-1, 1px) solid var(--border-hairline);
  box-shadow: inset 0 1px 0 var(--border-highlight-top), var(--shadow-card);
  border-radius: var(--radius-card);
}

.pill {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1, 6px);
  padding: 5px var(--space-3, 12px);
  border-radius: var(--radius-pill, 999px);
  background: var(--surface-tinted);
  border: var(--border-size-1, 1px) solid color-mix(in srgb, var(--brand-primary) 16%, transparent);
  color: var(--ink-primary);
  font-size: 12px;
  font-weight: 680;
  line-height: 1.25;
  white-space: nowrap;
}

.pill-positive {
  background: color-mix(in srgb, var(--semantic-positive) 13%, var(--surface-bg));
  border-color: color-mix(in srgb, var(--semantic-positive) 26%, transparent);
  color: var(--ink-primary);
}

.pill-warning {
  background: color-mix(in srgb, var(--semantic-warning) 14%, var(--surface-bg));
  border-color: color-mix(in srgb, var(--semantic-warning) 26%, transparent);
  color: var(--ink-primary);
}

.tag {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2, 8px);
  color: var(--brand-primary);
  font-size: 12px;
  font-weight: 740;
  letter-spacing: var(--tracking-eyebrow, 0.08em);
  text-transform: uppercase;
}

.page-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-7, 32px);
  margin-bottom: var(--space-7, 32px);
}

.page-head-main {
  display: grid;
  gap: var(--space-2, 10px);
  min-width: 0;
  flex: 1 1 560px;
}

.page-head-sub {
  max-width: var(--size-content-2, 440px);
  font-size: 15px;
  line-height: var(--lh-3, 1.65);
  color: var(--ink-secondary);
}

.page-head.header-rules {
  padding-bottom: var(--space-5, 22px);
  border-bottom: var(--border-size-1, 1px) solid var(--border-hairline);
}

.page-head.header-folio .header-index {
  font-family: var(--font-display);
  font-size: 52px;
  font-weight: 800;
  line-height: 0.9;
  color: var(--brand-primary);
  opacity: 0.22;
}

.header-badge-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: var(--space-1, 4px) var(--space-3, 12px);
  border-radius: var(--radius-pill, 999px);
  background: var(--hero-gradient);
  color: var(--ink-on-accent);
  font-family: var(--font-mono-num);
  font-size: 12px;
  font-weight: 760;
  letter-spacing: 0.06em;
  width: fit-content;
}

.stack {
  display: grid;
  gap: var(--space-4, 18px);
}

.icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}

.icon svg {
  display: block;
}

.card {
  padding: var(--space-6, 26px);
}

@media (max-width: 780px) {
  .page, .page.scene-ppt {
    padding: var(--space-6, 28px) var(--space-5, 22px);
  }
  .page-head {
    flex-direction: column;
    align-items: flex-start;
    gap: var(--space-3, 14px);
    margin-bottom: var(--space-5, 24px);
  }
  .page-head-sub {
    max-width: none;
  }
}
"""


def stylesheet(theme, selector: str = ":root", *, include_primitives: bool = True, include_fonts: bool = True) -> str:
    return css(theme, selector=selector, include_primitives=include_primitives, include_fonts=include_fonts) + "\n" + BASE


def document(body: str, theme, title: str = "IconCraft", extra_css: str = "") -> str:
    return (
        '<!doctype html>\n<html lang="zh-CN">\n<head>\n'
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"  <title>{escape(title)}</title>\n"
        f"  <style>{stylesheet(theme)}\n{extra_css}</style>\n"
        f"</head>\n<body>\n{body}\n</body>\n</html>\n"
    )
