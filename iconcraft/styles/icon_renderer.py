from html import escape
from functools import lru_cache
from ..catalog import namespace_svg_ids
from ..media import frame,paint,FONT
from ..tokens.palettes import ramp
from ..tokens.color import contrast_ratio
from ..tokens.typography import wrap_text
from .geometry import normalize_stroke_width,squircle,topology
from .presets import THEMES,ICONS


class Canvas:
    def __init__(self,cat,style,palette="auto"):
        self.cat,self.style=cat,style
        self.bg,default,self.accent=THEMES[style]
        self.palette=default if palette=="auto" else palette
        self.dark=contrast_ratio("#FFFFFF",self.bg)>4.5
        self.ink="#F8FAFC" if self.dark else "#13243B"
        self.defs={}
        self.used=set()

    def grad(self,name=None,white=False):
        name=name or self.palette
        uid=name+str(int(white))
        ink,colors=ramp(name,white)
        stops="".join(f'<stop offset="{i/(len(colors)-1)}" stop-color="{s}"/>' for i,s in enumerate(colors))
        self.defs[uid]=f'<linearGradient id="{uid}" x2="95%" y2="65%">{stops}</linearGradient>'
        return f"url(#{uid})",ink

    def shadow(self):
        self.defs["shade"]=f'<filter id="shade" x="-60%" y="-60%" width="220%" height="230%"><feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="{self.accent}" flood-opacity=".19"/></filter>'
        return 'filter="url(#shade)"'

    def finish(self,w,h,body,slot="page"):
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>{"".join(self.defs.values())}</defs>{rect(0,0,w,h,self.bg)}{body}</svg>'
        return namespace_svg_ids(svg,slot)

    def icon(self,uid,x,y,size,variant,sw=2,foreground=None):
        item=self.cat.assets[uid]
        self.used.add(uid.split("/")[0])
        v=ICONS.index(variant)
        ink=foreground or self.ink
        g,_=self.grad()
        shape=squircle(x,y,size)
        body=""
        if v==1:
            # A horizontal or vertical stroke has a zero-area object bounding box.
            unit=int(float(self.cat.metadata[uid]["viewBox"].split()[2]))
            if not self.dark:
                g=self.grad(white=True)[0]
            key=g[5:-1]
            gid=f"{key}-stroke-{unit}"
            self.defs[gid]=self.defs[key].replace(f'id="{key}" x2="95%" y2="65%"',
                f'id="{gid}" gradientUnits="userSpaceOnUse" x2="{unit}" y2="{unit}"')
            ink=f"url(#{gid})"
        if v==2:
            body=circle(x+size*.5,y+size*.5,size*.48,self.accent,.13)
        if v==3:
            ink="#FFFFFF"
            body=f'<path d="{shape}" fill="{self.grad(white=True)[0]}" stroke="#FFFFFF" stroke-opacity=".55" {self.shadow()}/>'
        if v==4:
            ink="#FFFFFF"
            body=rect(x,y,size,size,"#20375C",size*.32,f'stroke="{g}" fill-opacity=".92"')
            body+=circle(x+size*.32,y+size*.3,size*.24,g,.29)
        if v==5:
            body=f'<path d="{shape}" fill="{self.accent}" fill-opacity=".10" stroke="{self.accent}" stroke-opacity=".35"/>'
        if v==7:
            body=circle(x+size*.72,y+size*.27,size*.23,"#E37036",.48)
        s=size*(.55 if v in (3,4,5) else .74)
        def glyph(color,weight):
            svg=normalize_stroke_width(paint(item,color),float(self.cat.metadata[uid]["viewBox"].split()[2]),s,weight)
            if v==2:
                svg=svg.replace('opacity="0.2"',f'fill="{self.accent}" opacity=".36"')
            return frame(svg,x+(size-s)/2,y+(size-s)/2,s)
        if v==6:
            return f'<g transform="rotate(-4 {x+size/2} {y+size/2})" {self.shadow()}>'+glyph("#FFFFFF",sw+7)+glyph("#30244C",sw)+"</g>"
        return body+glyph(ink,sw)

    def combine(self,ids,kind):
        nodes,lines=topology(kind,len(ids))
        body=f'<g stroke="{self.accent}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">{lines}</g>'
        for uid,(x,y,s) in zip(ids,nodes):
            body+=self.icon(uid,x-s/2,y-s/2,s,"minimal-line")
        return body


def rect(x,y,w,h,fill,r=0,extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" rx="{r}" {extra}/>'


def circle(x,y,r,fill,opacity=1):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" opacity="{opacity}"/>'


def text(x,y,value,size,color,bold=400):
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{bold}" fill="{color}">{escape(value)}</text>'


_measure_lines = lru_cache(maxsize=512)(wrap_text)

def lines(x,y,value,width,size,color,count=4,bold=400):
    data=_measure_lines(value,width,size,count)
    if data["truncated"]:
        raise ValueError("text exceeds component; increase width or shorten copy")
    return "".join(text(x,y+i*size*1.5,s,size,color,bold) for i,s in enumerate(data["lines"]))
