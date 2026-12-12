import math
from .color import lch, from_lch, luminance, hex_to_srgb
from ..catalog import namespace_svg_ids


def stops(left: str,right: str,count: int=3) -> list[str]:
    if not 1<=count<=3:
        raise ValueError("1..3 intermediate stops")
    y,c,h = lch(left)
    z,d,k = lch(right)
    if c<1e-6:
        h=k
    if d<1e-6:
        k=h
    delta = math.remainder(k-h,math.tau)
    return [left]+[from_lch(y+(z-y)*t,c+(d-c)*t,h+delta*t)
                   for t in (i/(count+1) for i in range(1,count+1))]+[right]


def min_gradient_contrast(fg_hex: str, gradient_stops: list[str]) -> float:
    # Each sRGB segment has convex luminance. Max at endpoints, min by ternary search.
    colors = list(map(hex_to_srgb,gradient_stops))
    fg = luminance(hex_to_srgb(fg_hex))
    lo,hi = min(map(luminance,colors)),max(map(luminance,colors))
    for a,b in zip(colors,colors[1:]):
        if all(x<=y for x,y in zip(a,b)) or all(x>=y for x,y in zip(a,b)):
            continue
        def lum(t):
            return luminance(tuple(x+(y-x)*t for x,y in zip(a,b)))
        u,v = 0,1
        for _ in range(40):
            p,q = (2*u+v)/3,(u+2*v)/3
            if lum(p)<lum(q):
                v=q
            else:
                u=p
        lo=min(lo,lum((u+v)/2))
    if lo<=fg<=hi:
        return 1.
    return (lo+.05)/(fg+.05) if fg<lo else (fg+.05)/(hi+.05)


def pick_accessible_ink(bg_stops: list[str],prefer_dark: str="#0F172A",
                        prefer_light: str="#FFFFFF",min_ratio: float=4.5) -> tuple[str,list[str]]:
    values = list(map(lch,bg_stops))
    for i in range(101):
        options = []
        for ink,direction in ((prefer_dark,1),(prefer_light,-1)):
            adjusted = [from_lch(max(0,min(1,y+direction*i/100)),c,h) for y,c,h in values]
            options.append((min_gradient_contrast(ink,adjusted),ink,adjusted))
        ratio,ink,colors = max(options)
        if ratio>=min_ratio:
            return ink,colors
    raise ValueError("unreachable contrast")


def surface(colors: list[str], mode: str="linear", angle: float=0, slot: str="s") -> str:
    if mode not in ("linear","radial","aurora","border-gradient") or len(colors)<2:
        raise ValueError("gradient mode or stops")
    for color in colors:
        hex_to_srgb(color)
    dx,dy = math.cos(math.radians(angle)),math.sin(math.radians(angle))
    scale = abs(dx)*320+abs(dy)*120
    coords = f'gradientUnits="userSpaceOnUse" x1="{160-dx*scale/2}" y1="{60-dy*scale/2}" x2="{160+dx*scale/2}" y2="{60+dy*scale/2}"'
    body = "".join(f'<stop offset="{i/(len(colors)-1)}" stop-color="{s}"/>' for i,s in enumerate(colors))
    defs = f'<linearGradient id="g" {coords}>{body}</linearGradient>'
    if mode=="radial":
        defs = f'<radialGradient id="g">{body}</radialGradient>'
    paint = 'fill="url(#g)"'
    if mode=="border-gradient":
        paint = 'stroke="url(#g)" stroke-width="3" fill="#F8FAFC"'
    rect = '<rect x="2" y="2" width="316" height="116" rx="18" '
    layers = rect+paint+'/>'
    if mode=="aurora":
        for i,col in enumerate((colors[-1],colors[0])):
            defs += f'<radialGradient id="a{i}" cx="{.2+i*.6}" cy="{.8-i*.6}"><stop offset="0" stop-color="{col}" stop-opacity=".38"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>'
            layers += rect+f'fill="url(#a{i})"/>'
    return namespace_svg_ids(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 120"><defs>{defs}</defs>{layers}</svg>',slot)
