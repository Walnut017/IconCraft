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


def rank(cat, query, family="outline", domain="", top=6):
    q = norm(query)
    if not isinstance(family, str) or family not in FAMILIES or not 1 <= top <= 24:
        raise Problem("INVALID_QUERY", "family or top")
    context = norm(domain) if domain else ""
    result = dict(query=query, family=family, revision=cat.revision,
                  status="REVIEW", reason="no_match", candidates=[])
    if NEGATIVE.search(q):
        return dict(result, reason="excluded_meaning")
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
