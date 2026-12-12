import re


def segment(text, words, reverse=False):
    if reverse:
        return [s[::-1] for s in segment(text[::-1],{w[::-1] for w in words})[::-1]]
    size = max(map(len,words),default=1)
    result, unknown = [], ""
    cursor = 0
    while cursor<len(text):
        tail = text[cursor:cursor+size]
        hit = next((tail[:i] for i in range(len(tail),0,-1) if tail[:i] in words),"")
        if hit:
            if unknown:
                result.extend(unknown[j:j+2] for j in range(max(1,len(unknown)-1)))
                unknown=""
            result.append(hit)
        else:
            unknown+=tail[0]
        cursor+=len(hit) or 1
    if unknown:
        result.extend(unknown[j:j+2] for j in range(max(1,len(unknown)-1)))
    return result


def tokenize(text,words):
    text=re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",text)
    out=[]
    for part in re.findall(r"[a-zA-Z0-9]+|[\u3400-\u9fff]+",text):
        if part.isascii():
            out.append(part.lower())
        else:
            for rev in (False,True):
                out.extend(segment(part,words,rev))
    return list(dict.fromkeys(out))
