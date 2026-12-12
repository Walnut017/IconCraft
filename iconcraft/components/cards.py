from ..styles.icon_renderer import rect,lines


def card(c,item,x,y,w,h,variant,featured=False,kpi=False,elevate=False):
    bg="#18243C" if c.dark else "#FFFFFF"
    edge="#354359" if c.dark else "#DDE3EC"
    ink=c.ink
    g,_=c.grad()
    extra=c.shadow() if elevate else ""
    r=20
    out=""
    if c.style=="editorial-warm":
        r=2
        edge="#DED1BD"
    if c.style=="neo-brutal":
        out+=rect(x+6,y+7,w,h,"#18181B",4)
        r,edge=4,"#18181B"
        extra='stroke-width="2"'
    if c.style=="consulting-pro":
        r=5
    out+=rect(x,y,w,h,bg,r,f'stroke="{edge}" {extra}')
    if c.style=="gov-classic":
        out+=rect(x+6,y+6,w-12,h-12,"none",13,'stroke="#C9AF99"')
    if featured or c.style=="consulting-pro":
        out+=rect(x+1,y+24,5,h-48,g,2)
    if item.get("icon"):
        out+=c.icon(item["icon"],x+w-83,y+18,60,variant,2.25)
    if item.get("tag"):
        out+=lines(x+24,y+42,item["tag"],w-116,15,ink,1,600)
    metric=item.get("metric")
    if metric:
        mg=c.grad(white=True)[0] if not c.dark else ink
        out+=lines(x+24,y+115,metric,w-50,38 if not kpi else 44,mg,1,700)
    pos=y+(154 if metric else 96)
    out+=lines(x+24,pos,item["label"],w-48,26 if featured else 21,ink,1,700)
    if item.get("description"):
        out+=lines(x+24,pos+36,item["description"],w-48,17,ink,int((y+h-pos-25)/26))
    return out
