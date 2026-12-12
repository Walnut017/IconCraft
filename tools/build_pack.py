"""Build independent SVG packs from local npm archives."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "outline": ("@tabler/icons", "3.46.0", "icons/outline/{}.svg",
                "f2RYFl3fzPwj5WO82x6en0dmkjefxEfOm16D1ByM6cj/McNiwOkL4VaPUoP9VVIrXAD9WnTSVFr70px703b//A=="),
    "duotone": ("@phosphor-icons/core", "2.1.1", "assets/duotone/{}-duotone.svg",
                "v4ARvrip4qBCImOE5rmPUylOEK4iiED9ZyKjcvzuezqMaiRASCHKcRIuvvxL/twvLpkfnEODCOJp5dM4eZilxQ==")
}


import argparse
import re
sys.path.insert(0,str(ROOT))
from iconcraft.catalog import validate_svg_v2

LUCIDE="ravTgZodIVLO53rJyjIq0iuCRHs+kjd3dAfOcTbA41KCDfdy0Pt6Me8akkhda3jRpbIxjKe1PpYZOg2eQnI/lA=="


def extract(path, package, version, sri, prefix, suffix, names, limit):
    if hashlib.sha512(path.read_bytes()).digest()!=base64.b64decode(sri,validate=True):
        raise ValueError("archive integrity")
    with tarfile.open(path) as t:
        members=set(t.getnames())
        def read(p):
            if t.getmember(p).size>500000 or not t.getmember(p).isfile():
                raise ValueError("invalid tar member")
            return t.extractfile(p).read().decode().replace("\r\n","\n")
        meta=json.loads(read("package/package.json"))
        if (meta["name"],meta["version"])!=(package,version):
            raise ValueError("wrong archive")
        notice=read(next(p for p in ("package/LICENSE","package/LICENSE.md","package/License") if p in members))
        icons={}
        for name in names:
            key=prefix+name+suffix
            if key not in members:
                continue
            svg=read(key)
            svg=re.sub(r"<!--.*?-->","",svg,flags=re.S).strip()
            validate_svg_v2(svg)
            icons[name]=svg
            if len(icons)>=limit:
                break
        if not icons:
            raise ValueError("empty pack")
        return dict(package=package, version=version, license=meta.get("license"), notice=notice,files=icons)


def archive_names(path):
    with tarfile.open(path) as t:
        return set(t.getnames())


def main():
    parser=argparse.ArgumentParser()
    for name in ("tabler","phosphor","lucide","remix"):
        parser.add_argument("--"+name,type=Path)
    parser.add_argument("--only",nargs="+")
    parser.add_argument("--remix-sha512")
    parser.add_argument("--remix-version")
    parser.add_argument("--remix-category",default="System")
    args=parser.parse_args()
    if args.only and any(not re.fullmatch("[a-z0-9-]+",key) for key in args.only):
        parser.error("invalid icon ID")
    if args.remix and not (args.remix_version and args.remix_sha512 and re.fullmatch("[A-Za-z0-9 &-]+",args.remix_category)):
        parser.error("provide remix version, category and expected SHA-512 (base64)")
    if not any((args.tabler,args.lucide,args.phosphor,args.remix)):
        parser.error("supply at least one local archive")
    data=ROOT/"data"
    names=json.loads((data/"concepts_core.json").read_text("utf8"))
    def add(key,path,source,prefix,suffix,style,limit,skip=()):
        if not path:
            return
        pkg,v,_,sri=source
        wanted=args.only or [k for k in names if k not in skip]
        if args.only and key.startswith("tabler-") and not set(prefix+k+suffix for k in wanted).intersection(archive_names(path)):
            return
        pack=extract(path,pkg,v,sri,prefix,suffix,wanted,len(wanted) if args.only else limit)
        pack.update(native_style=style)
        if pack["license"] not in ("MIT","ISC","Apache-2.0"):
            raise ValueError(pack["license"])
        dest=data/"packs"/(key+("-extra" if args.only else "")+".json")
        dest.write_text(json.dumps(pack,ensure_ascii=False,sort_keys=True,indent=1)+"\n","utf8",newline="\n")
        print(key,len(pack["files"]))
    old=lambda f: json.loads((data/(f+".json")).read_bytes())["files"]
    add("lucide",args.lucide,("lucide-static","0.469.0","",LUCIDE),"package/icons/",".svg","outline",220)
    for variant,limit in [("outline",45),("filled",60)]:
        add("tabler-"+variant,args.tabler,SOURCES["outline"],"package/icons/"+variant+"/",".svg",variant,limit,old("outline") if variant=="outline" else ())
    add("phosphor",args.phosphor,SOURCES["duotone"],"package/assets/duotone/","-duotone.svg","duotone",60,old("duotone"))
    if args.remix:
        add("remix",args.remix,("remixicon",args.remix_version,"",args.remix_sha512),"package/icons/"+args.remix_category+"/","-line.svg","outline",60)
    paths=list((data/"packs").glob("*.json"))+[data/n for n in ("outline.json","duotone.json","outline.LICENSE","duotone.LICENSE","concepts.txt","concepts_core.json","metaphors.json")]
    lock={p.relative_to(data).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    (data/"lock.json").write_text(json.dumps(lock,sort_keys=True,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    main()
