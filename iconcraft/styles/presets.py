"""Option lists and tuple compatibility for the studio CLI and theme lookups."""
from ..schema import OPTIONS
from ..tokens.system import get_theme

STYLES = OPTIONS["style"].split()
ICONS = OPTIONS["icon_style"].split()[1:]
BOXES = OPTIONS["textbox_style"].split()[1:]
# Preserve the 6 historical SVG composer layouts for M2 regression compatibility;
# schema.py and html_engine additionally support hero-split and kpi-dashboard.
LAYOUTS = ["bento", "process-flow", "editorial-stack", "split-compare", "kpi-strip", "floating-kit"]
HTML_LAYOUTS = ["bento", "hero-split", "process-flow", "editorial-stack", "split-compare", "kpi-dashboard"]
ALL_LAYOUTS = OPTIONS["layout"].split()[1:]
DEFAULT_PALETTE = {
    "apple-minimal": "ocean-aurora",
    "linear-dark": "midnight-violet",
    "editorial-warm": "terracotta",
    "consulting-pro": "atlantic",
    "xiaohongshu-pop": "peach",
    "glass-aurora": "glacier",
    "gov-classic": "carmine",
    "neo-brutal": "warm-amber",
    "weibei-ink": "carmine",
    "gov-redhead": "carmine",
}
THEMES = {
    name: (get_theme(name).canvas_bg, DEFAULT_PALETTE[name], get_theme(name).accent_highlight)
    for name in STYLES
}
