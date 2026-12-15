"""Offline asset extractor and SHA-256 lock builder for IconCraft v3.0 design_system/."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import posixpath
import re
import shutil
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DESIGN_SYSTEM = ROOT / "design_system"
NPM_REGISTRY = "https://registry.npmjs.org"


def _sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def _fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as resp:
        return json.loads(resp.read().decode("utf8"))


def _fetch_tarball(pkg: str, version: str, cache_dir: Path | None = None) -> tuple[bytes, dict]:
    safe_name = pkg.replace("/", "__")
    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
        tgz_path = cache_dir / f"{safe_name}-{version}.tgz"
        meta_path = cache_dir / f"{safe_name}-{version}.json"
        if tgz_path.is_file() and meta_path.is_file():
            return tgz_path.read_bytes(), json.loads(meta_path.read_text("utf8"))

    meta = _fetch_json(f"{NPM_REGISTRY}/{pkg}/{version}")
    tar_url = meta["dist"]["tarball"]
    with urllib.request.urlopen(tar_url, timeout=120) as resp:
        raw = resp.read()
    if cache_dir:
        (cache_dir / f"{safe_name}-{version}.tgz").write_bytes(raw)
        (cache_dir / f"{safe_name}-{version}.json").write_text(json.dumps(meta), encoding="utf8")
    return raw, meta


def _parse_css_decls(css_text: str) -> dict[str, str]:
    decls: dict[str, str] = {}
    # Match innermost :where(html){...} or :root{...} declaration blocks
    for block in re.findall(r"(?::where\(html\)|:root[^{]*)\{([^{}]+)\}", css_text):
        for item in block.split(";"):
            item = item.strip()
            if not item or ":" not in item:
                continue
            k, v = item.split(":", 1)
            k, v = k.strip(), v.strip()
            if k.startswith("--"):
                decls[k] = v
    return decls


def _resolve_shadow_expr(expr: str, hsl_color: str, base_strength_pct: float) -> str:
    """Resolve Open Props shadow calc() expressions to standalone concrete CSS shadow strings."""
    strengths = {
        "--shadow-strength": f"{base_strength_pct:g}%",
        "--shadow-strength-3": f"{base_strength_pct + 2:g}%",
        "--shadow-strength-4": f"{base_strength_pct + 3:g}%",
        "--shadow-strength-5": f"{base_strength_pct + 4:g}%",
        "--shadow-strength-6": f"{base_strength_pct + 5:g}%",
        "--shadow-strength-7": f"{base_strength_pct + 6:g}%",
        "--shadow-strength-8": f"{base_strength_pct + 7:g}%",
        "--shadow-strength-10": f"{base_strength_pct + 9:g}%",
    }
    highlight = (
        "inset 0 -.5px 0 0 #fff,inset 0 .5px 0 0 rgba(0,0,0,.067)"
        if base_strength_pct < 10
        else "inset 0 -.5px 0 0 hsla(0,0%,100%,.067),inset 0 .5px 0 0 rgba(0,0,0,.467)"
    )
    out = expr.replace("var(--shadow-color)", hsl_color)
    out = out.replace("var(--inner-shadow-highlight)", highlight)
    for k, v in strengths.items():
        out = out.replace(f"var({k})", v)
    return out


def extract_tokens(out_dir: Path, cache_dir: Path | None = None) -> None:
    tokens_dir = out_dir / "tokens"
    tokens_dir.mkdir(parents=True, exist_ok=True)

    # 1. open-props@1.7.23
    op_raw, op_meta = _fetch_tarball("open-props", "1.7.23", cache_dir)
    with tarfile.open(fileobj=io.BytesIO(op_raw), mode="r:gz") as tf:
        op_tokens = json.loads(tf.extractfile("package/open-props.tokens.json").read().decode("utf8"))
        shadows_css = tf.extractfile("package/shadows.min.css").read().decode("utf8")
        fonts_css = tf.extractfile("package/fonts.min.css").read().decode("utf8")
        op_lic = tf.extractfile("package/LICENSE").read().decode("utf8")

    shadow_vars = _parse_css_decls(shadows_css.split("@media", 1)[0])
    font_vars = _parse_css_decls(fonts_css)

    space = {
        k.removeprefix("--size-"): op_tokens[k]["$value"]
        for k in sorted(op_tokens)
        if re.fullmatch(r"--size-(?:000|00|[1-9]|1[0-5]|px-(?:000|00|[1-9]|1[0-5])|content-[1-3]|header-[1-3])", k)
    }
    radius = {
        k.removeprefix("--radius-"): op_tokens[k]["$value"]
        for k in sorted(op_tokens)
        if re.fullmatch(r"--radius-(?:[1-6]|round|blob-[1-5]|drawn-[1-6])", k)
    }
    border_size = {
        k.removeprefix("--border-size-"): op_tokens[k]["$value"]
        for k in sorted(op_tokens)
        if re.fullmatch(r"--border-size-[1-5]", k)
    }
    ratio = {
        k.removeprefix("--ratio-"): op_tokens[k]["$value"]
        for k in sorted(op_tokens)
        if k.startswith("--ratio-")
    }
    layer = {
        k.removeprefix("--layer-"): op_tokens[k]["$value"]
        for k in sorted(op_tokens)
        if k.startswith("--layer-")
    }
    ease = {
        k.removeprefix("--ease-"): op_tokens[k]["$value"]
        for k in sorted(op_tokens)
        if re.fullmatch(r"--ease-(?:[1-5]|spring-[1-5]|out-[1-5]|in-out-[1-5])", k)
    }
    font_size = {
        k.removeprefix("--font-size-"): v
        for k, v in sorted(font_vars.items())
        if k.startswith("--font-size-")
    }
    font_lineheight = {
        k.removeprefix("--font-lineheight-"): v
        for k, v in sorted(font_vars.items())
        if k.startswith("--font-lineheight-")
    }
    font_letterspacing = {
        k.removeprefix("--font-letterspacing-"): v
        for k, v in sorted(font_vars.items())
        if k.startswith("--font-letterspacing-")
    }

    shadow_light: dict[str, str] = {}
    shadow_dark: dict[str, str] = {}
    for k, v in sorted(shadow_vars.items()):
        if re.fullmatch(r"--(?:shadow-[1-6]|inner-shadow-[0-4])", k):
            short = k.removeprefix("--")
            shadow_light[short] = _resolve_shadow_expr(v, "220 3% 15%", 1.0)
            shadow_dark[short] = _resolve_shadow_expr(v, "220 40% 2%", 25.0)

    open_props_doc = {
        "_meta": {
            "package": "open-props",
            "version": op_meta["version"],
            "license": op_meta.get("license", "MIT"),
        },
        "space": space,
        "radius": radius,
        "border_size": border_size,
        "ratio": ratio,
        "font_size": font_size,
        "font_lineheight": font_lineheight,
        "font_letterspacing": font_letterspacing,
        "layer": layer,
        "ease": ease,
        "shadow": shadow_light,
        "shadow_dark": shadow_dark,
    }
    (tokens_dir / "open-props.primitives.json").write_text(
        json.dumps(open_props_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    (tokens_dir / "LICENSE.open-props").write_text(op_lic, encoding="utf8")

    # 2. @radix-ui/colors@3.0.0
    rx_raw, rx_meta = _fetch_tarball("@radix-ui/colors", "3.0.0", cache_dir)
    radix_hues = (
        "gray", "mauve", "slate", "sage", "olive", "sand",
        "tomato", "red", "ruby", "crimson", "pink", "plum", "purple", "violet", "iris",
        "indigo", "blue", "cyan", "teal", "jade", "green", "grass",
        "bronze", "gold", "brown", "orange", "amber", "yellow", "lime", "mint", "sky",
    )
    scales: dict[str, dict[str, dict[str, str]]] = {}
    with tarfile.open(fileobj=io.BytesIO(rx_raw), mode="r:gz") as tf:
        rx_lic = tf.extractfile("package/LICENSE").read().decode("utf8")
        for hue in radix_hues:
            scales[hue] = {}
            for mode, suffix in (("light", ""), ("dark", "-dark")):
                css_txt = tf.extractfile(f"package/{hue}{suffix}.css").read().decode("utf8")
                srgb_block = css_txt.split("@supports", 1)[0]
                steps: dict[str, str] = {}
                for step in range(1, 13):
                    m = re.search(rf"--{hue}-{step}:\s*(#[0-9a-fA-F]{{6}})\s*;", srgb_block)
                    if not m:
                        raise RuntimeError(f"Missing Radix scale token --{hue}-{step} ({mode})")
                    steps[str(step)] = m.group(1).upper()
                scales[hue][mode] = steps

    radix_doc = {
        "_meta": {
            "package": "@radix-ui/colors",
            "version": rx_meta["version"],
            "license": rx_meta.get("license", "MIT"),
        },
        "step_roles": {
            "1": "app_bg",
            "2": "subtle_bg",
            "3": "ui_bg",
            "4": "ui_hover",
            "5": "ui_active",
            "6": "subtle_border",
            "7": "ui_border",
            "8": "strong_border",
            "9": "solid_bg",
            "10": "solid_hover",
            "11": "low_contrast_text",
            "12": "high_contrast_text",
        },
        "scales": scales,
    }
    (tokens_dir / "radix-colors.scales.json").write_text(
        json.dumps(radix_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    (tokens_dir / "LICENSE.radix-colors").write_text(rx_lic, encoding="utf8")

    # 3. open-color@1.9.1
    oc_raw, oc_meta = _fetch_tarball("open-color", "1.9.1", cache_dir)
    with tarfile.open(fileobj=io.BytesIO(oc_raw), mode="r:gz") as tf:
        oc_data = json.loads(tf.extractfile("package/open-color.json").read().decode("utf8"))
        oc_lic = tf.extractfile("package/LICENSE").read().decode("utf8")

    categorical = {
        "light_6": [
            oc_data["blue"][6].upper(),
            oc_data["teal"][6].upper(),
            oc_data["orange"][6].upper(),
            oc_data["violet"][6].upper(),
            oc_data["red"][6].upper(),
            oc_data["lime"][7].upper(),
        ],
        "light_8": [
            oc_data["blue"][6].upper(),
            oc_data["teal"][6].upper(),
            oc_data["orange"][6].upper(),
            oc_data["violet"][6].upper(),
            oc_data["pink"][6].upper(),
            oc_data["green"][6].upper(),
            oc_data["indigo"][6].upper(),
            oc_data["yellow"][7].upper(),
        ],
        "dark_6": [
            oc_data["blue"][4].upper(),
            oc_data["teal"][4].upper(),
            oc_data["orange"][4].upper(),
            oc_data["violet"][4].upper(),
            oc_data["red"][4].upper(),
            oc_data["lime"][4].upper(),
        ],
        "dark_8": [
            oc_data["blue"][4].upper(),
            oc_data["teal"][4].upper(),
            oc_data["orange"][4].upper(),
            oc_data["violet"][4].upper(),
            oc_data["pink"][4].upper(),
            oc_data["green"][4].upper(),
            oc_data["indigo"][4].upper(),
            oc_data["yellow"][4].upper(),
        ],
    }
    oc_doc = {
        "_meta": {
            "package": "open-color",
            "version": oc_meta["version"],
            "license": oc_meta.get("license", "MIT"),
        },
        "white": oc_data["white"].upper(),
        "black": oc_data["black"].upper(),
        "hues": {
            k: [c.upper() for c in v]
            for k, v in oc_data.items()
            if isinstance(v, list)
        },
        "categorical": categorical,
    }
    (tokens_dir / "open-color.palettes.json").write_text(
        json.dumps(oc_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    (tokens_dir / "LICENSE.open-color").write_text(oc_lic, encoding="utf8")


FONT_SPECS = [
    {
        "id": "inter",
        "pkg": "@fontsource/inter",
        "version": "5.3.2",
        "css_paths": ["package/latin-400.css", "package/latin-600.css", "package/latin-700.css", "package/latin-ext-400.css", "package/latin-ext-600.css", "package/latin-ext-700.css"],
        "display_name_zh": "Inter 现代西文",
        "display_name_en": "Inter",
        "category": "sans-modern",
        "script": "latin",
        "weights": [400, 600, 700],
        "license": "SIL OFL 1.1",
        "recommended_for": ["body", "heading", "ui", "ppt"],
    },
    {
        "id": "newsreader",
        "pkg": "@fontsource/newsreader",
        "version": "5.3.1",
        "css_paths": ["package/latin-400.css", "package/latin-600.css", "package/latin-700.css", "package/latin-ext-400.css", "package/latin-ext-600.css", "package/latin-ext-700.css"],
        "display_name_zh": "Newsreader 编辑衬线",
        "display_name_en": "Newsreader",
        "category": "serif-editorial",
        "script": "latin",
        "weights": [400, 600, 700],
        "license": "SIL OFL 1.1",
        "recommended_for": ["editorial", "magazine", "latin-serif"],
    },
    {
        "id": "jetbrains-mono",
        "pkg": "@fontsource/jetbrains-mono",
        "version": "5.3.1",
        "css_paths": ["package/latin-400.css", "package/latin-600.css", "package/latin-700.css", "package/latin-ext-400.css", "package/latin-ext-600.css", "package/latin-ext-700.css"],
        "display_name_zh": "JetBrains Mono 工程等宽",
        "display_name_en": "JetBrains Mono",
        "category": "mono-data",
        "script": "latin",
        "weights": [400, 600, 700],
        "license": "SIL OFL 1.1",
        "recommended_for": ["metric", "code", "tabular-nums"],
    },
    {
        "id": "lxgw-neoxihei",
        "pkg": "cn-fontsource-lxgw-neo-xi-hei-regular",
        "version": "1.0.1",
        "css_paths": ["package/font.css"],
        "display_name_zh": "霞鹜新晰黑",
        "display_name_en": "LXGW Neo XiHei",
        "category": "sans-modern",
        "script": "cjk",
        "weights": [400],
        "license": "SIL OFL 1.1",
        "recommended_for": ["body", "ppt", "tech", "heading"],
    },
    {
        "id": "hwmct",
        "pkg": "@chinese-fonts/hwmct",
        "version": "3.0.0",
        "css_paths": ["package/dist/*/result.css"],
        "display_name_zh": "汇文明朝体",
        "display_name_en": "Huiwen Mincho",
        "category": "serif-editorial",
        "script": "cjk",
        "weights": [400],
        "license": "Public Domain",
        "recommended_for": ["editorial", "magazine", "gov-title", "song"],
    },
    {
        "id": "zhuque-fangsong",
        "pkg": "@chinese-fonts/zqfs",
        "version": "3.0.0",
        "css_paths": ["package/dist/ZhuqueFangsong-Regular/result.css"],
        "display_name_zh": "朱雀仿宋",
        "display_name_en": "Zhuque Fangsong",
        "category": "gov-official",
        "script": "cjk",
        "weights": [400],
        "license": "SIL OFL 1.1",
        "recommended_for": ["gov-official", "fangsong", "legal", "document"],
    },
    {
        "id": "lxgw-wenkai",
        "pkg": "lxgw-wenkai-lite-webfont",
        "version": "1.7.0",
        "css_paths": ["package/lxgwwenkailite-regular.css", "package/lxgwwenkailite-bold.css"],
        "display_name_zh": "霞鹜文楷（Regular + Bold）",
        "display_name_en": "LXGW WenKai",
        "category": "kai-regular",
        "script": "cjk",
        "weights": [400, 700],
        "variable": False,
        "weight_range": None,
        "license": "SIL OFL 1.1",
        "recommended_for": ["kai", "reading", "quote", "gov-heading3"],
    },
    {
        "id": "canger-bangshu",
        "pkg": "@chinese-fonts/cezkzdbs",
        "version": "3.0.0",
        "css_paths": ["package/dist/仓耳周珂正大榜书/result.css"],
        "display_name_zh": "仓耳周珂正大榜书",
        "display_name_en": "Tsanger Zhouke Zhengdabangshu",
        "category": "weibei-monument",
        "script": "cjk",
        "weights": [400],
        "license": "Tsanger Free Commercial",
        "recommended_for": ["weibei", "display", "monument", "poster", "vertical"],
    },
    {
        "id": "jiangxi-zhuokai",
        "pkg": "@chinese-fonts/jxzk",
        "version": "3.0.0",
        "css_paths": ["package/dist/江西拙楷/result.css"],
        "display_name_zh": "江西拙楷",
        "display_name_en": "Jiangxi Zhuokai",
        "category": "weibei-monument",
        "script": "cjk",
        "weights": [400],
        "license": "Free Commercial",
        "recommended_for": ["stele-kai", "culture", "heading", "whiteboard"],
    },
    {
        "id": "honglei-xingshu",
        "pkg": "@chinese-fonts/hlxsjt",
        "version": "3.0.0",
        "css_paths": ["package/dist/鸿雷行书简体/result.css"],
        "display_name_zh": "鸿雷行书简体",
        "display_name_en": "Honglei Xingshu",
        "category": "calligraphy-brush",
        "script": "cjk",
        "weights": [400],
        "license": "Free Commercial",
        "recommended_for": ["calligraphy", "brush", "poster", "vertical"],
    },
    {
        "id": "ma-shan-zheng",
        "pkg": "@fontsource/ma-shan-zheng",
        "version": "5.3.2",
        "css_paths": ["package/index.css"],
        "display_name_zh": "马善政毛笔楷书",
        "display_name_en": "Ma Shan Zheng",
        "category": "calligraphy-brush",
        "script": "cjk",
        "weights": [400],
        "license": "SIL OFL 1.1",
        "recommended_for": ["calligraphy", "brush-kai", "quote", "culture"],
    },
    {
        "id": "smiley-sans",
        "pkg": "@chinese-fonts/dyh",
        "version": "3.0.0",
        "css_paths": ["package/dist/SmileySans-Oblique/result.css"],
        "display_name_zh": "得意黑",
        "display_name_en": "Smiley Sans",
        "category": "art-poster",
        "script": "cjk",
        "weights": [400],
        "license": "SIL OFL 1.1",
        "recommended_for": ["poster", "art-display", "xiaohongshu", "title"],
    },
    {
        "id": "youshe-biaotihei",
        "pkg": "@chinese-fonts/ysbth",
        "version": "3.0.0",
        "css_paths": ["package/dist/优设标题黑/result.css"],
        "display_name_zh": "优设标题黑",
        "display_name_en": "YouSheBiaoTiHei",
        "category": "art-poster",
        "script": "cjk",
        "weights": [400],
        "license": "YouShe Free Commercial",
        "recommended_for": ["poster", "banner", "impact-title"],
    },
    {
        "id": "zcool-xiaowei",
        "pkg": "@fontsource/zcool-xiaowei",
        "version": "5.3.1",
        "css_paths": ["package/index.css"],
        "display_name_zh": "站酷小薇LOGO体",
        "display_name_en": "ZCOOL XiaoWei",
        "category": "art-poster",
        "script": "cjk",
        "weights": [400],
        "license": "SIL OFL 1.1",
        "recommended_for": ["luxury-serif", "magazine", "display", "logo"],
    },
    {
        "id": "zcool-kuaile",
        "pkg": "@fontsource/zcool-kuaile",
        "version": "5.3.1",
        "css_paths": ["package/index.css"],
        "display_name_zh": "站酷快乐体",
        "display_name_en": "ZCOOL KuaiLe",
        "category": "handwritten-sketch",
        "script": "cjk",
        "weights": [400],
        "license": "SIL OFL 1.1",
        "recommended_for": ["sketch", "whiteboard", "playful", "annotation"],
    },
    {
        "id": "noto-sans-sc",
        "pkg": "@fontsource-variable/noto-sans-sc",
        "version": "5.3.2",
        "css_paths": ["package/index.css"],
        "display_name_zh": "思源黑体（全字重可变）",
        "display_name_en": "Noto Sans SC Variable",
        "category": "sans-modern",
        "script": "cjk",
        "weights": [100, 200, 300, 400, 500, 600, 700, 800, 900],
        "variable": True,
        "weight_range": "100 900",
        "license": "SIL OFL 1.1",
        "recommended_for": ["body", "heading", "ui", "ppt", "tech", "report", "executive"],
    },
    {
        "id": "noto-serif-sc",
        "pkg": "@fontsource-variable/noto-serif-sc",
        "version": "5.3.2",
        "css_paths": ["package/index.css"],
        "display_name_zh": "思源宋体（全字重可变）",
        "display_name_en": "Noto Serif SC Variable",
        "category": "serif-editorial",
        "script": "cjk",
        "weights": [200, 300, 400, 500, 600, 700, 800, 900],
        "variable": True,
        "weight_range": "200 900",
        "license": "SIL OFL 1.1",
        "recommended_for": ["serif", "editorial", "magazine", "gov-title", "song", "heading"],
    },
]

CATEGORIES = {
    "sans-modern": {"name_zh": "现代黑体", "name_en": "Modern Sans"},
    "serif-editorial": {"name_zh": "书刊宋体 / 明朝", "name_en": "Editorial Serif & Mincho"},
    "gov-official": {"name_zh": "正式公文仿宋", "name_en": "Official Document Fangsong"},
    "kai-regular": {"name_zh": "端庄正楷", "name_en": "Regular Kai"},
    "weibei-monument": {"name_zh": "魏碑 / 榜书碑刻", "name_en": "Weibei & Monument Stele"},
    "calligraphy-brush": {"name_zh": "行楷 / 毛笔书法", "name_en": "Brush & Running Script"},
    "art-poster": {"name_zh": "潮流艺术标题", "name_en": "Art & Poster Display"},
    "handwritten-sketch": {"name_zh": "手写 / 白板趣味", "name_en": "Handwritten & Sketch"},
    "mono-data": {"name_zh": "数字 / 代码等宽", "name_en": "Data & Code Monospace"},
}

TYPOGRAPHY_MODES = {
    "modern-tech": {
        "label_zh": "现代科技（思源黑体全字重 + Inter）",
        "display": "noto-sans-sc",
        "heading": "noto-sans-sc",
        "body": "noto-sans-sc",
        "accent": "inter",
        "mono": "jetbrains-mono",
        "latin": "inter",
        "system_fallbacks": {
            "display": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "heading": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "body": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "accent": ["PingFang SC", "Microsoft YaHei", "sans-serif"],
            "mono": ["SF Mono", "Consolas", "Noto Sans Mono CJK SC", "monospace"],
        },
        "type_scale": {"display": 44, "h1": 34, "h2": 24, "body": 14.5, "caption": 12, "metric": 42},
        "line_height_body": 1.62,
        "tracking_display": "-0.025em",
        "supports_vertical": False,
    },
    "gov-official": {
        "label_zh": "正式公文（国标红头/仿宋体系）",
        "display": "hwmct",
        "heading": "noto-sans-sc",
        "body": "zhuque-fangsong",
        "accent": "lxgw-wenkai",
        "mono": "jetbrains-mono",
        "latin": "newsreader",
        "system_fallbacks": {
            "display": ["FZXiaoBiaoSong-B05S", "方正小标宋简体", "Songti SC", "Noto Serif CJK SC", "SimSun", "serif"],
            "heading": ["SimHei", "黑体", "Heiti SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "body": ["FangSong_GB2312", "仿宋_GB2312", "FangSong", "仿宋", "STFangsong", "Noto Serif CJK SC", "serif"],
            "accent": ["KaiTi_GB2312", "楷体_GB2312", "KaiTi", "楷体", "STKaiti", "serif"],
            "mono": ["Consolas", "Noto Sans Mono CJK SC", "monospace"],
        },
        "type_scale": {"display": 46, "h1": 34, "h2": 22, "body": 15.0, "caption": 12, "metric": 38},
        "line_height_body": 1.75,
        "tracking_display": "0.02em",
        "supports_vertical": False,
    },
    "weibei-culture": {
        "label_zh": "魏碑国风（榜书碑刻 + 端楷）",
        "display": "canger-bangshu",
        "heading": "jiangxi-zhuokai",
        "body": "lxgw-wenkai",
        "accent": "hwmct",
        "mono": "jetbrains-mono",
        "latin": "newsreader",
        "system_fallbacks": {
            "display": ["STXinwei", "华文新魏", "LiSu", "隶书", "Noto Serif CJK SC", "serif"],
            "heading": ["STXinwei", "华文新魏", "STKaiti", "楷体", "serif"],
            "body": ["STKaiti", "KaiTi", "Noto Serif CJK SC", "serif"],
            "accent": ["Songti SC", "SimSun", "Noto Serif CJK SC", "serif"],
            "mono": ["Consolas", "monospace"],
        },
        "type_scale": {"display": 52, "h1": 36, "h2": 24, "body": 15.0, "caption": 12, "metric": 40},
        "line_height_body": 1.72,
        "tracking_display": "0.04em",
        "supports_vertical": True,
    },
    "calligraphy-editorial": {
        "label_zh": "行楷书法（水墨行书 + 明朝正文）",
        "display": "honglei-xingshu",
        "heading": "ma-shan-zheng",
        "body": "hwmct",
        "accent": "lxgw-wenkai",
        "mono": "jetbrains-mono",
        "latin": "newsreader",
        "system_fallbacks": {
            "display": ["STXingkai", "华文行楷", "FZShuTi", "方正舒体", "STKaiti", "serif"],
            "heading": ["STXingkai", "STKaiti", "楷体", "serif"],
            "body": ["Songti SC", "Noto Serif CJK SC", "SimSun", "serif"],
            "accent": ["KaiTi", "STKaiti", "serif"],
            "mono": ["Consolas", "monospace"],
        },
        "type_scale": {"display": 54, "h1": 36, "h2": 24, "body": 15.0, "caption": 12, "metric": 40},
        "line_height_body": 1.74,
        "tracking_display": "0.03em",
        "supports_vertical": True,
    },
    "poster-impact": {
        "label_zh": "潮流海报（得意黑 + 优设标题黑）",
        "display": "smiley-sans",
        "heading": "youshe-biaotihei",
        "body": "lxgw-neoxihei",
        "accent": "zcool-xiaowei",
        "mono": "jetbrains-mono",
        "latin": "inter",
        "system_fallbacks": {
            "display": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "heading": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "body": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "accent": ["Songti SC", "Noto Serif CJK SC", "serif"],
            "mono": ["SF Mono", "Consolas", "monospace"],
        },
        "type_scale": {"display": 50, "h1": 36, "h2": 24, "body": 14.5, "caption": 12, "metric": 44},
        "line_height_body": 1.60,
        "tracking_display": "-0.015em",
        "supports_vertical": False,
    },
    "magazine-vintage": {
        "label_zh": "复古刊物（小薇艺术衬线 + 思源宋体 + 霞鹜文楷）",
        "display": "zcool-xiaowei",
        "heading": "noto-serif-sc",
        "body": "lxgw-wenkai",
        "accent": "newsreader",
        "mono": "jetbrains-mono",
        "latin": "newsreader",
        "system_fallbacks": {
            "display": ["Songti SC", "Noto Serif CJK SC", "Georgia", "serif"],
            "heading": ["Songti SC", "Noto Serif CJK SC", "SimSun", "serif"],
            "body": ["STKaiti", "Noto Serif CJK SC", "serif"],
            "accent": ["Georgia", "Noto Serif CJK SC", "serif"],
            "mono": ["SF Mono", "Consolas", "monospace"],
        },
        "type_scale": {"display": 46, "h1": 34, "h2": 23, "body": 15.0, "caption": 12, "metric": 40},
        "line_height_body": 1.72,
        "tracking_display": "-0.01em",
        "supports_vertical": False,
    },
    "executive-consult": {
        "label_zh": "高管咨询（思源黑体标题 + 思源宋体要点）",
        "display": "noto-sans-sc",
        "heading": "noto-serif-sc",
        "body": "noto-sans-sc",
        "accent": "inter",
        "mono": "jetbrains-mono",
        "latin": "inter",
        "system_fallbacks": {
            "display": ["Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "sans-serif"],
            "heading": ["Songti SC", "Noto Serif CJK SC", "SimSun", "serif"],
            "body": ["Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "sans-serif"],
            "accent": ["Georgia", "sans-serif"],
            "mono": ["Consolas", "monospace"],
        },
        "type_scale": {"display": 42, "h1": 32, "h2": 22, "body": 14.0, "caption": 12, "metric": 42},
        "line_height_body": 1.60,
        "tracking_display": "-0.02em",
        "supports_vertical": False,
    },
    "sketch-whiteboard": {
        "label_zh": "手绘白板（快乐体 + 拙楷 + 文楷）",
        "display": "zcool-kuaile",
        "heading": "jiangxi-zhuokai",
        "body": "lxgw-wenkai",
        "accent": "zcool-kuaile",
        "mono": "jetbrains-mono",
        "latin": "inter",
        "system_fallbacks": {
            "display": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "cursive", "sans-serif"],
            "heading": ["STKaiti", "Noto Serif CJK SC", "cursive", "serif"],
            "body": ["STKaiti", "Noto Sans CJK SC", "sans-serif"],
            "accent": ["cursive", "sans-serif"],
            "mono": ["Consolas", "monospace"],
        },
        "type_scale": {"display": 44, "h1": 32, "h2": 22, "body": 14.5, "caption": 12, "metric": 38},
        "line_height_body": 1.65,
        "tracking_display": "0em",
        "supports_vertical": False,
    },
    "mono-engineering": {
        "label_zh": "工程看板（等宽数字 + 现代黑体）",
        "display": "jetbrains-mono",
        "heading": "lxgw-neoxihei",
        "body": "lxgw-neoxihei",
        "accent": "jetbrains-mono",
        "mono": "jetbrains-mono",
        "latin": "jetbrains-mono",
        "system_fallbacks": {
            "display": ["JetBrains Mono", "SF Mono", "Consolas", "Noto Sans CJK SC", "monospace"],
            "heading": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "body": ["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "sans-serif"],
            "accent": ["SF Mono", "Consolas", "monospace"],
            "mono": ["SF Mono", "Consolas", "Noto Sans Mono CJK SC", "monospace"],
        },
        "type_scale": {"display": 42, "h1": 32, "h2": 22, "body": 14.0, "caption": 12, "metric": 46},
        "line_height_body": 1.60,
        "tracking_display": "-0.02em",
        "supports_vertical": False,
    },
}


def _rewrite_font_css(css_path_in_tar: str, css_text: str, css_family: str, members_by_name: dict, tf: tarfile.TarFile, font_dir: Path) -> list[str]:
    css_dir = posixpath.dirname(css_path_in_tar)
    blocks: list[str] = []
    copied_files: set[str] = set()

    for m in re.finditer(r"@font-face\s*\{([^}]+)\}", css_text):
        body = m.group(1)
        # Find the .woff2 URL inside src:
        url_match = re.search(r"url\(\s*['\"]?([^'\")]+?\.woff2)['\"]?\s*\)", body, re.I)
        if not url_match:
            continue
        rel_woff2 = url_match.group(1)
        tar_member_name = posixpath.normpath(posixpath.join(css_dir, rel_woff2))
        member = members_by_name.get(tar_member_name)
        if member is None:
            raise RuntimeError(f"Missing referenced woff2 {tar_member_name} from {css_path_in_tar}")

        flat_name = posixpath.basename(tar_member_name)
        dest = font_dir / flat_name
        if flat_name not in copied_files:
            dest.write_bytes(tf.extractfile(member).read())
            copied_files.add(flat_name)

        style_m = re.search(r"font-style\s*:\s*([^;}\n]+)", body)
        weight_m = re.search(r"font-weight\s*:\s*([^;}\n]+)", body)
        range_m = re.search(r"unicode-range\s*:\s*([^;}]+)", body)

        font_style = style_m.group(1).strip().rstrip(";") if style_m else "normal"
        font_weight = weight_m.group(1).strip().rstrip(";") if weight_m else "400"
        src_format = "woff2-variations" if "woff2-variations" in body else "woff2"
        lines = [
            "@font-face {",
            f"  font-family: '{css_family}';",
            f"  font-style: {font_style};",
            f"  font-weight: {font_weight};",
            "  font-display: block;",
            f"  src: url('./{flat_name}') format('{src_format}');",
        ]
        if range_m:
            lines.append(f"  unicode-range: {range_m.group(1).strip().rstrip(';')};")
        lines.append("}")
        blocks.append("\n".join(lines))

    return blocks


def extract_fonts(out_dir: Path, cache_dir: Path | None = None, *, only_ids: set[str] | None = None) -> dict[str, dict]:
    fonts_root = out_dir / "fonts"
    existing_reg_fonts: dict[str, dict] = {}
    existing_font_locks: dict[str, dict] = {}
    if only_ids is None:
        if fonts_root.exists():
            shutil.rmtree(fonts_root)
    else:
        reg_path = fonts_root / "registry.json"
        lock_path = out_dir / "manifest.lock.json"
        if reg_path.is_file():
            existing_reg_fonts = json.loads(reg_path.read_text(encoding="utf8")).get("fonts", {})
        if lock_path.is_file():
            existing_font_locks = json.loads(lock_path.read_text(encoding="utf8")).get("fonts", {})
    fonts_root.mkdir(parents=True, exist_ok=True)

    registry_fonts: dict[str, dict] = {}
    font_locks: dict[str, dict] = {}

    for spec in FONT_SPECS:
        fid = spec["id"]
        css_family = f"IC-{fid}"
        if only_ids is not None and fid not in only_ids:
            if fid not in existing_reg_fonts or fid not in existing_font_locks:
                raise RuntimeError(f"Missing existing font metadata for untouched pack {fid}")
            prev = dict(existing_reg_fonts[fid])
            prev["variable"] = bool(spec.get("variable", False))
            prev["weight_range"] = spec.get("weight_range")
            registry_fonts[fid] = prev
            font_locks[fid] = dict(existing_font_locks[fid])
            continue

        raw, meta = _fetch_tarball(spec["pkg"], spec["version"], cache_dir)
        actual_version = meta["version"]
        font_dir = fonts_root / fid
        if font_dir.exists():
            shutil.rmtree(font_dir)
        font_dir.mkdir(parents=True, exist_ok=True)

        all_blocks: list[str] = []
        has_upstream_unicode_range = False
        lic_parts: list[str] = [f"{spec['display_name_en']} ({spec['display_name_zh']}) — {spec['pkg']}@{actual_version}\nLicense: {spec['license']}\n"]
        css_header_note = ""

        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
            import fnmatch
            members = {m.name: m for m in tf.getmembers() if m.isfile()}
            matched_css = []
            for pat in spec["css_paths"]:
                matched_css.extend(sorted(name for name in members if fnmatch.fnmatch(name, pat)))
            for css_rel in matched_css:
                member = members[css_rel]
                css_text = tf.extractfile(member).read().decode("utf8", "replace")
                if "unicode-range" in css_text:
                    has_upstream_unicode_range = True
                if not css_header_note and "@font-face" in css_text:
                    css_header_note = css_text.split("@font-face", 1)[0].strip()
                all_blocks.extend(_rewrite_font_css(css_rel, css_text, css_family, members, tf, font_dir))

            for lic_name in ("package/OFL.txt", "package/LICENSE", "package/LICENSE.md", "package/README.md"):
                if lic_name in members:
                    lic_parts.append(f"\n--- {lic_name} ---\n" + tf.extractfile(members[lic_name]).read().decode("utf8", "replace")[:4000])
            if css_header_note:
                lic_parts.append("\n--- Upstream Font Header ---\n" + css_header_note[:2500])

        if not all_blocks:
            raise RuntimeError(f"Zero @font-face rules extracted for {fid}")
        if has_upstream_unicode_range and len(all_blocks) > 1:
            missing_ur = [i for i, b in enumerate(all_blocks) if "unicode-range:" not in b]
            if missing_ur:
                raise RuntimeError(f"Dropped unicode-range on {len(missing_ur)}/{len(all_blocks)} blocks for {fid}")

        css_out = "\n".join(all_blocks) + "\n"
        if "http://" in css_out or "https://" in css_out:
            raise RuntimeError(f"External URL leaked into font.css for {fid}")
        (font_dir / "font.css").write_text(css_out, encoding="utf8")
        (font_dir / "LICENSE").write_text("\n".join(lic_parts), encoding="utf8")

        woff2_files = sorted(font_dir.glob("*.woff2"))
        total_bytes = sum(p.stat().st_size for p in woff2_files)
        tree_manifest = "\n".join(f"{p.name}:{_sha256_bytes(p.read_bytes())}" for p in woff2_files)

        registry_fonts[fid] = {
            "id": fid,
            "css_family": css_family,
            "display_name_zh": spec["display_name_zh"],
            "display_name_en": spec["display_name_en"],
            "category": spec["category"],
            "script": spec["script"],
            "weights": spec["weights"],
            "variable": bool(spec.get("variable", False)),
            "weight_range": spec.get("weight_range"),
            "license": spec["license"],
            "upstream": f"{spec['pkg']}@{actual_version}",
            "slice_count": len(woff2_files),
            "total_bytes": total_bytes,
            "recommended_for": spec["recommended_for"],
        }
        font_locks[fid] = {
            "upstream": f"{spec['pkg']}@{actual_version}",
            "license": spec["license"],
            "css_sha256": _sha256_bytes((font_dir / "font.css").read_bytes()),
            "slice_count": len(woff2_files),
            "total_bytes": total_bytes,
            "tree_sha256": _sha256_bytes(tree_manifest.encode("utf8")),
        }
        print(f"  [font] {fid:<18} slices={len(woff2_files):>3} size={total_bytes/1024/1024:>5.2f} MB ({spec['category']})")

    registry_doc = {
        "schema_version": 1,
        "categories": CATEGORIES,
        "fonts": registry_fonts,
        "modes": TYPOGRAPHY_MODES,
    }
    (fonts_root / "registry.json").write_text(
        json.dumps(registry_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    return font_locks


def extract_shapes(out_dir: Path) -> dict[str, dict]:
    """Generate and validate 18 curated SVG shapes + design_system/shapes/registry.json."""
    import sys

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from iconcraft.catalog import validate_svg_v2
    from iconcraft.primitives import shapes as ic_shapes

    shapes_dir = out_dir / "shapes"
    shapes_dir.mkdir(parents=True, exist_ok=True)
    for stale in shapes_dir.glob("*.svg"):
        stale.unlink()

    specs = [
        ("bg/waves-hero", "bg-waves-hero.svg", "bg", "Layered Hero Waves", ["hero", "wave", "flow", "gradient"], {"aspect": "3.75:1", "blend": "normal"}, lambda: ic_shapes.generate_layered_waves(1200, 320, layers=4, seed=101, smooth=True)),
        ("bg/waves-layered", "bg-waves-layered.svg", "bg", "Top Inverted Layered Waves", ["header", "wave", "divider", "organic"], {"aspect": "3.33:1", "blend": "normal"}, lambda: ic_shapes.generate_layered_waves(1200, 360, layers=5, seed=202, flip=True, smooth=True)),
        ("bg/peaks-hero", "bg-peaks-hero.svg", "bg", "Stacked Mountain Peaks", ["peaks", "mountain", "horizon", "terrain"], {"aspect": "3.75:1", "blend": "normal"}, lambda: ic_shapes.generate_stacked_peaks(1200, 320, layers=4, peaks=6, seed=303)),
        ("bg/low-poly-dark", "bg-low-poly-dark.svg", "bg", "Low-Poly Mosaic Grid", ["poly", "geometric", "mosaic", "facet", "poster"], {"aspect": "16:9", "blend": "normal"}, lambda: ic_shapes.generate_low_poly_grid(960, 540, cols=8, rows=5, jitter=0.38, seed=404)),
        ("bg/topo-subtle", "bg-topo-subtle.svg", "bg", "Topographic Contours", ["topo", "map", "contour", "wireframe"], {"aspect": "16:10", "blend": "multiply"}, lambda: ic_shapes.generate_topo_contours(800, 500, rings=9, seed=505, opacity=0.45)),
        ("bg/grid-fade-dots", "bg-grid-fade-dots.svg", "bg", "Radial Dot Matrix Grid", ["dots", "grid", "blueprint", "fade"], {"aspect": "16:10", "blend": "normal"}, lambda: ic_shapes.generate_grid_fade(800, 500, step=32, style="dots", seed=606)),
        ("accent/blob-soft", "accent-blob-soft.svg", "accent", "Soft Organic Blob", ["blob", "organic", "backdrop", "badge"], {"aspect": "1:1", "blend": "normal"}, lambda: ic_shapes.generate_organic_blob(400, 400, lobes=7, variance=0.22, seed=808, gradient=True)),
        ("accent/blob-organic", "accent-blob-organic.svg", "accent", "Dynamic Organic Blob", ["blob", "splash", "accent", "vibrant"], {"aspect": "1:1", "blend": "normal"}, lambda: ic_shapes.generate_organic_blob(400, 400, lobes=10, variance=0.32, seed=909, gradient=True)),
        ("accent/radial-burst", "accent-radial-burst.svg", "accent", "Radial Spotlight Burst", ["burst", "rays", "spotlight", "radial"], {"aspect": "1:1", "blend": "screen"}, lambda: ic_shapes.generate_radial_burst(500, 500, rays=24, inner_radius=24, seed=1010, opacity=0.26)),
        ("texture/paper-grain", "texture-paper-grain.svg", "texture", "Xuan Paper Fractal Grain", ["grain", "paper", "noise", "xuan", "ink"], {"aspect": "3:2", "blend": "overlay"}, lambda: ic_shapes.generate_paper_grain_svg(600, 400, base_frequency=0.65, num_octaves=3, opacity=0.10, seed=1212)),
        ("texture/grid-fade-lines", "texture-grid-fade-lines.svg", "texture", "Fading Engineering Blueprint Lines", ["lines", "blueprint", "tech", "draft"], {"aspect": "16:10", "blend": "normal"}, lambda: ic_shapes.generate_grid_fade(800, 500, step=36, style="lines", seed=707)),
        ("divider/double-hairline", "divider-double-hairline.svg", "divider", "Double Hairline Editorial Rule", ["divider", "hairline", "rule", "editorial"], {"aspect": "25:1", "blend": "normal"}, lambda: ic_shapes.generate_divider_svg(1200, 48, style="double-hairline", seed=1313)),
        ("divider/diamond-rule", "divider-diamond-rule.svg", "divider", "Diamond Centerpiece Divider", ["divider", "diamond", "crest", "section"], {"aspect": "25:1", "blend": "normal"}, lambda: ic_shapes.generate_divider_svg(1200, 48, style="diamond-rule", seed=1414)),
        ("divider/cloud-knot", "divider-cloud-knot.svg", "divider", "Cloud-Knot Symmetry Divider", ["divider", "knot", "guochao", "oriental", "chinese"], {"aspect": "25:1", "blend": "normal"}, lambda: ic_shapes.generate_divider_svg(1200, 48, style="cloud-knot", seed=1616)),
        ("frame/corner-bracket", "frame-corner-bracket.svg", "frame", "Architectural Corner Brackets", ["frame", "bracket", "corner", "callout"], {"aspect": "16:11", "blend": "normal"}, lambda: ic_shapes.generate_corner_frame_svg(320, 220, style="bracket", seed=1717)),
        ("frame/corner-huiwen", "frame-corner-huiwen.svg", "frame", "Huiwen Lattice Corner Frame", ["frame", "huiwen", "chinese", "lattice", "traditional"], {"aspect": "16:11", "blend": "normal"}, lambda: ic_shapes.generate_corner_frame_svg(320, 220, style="huiwen", seed=1818)),
        ("seal/zhuwen", "seal-zhuwen.svg", "seal", "Zhuwen Red-Ink Stamp Seal Frame", ["seal", "stamp", "zhuwen", "vermilion", "chinese", "gov"], {"aspect": "1:1", "blend": "multiply"}, lambda: ic_shapes.generate_stamp_seal_frame(140, variant="zhuwen", primary="#2563eb", secondary="#7c3aed", seed=1919)),
        ("seal/baiwen", "seal-baiwen.svg", "seal", "Baiwen Carved Stamp Seal Frame", ["seal", "stamp", "baiwen", "carved", "chinese", "ink"], {"aspect": "1:1", "blend": "multiply"}, lambda: ic_shapes.generate_stamp_seal_frame(140, variant="baiwen", primary="#2563eb", secondary="#7c3aed", seed=2020)),
    ]

    entries: dict[str, dict] = {}
    for shape_id, filename, cat, title, tags, hints, fn in specs:
        svg = fn()
        validate_svg_v2(svg, allow_defs=True)
        out_path = shapes_dir / filename
        out_path.write_text(svg, encoding="utf8")
        raw = out_path.read_bytes()
        entries[shape_id] = {
            "id": shape_id,
            "file": f"shapes/{filename}",
            "category": cat,
            "title": title,
            "tags": tags,
            "default_primary": "#2563eb",
            "default_secondary": "#7c3aed",
            "sha256": _sha256_bytes(raw),
            "bytes": len(raw),
            "hints": hints,
        }

    reg_doc = {
        "schema_version": 1,
        "count": len(entries),
        "categories": sorted({v["category"] for v in entries.values()}),
        "shapes": entries,
    }
    (shapes_dir / "registry.json").write_text(
        json.dumps(reg_doc, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
    )
    return entries


def write_manifest_lock(out_dir: Path, font_locks: dict[str, dict]) -> None:
    locked_files: dict[str, dict] = {}
    for rel in sorted(
        list((out_dir / "tokens").glob("*"))
        + [out_dir / "fonts" / "registry.json"]
        + (list((out_dir / "shapes").glob("*")) if (out_dir / "shapes").is_dir() else [])
        + (list((out_dir / "components").glob("*")) if (out_dir / "components").is_dir() else [])
        + (list((out_dir / "media").glob("*")) if (out_dir / "media").is_dir() else [])
    ):
        if rel.is_file():
            raw = rel.read_bytes()
            key = rel.relative_to(out_dir).as_posix()
            locked_files[key] = {"sha256": _sha256_bytes(raw), "bytes": len(raw)}

    lock_doc = {
        "schema_version": 1,
        "files": locked_files,
        "fonts": font_locks,
    }
    (out_dir / "manifest.lock.json").write_text(
        json.dumps(lock_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build offline IconCraft design_system/ tokens, fonts, and shapes")
    parser.add_argument("--cache-dir", type=Path, help="Optional tarball cache directory")
    parser.add_argument("--out", type=Path, default=DESIGN_SYSTEM)
    parser.add_argument("--shapes-only", action="store_true", help="Offline: regenerate curated shapes and refresh manifest.lock.json without fetching npm")
    parser.add_argument("--refresh-lock", action="store_true", help="Offline: refresh manifest.lock.json hashes for all local tokens/shapes/components/media without fetching npm")
    parser.add_argument("--update-fonts", nargs="+", metavar="ID", help="Fetch/update specific font IDs and refresh registry + manifest.lock.json")
    args = parser.parse_args()

    if args.shapes_only or args.refresh_lock:
        lock_file = args.out / "manifest.lock.json"
        font_locks = json.loads(lock_file.read_text(encoding="utf8")).get("fonts", {}) if lock_file.is_file() else {}
        if args.shapes_only:
            extract_shapes(args.out)
        write_manifest_lock(args.out, font_locks)
        locked_cnt = len(json.loads(lock_file.read_text(encoding="utf8")).get("files", {}))
        print(f"Done (offline lock refresh). Locked {locked_cnt} files and {len(font_locks)} font packs in {lock_file}")
        return

    with tempfile.TemporaryDirectory() as tmp:
        cache = args.cache_dir or Path(tmp)
        if args.update_fonts:
            known = {s["id"] for s in FONT_SPECS}
            unknown = [fid for fid in args.update_fonts if fid not in known]
            if unknown:
                raise SystemExit(f"Unknown font id(s): {unknown}")
            print(f"Incrementally updating font pack(s): {', '.join(args.update_fonts)} ...")
            font_locks = extract_fonts(args.out, cache, only_ids=set(args.update_fonts))
            write_manifest_lock(args.out, font_locks)
            total_font_mb = sum(v["total_bytes"] for v in font_locks.values()) / (1024 * 1024)
            print(f"Done. Locked {len(font_locks)} font packs ({total_font_mb:.2f} MB) in {args.out}")
            return

        print("Extracting Layer 1 tokens...")
        extract_tokens(args.out, cache)
        print(f"Extracting Layer 2 open-source font packs ({len(FONT_SPECS)} families)...")
        font_locks = extract_fonts(args.out, cache)
        print("Extracting Layer 3 curated SVG shapes (18 shapes)...")
        shapes_entries = extract_shapes(args.out)
        write_manifest_lock(args.out, font_locks)

    total_font_mb = sum(v["total_bytes"] for v in font_locks.values()) / (1024 * 1024)
    print(f"Done. Locked {len(font_locks)} font packs ({total_font_mb:.2f} MB) and {len(shapes_entries)} shapes into {args.out}")


if __name__ == "__main__":
    main()
