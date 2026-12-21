"""WeChat Official Account (公众号) HTML normalizer: CSS var/color-mix evaluation & style inliner."""
from __future__ import annotations

import html as html_mod
from html.parser import HTMLParser
import re
from typing import Any

from ..tokens.color import hex_to_srgb
from ..tokens.system import ThemeTokens, get_theme

_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
_SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.I | re.S)
_VAR_DECL_RE = re.compile(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;{}]+)")

_VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})
_RAW_PASSTHROUGH_TAGS = frozenset({"svg"})

_SYSTEM_FONT_CATCHALL = "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif"
_SYSTEM_SERIF_CATCHALL = "Georgia, 'Songti SC', 'Noto Serif CJK SC', serif"
_SYSTEM_MONO_CATCHALL = "Menlo, Consolas, 'Liberation Mono', monospace"


def _seed_theme_vars(t: ThemeTokens) -> dict[str, str]:
    return {
        "--canvas-bg": t.canvas_bg,
        "--surface-bg": t.surface_bg,
        "--surface-elevated": t.surface_elevated,
        "--surface-tinted": t.surface_tinted,
        "--surface-glass": t.surface_glass,
        "--ink-primary": t.ink_primary,
        "--ink-secondary": t.ink_secondary,
        "--ink-muted": t.ink_muted,
        "--ink-muted-canvas": t.ink_muted_on_canvas,
        "--ink-on-accent": t.ink_on_accent,
        "--brand-primary": t.brand_primary,
        "--brand-secondary": t.brand_secondary,
        "--accent-highlight": t.accent_highlight,
        "--semantic-positive": t.semantic_positive,
        "--semantic-warning": t.semantic_warning,
        "--semantic-danger": t.semantic_danger,
        "--semantic-info": t.semantic_info,
        "--border-hairline": t.border_hairline,
        "--border-strong": t.border_strong,
        "--border-highlight-top": t.border_highlight_top,
        "--shadow-card": t.shadow_card,
        "--shadow-badge": t.shadow_badge,
        "--radius-card": f"{t.radius_card}px",
        "--radius-pill": f"{t.radius_pill}px",
        "--font-display": t.font_display,
        "--font-heading": t.font_heading or t.font_display,
        "--font-body": t.font_body,
        "--font-mono-num": t.font_mono_num,
        "--size-body": f"{t.type_scale.get('body', 15)}px",
        "--line-height-body": str(t.line_height_body if hasattr(t, "line_height_body") else 1.7),
        "--tracking-eyebrow": t.tracking_eyebrow,
        "--tracking-display": t.tracking_display,
    }


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    depth = 0
    quote: str | None = None
    start = 0
    for idx, ch in enumerate(text):
        if quote:
            if ch == quote and (idx == 0 or text[idx - 1] != "\\"):
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == sep and depth == 0:
            parts.append(text[start:idx].strip())
            start = idx + 1
    tail = text[start:].strip()
    if tail or parts:
        parts.append(tail)
    return parts


def _find_matching_paren(s: str, open_idx: int) -> int:
    depth = 0
    quote: str | None = None
    for i in range(open_idx, len(s)):
        ch = s[i]
        if quote:
            if ch == quote and (i == 0 or s[i - 1] != "\\"):
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _resolve_vars(value: str, vars_map: dict[str, str]) -> str:
    cur = value
    for _ in range(8):
        idx = cur.find("var(")
        if idx < 0:
            break
        out: list[str] = []
        pos = 0
        changed = False
        while True:
            hit = cur.find("var(", pos)
            if hit < 0:
                out.append(cur[pos:])
                break
            out.append(cur[pos:hit])
            end = _find_matching_paren(cur, hit + 3)
            if end < 0:
                out.append(cur[hit:])
                break
            inner = cur[hit + 4 : end].strip()
            parts = _split_top_level(inner, ",")
            var_name = parts[0].strip() if parts else ""
            fallback = parts[1].strip() if len(parts) > 1 else ""
            repl = vars_map.get(var_name, fallback)
            if repl and repl != cur[hit : end + 1]:
                changed = True
            out.append(repl)
            pos = end + 1
        new_cur = "".join(out)
        if not changed and new_cur == cur:
            break
        cur = new_cur
    return cur


def _parse_rgba(token: str) -> tuple[int, int, int, float] | None:
    s = token.strip().lower()
    if s == "transparent":
        return (0, 0, 0, 0.0)
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            r, g, b = int(h[0] * 2, 16), int(h[1] * 2, 16), int(h[2] * 2, 16)
            return (r, g, b, 1.0)
        if len(h) == 6:
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return (r, g, b, 1.0)
        if len(h) == 8:
            r, g, b, a = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16) / 255.0
            return (r, g, b, a)
        return None
    m = re.fullmatch(r"rgba?\(\s*([^)]+)\)", s)
    if m:
        parts = [p.strip() for p in m.group(1).replace("/", ",").split(",") if p.strip()]
        if len(parts) >= 3:
            try:
                r = int(round(float(parts[0])))
                g = int(round(float(parts[1])))
                b = int(round(float(parts[2])))
                a = float(parts[3].rstrip("%")) / 100.0 if len(parts) > 3 and "%" in parts[3] else (float(parts[3]) if len(parts) > 3 else 1.0)
                return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)), max(0.0, min(1.0, a)))
            except ValueError:
                return None
    return None


def _parse_mix_component(part: str) -> tuple[str, float | None]:
    tokens = part.strip().rsplit(" ", 1)
    if len(tokens) == 2 and tokens[1].endswith("%"):
        try:
            return tokens[0].strip(), float(tokens[1][:-1]) / 100.0
        except ValueError:
            pass
    return part.strip(), None


def _eval_color_mix(value: str) -> str:
    cur = value
    for _ in range(5):
        hit = cur.lower().find("color-mix(")
        if hit < 0:
            break
        end = _find_matching_paren(cur, hit + 9)
        if end < 0:
            break
        inner = cur[hit + 10 : end]
        args = _split_top_level(inner, ",")
        if len(args) < 3:
            break
        c1_str, p1 = _parse_mix_component(args[1])
        c2_str, p2 = _parse_mix_component(args[2])
        rgba1 = _parse_rgba(c1_str)
        rgba2 = _parse_rgba(c2_str)
        if rgba1 is None or rgba2 is None:
            break
        if p1 is None and p2 is None:
            w1, w2 = 0.5, 0.5
        elif p1 is not None and p2 is None:
            w1, w2 = p1, max(0.0, 1.0 - p1)
        elif p2 is not None and p1 is None:
            w2, w1 = p2, max(0.0, 1.0 - p2)
        else:
            tot = max(p1 + p2, 1e-6)
            w1, w2 = p1 / tot, p2 / tot

        a_out = rgba1[3] * w1 + rgba2[3] * w2
        if rgba1[3] == 0 and rgba2[3] > 0:
            r, g, b = rgba2[0], rgba2[1], rgba2[2]
        elif rgba2[3] == 0 and rgba1[3] > 0:
            r, g, b = rgba1[0], rgba1[1], rgba1[2]
        elif a_out <= 1e-6:
            r, g, b = 0, 0, 0
        else:
            r = int(round((rgba1[0] * rgba1[3] * w1 + rgba2[0] * rgba2[3] * w2) / a_out))
            g = int(round((rgba1[1] * rgba1[3] * w1 + rgba2[1] * rgba2[3] * w2) / a_out))
            b = int(round((rgba1[2] * rgba1[3] * w1 + rgba2[2] * rgba2[3] * w2) / a_out))
        r, g, b = max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))
        if a_out >= 0.995:
            rep = f"#{r:02x}{g:02x}{b:02x}"
        else:
            rep = f"rgba({r}, {g}, {b}, {a_out:.3f}".rstrip("0").rstrip(".") + ")"
        cur = cur[:hit] + rep + cur[end + 1 :]
    return cur


def _sanitize_font_value(val: str) -> str:
    if "IC-" not in val:
        return val
    low = val.lower()
    if "mono" in low or "jetbrains" in low:
        return _SYSTEM_MONO_CATCHALL
    if "serif" in low or "hwmct" in low or "fangsong" in low or "wenkai" in low or "xiaowei" in low:
        return _SYSTEM_SERIF_CATCHALL
    return _SYSTEM_FONT_CATCHALL


def _eval_prop_value(prop: str, val: str, vars_map: dict[str, str]) -> str:
    v = _resolve_vars(val, vars_map)
    v = _eval_color_mix(v)
    if prop == "font-family":
        v = _sanitize_font_value(v)
    return v.strip()


def _strip_at_blocks(css_text: str) -> str:
    """Remove @font-face, @keyframes, @media, @supports, @page blocks cleanly."""
    out: list[str] = []
    i = 0
    n = len(css_text)
    while i < n:
        if css_text[i] == "@":
            brace = css_text.find("{", i)
            semi = css_text.find(";", i)
            if semi != -1 and (brace == -1 or semi < brace):
                i = semi + 1
                continue
            if brace != -1:
                depth = 1
                j = brace + 1
                while j < n and depth > 0:
                    if css_text[j] == "{":
                        depth += 1
                    elif css_text[j] == "}":
                        depth -= 1
                    j += 1
                i = j
                continue
        out.append(css_text[i])
        i += 1
    return "".join(out)


def _selector_specificity(sel: str) -> tuple[int, int, int] | None:
    if any(bad in sel for bad in (":hover", "::before", "::after", "::marker", ":focus", ":active", "[")):
        if "[data-" not in sel:
            return None
    if "::" in sel or ":hover" in sel or ":focus" in sel:
        return None
    ids = len(re.findall(r"#[a-zA-Z0-9_-]+", sel))
    classes = len(re.findall(r"\.[a-zA-Z0-9_-]+", sel)) + len(re.findall(r"\[[^\]]+\]", sel))
    tags = len(re.findall(r"(?<![.#a-zA-Z0-9_-])[a-zA-Z][a-zA-Z0-9_-]*", sel))
    return (ids, classes, tags)


def _match_simple(sel: str, node: tuple[str, set[str], dict[str, str]]) -> bool:
    tag, cls_set, attrs = node
    # Extract classes
    req_classes = re.findall(r"\.([a-zA-Z0-9_-]+)", sel)
    if any(c not in cls_set for c in req_classes):
        return False
    req_id = re.findall(r"#([a-zA-Z0-9_-]+)", sel)
    if req_id and attrs.get("id") != req_id[0]:
        return False
    base = re.sub(r"[.#][a-zA-Z0-9_-]+|\[[^\]]+\]|:[a-zA-Z0-9_-]+(?:\([^)]*\))?", "", sel).strip()
    if base and base != "*" and base.lower() != tag.lower():
        return False
    return True


def _match_selector(sel: str, stack: list[tuple[str, set[str], dict[str, str]]]) -> bool:
    if not stack:
        return False
    # Support '>' direct child and ' ' descendant
    norm = re.sub(r"\s*>\s*", " > ", sel.strip())
    tokens = norm.split()
    if not tokens:
        return False
    # Rightmost simple selector must match current element (stack[-1])
    if tokens[-1] == ">" or not _match_simple(tokens[-1], stack[-1]):
        return False
    tok_i = len(tokens) - 2
    anc_i = len(stack) - 2
    while tok_i >= 0:
        if tokens[tok_i] == ">":
            tok_i -= 1
            if tok_i < 0 or anc_i < 0:
                return False
            if not _match_simple(tokens[tok_i], stack[anc_i]):
                return False
            anc_i -= 1
            tok_i -= 1
        else:
            found = False
            while anc_i >= 0:
                if _match_simple(tokens[tok_i], stack[anc_i]):
                    found = True
                    anc_i -= 1
                    break
                anc_i -= 1
            if not found:
                return False
            tok_i -= 1
    return True


def _parse_decls(block: str) -> list[tuple[str, str]]:
    decls: list[tuple[str, str]] = []
    for item in block.split(";"):
        item = item.strip()
        if not item or ":" not in item:
            continue
        k, v = item.split(":", 1)
        k = k.strip().lower()
        v = v.strip()
        if k.startswith("--"):
            continue
        # Strip !important for clean inline serialization
        v = re.sub(r"\s*!important\s*$", "", v, flags=re.I)
        if k and v:
            decls.append((k, v))
    return decls


def _extract_css_rules_and_vars(
    styles: list[str],
    base_theme: ThemeTokens,
) -> tuple[dict[str, str], list[tuple[str, tuple[int, int, int], int, list[tuple[str, str]]]]]:
    vars_map = _seed_theme_vars(base_theme)
    raw_all = "\n".join(styles)
    for m in _VAR_DECL_RE.finditer(raw_all):
        k, v = m.group(1).strip(), m.group(2).strip()
        vars_map[k] = v
    # Multi-pass resolve vars in vars_map itself
    for _ in range(4):
        for k, v in list(vars_map.items()):
            vars_map[k] = _eval_color_mix(_resolve_vars(v, vars_map))

    stripped = _strip_at_blocks(raw_all)
    stripped = re.sub(r"/\*.*?\*/", "", stripped, flags=re.S)
    rules: list[tuple[str, tuple[int, int, int], int, list[tuple[str, str]]]] = []
    order = 0
    for m in re.finditer(r"([^{}]+)\{([^}]*)\}", stripped):
        sel_group = m.group(1).strip()
        body = m.group(2).strip()
        if not body or ":root" in sel_group:
            continue
        decls = _parse_decls(body)
        if not decls:
            continue
        for sel in sel_group.split(","):
            s = sel.strip()
            if not s:
                continue
            spec = _selector_specificity(s)
            if spec is not None:
                order += 1
                rules.append((s, spec, order, decls))
    return vars_map, rules


_DROP_POS_PROPS = frozenset({"top", "right", "bottom", "left", "inset", "z-index"})
_PX_VAL_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)px\s*$", re.I)
_GRADIENT_RE = re.compile(r"(?:linear|radial|conic)-gradient\s*\(", re.I)


def _sanitize_wechat_decls(
    tag: str,
    merged: dict[str, str],
    *,
    max_width: int,
    safe_tinted_bg: str,
    in_code: bool,
    is_canvas: bool,
) -> dict[str, str]:
    out: dict[str, str] = {}
    is_abs = merged.get("position", "").strip().lower() in ("absolute", "fixed")
    for raw_k, raw_v in merged.items():
        k = raw_k.strip().lower()
        v = re.sub(r"\s*!important\s*$", "", str(raw_v or ""), flags=re.I).strip()
        if not k or not v:
            continue
        # IC201: drop custom font-family on all non-code elements (WeChat 2026 iOS 17+ spec)
        if k == "font-family":
            if in_code or tag in ("code", "pre"):
                out[k] = _SYSTEM_MONO_CATCHALL
            continue
        # IC202: strip position:absolute/fixed and anchor coordinates
        if k == "position" and v.lower() in ("absolute", "fixed"):
            continue
        if is_abs and k in _DROP_POS_PROPS:
            continue
        # IC203: convert logical text-align start/end to physical left/right
        if k == "text-align":
            lv = v.lower()
            if lv == "start":
                v = "left"
            elif lv == "end":
                v = "right"
        # IC204: replace fixed widths > max_width with fluid 100%
        if k in ("width", "min-width"):
            mw = _PX_VAL_RE.match(v)
            if mw and float(mw.group(1)) > float(max_width):
                out["width"] = "100%"
                out["max-width"] = "100%"
                continue
        # Fluid height for converted fixed-height stage canvas
        if is_canvas and k in ("height", "min-height"):
            mw = _PX_VAL_RE.match(v)
            if mw and float(mw.group(1)) >= 600.0:
                continue
        if is_canvas and k == "overflow" and v.lower() in ("hidden", "clip"):
            continue
        # IC205: strip data:image/ CSS backgrounds & replace gradients with dark-mode-safe solid fill
        if k in ("background", "background-image"):
            lv = v.lower()
            if "data:image/" in lv:
                continue
            if _GRADIENT_RE.search(lv):
                if k == "background":
                    out["background-color"] = safe_tinted_bg
                continue
        if k in ("pointer-events", "font-synthesis", "text-wrap", "line-break"):
            continue
        out[k] = v
    return out


class _WeChatHTMLInliner(HTMLParser):
    def __init__(
        self,
        vars_map: dict[str, str],
        rules: list[Any],
        *,
        max_width: int,
        safe_tinted_bg: str,
    ) -> None:
        super().__init__(convert_charrefs=False)
        self.vars_map = vars_map
        self.rules = rules
        self.max_width = max_width
        self.safe_tinted_bg = safe_tinted_bg
        self.out: list[str] = []
        self.stack: list[tuple[str, set[str], dict[str, str]]] = []
        self.emitted_stack: list[tuple[str, bool]] = []  # (tag, suppressed_wrapper)
        self.skip_depth = 0
        self.drop_layer_depth = 0
        self.svg_depth = 0
        self.code_depth = 0

    def _same_tag_chain(self, tag: str) -> int:
        depth = 0
        for et, sup in reversed(self.emitted_stack):
            if sup:
                continue
            if et == tag:
                depth += 1
            else:
                break
        return depth

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        if low in ("meta", "link", "base"):
            return
        if low in ("head", "style", "script", "title"):
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        if self.drop_layer_depth > 0:
            if low not in _VOID_TAGS:
                self.drop_layer_depth += 1
            return
        if low in ("html", "body"):
            return

        attr_map = {k.lower(): ("" if v is None else v) for k, v in attrs}
        cls_set = set(attr_map.get("class", "").split())
        layer = attr_map.get("data-ic-layer", "").lower()
        if layer in ("backdrop", "overlay"):
            if low not in _VOID_TAGS:
                self.drop_layer_depth = 1
            return

        if self.svg_depth > 0 or low in _RAW_PASSTHROUGH_TAGS:
            if self.svg_depth == 0:
                # Wrap inline SVG in dark-mode-safe opaque light card so dark strokes stay legible on #191919
                self.out.append(
                    '<div style="background:#FFFFFF;border-radius:8px;padding:8px;max-width:100%;box-sizing:border-box;overflow:hidden;">'
                )
            self.svg_depth += 1
            attr_str = self._format_raw_attrs(attrs)
            self.out.append(f"<{tag}{attr_str}>")
            return

        # Drop purely absolute-positioned non-content decoration wrappers
        inline_pos_abs = bool(re.search(r"position\s*:\s*(?:absolute|fixed)\b", attr_map.get("style", ""), re.I))
        if inline_pos_abs and (attr_map.get("aria-hidden") == "true" or "pointer-events:none" in attr_map.get("style", "").replace(" ", "").lower()):
            if low not in _VOID_TAGS:
                self.drop_layer_depth = 1
            return

        self.stack.append((low, cls_set, attr_map))
        if low in ("code", "pre"):
            self.code_depth += 1

        matched = []
        for sel, spec, order, decls in self.rules:
            if _match_selector(sel, self.stack):
                matched.append((spec, order, decls))
        matched.sort(key=lambda item: (item[0], item[1]))

        merged: dict[str, str] = {}
        for _, _, decls in matched:
            for k, v in decls:
                merged[k] = _eval_prop_value(k, v, self.vars_map)
        if attr_map.get("style"):
            for k, v in _parse_decls(attr_map["style"]):
                merged[k] = _eval_prop_value(k, v, self.vars_map)

        is_canvas = "ic-stage-canvas" in cls_set
        cleaned = _sanitize_wechat_decls(
            low,
            merged,
            max_width=self.max_width,
            safe_tinted_bg=self.safe_tinted_bg,
            in_code=self.code_depth > 0,
            is_canvas=is_canvas,
        )

        # IC206: flatten redundant unstyled wrapper divs/sections to keep nesting depth well below 10
        suppress_wrapper = (
            low in ("div", "section")
            and not cleaned
            and not attr_map.get("data-ic-wechat")
            and self._same_tag_chain(low) >= 4
        )
        if low not in _VOID_TAGS and suppress_wrapper:
            self.emitted_stack.append((low, True))
            return

        if low == "img":
            cleaned.setdefault("max-width", "100%")
            cleaned.setdefault("height", "auto")
            cleaned.setdefault("display", "block")

        style_str = ";".join(f"{k}:{v}" for k, v in cleaned.items() if v)
        new_attrs: list[str] = []
        has_data_w = False
        for k, v in attrs:
            kl = k.lower()
            if kl in ("style", "class", "data-ic-layer", "data-ic-node", "data-ic-role", "data-ic-preset", "data-ic-archetype", "data-ic-density", "data-ic-page"):
                continue
            if kl == "data-w":
                has_data_w = True
            if v is None:
                new_attrs.append(f" {k}")
            else:
                new_attrs.append(f' {k}="{html_mod.escape(v, quote=True)}"')
        if low == "img" and not has_data_w:
            new_attrs.append(f' data-w="{self.max_width}"')
        if style_str:
            safe_style = style_str.replace('"', "'")
            new_attrs.append(f' style="{html_mod.escape(safe_style, quote=False)}"')
        self.out.append(f"<{tag}{''.join(new_attrs)}>")
        if low in _VOID_TAGS:
            self.stack.pop()
        else:
            self.emitted_stack.append((low, False))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        if low in ("meta", "link", "base"):
            return
        if self.skip_depth > 0 or self.drop_layer_depth > 0:
            return
        if self.svg_depth > 0 or low in _RAW_PASSTHROUGH_TAGS:
            opened_wrap = self.svg_depth == 0
            if opened_wrap:
                self.out.append(
                    '<div style="background:#FFFFFF;border-radius:8px;padding:8px;max-width:100%;box-sizing:border-box;overflow:hidden;">'
                )
            attr_str = self._format_raw_attrs(attrs)
            self.out.append(f"<{tag}{attr_str}/>")
            if opened_wrap:
                self.out.append("</div>")
            return
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1][0] == low:
            self.stack.pop()
            if self.emitted_stack and self.emitted_stack[-1][0] == low:
                _, sup = self.emitted_stack.pop()
                if not sup and low not in _VOID_TAGS:
                    self.out.append(f"</{tag}>")
            elif low not in _VOID_TAGS:
                self.out.append(f"</{tag}>")

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in ("meta", "link", "base"):
            return
        if low in ("head", "style", "script", "title"):
            if self.skip_depth > 0:
                self.skip_depth -= 1
            return
        if self.skip_depth > 0:
            return
        if self.drop_layer_depth > 0:
            if low not in _VOID_TAGS:
                self.drop_layer_depth -= 1
            return
        if low in ("html", "body"):
            return
        if self.svg_depth > 0:
            self.out.append(f"</{tag}>")
            self.svg_depth -= 1
            if self.svg_depth == 0:
                self.out.append("</div>")
            return
        if low in ("code", "pre") and self.code_depth > 0:
            self.code_depth -= 1
        if low in _VOID_TAGS:
            return
        if self.stack and self.stack[-1][0] == low:
            self.stack.pop()
        if self.emitted_stack and self.emitted_stack[-1][0] == low:
            _, sup = self.emitted_stack.pop()
            if not sup:
                self.out.append(f"</{tag}>")
        else:
            self.out.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if self.skip_depth > 0 or self.drop_layer_depth > 0:
            return
        self.out.append(data)

    def handle_entityref(self, name: str) -> None:
        if self.skip_depth == 0 and self.drop_layer_depth == 0:
            self.out.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if self.skip_depth == 0 and self.drop_layer_depth == 0:
            self.out.append(f"&#{name};")

    def _format_raw_attrs(self, attrs: list[tuple[str, str | None]]) -> str:
        parts: list[str] = []
        for k, v in attrs:
            if v is None:
                parts.append(f" {k}")
            else:
                resolved = _eval_color_mix(_resolve_vars(v, self.vars_map)) if ("var(" in v or "color-mix(" in v.lower()) else v
                parts.append(f' {k}="{html_mod.escape(resolved, quote=True)}"')
        return "".join(parts)


def _rasterize_complex_blocks(
    html_text: str,
    *,
    theme: ThemeTokens,
    max_width: int,
    renderer: Any,
    asset_out_dir: Any,
) -> str:
    """Optionally offload complex SVG chart/diagram figures to crisp 2x PNG <img> tags."""
    from pathlib import Path
    import tempfile

    browser = getattr(renderer, "_browser", None)
    if browser is None:
        return html_text
    out_dir = Path(asset_out_dir) if asset_out_dir else Path(tempfile.mkdtemp(prefix="ic_wechat_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_re = re.compile(
        r'(<figure\b[^>]*class="[^"]*(?:ic-chart-frame|ic-diagram-frame)[^"]*"[^>]*>.*?</figure>)',
        re.I | re.S,
    )
    matches = list(fig_re.finditer(html_text))
    if not matches:
        return html_text

    head_m = re.search(r"<head\b[^>]*>.*?</head>", html_text, re.I | re.S)
    head_html = head_m.group(0) if head_m else "<head><meta charset='utf-8'></head>"

    replaced = html_text
    for idx, m in enumerate(reversed(matches), 1):
        frag = m.group(1)
        png_name = f"wechat-visual-{idx:02d}.png"
        png_path = out_dir / png_name
        tmp_html = out_dir / f".tmp-{idx:02d}.html"
        tmp_doc = (
            f"<!doctype html><html>{head_html}"
            f"<body style='margin:0;padding:12px;background:#FFFFFF;width:{max_width}px;box-sizing:border-box;'>"
            f"{frag}</body></html>"
        )
        tmp_html.write_text(tmp_doc, "utf8")
        try:
            page = browser.new_page(viewport={"width": max_width, "height": 640}, device_scale_factor=2)
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("file://", "data:")) else r.abort())
            page.goto(tmp_html.resolve().as_uri(), wait_until="load")
            page.evaluate("() => document.fonts.ready")
            loc = page.locator("figure").first
            loc.screenshot(path=str(png_path), type="png", timeout=10000)
            page.close()
        except Exception:
            tmp_html.unlink(missing_ok=True)
            continue
        tmp_html.unlink(missing_ok=True)
        if png_path.is_file():
            img_tag = (
                f'<img src="{html_mod.escape(png_path.name, quote=True)}" data-w="{max_width}" '
                f'alt="图表视觉切片 {idx}" style="display:block;width:100%;max-width:100%;height:auto;border-radius:8px;margin:12px 0;"/>'
            )
            replaced = replaced[: m.start()] + img_tag + replaced[m.end() :]
    return replaced


def build_wechat_html(
    html: str,
    *,
    theme: str | ThemeTokens | None = None,
    max_width: int = 780,
    rasterize_complex: bool = False,
    renderer: Any = None,
    asset_out_dir: Any = None,
) -> str:
    """Inline CSS tokens into WeChat Official Account 2026-compliant safe HTML (passes IC201–IC206)."""
    detected = theme
    if detected is None:
        m = re.search(r'<style\s+data-ic-bundle="([^"]+)"', html, re.I)
        detected = m.group(1) if m else "apple-minimal"
    t = detected if isinstance(detected, ThemeTokens) else get_theme(detected)

    working = _SCRIPT_RE.sub("", html)
    if rasterize_complex and renderer is not None:
        working = _rasterize_complex_blocks(
            working, theme=t, max_width=max_width, renderer=renderer, asset_out_dir=asset_out_dir
        )

    styles = _STYLE_RE.findall(working)
    vars_map, rules = _extract_css_rules_and_vars(styles, t)

    parser = _WeChatHTMLInliner(
        vars_map,
        rules,
        max_width=min(max_width, 780),
        safe_tinted_bg=t.surface_tinted,
    )
    parser.feed(working)
    parser.close()

    inner = "".join(parser.out).strip()
    # Root follows 2026 WeChat official spec: NO custom font-family on prose, fluid max-width <= 780px
    eff_w = min(max_width, 780)
    root_style = (
        f"max-width:{eff_w}px;width:100%;margin:0 auto;padding:24px 20px;"
        f"background:{t.canvas_bg};color:{t.ink_primary};"
        "font-size:15px;line-height:1.7;box-sizing:border-box;"
    )
    return f'<section data-ic-wechat="1" style="{root_style}">\n{inner}\n</section>\n'


__all__ = ["build_wechat_html"]

