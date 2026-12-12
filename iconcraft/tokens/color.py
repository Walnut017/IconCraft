"""Normalized sRGB triples. LCH hue in radians. WCAG uses opaque colors."""
import math
import re

RGB = tuple[float,float,float]


def hex_to_srgb(s: str) -> RGB:
    if not re.fullmatch("#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})",s):
        raise ValueError("opaque hex required")
    s = s[1:]
    if len(s)==3:
        s = "".join(c*2 for c in s)
    return tuple(int(s[i:i+2],16)/255 for i in (0,2,4))


def srgb_to_hex(rgb: RGB) -> str:
    return "#"+"".join(f"{round(max(0,min(1,x))*255):02X}" for x in rgb)


def linear(rgb: RGB) -> RGB:
    return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in rgb)


def srgb(rgb: RGB) -> RGB:
    return tuple(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055 for x in rgb)


def to_lab(rgb: RGB) -> RGB:
    r,g,b = linear(rgb)
    l,m,s = map(math.cbrt,(.4122214708*r+.5363325363*g+.0514459929*b,
                           .2119034982*r+.6806995451*g+.1073969566*b,
                           .0883024619*r+.2817188376*g+.6299787005*b))
    return (.2104542553*l+.793617785*m-.0040720468*s,
            1.9779984951*l-2.428592205*m+.4505937099*s,
            .0259040371*l+.7827717662*m-.808675766*s)


def from_lab(lab: RGB) -> RGB:
    y,a,b = lab
    l = (y+.3963377774*a+.2158037573*b)**3
    m = (y-.1055613458*a-.0638541728*b)**3
    s = (y-.0894841775*a-1.291485548*b)**3
    return srgb((4.0767416621*l-3.3077115913*m+.2309699292*s,
                 -1.2684380046*l+2.6097574011*m-.3413193965*s,
                 -.0041960863*l-.7034186147*m+1.707614701*s))


def lch(color: str) -> RGB:
    y,a,b = to_lab(hex_to_srgb(color))
    return y,math.hypot(a,b),math.atan2(b,a)


def from_lch(y: float,c: float,h: float) -> str:
    for _ in range(90):
        rgb = from_lab((y,c*math.cos(h),c*math.sin(h)))
        if min(rgb)>=-1e-5 and max(rgb)<=1.00001:
            break
        c *= .92
    return srgb_to_hex(rgb)


def luminance(rgb: RGB) -> float:
    return sum(a*b for a,b in zip(linear(rgb),(.2126,.7152,.0722)))


def contrast_ratio(fg_hex: str,bg_hex: str) -> float:
    a,b = sorted(luminance(hex_to_srgb(x)) for x in (fg_hex,bg_hex))
    return (b+.05)/(a+.05)
