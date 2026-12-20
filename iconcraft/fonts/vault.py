"""SHA-256 verified offline FontVault, 9 Typography Modes, and OS/user font auto-discovery."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Iterable

from ..catalog import Problem
from ..paths import user_fonts_dir

ROOT = Path(__file__).resolve().parents[2]
DESIGN_SYSTEM = ROOT / "design_system"
_URL_RE = re.compile(r"url\(\s*['\"]?(\./[^'\")]+\.(?:woff2|ttf|otf))['\"]?\s*\)", re.IGNORECASE)

_SYSTEM_FONT_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("fangsong", ("fangsong", "仿宋", "stfangsong")),
    ("kai", ("kaiti", "stkaiti", "楷体", "wenkai")),
    ("weibei_calligraphy", ("xinwei", "新魏", "weibei", "魏碑", "xingkai", "行楷", "lisu", "隶书", "shuti", "舒体", "bangshu")),
    ("serif", ("songti", "simsun", "xiaobiaosong", "小标宋", "noto serif cjk", "source han serif", "mingliu")),
    ("mono", ("jetbrains mono", "sf mono", "consolas", "noto sans mono", "zen hei mono", "fira code", "menlo")),
    ("sans", ("microsoft yahei", "pingfang", "noto sans cjk", "source han sans", "harmonyos", "wenquanyi", "heiti", "simhei", "inter")),
]


def _sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def _quote_family(name: str) -> str:
    if name in ("sans-serif", "serif", "monospace", "cursive", "fantasy", "system-ui"):
        return name
    return f"'{name}'"


def _format_stack(families: Iterable[str]) -> str:
    seen: set[str] = set()
    parts: list[str] = []
    for fam in families:
        if fam and fam not in seen:
            seen.add(fam)
            parts.append(_quote_family(fam))
    return ", ".join(parts)


@dataclass(frozen=True)
class TypographySpec:
    mode: str
    label_zh: str
    display_stack: str
    heading_stack: str
    body_stack: str
    accent_stack: str
    mono_stack: str
    required_fonts: tuple[str, ...]
    type_scale: dict[str, float]
    line_height_body: float
    tracking_display: str
    supports_vertical: bool = False


class FontVault:
    """Offline manager for bundled multi-style fonts, typography modes, OS fonts, and ~/.iconcraft/fonts."""

    def __init__(self, design_system_dir: Path = DESIGN_SYSTEM):
        self.root = Path(design_system_dir)
        self.fonts_dir = self.root / "fonts"
        lock_path = self.root / "manifest.lock.json"
        if not lock_path.is_file():
            raise Problem("ASSET_MISSING", "design_system/manifest.lock.json")
        self.lock = json.loads(lock_path.read_text("utf8"))
        self._verified_files: set[str] = set()
        self._verified_fonts: set[str] = set()

        self._verify_locked_file("fonts/registry.json")
        reg = json.loads((self.fonts_dir / "registry.json").read_text("utf8"))
        self.categories: dict[str, dict] = reg["categories"]
        self.fonts: dict[str, dict] = reg["fonts"]
        self.modes: dict[str, dict] = reg["modes"]

    def _verify_locked_file(self, rel_path: str) -> None:
        if rel_path in self._verified_files:
            return
        entry = self.lock.get("files", {}).get(rel_path)
        if not entry:
            raise Problem("INTEGRITY", f"unlocked file: {rel_path}")
        target = self.root / rel_path
        if not target.is_file() or not target.resolve().is_relative_to(self.root.resolve()):
            raise Problem("ASSET_MISSING", rel_path)
        raw = target.read_bytes()
        if len(raw) != entry["bytes"] or _sha256_bytes(raw) != entry["sha256"]:
            raise Problem("INTEGRITY", rel_path)
        self._verified_files.add(rel_path)

    def verify_font_pack(self, font_id: str) -> None:
        if font_id in self._verified_fonts:
            return
        meta = self.lock.get("fonts", {}).get(font_id)
        if not meta:
            raise Problem("INVALID_ID", f"unknown font pack: {font_id}")
        fdir = self.fonts_dir / font_id
        css_path = fdir / "font.css"
        if not css_path.is_file():
            raise Problem("ASSET_MISSING", f"fonts/{font_id}/font.css")
        css_bytes = css_path.read_bytes()
        if _sha256_bytes(css_bytes) != meta["css_sha256"]:
            raise Problem("INTEGRITY", f"fonts/{font_id}/font.css")
        woff2_files = sorted(fdir.glob("*.woff2"))
        if len(woff2_files) != meta["slice_count"]:
            raise Problem("INTEGRITY", f"fonts/{font_id} slice count mismatch")
        total_bytes = sum(p.stat().st_size for p in woff2_files)
        if total_bytes != meta["total_bytes"]:
            raise Problem("INTEGRITY", f"fonts/{font_id} size mismatch")
        tree_manifest = "\n".join(f"{p.name}:{_sha256_bytes(p.read_bytes())}" for p in woff2_files)
        if _sha256_bytes(tree_manifest.encode("utf8")) != meta["tree_sha256"]:
            raise Problem("INTEGRITY", f"fonts/{font_id} woff2 tree")
        self._verified_fonts.add(font_id)

    def verify_all(self) -> dict[str, int]:
        for rel in self.lock.get("files", {}):
            self._verify_locked_file(rel)
        for fid in self.lock.get("fonts", {}):
            self.verify_font_pack(fid)
        return {
            "locked_files": len(self.lock.get("files", {})),
            "locked_fonts": len(self.lock.get("fonts", {})),
        }

    def list_fonts(self, category: str | None = None) -> list[dict]:
        rows = list(self.fonts.values())
        if category:
            if category not in self.categories:
                raise ValueError(f"Unknown font category: {category}")
            rows = [r for r in rows if r["category"] == category]
        return rows

    def list_modes(self) -> list[dict]:
        out = []
        for mode_id, m in self.modes.items():
            out.append(
                {
                    "id": mode_id,
                    "label_zh": m["label_zh"],
                    "display": m["display"],
                    "heading": m["heading"],
                    "body": m["body"],
                    "accent": m["accent"],
                    "mono": m["mono"],
                    "supports_vertical": bool(m.get("supports_vertical", False)),
                }
            )
        return out

    @staticmethod
    def detect_system_fonts() -> dict[str, list[str]]:
        buckets: dict[str, list[str]] = {
            "sans": [],
            "serif": [],
            "fangsong": [],
            "kai": [],
            "weibei_calligraphy": [],
            "mono": [],
        }
        families: set[str] = set()
        fc_list = shutil.which("fc-list")
        if fc_list:
            try:
                res = subprocess.run(
                    [fc_list, ":", "family"],
                    capture_output=True,
                    text=True,
                    encoding="utf8",
                    errors="replace",
                    timeout=5,
                    check=False,
                )
                for line in res.stdout.splitlines():
                    for part in line.split(","):
                        name = part.strip()
                        if name:
                            families.add(name)
            except Exception:
                pass
        else:
            # Windows / macOS offline directory scan fallback
            for folder in (
                Path("C:/Windows/Fonts"),
                Path("/System/Library/Fonts"),
                Path("/Library/Fonts"),
                Path.home() / "Library/Fonts",
            ):
                if folder.is_dir():
                    for p in folder.iterdir():
                        if p.suffix.lower() in (".ttf", ".otf", ".ttc"):
                            families.add(p.stem)

        for name in sorted(families):
            low = name.casefold()
            for bucket, needles in _SYSTEM_FONT_RULES:
                if any(needle in low for needle in needles):
                    buckets[bucket].append(name)
                    break
        return buckets

    @staticmethod
    def scan_user_fonts(folder: Path | None = None) -> dict[str, dict]:
        base = Path(folder) if folder else user_fonts_dir()
        discovered: dict[str, dict] = {}
        if not base.is_dir():
            return discovered
        fmt_map = {".woff2": "woff2", ".ttf": "truetype", ".otf": "opentype"}
        reg_path = base / "registry.json"
        registered_files: set[Path] = set()
        if reg_path.is_file():
            try:
                reg_data = json.loads(reg_path.read_text("utf8"))
                for uid, rec in reg_data.get("fonts", {}).items():
                    css_raw = rec.get("css_path")
                    css_path = Path(css_raw) if css_raw else (base / uid.split("/", 1)[-1] / "font.css")
                    if not css_path.is_file():
                        continue
                    fdir = css_path.parent
                    for fname in rec.get("files", []):
                        fp = (fdir / fname).resolve()
                        if fp.is_file():
                            registered_files.add(fp)
                    for p in fdir.iterdir():
                        if p.is_file() and p.suffix.lower() in fmt_map:
                            registered_files.add(p.resolve())
                    entry = {
                        "id": uid,
                        "css_family": rec.get("css_family") or f"IC-user-{uid.split('/', 1)[-1]}",
                        "display_name_zh": rec.get("display_name_zh") or uid.split("/", 1)[-1],
                        "category": rec.get("category") or "sans-modern",
                        "weights": list(rec.get("weights", [400])),
                        "variable": bool(rec.get("variable", False)),
                        "weight_range": rec.get("weight_range"),
                        "css_path": css_path.resolve(),
                        "path": css_path.resolve(),
                        "format": "css",
                        "bytes": int(rec.get("bytes", css_path.stat().st_size)),
                        "license": rec.get("license", "USER_REVIEW"),
                    }
                    discovered[uid] = entry
            except Exception:
                pass

        try:
            from ..ingest.pipeline import infer_font_weight
        except Exception:
            def infer_font_weight(stem: str) -> tuple[int | str, bool]:  # type: ignore[misc]
                return 400, False

        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in fmt_map:
                continue
            resolved = path.resolve()
            if resolved in registered_files:
                continue
            stem = re.sub(r"[^a-zA-Z0-9_-]+", "-", path.stem).strip("-").lower() or "custom"
            uid = f"user/{stem}"
            if uid in discovered:
                continue
            inferred_w, inferred_var = infer_font_weight(path.stem)
            ext = path.suffix.lower()
            fmt = "woff2-variations" if (ext == ".woff2" and inferred_var) else fmt_map[ext]
            discovered[uid] = {
                "id": uid,
                "css_family": f"IC-user-{stem}",
                "display_name_zh": stem,
                "category": "sans-modern",
                "weights": [inferred_w] if isinstance(inferred_w, int) else [100, 300, 400, 500, 600, 700, 800, 900],
                "variable": inferred_var,
                "weight_range": str(inferred_w) if inferred_var else None,
                "weight": inferred_w,
                "path": resolved,
                "format": fmt,
                "bytes": path.stat().st_size,
            }
        return discovered

    def _resolve_slot_id(self, value: str, user_fonts: dict[str, dict]) -> tuple[str, str | None]:
        """Resolve a font ID, category name, or user/<stem> into (css_family, bundled_or_user_id)."""
        if value in self.fonts:
            return self.fonts[value]["css_family"], value
        if value in self.categories:
            match = next((fid for fid, meta in self.fonts.items() if meta["category"] == value), None)
            if match:
                return self.fonts[match]["css_family"], match
        if value in user_fonts:
            return user_fonts[value]["css_family"], value
        raise ValueError(f"Unknown font ID or category: {value}")

    def resolve_mode(
        self,
        mode_name: str = "modern-tech",
        *,
        display_font: str | None = None,
        heading_font: str | None = None,
        body_font: str | None = None,
        prefer_system_gov: bool = False,
        user_folder: Path | None = None,
    ) -> TypographySpec:
        if mode_name not in self.modes:
            raise ValueError(f"Unknown typography mode: {mode_name}")
        m = self.modes[mode_name]
        user_fonts = self.scan_user_fonts(user_folder)
        sys_fonts = self.detect_system_fonts() if prefer_system_gov else {}

        required: list[str] = []

        def add_req(fid: str | None) -> None:
            if fid and fid not in required:
                required.append(fid)

        latin_id = m.get("latin", "inter")
        latin_family = self.fonts[latin_id]["css_family"] if latin_id in self.fonts else None

        def build_slot(slot_key: str, override: str | None) -> str:
            raw_id = override or m[slot_key]
            css_fam, req_id = self._resolve_slot_id(raw_id, user_fonts)
            add_req(req_id)

            chain: list[str] = []
            if prefer_system_gov and mode_name == "gov-official":
                if slot_key == "body" and sys_fonts.get("fangsong"):
                    chain.extend(sys_fonts["fangsong"][:2])
                elif slot_key == "accent" and sys_fonts.get("kai"):
                    chain.extend(sys_fonts["kai"][:2])
                elif slot_key == "display" and sys_fonts.get("serif"):
                    chain.extend(sys_fonts["serif"][:2])

            chain.append(css_fam)
            if latin_family and latin_family != css_fam and slot_key in ("display", "heading", "body"):
                add_req(latin_id)
                chain.append(latin_family)
            chain.extend(m.get("system_fallbacks", {}).get(slot_key, ["sans-serif"]))
            return _format_stack(chain)

        display_stack = build_slot("display", display_font)
        heading_stack = build_slot("heading", heading_font)
        body_stack = build_slot("body", body_font)
        accent_stack = build_slot("accent", None)
        mono_stack = build_slot("mono", None)

        return TypographySpec(
            mode=mode_name,
            label_zh=m["label_zh"],
            display_stack=display_stack,
            heading_stack=heading_stack,
            body_stack=body_stack,
            accent_stack=accent_stack,
            mono_stack=mono_stack,
            required_fonts=tuple(required),
            type_scale=dict(m["type_scale"]),
            line_height_body=float(m["line_height_body"]),
            tracking_display=str(m["tracking_display"]),
            supports_vertical=bool(m.get("supports_vertical", False)),
        )

    def render_font_face_css(self, font_ids: Iterable[str], *, user_folder: Path | None = None) -> str:
        chunks: list[str] = []
        seen: set[str] = set()
        user_fonts: dict[str, dict] | None = None

        for fid in font_ids:
            if not fid or fid in seen:
                continue
            seen.add(fid)
            if fid.startswith("user/"):
                if user_fonts is None:
                    user_fonts = self.scan_user_fonts(user_folder)
                if fid not in user_fonts:
                    raise Problem("ASSET_MISSING", fid)
                uf = user_fonts[fid]
                if uf.get("css_path") and Path(uf["css_path"]).is_file():
                    fdir = Path(uf["css_path"]).parent
                    css_text = Path(uf["css_path"]).read_text("utf8")

                    def _rewrite_user_url(match: re.Match[str], _base: Path = fdir) -> str:
                        rel = match.group(1).removeprefix("./")
                        target = (_base / rel).resolve()
                        if not target.is_relative_to(_base.resolve()):
                            raise Problem("INTEGRITY", f"escaped user font path: {rel}")
                        return f"url('{target.as_uri()}')"

                    rewritten = _URL_RE.sub(_rewrite_user_url, css_text)
                    if "http://" in rewritten or "https://" in rewritten:
                        raise Problem("INTEGRITY", f"external url in user font.css: {fid}")
                    chunks.append(rewritten)
                else:
                    fw = uf.get("weight", 400)
                    chunks.append(
                        "@font-face {\n"
                        f"  font-family: '{uf['css_family']}';\n"
                        "  font-style: normal;\n"
                        f"  font-weight: {fw};\n"
                        "  font-display: block;\n"
                        f"  src: url('{uf['path'].as_uri()}') format('{uf['format']}');\n"
                        "}\n"
                    )
                continue

            self.verify_font_pack(fid)
            fdir = self.fonts_dir / fid
            css_text = (fdir / "font.css").read_text("utf8")

            def _rewrite_url(match: re.Match[str]) -> str:
                rel = match.group(1).removeprefix("./")
                target = (fdir / rel).resolve()
                return f"url('{target.as_uri()}')"

            rewritten = _URL_RE.sub(_rewrite_url, css_text)
            if "http://" in rewritten or "https://" in rewritten:
                raise Problem("INTEGRITY", f"external url in font.css: {fid}")
            chunks.append(rewritten)

        return "\n".join(chunks)


@lru_cache(maxsize=4)
def get_vault(design_system_dir: Path = DESIGN_SYSTEM) -> FontVault:
    return FontVault(design_system_dir)
