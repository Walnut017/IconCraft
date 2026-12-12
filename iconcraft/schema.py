"""DesignSpec v2 normalization; retain v1 overrides for downstream adapters."""
OPTIONS = {
    "scene":"ppt pdf graphic wechat",
    "style":"apple-minimal linear-dark editorial-warm consulting-pro xiaohongshu-pop glass-aurora gov-classic neo-brutal",
    "surface_mode":"light dark transparent image",
    "layout":"auto bento process-flow editorial-stack split-compare kpi-strip floating-kit",
    "icon_style":"auto minimal-line gradient-stroke duotone-soft gradient-badge glass-pill tinted-squircle sticker-pop editorial-ink",
    "textbox_style":"auto solid-gradient soft-tint-border glass-frost left-accent-bar quote-callout aurora-banner",
}


def normalize_spec(spec: dict) -> dict:
    if not isinstance(spec,dict) or type(spec.get("schema_version")) is not int:
        raise ValueError("schema_version")
    data = dict(spec)
    if data["schema_version"]==1:
        labels=data.pop("concepts",None)
        if not isinstance(labels,list):
            raise ValueError("concepts")
        data.setdefault("title",data.get("domain") or "IconCraft")
        data.update(schema_version=2,items=[dict(label=x) for x in labels],
                    icon_style="duotone-soft" if data.get("family")=="duotone" else "minimal-line")
    if data["schema_version"]!=2 or set(data)-set(OPTIONS)-set("schema_version title subtitle palette header ambient_glow dot_grid card_elevation items family domain color choices".split()):
        raise ValueError("unknown fields or version")
    for field,values in OPTIONS.items():
        if data.setdefault(field,values.split()[0]) not in values.split():
            raise ValueError(field)
    for flag in ("ambient_glow", "dot_grid", "card_elevation"):
        if not isinstance(data.get(flag, False), bool):
            raise ValueError(flag)
    data.setdefault("palette","auto")
    data.setdefault("subtitle","")
    for key in ("title","palette","subtitle"):
        if not isinstance(data.get(key),str) or (key!="subtitle" and not data[key].strip()):
            raise ValueError(key)
    if not isinstance(data.get("items"),list) or not data["items"]:
        raise ValueError("items")
    for item in data["items"]:
        if not isinstance(item,dict) or set(item)-set("label description tag metric emphasis icon metaphor_hint".split()):
            raise ValueError("item")
        if not isinstance(item.get("label"),str) or not item["label"].strip():
            raise ValueError("label")
        if any(not isinstance(v,bool if k=="emphasis" else str) for k,v in item.items()):
            raise ValueError("item type")
    return data
