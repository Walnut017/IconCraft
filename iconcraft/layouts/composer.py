from ..styles.icon_renderer import rect, circle, text, lines
from ..components.cards import card
from ..components.headers import header
from ..components.textbox import textbox


def layout(c, spec):
    items = spec["items"]
    n = len(items)
    mobile = spec.get("scene") == "wechat"
    kind = spec.get("layout", "auto")
    if kind == "auto":
        kind = "kpi-strip" if all(i.get("metric") for i in items) else "editorial-stack" if mobile else "bento"
    elif kind == "kpi-dashboard":
        kind = "kpi-strip"
    elif kind == "hero-split":
        kind = "bento"
    variant = spec.get("icon_style", "auto")
    if variant == "auto":
        variant = {
            "editorial-warm": "editorial-ink",
            "linear-dark": "glass-pill",
            "xiaohongshu-pop": "sticker-pop",
            "consulting-pro": "minimal-line",
        }.get(c.style, "gradient-badge")
    w = 720 if mobile else max(1200, min(n, 5) * 310 + 64)
    body = header(c, spec["title"], width=w, variant=spec.get("header", "number"))
    y = 104
    if spec.get("subtitle"):
        body += lines(42, y, spec["subtitle"], w - 84, 19, c.tokens.ink_secondary, 2)
        y += 66
    if spec.get("ambient_glow"):
        body += circle(w - 88, 50, 154, c.accent, 0.065)
    if spec.get("dot_grid"):
        body += '<g opacity=".07">' + "".join(circle(x, j, 1, c.ink) for x in range(18, w, 24) for j in range(8, 100, 24)) + "</g>"
    if spec.get("textbox_style", "auto") != "auto":
        for item in items:
            body += textbox(c, item, spec["textbox_style"], 38, y, w - 76, 192, variant)
            y += 216
        return w, y + 12, body
    if kind == "split-compare":
        if n != 2:
            raise ValueError("split-compare needs two items")
        old = c.palette
        bw = (w - 126) / 2 if not mobile else w - 76
        for i, item in enumerate(items):
            c.palette = ("compare-a", "compare-b")[i]
            body += textbox(c, item, "solid-gradient", 38 + i * (bw + 50) * (not mobile), y + i * 242 * mobile, bw, 200, variant)
        c.palette = old
        x, cy = w / 2, y + (221 if mobile else 100)
        body += circle(x, cy, 34, c.ink) + text(x - 15, cy + 7, "VS", 20, c.bg, 700)
        return w, y + (442 if mobile else 200) + 36, body
    if kind == "bento":
        items = sorted(items, key=lambda i: not i.get("emphasis", False))
    if kind == "process-flow":
        items = [dict(item, tag=f"{i + 1:02}") for i, item in enumerate(items)]
    start = 0
    while start < n:
        lead = kind in ("bento", "editorial-stack") and start == 0
        cols = 1 if mobile else 3 if kind == "editorial-stack" else 4
        if kind == "process-flow" and not mobile:
            cols = 5
        count = min(n - start, (1 if mobile or kind == "editorial-stack" else 2) if lead else cols)
        gap = 42 if kind == "process-flow" else 20
        unit = (w - 76 - (count - 1) * gap) / (count + int(lead and count == 2))
        x = 38
        h = 188 if kind == "floating-kit" else 220 if lead else 204
        if any(it.get("metric") or len(it.get("description", "")) > 24 for it in items[start:start + count]):
            h = max(h, 246)
        for j, item in enumerate(items[start:start + count]):
            bw = unit * (2 if lead and j == 0 and count == 2 else 1)
            if kind == "floating-kit":
                body += c.icon(item["icon"], x + bw / 2 - 48, y + 8, 96, variant, 3)
                body += lines(x + 24, y + 151, item["label"], bw - 48, 20, c.ink, 1)
            else:
                body += card(c, item, x, y, bw, h, variant, lead and j == 0, kind == "kpi-strip", spec.get("card_elevation", False))
            x += bw + gap
            if kind == "process-flow" and j < count - 1:
                body += f'<path d="M{x - 34} {y + h / 2}h25l-8 -8m8 8l-8 8" stroke="{c.ink}" stroke-width="2" fill="none"/>'
        start += count
        y += h + gap
        if kind == "process-flow" and start < n:
            body += text(w / 2 - 10, y - 12, "↓", 26, c.ink)
    return w, y + 16, body
