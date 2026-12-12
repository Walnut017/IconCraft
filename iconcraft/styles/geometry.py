import math
import re


def normalize_stroke_width(svg: str, source_unit: float, target_render_size: float,
                           desired_visual_px: float=2.0) -> str:
    if min(source_unit,target_render_size,desired_visual_px)<=0:
        raise ValueError("positive dimensions required")
    sw=desired_visual_px*source_unit/target_render_size
    return re.sub(r'stroke-width="[0-9.]+"', f'stroke-width="{sw:.7f}"',svg)


def squircle(x,y,s):
    # Four cubic arcs approximating x^4 + y^4 = 1.
    r=s/2
    k=r*.913
    return (f'M{x+r} {y} C{x+r+k} {y} {x+s} {y+r-k} {x+s} {y+r} '
            f'C{x+s} {y+r+k} {x+r+k} {y+s} {x+r} {y+s} '
            f'C{x+r-k} {y+s} {x} {y+r+k} {x} {y+r} '
            f'C{x} {y+r-k} {x+r-k} {y} {x+r} {y}Z')


def topology(kind,n):
    if n not in (2,3,4):
        raise ValueError("2..4 icons")
    if kind in ("flow-horizontal","bidirectional"):
        size=128/n
        nodes=[(18+i*124/(n-1),80,size*.49) for i in range(n)]
        pairs=list(zip(nodes,nodes[1:]))
    elif kind=="badge-corner":
        nodes=[(61,62,96)]+[(134-i*43,133,36) for i in range(n-1)]
        pairs=[]
    elif kind in ("hub-spoke","orbit-4"):
        hub=kind=="hub-spoke"
        count=n-int(hub)
        nodes=[(80+55*math.sin(math.tau*i/count),80-55*math.cos(math.tau*i/count),36)
               for i in range(count)]
        center=(80,80,40 if hub else 0)
        pairs=[(center,p) for p in nodes]
        if hub:
            nodes.insert(0,center)
    else:
        raise ValueError(kind)
    lines=""
    for (x,y,s),(a,b,t) in pairs:
        theta=math.atan2(b-y,a-x)
        length=math.hypot(a-x,b-y)-.57*(s+t)-4
        d=f'M0 0H{length}'
        if kind in ("bidirectional","flow-horizontal"):
            d+=f'm-4 -4l4 4 -4 4'
        if kind=="bidirectional":
            d+='M4 -4L0 0 4 4'
        lines+=f'<path transform="translate({x} {y}) rotate({math.degrees(theta)}) translate({.57*s+2} 0)" d="{d}"/>'
    return nodes,lines
