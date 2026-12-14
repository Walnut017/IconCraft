from functools import lru_cache
import re
import unicodedata

OPEN="（【《「『“‘("
CLOSE="，。、！？；：）】》」』”’…,.!?;:)"


@lru_cache(maxsize=32)
def font(size: int):
    try:
        from PIL import ImageFont
    except ImportError:
        return None
    for name in (
        "msyh.ttc",
        "PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "NotoSansCJK-Regular.ttc",
        "SourceHanSansSC-Regular.otf",
        "simhei.ttf",
    ):
        try:
            return ImageFont.truetype(name,size)
        except OSError:
            pass
    return None


def units(c: str) -> float:
    if c.isspace():
        return .30
    if c in "il1.,:":
        return .32
    if unicodedata.east_asian_width(c) in "WF":
        return .95 if unicodedata.category(c).startswith("P") else 1.
    return .58 if c.isdigit() else .66 if c.isupper() else .54


def measure(text: str,size: int) -> float:
    f=font(size)
    return f.getlength(text) if f else sum(map(units,text))*size


def wrap_text(text: str,max_width_px: float,font_size: int,max_lines: int=3,ellipsis: bool=True) -> dict:
    if min(max_width_px,font_size,max_lines)<=0:
        raise ValueError("positive dimensions required")
    def fits(s):
        return measure(s,font_size)<=max_width_px
    lines=[]
    for paragraph in text.split("\n"):
        line=""
        for token in re.findall(r"[A-Za-z0-9_]+|.",paragraph):
            if fits(line+token):
                line+=token
                continue
            carry=""
            if line and (line[-1] in OPEN or token[0] in CLOSE):
                carry,line=line[-1],line[:-1]
            if line.strip():
                lines.append(line.rstrip())
            line=carry
            for ch in token.lstrip():
                if not fits(ch):
                    raise ValueError("glyph exceeds box")
                if not fits(line+ch):
                    lines.append(line)
                    line=""
                line+=ch
        lines.append(line.rstrip())
    clipped=len(lines)>max_lines
    lines=lines[:max_lines]
    if clipped and ellipsis:
        if not fits("…"):
            raise ValueError("ellipsis exceeds box")
        while not fits(lines[-1]+"…") or lines[-1].endswith(tuple(OPEN)):
            lines[-1]=lines[-1][:-1]
        lines[-1]+="…"
    return dict(lines=lines,widths=[measure(s,font_size) for s in lines],
                height=len(lines)*font_size*1.35,truncated=clipped)
