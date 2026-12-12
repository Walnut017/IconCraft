from .tokenizer import tokenize


def suggest(cat, q, original, family, top):
    match=max((k for k in cat.metaphors if k.casefold() in q),key=len,default=None)
    parts=tokenize(original,set(cat.labels.values())|set(cat.metaphors))
    names=cat.metaphors.get(match,[])
    if not names:
        names=[key for key,label in cat.labels.items() if q in (label,key) or label in parts or key=="-".join(parts)]
    result=[]
    for name in names:
        for pack in dict.fromkeys([family,"lucide",*cat.packs]):
            uid=pack+"/"+name
            if uid in cat.assets:
                item=cat.assets[uid]
                result.append(dict(id=uid,label=item.label,evidence=[match or q,item.label],
                                   reason=f"{match or q} → {item.label}（{name}）" + CUES.get(name,"，以具体物件提示主题，需结合标签复核"),exact=False))
                break
    return result[:top]

CUES = {
    "refresh-cw":"，回环强调持续反馈",
    "rocket":"，向上推进突出加速",
    "trending-up":"，斜率表达趋势",
    "triangle-alert":"，警示轮廓标出风险",
    "compass":"，方向隐喻引导",
    "bot":"，角色形象强调代理执行",
    "cpu":"，芯片指代底层计算",
    "sparkles":"，星芒暗示智能辅助",
    "workflow":"，节点连接表示任务编排",
    "layers":"，层叠表现结构拆分",
    "target":"，同心聚焦突出关键点",
    "magnet":"，吸引力指代聚集",
    "scissors":"，剪切表达分解",
}
