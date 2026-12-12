"""Conservative bilingual ranking with evidence attached to every result."""
from collections import Counter
import math
import re
import unicodedata

from .catalog import FAMILIES, Problem

NEGATIVE = re.compile(r"禁止|严禁|不得|不可|禁用|无需|不要|不使用|消防车|防火墙|付费墙|\b(no|not|without|off|firetruck|firewall|paywall)\b")
COMPOUND = ("虚拟电厂", "源网荷储", "资产处置", "行政处置", "碳排放监测", "电动重卡调度")
SENSITIVE = {"利用", "处置", "资源", "管理", "系统", "平台"}
INDUSTRY = ("废弃物", "建筑垃圾", "固废", "再生建材")


def norm(s):
    if not isinstance(s, str) or not s.strip() or len(s) > 160 or not s.isprintable():
        raise Problem("INVALID_QUERY", "expected 1..160 printable characters")
    return unicodedata.normalize("NFKC", s).strip().casefold()


def tokens(value):
    return re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", value)


# Grouping by primary catalog label keeps both families in sync.
TERMS = {
    "收集":"定点收集 建筑垃圾收集 分类归集",
    "运输":"渣土运输 建筑垃圾清运 骨料运输 固废转运",
    "处置":"资源化处理厂 固废处理厂 再生骨料生产线",
    "利用":"再生砌块 透水砖 再生路面砖",
    "回收":"材料回收 废料回收 资源再利用",
    "储能":"电化学储能 储能电池 储能系统 削峰储能",
    "太阳能":"分布式光伏 屋顶光伏 光伏发电",
    "风能":"风力发电 风电场 海上风电",
    "充电":"充电桩 充电设施 车辆充电",
    "电网":"电网接入 配电网络 并网",
    "制冷":"冷水机组 集中供冷 冷冻站",
    "热源":"集中供热 供暖 热源站",
    "温度":"供水温度 回水温度 室内温度",
    "运维":"设备检修 预防性维护 机房运维",
    "归档":"电子归档 竣工归档 文件归档",
    "查询":"档案检索 全文检索 档案查询",
    "隐私":"访问控制 数据加密 权限锁定",
    "审核":"专项审计 竣工验收 合规审查",
    "成本":"专项债资金 建设投资 运营成本",
    "核算":"碳核算 能耗核算 成本核算",
    "统计":"能耗统计 排放统计 用能分析",
    "占比":"能源结构 用能占比 排放构成",
    "下降":"能耗下降 碳排放下降 碳减排",
    "仓储":"原料仓库 成品仓库 骨料仓储",
    "建筑":"办公楼 商业建筑 公共楼宇",
    "路线":"运输路线 行车路线 路径规划",
}
ALIASES = {term: label for label, terms in TERMS.items() for term in terms.split()}


def rank(cat, query, family="outline", domain="", top=6):
    q = norm(query)
    if not isinstance(family, str) or family not in cat.packs or not 1 <= top <= 24:
        raise Problem("INVALID_QUERY", "family or top")
    context = norm(domain) if domain else ""
    result = dict(query=query, family=family, revision=cat.revision,
                  status="REVIEW", reason="no_match", candidates=[])
    if "非盈利" in q or "非营利" in q or NEGATIVE.search(q) or re.search(r"非回收|不回收|停止|关闭|未通过|不合规|禁止", q):
        return dict(result,status="EXCLUDED", reason="excluded_meaning")
    if q in ("处置", "利用") and any(t in context for t in ("资产","行政","金融")):
        return dict(result, reason="domain_conflict")
    from .semantic.metaphors import suggest
    if family not in FAMILIES:
        hits=[i for i in cat.assets.values() if i.id.startswith(family+"/") and (q in i.terms or q==i.id)]
        if len(hits)==1:
            i=hits[0]
            return dict(result,status="MATCH",reason="pack",candidates=[dict(id=i.id,label=i.label,exact=True,evidence=[q])])
    if q in ALIASES and family in FAMILIES:
        item = next(i for i in cat.icons.values()
                    if i.id.startswith(family + "/") and i.label == ALIASES[q])
        hit = dict(id=item.id, label=item.label, score=100, exact=True, evidence=[q,item.label])
        return dict(result, status="MATCH", reason="industry_alias", candidates=[hit])
    if q in ("源网荷储", "虚拟电厂", "车网互动", "资产处置", "行政处置", "电动重卡调度"):
        return dict(result, reason="needs_diagram")
    options=suggest(cat,q,query,family,top)
    if options and (family not in FAMILIES or not any(q in i.terms or q==i.id for i in cat.icons.values())):
        return dict(result,status="SUGGESTED",reason="visual_candidates",candidates=options)
    if family not in FAMILIES:
        return result
    industry = any(x in context for x in INDUSTRY)
    ambiguous = any(x in q for x in COMPOUND) or (q in SENSITIVE and not industry)
    items = [i for i in cat.icons.values() if i.id.startswith(family+"/")]
    docs = [Counter(tokens(" ".join(i.terms))) for i in items]
    df = Counter(t for doc in docs for t in doc)
    avg = sum(d.total() for d in docs)/len(docs)
    words = set(tokens(q))
    scored = []
    for item, doc in zip(items, docs):
        exact = q in item.terms or q == item.id
        phrases = [t for t in item.terms if re.search("[\u3400-\u9fff]", t)
                   and len(t) >= 2 and t in q]
        matched = sorted(words & doc.keys())
        if not exact and not phrases and not matched:
            continue
        bm25 = sum(math.log(1+(len(docs)-df[t]+.5)/(df[t]+.5))*doc[t]*2.5/
                   (doc[t]+1.5*(.25+.75*doc.total()/avg)) for t in matched)
        coverage = max([len(t)/len(q) for t in phrases] + [0])
        score = 100*exact + coverage*10 + bm25
        scored.append(dict(id=item.id, label=item.label, score=round(score, 5),
                           exact=exact, evidence=sorted(set(phrases + matched + ([q] if exact else [])))))
    scored.sort(key=lambda r: (-r["score"], r["id"]))
    result["candidates"] = scored[:top]
    if ambiguous:
        result["reason"] = "compound_or_ambiguous"
    elif scored and scored[0]["exact"] and sum(x["exact"] for x in scored) == 1:
        result.update(status="MATCH", reason="unique_exact")
    elif scored:
        result["reason"] = "partial_or_tied"
    return result
