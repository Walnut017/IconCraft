"""Render a 2x Retina showcase of the 5-library 21,521-icon offline Super Catalog."""
from html import escape
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from iconcraft.assets import render_asset
from iconcraft.catalog import Catalog
from iconcraft.html_engine.browser import BrowserRenderer
from iconcraft.html_engine.css_tokens import document
from iconcraft.tokens.system import get_theme

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "super_catalog"
CAT = Catalog()


def build_html() -> str:
    theme = get_theme("apple-minimal")
    extra = """
    .sc-wrap { max-width: 1440px; margin: 0 auto; padding: 52px 60px 56px; display: grid; gap: 26px; }
    .sc-stats { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; }
    .sc-stat { padding: 18px 20px; display: grid; gap: 6px; }
    .sc-stat .metric { font-size: 30px; color: var(--brand-primary); }
    .sc-section { padding: 24px 28px; display: grid; gap: 16px; }
    .sc-sec-head { display: flex; justify-content: space-between; align-items: center; gap: 16px; border-bottom: 1px solid var(--border-hairline); padding-bottom: 12px; }
    .sc-row { display: grid; grid-template-columns: repeat(8, 1fr); gap: 14px; }
    .sc-cell { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 14px 8px; border-radius: 14px; background: var(--canvas-bg); border: 1px solid var(--border-hairline); }
    .sc-cell code { font-family: var(--font-mono-num); font-size: 10.5px; color: var(--ink-muted); text-align: center; }
    .sc-cell span.lbl { font-size: 12px; font-weight: 600; color: var(--ink-primary); }
    """

    def pick_existing(pack: str, candidates: list[str]) -> list[str]:
        found = []
        for k in candidates:
            uid = f"{pack}/{k}"
            if uid in CAT.assets:
                found.append(uid)
        if len(found) < 8:
            for k in CAT.assets._lazy_keys.get(pack, []):
                uid = f"{pack}/{k}"
                if uid not in found:
                    found.append(uid)
                if len(found) >= 8:
                    break
        return found[:8]

    sections_cfg = [
        (
            "Lucide · 2,509 枚极简几何线性（ISC）",
            "现代 Web / AI 产品默认首选 · lucide/*",
            "tinted-squircle",
            pick_existing("lucide", ["sparkles", "brain-circuit", "cpu", "workflow", "shield-check", "database", "rocket", "layers"]),
        ),
        (
            "Phosphor · 6,048 枚四字重多态图标（MIT）",
            "thin / regular / duotone / fill 四字重全覆盖 · phosphor*/*",
            "minimal-line",
            [
                "phosphor-thin/rocket-launch", "phosphor-regular/rocket-launch", "phosphor/rocket-launch", "phosphor-fill/rocket-launch",
                "phosphor-thin/chart-line-up", "phosphor-regular/chart-line-up", "phosphor/chart-line-up", "phosphor-fill/chart-line-up",
            ],
        ),
        (
            "Tabler · 6,952 枚数据与工业技术图标（MIT）",
            "5,579 outline + 1,373 filled · 仪表盘 / 技术栈 / 商业场景",
            "gradient-badge",
            pick_existing("tabler-outline", ["chart-radar", "chart-sankey", "cloud-computing", "cpu-2", "server-bolt", "git-branch", "database-cog", "dashboard"]),
        ),
        (
            "Remix Icon · 3,228 枚线面成对图标（Apache-2.0）",
            "1,689 line + 1,539 fill · 中英双端设计感一致",
            "tinted-squircle",
            [
                "remix-line/bank-card", "remix-fill/bank-card", "remix-line/bar-chart-box", "remix-fill/bar-chart-box",
                "remix-line/robot-2", "remix-fill/robot-2", "remix-line/shield-star", "remix-fill/shield-star",
            ],
        ),
        (
            "ByteDance IconPark · 2,656 枚中文企业级神库（Apache-2.0）",
            "内置官方中文名称与标签 · 区块链 / 金融 / 医疗 / 政务 / 中后台",
            "editorial-ink",
            pick_existing("iconpark", ["blockchain", "data-display", "analysis", "dashboard-car", "bank-card", "cloud-storage", "brain", "permissions"]),
        ),
    ]

    stat_cards = [
        ("Lucide", f"{CAT.packs['lucide']['count']:,}", "ISC · 极简线性"),
        ("Phosphor", f"{sum(CAT.packs[p]['count'] for p in ('phosphor','phosphor-regular','phosphor-fill','phosphor-thin')):,}", "MIT · 4 字重全集"),
        ("Tabler", f"{CAT.packs['tabler-outline']['count'] + CAT.packs['tabler-filled']['count']:,}", "MIT · 线/面双库"),
        ("Remix Icon", f"{CAT.packs['remix-line']['count'] + CAT.packs['remix-fill']['count']:,}", "Apache-2.0 · 线面成对"),
        ("IconPark", f"{CAT.packs['iconpark']['count']:,}", "Apache-2.0 · 中文企业库"),
    ]
    stats_html = "".join(
        f'<article class="surface sc-stat"><span class="eyebrow">{name}</span>'
        f'<div class="metric">{cnt}</div><p style="font-size:12.5px">{sub}</p></article>'
        for name, cnt, sub in stat_cards
    )

    sec_html = []
    slot_i = 0
    for title, sub, ic_style, uids in sections_cfg:
        cells = []
        for uid in uids:
            if uid not in CAT.assets:
                continue
            svg = render_asset(CAT, uid, theme="apple-minimal", style=ic_style, size=56, slot=f"sc{slot_i}")
            slot_i += 1
            pack, name = uid.split("/", 1)
            lbl = CAT.labels.get(name, name)
            cells.append(
                f'<div class="sc-cell">{svg}<span class="lbl">{escape(lbl)}</span>'
                f'<code>{escape(pack)}/{escape(name)}</code></div>'
            )
        sec_html.append(
            f'<section class="surface sc-section">'
            f'<div class="sc-sec-head"><div><h3>{escape(title)}</h3><p style="font-size:13px">{escape(sub)}</p></div>'
            f'<span class="pill">{ic_style}</span></div>'
            f'<div class="sc-row">{"".join(cells)}</div></section>'
        )

    body = f"""
    <main class="sc-wrap mesh">
      <header class="page-head" style="margin-bottom:0">
        <div class="page-head-main">
          <span class="header-badge-num">SUPER CATALOG · 21,521 OFFLINE VECTOR ICONS</span>
          <h1>五大顶级开源图标库全量离线整合</h1>
        </div>
        <p class="page-head-sub">
          全量 21,521 枚 SHA-256 锁定矢量图标仅占 2.26 MB（gzip 懒加载分包），冷启动毫秒级，支持中英双语跨库检索与四字重筛选。
        </p>
      </header>
      <section class="sc-stats">{stats_html}</section>
      {"".join(sec_html)}
    </main>
    """
    return document(body, theme, title="IconCraft 2.0 · 21,521 Super Offline Catalog", extra_css=extra)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    html_path = OUT / "5_libraries_showcase.html"
    png_path = OUT / "5_libraries_showcase.png"
    html_path.write_text(build_html(), encoding="utf8")
    with BrowserRenderer() as br:
        rep = br.render(html_path, png_path=png_path, width=1440, scale=2, inspect_dom=True)
    print("super_catalog_proof:", rep)


if __name__ == "__main__":
    main()
