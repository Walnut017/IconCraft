"""DesignSpec v2 normalization; retains v1 overrides and supports extended v2 open fields."""
import re

OPTIONS = {
    "scene": "ppt pdf graphic wechat",
    "style": "apple-minimal linear-dark editorial-warm consulting-pro xiaohongshu-pop glass-aurora gov-classic neo-brutal weibei-ink gov-redhead",
    "surface_mode": "light dark transparent image",
    "layout": "auto bento hero-split process-flow editorial-stack split-compare kpi-dashboard kpi-strip floating-kit",
    "icon_style": "auto minimal-line gradient-stroke duotone-soft gradient-badge glass-pill tinted-squircle sticker-pop editorial-ink",
    "textbox_style": "auto solid-gradient soft-tint-border glass-frost left-accent-bar quote-callout aurora-banner",
}

_TOP_KEYS = (
    set(OPTIONS)
    | {
        "schema_version", "title", "subtitle", "palette", "brand", "header", "font_mode",
        "ambient_glow", "dot_grid", "card_elevation", "items",
        "family", "domain", "color", "choices",
    }
)
_ITEM_KEYS = {
    "label", "description", "tag", "metric", "emphasis", "icon",
    "metaphor_hint", "trend", "unit", "progress", "eyebrow", "author", "sparkline",
}
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def normalize_spec(spec: dict) -> dict:
    if not isinstance(spec, dict) or type(spec.get("schema_version")) is not int:
        raise ValueError("schema_version")
    data = dict(spec)
    if data["schema_version"] == 1:
        labels = data.pop("concepts", None)
        if not isinstance(labels, list):
            raise ValueError("concepts")
        data.setdefault("title", data.get("domain") or "IconCraft")
        data.update(
            schema_version=2,
            items=[dict(label=x) for x in labels],
            icon_style="duotone-soft" if data.get("family") == "duotone" else "minimal-line",
        )
    if data["schema_version"] != 2 or (set(data) - _TOP_KEYS):
        raise ValueError("unknown fields or version")
    for field, values in OPTIONS.items():
        if data.setdefault(field, values.split()[0]) not in values.split():
            raise ValueError(field)
    for flag in ("ambient_glow", "dot_grid", "card_elevation"):
        if not isinstance(data.get(flag, False), bool):
            raise ValueError(flag)
    data.setdefault("palette", "auto")
    data.setdefault("subtitle", "")
    if "font_mode" in data and data["font_mode"] is not None:
        if not isinstance(data["font_mode"], str) or not data["font_mode"].strip():
            raise ValueError("font_mode")
    for key in ("title", "palette", "subtitle"):
        if not isinstance(data.get(key), str) or (key != "subtitle" and not data[key].strip()):
            raise ValueError(key)
    if "brand" in data and data["brand"] is not None:
        if not isinstance(data["brand"], str) or not _HEX_RE.fullmatch(data["brand"].strip()):
            raise ValueError("brand")
        data["brand"] = data["brand"].strip().upper()
    if not isinstance(data.get("items"), list) or not data["items"]:
        raise ValueError("items")
    for item in data["items"]:
        if not isinstance(item, dict) or (set(item) - _ITEM_KEYS):
            raise ValueError("item")
        if not isinstance(item.get("label"), str) or not item["label"].strip():
            raise ValueError("label")
        for k, v in item.items():
            if k == "emphasis":
                if not isinstance(v, bool):
                    raise ValueError("item type")
            elif k == "progress":
                if not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 <= v <= 100:
                    raise ValueError("item type")
            elif k == "sparkline":
                if not isinstance(v, list) or not all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v):
                    raise ValueError("item type")
            elif not isinstance(v, str):
                raise ValueError("item type")
    return data
