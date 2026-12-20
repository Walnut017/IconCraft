"""Bilingual search & metaphor ranking across 21,393 offline super-pack vector icons."""
from collections import Counter
import re
import unicodedata

from .catalog import Problem

NEGATIVE = re.compile(r"禁止|严禁|不得|不可|禁用|无需|不要|不使用|消防车|防火墙|付费墙|\b(no|not|without|off|firetruck|firewall|paywall)\b")

PACK_PRIORITY = {
    "lucide": 1.18,
    "iconpark": 1.15,
    "phosphor": 1.10,
    "phosphor-regular": 1.08,
    "tabler-outline": 1.06,
    "remix-line": 1.05,
    "phosphor-fill": 1.03,
    "tabler-filled": 1.02,
    "remix-fill": 1.01,
    "phosphor-thin": 1.00,
}

# Domain concept synonyms -> canonical icon keys across the super catalog
INDUSTRY_ALIASES = {
    "定点收集": "package-import", "建筑垃圾收集": "package-import", "分类归集": "package-import",
    "渣土运输": "truck", "建筑垃圾清运": "truck", "骨料运输": "truck", "固废转运": "truck",
    "分选处置": "building-factory", "资源化处理厂": "building-factory", "固废处理厂": "building-factory", "再生骨料生产线": "building-factory",
    "再生砌块": "wall", "透水砖": "wall", "再生路面砖": "wall",
    "电化学储能": "battery-3", "储能电池": "battery-3", "储能系统": "battery-3", "削峰储能": "battery-3",
    "分布式光伏": "sun", "屋顶光伏": "sun", "光伏发电": "sun",
    "风力发电": "wind", "风电场": "wind", "海上风电": "wind",
    "充电桩": "battery-charging", "充电设施": "battery-charging", "车辆充电": "battery-charging",
    "电网接入": "network", "配电网络": "network", "并网": "network",
    "冷水机组": "snowflake", "集中供冷": "snowflake", "冷冻站": "snowflake",
    "集中供热": "flame", "供暖": "flame", "热源站": "flame",
    "设备检修": "tools", "预防性维护": "tools", "机房运维": "tools",
    "电子归档": "archive", "竣工归档": "archive", "文件归档": "archive",
    "档案检索": "search", "全文检索": "search", "档案查询": "search",
    "访问控制": "lock", "数据加密": "lock", "权限锁定": "lock",
    "专项审计": "clipboard-check", "竣工验收": "clipboard-check", "合规审查": "clipboard-check",
    "专项债资金": "coins", "建设投资": "coins", "运营成本": "coins",
    "碳核算": "calculator", "能耗核算": "calculator", "成本核算": "calculator",
    "能耗统计": "chart-bar", "排放统计": "chart-bar", "用能分析": "chart-bar",
    "能源结构": "chart-pie", "用能占比": "chart-pie", "排放构成": "chart-pie",
    "能耗下降": "trending-down", "碳排放下降": "trending-down", "碳减排": "trending-down",
    "原料仓库": "box", "成品仓库": "box", "骨料仓储": "box",
    "建筑节能": "building", "办公楼": "building", "商业建筑": "building", "公共楼宇": "building",
    "运输路线": "route", "行车路线": "route", "路径规划": "route",
}


def norm(s):
    if not isinstance(s, str) or not s.strip() or len(s) > 160 or not s.isprintable():
        raise Problem("INVALID_QUERY", "expected 1..160 printable characters")
    return unicodedata.normalize("NFKC", s).strip().casefold()


def tokens(value):
    return re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", value)


def _search_super_packs(cat, q: str, family: str, weight: str | None, top: int) -> list[dict]:
    """Millisecond bilingual search across Lucide, Phosphor (4 weights), Tabler, Remix, and IconPark."""
    inv = cat.get_inverted_index()
    q_slug = re.sub(r"[\s_]+", "-", q)
    q_tokens = set(tokens(q))
    q_bigrams = set()
    for chunk in re.findall(r"[\u3400-\u9fff]{2,}", q):
        q_bigrams.add(chunk)
        for i in range(len(chunk) - 1):
            q_bigrams.add(chunk[i : i + 2])

    lookup_tokens = q_tokens | q_bigrams
    candidate_keys: Counter = Counter()
    for tok in lookup_tokens:
        for key in inv.get(tok, ()):
            candidate_keys[key] += 1
    if q_slug in cat.labels or q_slug in cat.index_terms or any(q_slug in ks for ks in cat.assets._lazy_keys.values()):
        candidate_keys[q_slug] += 5
    alias_key = INDUSTRY_ALIASES.get(q)
    if alias_key:
        candidate_keys[alias_key] += 12

    target_packs = list(cat.packs) if family == "all" else [family]
    if weight and weight != "all":
        target_packs = [p for p in target_packs if cat.packs[p].get("native_style") == weight]

    pack_key_sets = {p: set(cat.assets._lazy_keys.get(p, ())) for p in target_packs}
    # Merge eagerly loaded user/custom icons (~/.iconcraft/icons & ~/.iconcraft/custom)
    for uid in cat.assets._eager:
        if "/" in uid:
            pk, ik = uid.split("/", 1)
            if pk in pack_key_sets:
                pack_key_sets[pk].add(ik)
                if q_slug == ik or q in ik:
                    candidate_keys[ik] += 6
    scored = []
    for key, hit_count in candidate_keys.most_common(400):
        label = cat.labels.get(key, key)
        label_low = label.casefold()
        terms = [t.casefold() for t in cat.index_terms.get(key, ())]
        exact_key = q_slug == key or q == label_low or key == alias_key
        exact_term = q in terms
        sub_label = (len(q) >= 2 and q in label_low) or (len(label_low) >= 2 and label_low in q)
        key_parts = set(re.findall(r"[a-z0-9]+", key))
        token_overlap = len(q_tokens & key_parts)

        base_score = (
            (120.0 if exact_key else 0.0)
            + (65.0 if exact_term else 0.0)
            + (28.0 if sub_label else 0.0)
            + token_overlap * 14.0
            + hit_count * 4.0
        )
        if base_score <= 0:
            continue

        evidence = sorted(
            set(([q] if (exact_key or exact_term) else []) + list(q_tokens & key_parts) + ([label] if sub_label else []))
        )
        for p in target_packs:
            if key not in pack_key_sets[p]:
                continue
            uid = f"{p}/{key}"
            p_boost = PACK_PRIORITY.get(p, 1.0)
            # Boost IconPark slightly on Chinese queries since it has native Chinese enterprise coverage
            if p == "iconpark" and re.search(r"[\u3400-\u9fff]", q):
                p_boost += 0.10
            scored.append(
                dict(
                    id=uid,
                    label=label,
                    pack=p,
                    weight=cat.packs[p].get("native_style", "outline"),
                    score=round(base_score * p_boost, 4),
                    exact=exact_key,
                    evidence=evidence or [key],
                )
            )

    scored.sort(key=lambda r: (-r["score"], r["id"]))
    if family == "all" and len(scored) > top:
        picked = []
        seen_pack_key = set()
        for row in scored:
            k = (row["pack"], row["id"].split("/", 1)[1])
            if k not in seen_pack_key:
                seen_pack_key.add(k)
                picked.append(row)
                if len(picked) >= top:
                    break
        return picked
    return scored[:top]


def rank(cat, query, family="all", domain="", top=6, weight=None):
    q = norm(query)
    valid_families = set(cat.packs) | {"all"}
    if not isinstance(family, str) or family not in valid_families or not 1 <= top <= 50:
        raise Problem("INVALID_QUERY", "family or top")
    context = norm(domain) if domain else ""
    result = dict(
        query=query, family=family, revision=cat.revision,
        status="REVIEW", reason="no_match", candidates=[],
    )
    if "非盈利" in q or "非营利" in q or NEGATIVE.search(q) or re.search(r"非回收|不回收|停止|关闭|未通过|不合规|禁止", q):
        return dict(result, status="EXCLUDED", reason="excluded_meaning")
    if q in ("处置", "利用") and any(t in context for t in ("资产", "行政", "金融")):
        return dict(result, reason="domain_conflict")

    from .semantic.metaphors import suggest

    # Direct ID match (e.g. "lucide/rocket")
    if "/" in q and q in cat.assets:
        item = cat.assets[q]
        pack = q.split("/", 1)[0]
        return dict(
            result, status="MATCH", reason="pack",
            candidates=[
                dict(
                    id=item.id,
                    label=item.label,
                    pack=pack,
                    weight=cat.packs[pack].get("native_style", "outline"),
                    score=150.0,
                    exact=True,
                    evidence=[q],
                )
            ],
        )

    metaphor_family = "lucide" if family == "all" else family
    metaphor_hits = suggest(cat, q, query, metaphor_family, top)
    if metaphor_hits:
        for rank_idx, mhit in enumerate(metaphor_hits):
            pack = mhit["id"].split("/", 1)[0]
            mhit.setdefault("pack", pack)
            mhit.setdefault("weight", cat.packs.get(pack, {}).get("native_style", "outline"))
            mhit.setdefault("score", round(135.0 - rank_idx * 4.0, 2))
        if q in {k.casefold() for k in cat.metaphors}:
            return dict(result, status="SUGGESTED", reason="visual_candidates", candidates=metaphor_hits[:top])

    super_hits = _search_super_packs(cat, q, family, weight, top)
    if metaphor_hits and super_hits:
        merged = []
        seen = set()
        for row in [*metaphor_hits, *super_hits]:
            if row["id"] not in seen:
                seen.add(row["id"])
                merged.append(row)
        return dict(result, status="SUGGESTED", reason="visual_candidates", candidates=merged[:top])

    if super_hits:
        exact_hits = [h for h in super_hits if h["exact"]]
        if len(exact_hits) == 1 and family != "all":
            return dict(result, status="MATCH", reason="pack", candidates=exact_hits)
        return dict(result, status="SUGGESTED", reason="super_catalog", candidates=super_hits)

    if metaphor_hits:
        return dict(result, status="SUGGESTED", reason="visual_candidates", candidates=metaphor_hits[:top])
    return result
