from ..styles.icon_renderer import rect, text, lines


def header(c, title, n="01", variant="number", width=1200):
    g, on_accent = c.grad()
    if variant == "number":
        pre = rect(38, 28, 66, 42, g, 21) + text(57, 56, n, 20, on_accent, 700)
    elif variant == "icon":
        pre = c.icon("lucide/sparkles", 42, 20, 60, "gradient-stroke") + rect(120, 74, 118, 4, g)
    elif variant == "rules":
        pre = rect(32, 45, 65, 2, g) + rect(width - 105, 45, 65, 2, g)
    elif variant == "folio":
        pre = '<g opacity=".18">' + text(20, 80, n, 84, g, 700) + "</g>"
    else:
        raise ValueError(variant)
    return pre + lines(120, 61, title, width - 240, 30, c.ink, 1, 700)
