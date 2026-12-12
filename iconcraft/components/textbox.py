from ..styles.icon_renderer import rect,circle,text,lines
from ..styles.presets import BOXES


def textbox(c,item,variant,x,y,w,h=192,icon_style="gradient-badge"):
    i=BOXES.index(variant)
    g,fg=c.grad()
    ink="#15253A"
    bg="#FFFFFF"
    edge="none"
    extra=""
    if i in (0,5):
        bg,ink=g,fg
        edge="#FFFFFF"
        extra=c.shadow()
    elif i==1:
        bg,edge="#F6FAFF",g
    elif i==2:
        bg,edge="#14203B",g
        ink="#FFFFFF"
        extra='fill-opacity=".94"'
    out=rect(x,y,w,h,bg,22,f'stroke="{edge}" stroke-width="1.5" {extra}')
    if i==1:
        out+=rect(x+34,y-3,86,7,g,3)
        out+=rect(x,y,w,h,g,22,'opacity=".045"')
    if i==2:
        for j in range(5):
            out+=f'<path d="M{x+w-150+j*23} {y+h-8}l70 -150" stroke="#FFFFFF" stroke-opacity=".055"/>'
    if i==3:
        out+=rect(x,y+15,6,h-30,g,3)
    if i==4:
        out+=text(x+4,y+91,"“",84,g,700)+rect(x+97,y+h-28,w-145,2,g)
    if i==5:
        out+=circle(x+w-95,y+87,77,"#FFFFFF",.08)
    left=x+36
    if i==4:
        left=x+105
    elif item.get("icon"):
        if icon_style in ("gradient-badge","gradient-stroke") and i in (0,5):
            out+=circle(x+62,y+76,36,"#FFFFFF",.98)
            icon_style="minimal-line"
            icon_ink="#15253A"
        else:
            icon_ink=ink
        out+=c.icon(item["icon"],x+28,y+42,68,icon_style,2.4,icon_ink)
        left=x+120
    metric=item.get("metric","")
    if metric:
        out+=lines(x+w-175,y+103,metric,155,38,ink,1,700)
    width=w-(left-x)-36-(160 if metric else 0)
    out+=lines(left,y+64,item["label"],width,30,ink,1,700)
    out+=lines(left,y+107,item.get("description",""),width,19,ink,3)
    return out
