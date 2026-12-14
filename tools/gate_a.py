"""Generate 8 independent flagship Few-Shot Golden Templates and all 5 Gate A 2x Retina proofs."""
import base64
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from iconcraft.catalog import Catalog
from iconcraft.html_engine.browser import BrowserRenderer
from iconcraft.html_engine.components import (
    CSS as COMPONENT_CSS,
    icon,
    sparkline_svg,
    textbox,
)
from iconcraft.html_engine.css_tokens import document
from iconcraft.html_engine.layouts import (
    CSS as LAYOUT_CSS,
    page_header,
    render_layout,
)
from iconcraft.tokens.color import lch
from iconcraft.tokens.gradients import min_gradient_contrast
from iconcraft.tokens.serialize import css as serialize_css
from iconcraft.tokens.system import derive_theme, get_theme
from tools.phase1_proof import matrix

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "gate_v2_a"
GOLD_OUT = OUT / "goldens"
GOLD = ROOT / "templates" / "goldens"
CAT = Catalog()
SHARED_CSS = COMPONENT_CSS + "\n" + LAYOUT_CSS


def _ic(theme: str, uid: str, style: str, slot: str, size: int = 46, brand: str | None = None) -> str:
    return icon(theme, uid, style=style, slot=slot, brand=brand, size=size, cat=CAT)


def _page(body: str, theme, title: str, extra_css: str = "") -> str:
    return document(body, theme, title=title, extra_css=SHARED_CSS + "\n" + extra_css)


# ---------------------------------------------------------------------------
# 8 Independent Few-Shot Golden Templates
# ---------------------------------------------------------------------------

def _golden_01_apple_ppt() -> str:
    theme = get_theme("apple-minimal")
    extra = """
    .slide-16x9 {
      width: 1440px;
      min-height: 810px;
      padding: 46px 64px 40px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 28px;
      margin: 0 auto;
    }
    .slide-topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--border-hairline);
    }
    .slide-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.12fr) minmax(0, 0.88fr);
      gap: 28px;
      align-items: stretch;
      flex: 1;
    }
    .silicon-hero {
      padding: 36px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 22px;
      background:
        radial-gradient(circle at 88% 12%, color-mix(in srgb, var(--brand-primary) 10%, transparent), transparent 48%),
        linear-gradient(148deg, var(--surface-bg), var(--surface-tinted));
    }
    .silicon-hero h1 {
      font-size: 46px;
      line-height: 1.12;
      letter-spacing: -0.03em;
    }
    .stack-layers {
      display: grid;
      gap: 10px;
    }
    .stack-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 13px 18px;
      border-radius: 14px;
      background: var(--surface-bg);
      border: 1px solid var(--border-hairline);
      font-size: 13.5px;
      font-weight: 640;
      color: var(--ink-primary);
    }
    .stack-bar span.mono {
      color: var(--brand-primary);
      font-size: 12.5px;
      font-weight: 700;
    }
    .feature-col {
      display: grid;
      gap: 14px;
    }
    .apple-tile {
      display: flex;
      align-items: flex-start;
      gap: 18px;
      padding: 22px 24px;
    }
    .apple-tile h3 { font-size: 18px; margin-bottom: 5px; }
    .apple-tile p { font-size: 13.8px; line-height: 1.6; }
    .spec-ribbon {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 18px;
      padding-top: 20px;
      border-top: 1px solid var(--border-hairline);
    }
    .spec-cell {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 12px;
    }
    .spec-cell .metric { font-size: 32px; color: var(--ink-primary); }
    .spec-cell .eyebrow { color: var(--ink-secondary); }
    """
    body = f"""
    <main class="slide-16x9 mesh">
      <div class="slide-topbar">
        <span class="tag">KEYNOTE 2026 · SILICON ARCHITECTURE</span>
        <span class="mono" style="font-size:12px;color:var(--ink-muted)">NEURALCORE M4 · SLIDE 01 / 08</span>
      </div>

      <section class="slide-grid">
        <article class="surface silicon-hero">
          <div class="card-stack" style="gap:16px">
            <div class="card-head">
              <span class="pill">ON-DEVICE INTELLIGENCE</span>
              {_ic("apple-minimal", "lucide/cpu", "gradient-badge", "g1_cpu", 58)}
            </div>
            <h1>端侧推理，快至无感。</h1>
            <p style="font-size:15.5px;max-width:520px">
              全新 NeuralCore M4 将统一内存带宽与确定性离线编译融为一体，无需云端往返即可在笔记本上完成高并发多模态推理。
            </p>
          </div>
          <div class="stack-layers">
            <div class="stack-bar"><span>统一高带宽内存架构</span><span class="mono">128 GB/s</span></div>
            <div class="stack-bar"><span>16 核稀疏神经矩阵引擎</span><span class="mono">38 TOPS INT8</span></div>
            <div class="stack-bar"><span>端侧零外网确定性运行时</span><span class="mono">0.0 KB Egress</span></div>
          </div>
        </article>

        <div class="feature-col">
          <article class="surface apple-tile">
            {_ic("apple-minimal", "lucide/zap", "tinted-squircle", "g1_zap", 48)}
            <div>
              <span class="eyebrow">LATENCY</span>
              <h3>1.8 ms 首字响应延迟</h3>
              <p>静态图融合算子消除显存拷贝瓶颈，在本地长上下文补全中保持丝滑帧率。</p>
            </div>
          </article>
          <article class="surface apple-tile">
            {_ic("apple-minimal", "lucide/battery-charging", "tinted-squircle", "g1_bat", 48)}
            <div>
              <span class="eyebrow">EFFICIENCY</span>
              <h3>持续推理功耗降低 42%</h3>
              <p>动态电压频域与近存计算协同，全天候离线 AI 工作流依然保持静音与低温。</p>
            </div>
          </article>
          <article class="surface apple-tile">
            {_ic("apple-minimal", "lucide/lock", "tinted-squircle", "g1_lock", 48)}
            <div>
              <span class="eyebrow">PRIVACY BY DESIGN</span>
              <h3>硬件级安全隔区保护</h3>
              <p>敏感文档与个人知识索引全程留在端侧加密内存，满足金融与研发级合规边界。</p>
            </div>
          </article>
        </div>
      </section>

      <footer class="spec-ribbon">
        <div class="spec-cell"><span class="eyebrow">算力密度</span><span class="metric">38<span class="metric-unit">TOPS</span></span></div>
        <div class="spec-cell"><span class="eyebrow">首字延迟</span><span class="metric">1.8<span class="metric-unit">ms</span></span></div>
        <div class="spec-cell"><span class="eyebrow">能效提升</span><span class="metric">+42<span class="metric-unit">%</span></span></div>
      </footer>
    </main>
    """
    return _page(body, theme, "Apple Keynote 16:9 · NeuralCore M4", extra)


def _golden_02_linear_dark() -> str:
    theme = get_theme("linear-dark")
    extra = """
    .linear-wrap {
      padding: 56px 64px 64px;
      max-width: 1440px;
      margin: 0 auto;
    }
    .linear-card {
      background: var(--surface-bg);
      border: 1px solid var(--border-hairline);
      box-shadow: inset 0 1px 0 var(--border-highlight-top), var(--shadow-card);
      border-radius: var(--radius-card);
      padding: 26px;
      min-width: 0;
    }
    .linear-hero {
      grid-column: span 7;
      grid-row: span 2;
      background:
        radial-gradient(ellipse 65% 50% at 86% 6%, rgba(129, 140, 248, 0.16), transparent 62%),
        radial-gradient(ellipse 45% 45% at 12% 94%, rgba(56, 189, 248, 0.10), transparent 60%),
        var(--surface-elevated);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 24px;
      padding: 32px;
    }
    .pipe-strip {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      padding: 14px 16px;
      border-radius: 12px;
      background: rgba(9, 12, 20, 0.65);
      border: 1px solid rgba(255, 255, 255, 0.08);
    }
    .pipe-node {
      padding: 6px 12px;
      border-radius: 8px;
      background: rgba(129, 140, 248, 0.14);
      border: 1px solid rgba(129, 140, 248, 0.30);
      color: var(--ink-primary);
      font-family: var(--font-mono-num);
      font-size: 12px;
      font-weight: 640;
    }
    .pipe-sep { color: var(--ink-muted); font-size: 12px; }
    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 8px;
    }
    .model-chip {
      padding: 5px 11px;
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.10);
      color: var(--ink-secondary);
      font-family: var(--font-mono-num);
      font-size: 12px;
    }
    """
    body = f"""
    <main class="linear-wrap mesh">
      {page_header(
          "AETHER AGENTOS · V2.4",
          "面向复杂工程任务的多智能体编排内核",
          "以确定性路由、隔离沙盒与实时视觉遥测，让多模型协同在生产环境中可追踪、可验证、可回滚。",
          variant="tag",
      )}
      <section class="layout bento">
        <article class="linear-card linear-hero">
          <div class="card-stack" style="gap:14px">
            <div class="card-head">
              <span class="tag">ORCHESTRATION RUNTIME</span>
              {_ic("linear-dark", "lucide/brain-circuit", "glass-pill", "g2_brain", 54)}
            </div>
            <h2 style="font-size:30px">确定性 DAG 编排与上下文隔离</h2>
            <p style="font-size:15px">
              主控 Agent 按依赖图动态派生专项子代理，每条分支独立挂载 Token 预算、文件系统视图与失败自动重试边界，避免上下文污染。
            </p>
          </div>
          <div class="pipe-strip">
            <span class="pipe-node">01 Intent</span><span class="pipe-sep">&rarr;</span>
            <span class="pipe-node">02 Token Solver</span><span class="pipe-sep">&rarr;</span>
            <span class="pipe-node">03 Isolated Sandbox</span><span class="pipe-sep">&rarr;</span>
            <span class="pipe-node">04 Visual Audit</span>
          </div>
          <div class="card-foot">
            <span class="pill pill-positive">SLA 99.96%</span>
            <span class="mono" style="font-size:12.5px;color:var(--ink-secondary)">ZERO EXTERNAL TELEMETRY</span>
          </div>
        </article>

        <article class="linear-card side">
          <div class="card-head">
            <div class="card-stack"><span class="eyebrow">P99 DISPATCH LATENCY</span><h3>调度响应耗时</h3></div>
            {_ic("linear-dark", "lucide/activity", "glass-pill", "g2_act", 44)}
          </div>
          <div class="kpi-value-row">
            <div class="metric" style="font-size:36px">142<span class="metric-unit">ms</span></div>
            <span class="pill pill-positive">-38.4%</span>
          </div>
          {sparkline_svg([232, 221, 226, 194, 198, 172, 161, 154, 142], slot="g2_lat")}
        </article>

        <article class="linear-card side">
          <div class="card-head">
            <div class="card-stack"><span class="eyebrow">OFFLINE CACHE HIT</span><h3>本地资产命中率</h3></div>
            {_ic("linear-dark", "lucide/shield-check", "glass-pill", "g2_shield", 44)}
          </div>
          <div class="kpi-value-row">
            <div class="metric" style="font-size:36px">94.2<span class="metric-unit">%</span></div>
            <span class="pill">498 SVGs</span>
          </div>
          <div class="progress" style="--value:94%"><i></i></div>
          <p style="font-size:13px">SHA-256 锁定离线图标库与本地无头渲染桥，阻断一切外部网络请求。</p>
        </article>

        <article class="linear-card tile-wide">
          <div class="card-head">
            <div class="card-stack"><span class="eyebrow">MULTI-MODEL COMPATIBILITY</span><h3>统一 SKILL.md 与本地 MCP 协议</h3></div>
            {_ic("linear-dark", "lucide/git-branch", "glass-pill", "g2_git", 44)}
          </div>
          <p>通过标准 JSON-RPC 工具契约与盲态视觉体检闭环，使任意模型稳定输出一致的高水准设计成品。</p>
          <div class="chip-row">
            <span class="model-chip">Gemini</span>
            <span class="model-chip">Codex</span>
            <span class="model-chip">DeepSeek</span>
            <span class="model-chip">Qwen</span>
            <span class="model-chip">Claude</span>
          </div>
        </article>

        <article class="linear-card tile-wide">
          <div class="card-head">
            <div class="card-stack"><span class="eyebrow">VISUAL QUALITY GATE</span><h3>自动化美学不变量守护</h3></div>
            {_ic("linear-dark", "lucide/radar", "glass-pill", "g2_radar", 44)}
          </div>
          <p>每次渲染后同步检查留白率、高饱和面积占比、WCAG 对比度、彩度保真与 SVG 跨渲染器梯度完整性。</p>
          <div class="chip-row">
            <span class="pill pill-positive">Contrast &ge; 4.5:1</span>
            <span class="pill">Chroma &ge; 0.78</span>
            <span class="pill">Accent &le; 18%</span>
          </div>
        </article>
      </section>
    </main>
    """
    return _page(body, theme, "Linear Dark Bento · Aether AgentOS", extra)


def _golden_03_consulting() -> str:
    theme = get_theme("consulting-pro")
    extra = """
    .consult-page {
      max-width: 1440px;
      margin: 0 auto;
      padding: 44px 58px 48px;
      display: grid;
      gap: 22px;
    }
    .consult-top {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 28px;
      padding-bottom: 18px;
      border-bottom: 2px solid var(--brand-primary);
    }
    .consult-top h1 {
      font-size: 30px;
      line-height: 1.24;
      max-width: 980px;
    }
    .conf-badge {
      padding: 6px 12px;
      border-radius: 4px;
      background: var(--surface-bg);
      border: 1px solid var(--border-hairline);
      font-family: var(--font-mono-num);
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.08em;
      color: var(--accent-highlight);
      white-space: nowrap;
    }
    .pillars {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 16px;
    }
    .pillar {
      padding: 20px 22px;
      background: var(--surface-bg);
      border: 1px solid var(--border-hairline);
      border-top: 3px solid var(--brand-primary);
      border-radius: var(--radius-card);
      display: grid;
      gap: 8px;
    }
    .pillar-accent { border-top-color: var(--accent-highlight); }
    .pillar-num {
      font-family: var(--font-mono-num);
      font-size: 12px;
      font-weight: 760;
      color: var(--accent-highlight);
    }
    .consult-foot {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-top: 12px;
      border-top: 1px solid var(--border-hairline);
      font-size: 12px;
      color: var(--ink-muted);
    }
    """
    kpis = [
        dict(
            tag="INVENTORY TURNOVER",
            label="区域仓周转天数",
            metric="14.2",
            unit="天",
            trend="同比 -4.6 天",
            description="华东三中心仓动态安全库存联动，呆滞料占比降至 1.3%。",
            sparkline=[21.4, 20.6, 21.0, 18.2, 18.5, 16.0, 15.6, 14.2],
            icon="lucide/package",
        ),
        dict(
            tag="FACTORY EFFICIENCY",
            label="核心产线综合 OEE",
            metric="89.4",
            unit="%",
            trend="+6.8 pp",
            description="APS 排产与设备预测性维护上线，换型停机缩短 31%。",
            progress=89,
            icon="lucide/factory",
        ),
        dict(
            tag="SERVICE LEVEL",
            label="主机厂准时交付率",
            metric="98.7",
            unit="%",
            trend="+3.2 pp",
            description="峰值交付季零断供，合同违约罚金同比下降 84%。",
            sparkline=[94.1, 95.3, 94.9, 96.6, 96.4, 97.9, 98.2, 98.7],
            icon="lucide/truck",
        ),
    ]
    banner = textbox(
        "aurora-banner",
        "年度化供应链降本收益已锁定 ¥4,820 万，提前两季达成 FY26 目标",
        "前置仓网络整合贡献 54% 收益，智能排产与干线集拼分别贡献 29% 与 17%，预计 Q4 边际毛利再增 1.4 个百分点。",
        theme="consulting-pro",
        eyebrow="EXECUTIVE SUMMARY · ACTION CONCLUSION",
        metric="¥4,820万",
        trend="-18.6% 履约成本",
        icon_svg=_ic("consulting-pro", "lucide/chart-bar", "gradient-badge", "g3_bar", 52),
        slot="g3_banner",
    )
    body = f"""
    <main class="consult-page">
      <header class="consult-top">
        <div class="card-stack" style="gap:8px">
          <span class="tag">FY26 Q3 BOARD REVIEW · 华东新能源供应链专项</span>
          <h1>通过前置仓整合与智能排产，Q3 单位履约成本下降 18.6%，建议 Q4 全面复制至华南大区</h1>
        </div>
        <span class="conf-badge">CONFIDENTIAL · SLIDE 04</span>
      </header>

      {banner}

      {render_layout("kpi-dashboard", kpis, theme="consulting-pro", icon_style="minimal-line", slot="g3_kpi", cat=CAT)}

      <section class="pillars">
        <article class="pillar">
          <span class="pillar-num">PILLAR 01 · NETWORK</span>
          <h3>三仓合一与夜间甩挂干线</h3>
          <p>将 7 个分散外租仓收敛为常州/合肥/宁波 3 大枢纽仓，干线满载率从 71% 提升至 91%。</p>
        </article>
        <article class="pillar pillar-accent">
          <span class="pillar-num">PILLAR 02 · SCHEDULING</span>
          <h3>滚动 14 天约束排产引擎</h3>
          <p>打通电芯来料质检与 Pack 排程数据，紧急插单响应时间由 48 小时压缩至 6 小时。</p>
        </article>
        <article class="pillar">
          <span class="pillar-num">PILLAR 03 · SCALE-UP Q4</span>
          <h3>华南大区 8 周标准化复制</h3>
          <p>复用已验证的 WMS/APS 模板，预计新增年度降本空间 ¥2,600 万，CAPEX 回收期 4.5 个月。</p>
        </article>
      </section>

      <footer class="consult-foot">
        <span>数据来源：集团 ERP / WMS 2026 Q1–Q3 审计口径（经财务中心复核）</span>
        <span class="mono">ICONCRAFT CONSULTING SYSTEM · PAGE 04</span>
      </footer>
    </main>
    """
    return _page(body, theme, "Consulting Executive · Supply Chain Review", extra)


def _golden_04_editorial() -> str:
    theme = get_theme("editorial-warm")
    extra = """
    .ed-wrap {
      max-width: 900px;
      margin: 0 auto;
      padding: 56px 52px 64px;
      display: grid;
      gap: 28px;
    }
    .masthead {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 14px;
      border-bottom: 1px solid var(--border-hairline);
      font-size: 12px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--ink-muted);
    }
    .masthead strong {
      color: var(--brand-primary);
      font-weight: 760;
    }
    .ed-hero {
      display: grid;
      gap: 16px;
      padding: 8px 0 6px;
    }
    .ed-hero h1 {
      font-size: 42px;
      line-height: 1.22;
      font-weight: 700;
    }
    .ed-deck {
      font-size: 16.5px;
      line-height: 1.75;
      color: var(--ink-secondary);
      max-width: 720px;
    }
    .colophon {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-top: 16px;
      border-top: 1px solid var(--border-hairline);
      font-size: 12.5px;
      color: var(--ink-muted);
    }
    """
    entries = [
        dict(
            tag="ESSAY I · 留白即结构",
            label="当页面不再填满每一寸像素，重点才真正开始呼吸",
            description="在信息高度过载的数字产品中，克制的 35%–45% 留白并非浪费，而是为读者大脑预留的语义缓冲区。清晰的边距与行距比任何炫目特效都更耐久。",
            icon="lucide/compass",
        ),
        dict(
            tag="ESSAY II · 墨色分层",
            label="用四阶灰度建立阅读秩序，而非靠加粗与变红大声叫喊",
            description="主标题沉稳立柱，正文退后半阶柔和承接，辅助注脚隐于边缘。把朱砂点缀严格收敛在 10% 面积之内，反而能赋予关键节点无可替代的聚焦力。",
            icon="lucide/pen-tool",
        ),
        dict(
            tag="ESSAY III · 长文韧性",
            label="经得起真实文字长短考验的版面，才算完成设计",
            description="脱离理想化占位文案后，真正成熟的排版系统能够自然承接 8 字短标题与 120 字深度论述，不留空洞死框，也不发生生硬截断。",
            icon="lucide/book-open",
        ),
    ]
    quote = textbox(
        "quote-callout",
        "真正的优雅不是无物可加，而是每一处色彩、线条与留白都恰如其分。",
        "好的工具应当把设计纪律内化为默认能力，让创作者重新专注于思想的清晰与表达的诚实。",
        theme="editorial-warm",
        eyebrow="PULL QUOTE · ISSUE 14",
        author="《器物与秩序》编辑部 · 2026 秋季号",
        slot="g4_quote",
    )
    body = f"""
    <main class="ed-wrap">
      <div class="masthead">
        <span><strong>THE DESIGN REVIEW</strong> · 器物与秩序</span>
        <span>ISSUE NO. 14 · AUTUMN 2026</span>
      </div>

      <header class="ed-hero">
        <span class="tag">EDITORIAL MONOGRAPH</span>
        <h1>好的设计，始于对信息秩序的长期耐心。</h1>
        <p class="ed-deck">
          在算法生成速度越来越快的时代，为什么越是克制、有呼吸感、层次分明的版面，反而越能赢得专业读者的信任？这份季刊笔记整理了三条可复用的版式原则。
        </p>
      </header>

      {render_layout("editorial-stack", entries, theme="editorial-warm", icon_style="editorial-ink", slot="g4_stack", cat=CAT)}

      {quote}

      <footer class="colophon">
        <span>排版字体：Noto Serif CJK SC / Inter · 纸感底色 #F7F3EC</span>
        <span>朱砂点缀面积控制 &le; 10%</span>
      </footer>
    </main>
    """
    return _page(body, theme, "Editorial Magazine · 器物与秩序 No.14", extra)


def _golden_05_xiaohongshu() -> str:
    theme = get_theme("xiaohongshu-pop")
    extra = """
    .xhs-poster {
      max-width: 840px;
      margin: 0 auto;
      padding: 40px 40px 44px;
      display: grid;
      gap: 22px;
    }
    .xhs-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    .xhs-lilac-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 14px;
      border-radius: 999px;
      background: linear-gradient(125deg, #A78BFA, #F472B6);
      color: #1F172A;
      font-size: 12.5px;
      font-weight: 760;
    }
    .xhs-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
    .xhs-card {
      background: var(--surface-bg);
      border: 1.5px solid var(--border-hairline);
      border-radius: var(--radius-card);
      padding: 22px 24px;
      box-shadow: var(--shadow-card);
      display: grid;
      gap: 10px;
    }
    .xhs-step-tag {
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--surface-tinted);
      color: var(--ink-primary);
      font-family: var(--font-mono-num);
      font-size: 12px;
      font-weight: 760;
      width: fit-content;
    }
    .xhs-footer-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 18px 24px;
      border-radius: 22px;
      background: var(--surface-elevated);
      border: 1.5px solid var(--border-hairline);
    }
    """
    hero_box = textbox(
        "solid-gradient",
        "10 分钟搭好你的 AI 个人知识库，这 4 个动作最省力！",
        "告别收藏夹吃灰：桃粉珊瑚高彩度渐变搭配深墨字色，一眼抓住重点，照着抄作业就能跑通每日灵感复利。",
        theme="xiaohongshu-pop",
        eyebrow="2026 效率干货 · 零门槛实操",
        metric="4 步落地",
        trend="新手 10 分钟上手",
        icon_svg=_ic("xiaohongshu-pop", "lucide/sparkles", "sticker-pop", "g5_spark", 54),
        slot="g5_hero",
    )
    steps = [
        ("01 统一入口", "lucide/bookmark", "只留一个灵感收件箱", "公众号、播客与网页金句全部丢进同一文件夹，每周日统一用 AI 批量摘要。"),
        ("02 固定三标签", "lucide/tag", "主题 + 场景 + 行动", "别建 50 个空文件夹！三个轻标签让检索速度直接翻倍，随时可组合调用。"),
        ("03 卡片化沉淀", "lucide/lightbulb", "每条笔记不超过 150 字", "用「核心结论 + 1 个真实案例」替代全文复制，回顾时 10 秒就能唤醒记忆。"),
        ("04 每周输出", "lucide/rocket", "把笔记变成可视化作品", "每周挑 3 张卡片生成复盘海报或分享长图，输出才是最好的长期记忆。"),
    ]
    cards_html = ""
    for i, (tag, uid, title, desc) in enumerate(steps):
        cards_html += (
            f'<article class="xhs-card">'
            f'<div class="card-head"><span class="xhs-step-tag">{tag}</span>'
            f'{_ic("xiaohongshu-pop", uid, "sticker-pop", f"g5_c{i}", 46)}</div>'
            f"<h3>{title}</h3><p>{desc}</p></article>"
        )
    body = f"""
    <main class="xhs-poster mesh">
      <div class="xhs-top">
        <span class="tag">CREATIVE WORKFLOW · 效率研究所</span>
        <span class="xhs-lilac-pill">建议先赞后藏 · P1 / 04</span>
      </div>

      {hero_box}

      <section class="xhs-grid">{cards_html}</section>

      <footer class="xhs-footer-bar">
        <div style="display:flex;align-items:center;gap:12px">
          {_ic("xiaohongshu-pop", "lucide/heart", "tinted-squircle", "g5_heart", 38)}
          <div>
            <strong style="font-size:14.5px;display:block">今日行动清单</strong>
            <span style="font-size:13px;color:var(--ink-secondary)">现在就清空 1 个旧收藏夹，试着提炼出你的第 1 张卡片。</span>
          </div>
        </div>
        <span class="pill">CHROMA SAFE &ge; 0.78</span>
      </footer>
    </main>
    """
    return _page(body, theme, "Xiaohongshu Pop Poster · AI 知识库指南", extra)


def _golden_06_glass_photo() -> str:
    theme = get_theme("glass-aurora")
    photo_b64 = base64.b64encode((GOLD / "nasa_earth.jpg").read_bytes()).decode("ascii")
    extra = f"""
    .poster-stage {{
      position: relative;
      width: 1280px;
      min-height: 800px;
      margin: 0 auto;
      padding: 40px 48px 48px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      background:
        linear-gradient(180deg, rgba(6, 11, 24, 0.52) 0%, rgba(6, 11, 24, 0.16) 44%, rgba(6, 11, 24, 0.74) 100%),
        linear-gradient(95deg, rgba(6, 11, 24, 0.62) 0%, rgba(6, 11, 24, 0.18) 58%, rgba(6, 11, 24, 0.42) 100%),
        url("data:image/jpeg;base64,{photo_b64}") center/cover no-repeat;
    }}
    .glass-bar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 14px 22px;
      border-radius: 999px;
      background: rgba(11, 17, 32, 0.44);
      backdrop-filter: blur(20px) saturate(165%);
      -webkit-backdrop-filter: blur(20px) saturate(165%);
      border: 1px solid rgba(255, 255, 255, 0.18);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28);
    }}
    .live-dot {{
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: #38BDF8;
      box-shadow: 0 0 10px #38BDF8;
      display: inline-block;
      margin-right: 8px;
    }}
    .poster-bottom {{
      display: grid;
      grid-template-columns: minmax(0, 1.32fr) minmax(0, 0.68fr);
      gap: 24px;
      align-items: end;
    }}
    .photo-glass-hero {{
      padding: 36px 38px;
      border-radius: 28px;
      background: rgba(11, 18, 34, 0.50);
      backdrop-filter: blur(24px) saturate(170%);
      -webkit-backdrop-filter: blur(24px) saturate(170%);
      border: 1px solid rgba(255, 255, 255, 0.20);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.34), 0 24px 48px -12px rgba(2, 6, 18, 0.65);
      display: grid;
      gap: 16px;
    }}
    .photo-glass-hero h1 {{
      font-size: 46px;
      line-height: 1.14;
      color: #F8FAFC;
    }}
    .photo-glass-hero p {{
      font-size: 15.5px;
      line-height: 1.7;
      color: #E2E8F0;
    }}
    .telemetry-stack {{
      display: grid;
      gap: 14px;
    }}
    .telemetry-chip {{
      padding: 18px 22px;
      border-radius: 20px;
      background: rgba(11, 18, 34, 0.48);
      backdrop-filter: blur(22px) saturate(165%);
      -webkit-backdrop-filter: blur(22px) saturate(165%);
      border: 1px solid rgba(255, 255, 255, 0.18);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.26);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
    }}
    .telemetry-chip .metric {{
      font-size: 28px;
      color: #F8FAFC;
    }}
    .telemetry-chip .eyebrow {{
      color: #CBD5E1;
    }}
    .credit-line {{
      font-family: var(--font-mono-num);
      font-size: 11.5px;
      color: #CBD5E1;
      letter-spacing: 0.04em;
    }}
    """
    body = f"""
    <main class="poster-stage">
      <header class="glass-bar">
        <span style="font-size:12.5px;font-weight:700;letter-spacing:0.08em;color:#F8FAFC">
          <span class="live-dot"></span>ORBITAL OBSERVATION · ARTEMIS II
        </span>
        <span class="mono" style="font-size:12px;color:#CBD5E1">TRUE BACKDROP-FILTER GLASS · OFFLINE ASSET</span>
      </header>

      <section class="poster-bottom">
        <article class="photo-glass-hero">
          <div class="card-head">
            <span class="pill" style="background:rgba(56,189,248,0.18);border-color:rgba(56,189,248,0.38);color:#F8FAFC">
              GLASS AURORA · REAL PHOTO OVERLAY
            </span>
            {_ic("glass-aurora", "lucide/globe", "glass-pill", "g6_globe", 54)}
          </div>
          <h1>在寂静轨道之上，<br>重新丈量蓝色边界。</h1>
          <p>
            真实光学摄影底图叠加 24px 高斯模糊毛玻璃背板与 1px 顶部高光内边，在保留地球地平线光影细节的同时，严格确保前景文字高对比可读。
          </p>
          <div class="card-foot" style="padding-top:4px">
            <span class="credit-line">IMAGE CREDIT: NASA / ARTEMIS II (ART002E023506)</span>
          </div>
        </article>

        <div class="telemetry-stack">
          <article class="telemetry-chip">
            <div><span class="eyebrow">LUNAR DISTANCE</span><div class="metric">384,400<span class="metric-unit" style="color:#CBD5E1">km</span></div></div>
            {_ic("glass-aurora", "lucide/orbit" if "lucide/orbit" in CAT.assets else "lucide/compass", "glass-pill", "g6_t1", 44)}
          </article>
          <article class="telemetry-chip">
            <div><span class="eyebrow">OPTICAL CAPTURE</span><div class="metric">4K<span class="metric-unit" style="color:#CBD5E1">RAW</span></div></div>
            {_ic("glass-aurora", "lucide/camera", "glass-pill", "g6_t2", 44)}
          </article>
          <article class="telemetry-chip">
            <div><span class="eyebrow">NETWORK EGRESS</span><div class="metric">0<span class="metric-unit" style="color:#CBD5E1">bytes</span></div></div>
            {_ic("glass-aurora", "lucide/shield-check", "glass-pill", "g6_t3", 44)}
          </article>
        </div>
      </section>
    </main>
    """
    return _page(body, theme, "Glass Photo Overlay Poster · Artemis II", extra)


def _golden_07_wechat() -> str:
    theme = get_theme("editorial-warm")
    extra = """
    .wx-article {
      max-width: 780px;
      margin: 0 auto;
      padding: 40px 36px 48px;
      display: grid;
      gap: 24px;
    }
    .wx-meta {
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      font-size: 13px;
      color: var(--ink-muted);
    }
    .wx-section-head {
      display: flex;
      align-items: center;
      gap: 12px;
      padding-top: 8px;
    }
    .wx-sec-badge {
      padding: 4px 10px;
      border-radius: 6px;
      background: var(--hero-gradient);
      color: var(--ink-on-accent);
      font-family: var(--font-mono-num);
      font-size: 12px;
      font-weight: 760;
    }
    .wx-two-col {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
    }
    .wx-mini-card {
      padding: 20px;
      display: grid;
      gap: 10px;
    }
    """
    lead_box = textbox(
        "left-accent-bar",
        "核心判断：当内容供给无限膨胀，排版克制本身就是品牌信任度",
        "读者在手机屏幕上停留的前 3 秒内，首先感受到的不是辞藻，而是行距、色阶与信息密度。克制的视觉系统能显著提升长文完读率。",
        theme="editorial-warm",
        eyebrow="READING THESIS · 观点提要",
        icon_svg=_ic("editorial-warm", "lucide/sparkles", "editorial-ink", "g7_sp", 44),
        slot="g7_lead",
    )
    takeaways = [
        dict(tag="01", label="单屏只留一个视觉锚点", description="避免每段都塞满彩色底框；正文保持温暖纸面与清晰深墨，只在转折处放置渐变重点框。"),
        dict(tag="02", label="用短卡片拆解抽象概念", description="把 300 字密集段落拆成带原子图标的 2 列要点卡，移动端扫读效率倍增。"),
        dict(tag="03", label="文末收口给出行动提示", description="用轻描边总结卡沉淀三条可执行动作，提升转发与收藏转化率。"),
    ]
    quote_box = textbox(
        "quote-callout",
        "克制不是单调，而是把注意力留给真正值得被记住的那一句话。",
        "本样板为公众号高级视觉参考；Phase 4 将同步生成 100% 微信白名单内联 HTML 与暗黑模式一键复制预览壳。",
        theme="editorial-warm",
        eyebrow="EDITORIAL HIGHLIGHT",
        author="ICONCRAFT 深度排版方法论",
        slot="g7_quote",
    )
    end_box = textbox(
        "soft-tint-border",
        "今日阅读复盘 · 3 秒自查清单",
        "① 主副标题字号比 >= 2.0；② 高饱和色彩面积 <= 12%；③ 手机端无横向滚动与文字拥挤。",
        theme="editorial-warm",
        eyebrow="SUMMARY CARD · 文末总结",
        icon_svg=_ic("editorial-warm", "lucide/circle-check", "tinted-squircle", "g7_chk", 44),
        slot="g7_end",
    )
    body = f"""
    <main class="wx-article">
      <header class="card-stack" style="gap:12px">
        <span class="tag">WECHAT EDITORIAL SUITE · 深度长文样板</span>
        <h1 style="font-size:34px;line-height:1.28">AI 时代的产品设计：为什么“克制”重新成为最稀缺的壁垒？</h1>
        <div class="wx-meta">
          <span>作者：设计系统观察室</span><span>·</span><span>阅读约 5 分钟</span><span>·</span><span>780px 移动阅读基准</span>
        </div>
      </header>

      {lead_box}

      <div class="wx-section-head">
        <span class="wx-sec-badge">01</span>
        <h2>移动端长文的两个黄金抓手</h2>
      </div>
      <section class="wx-two-col">
        <article class="surface wx-mini-card">
          {_ic("editorial-warm", "lucide/layers", "editorial-ink", "g7_m1", 44)}
          <h3>视觉节奏分层</h3>
          <p>章节头、重点框与正文区形成松紧有致的呼吸律动，长文不再令人生畏。</p>
        </article>
        <article class="surface wx-mini-card">
          {_ic("editorial-warm", "lucide/eye", "editorial-ink", "g7_m2", 44)}
          <h3>暗黑模式友好</h3>
          <p>采用纯净矢量 SVG 与明确对比度墨色，避免白底贴图在深色模式下显得突兀。</p>
        </article>
      </section>

      <div class="wx-section-head">
        <span class="wx-sec-badge">02</span>
        <h2>落地执行的三个细节</h2>
      </div>
      {render_layout("editorial-stack", takeaways, theme="editorial-warm", icon_style="editorial-ink", slot="g7_st", cat=CAT)}

      {quote_box}
      {end_box}
    </main>
    """
    return _page(body, theme, "WeChat Article Suite · 克制排版样板", extra)


def _golden_08_saas_landing() -> str:
    theme = get_theme("apple-minimal")
    extra = """
    .saas-wrap {
      max-width: 1440px;
      margin: 0 auto;
      padding: 60px 64px 56px;
      display: grid;
      gap: 28px;
    }
    .saas-hero-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 32px;
    }
    .saas-badges {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 12px;
    }
    .trust-bar {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 16px;
      padding: 20px 26px;
      border-radius: 18px;
      background: var(--surface-bg);
      border: 1px solid var(--border-hairline);
    }
    .trust-item {
      display: flex;
      align-items: center;
      gap: 14px;
    }
    .trust-item strong {
      display: block;
      font-size: 15px;
      color: var(--ink-primary);
    }
    .trust-item span {
      font-size: 13px;
      color: var(--ink-secondary);
    }
    """
    bento_items = [
        dict(
            tag="REAL-TIME EDGE FABRIC",
            label="把全球边缘节点编排成一台低延迟协同引擎",
            description="声明式定义数据流、缓存失效策略与灰度流量切分，配置变更 3 秒内原子级同步至 42 个边缘区域，支持任意时刻一键回滚。",
            icon="lucide/cloud",
            metric="11.4 ms",
            unit="全球 P95",
            trend="99.99% 可用性",
            emphasis=True,
        ),
        dict(
            tag="SCHEMA SYNC",
            label="零停机模式演进",
            description="双写影子表与自动契约校验，让高频数据库迁移不再中断线上交易。",
            icon="lucide/database",
            trend="零锁表发布",
        ),
        dict(
            tag="GOVERNANCE",
            label="确定性审计回放",
            description="每一次路由决策与权限变更均生成不可篡改签名日志，原生满足 SOC2 与私有化部署。",
            icon="lucide/shield-check",
            metric="100%",
            trend="全链路可追溯",
        ),
    ]
    flow_items = [
        dict(tag="01", label="连接数据源", description="30 秒接入 Postgres、Kafka 或私有对象存储。", icon="lucide/plug"),
        dict(tag="02", label="声明编排图", description="以类型安全 DSL 定义转换规则与容错策略。", icon="lucide/workflow"),
        dict(tag="03", label="边缘灰度发布", description="按地域与租户比例渐进放量，异常自动熔断。", icon="lucide/rocket"),
        dict(tag="04", label="实时观测闭环", description="毫秒级延迟热图与成本归因看板同步呈现。", icon="lucide/gauge"),
    ]
    body = f"""
    <main class="saas-wrap mesh">
      <header class="saas-hero-head">
        <div style="max-width:740px">
          <div class="saas-badges">
            <span class="pill pill-positive">FLUXGRID CLOUD 2.0</span>
            <span class="tag">MODERN DATA INFRASTRUCTURE</span>
          </div>
          <h1>为高吞吐研发团队打造的实时边缘编排平台</h1>
        </div>
        <p style="max-width:440px;font-size:15px">
          从数据接入、声明式工作流到全球边缘发布，用一套干净统一的控制平面替代脆弱的胶水脚本。
        </p>
      </header>

      {render_layout("bento", bento_items, theme="apple-minimal", icon_style="tinted-squircle", slot="g8_bento", cat=CAT)}

      <div style="margin-top:8px">
        <span class="eyebrow" style="display:block;margin-bottom:14px">FROM CONNECTION TO PRODUCTION IN FOUR STEPS</span>
        {render_layout("process-flow", flow_items, theme="apple-minimal", icon_style="tinted-squircle", slot="g8_flow", cat=CAT)}
      </div>

      <footer class="trust-bar">
        <div class="trust-item">
          {_ic("apple-minimal", "lucide/globe", "tinted-squircle", "g8_t1", 40)}
          <div><strong>42 个全球边缘节点</strong><span>自动就近路由与多活容灾</span></div>
        </div>
        <div class="trust-item">
          {_ic("apple-minimal", "lucide/lock", "tinted-squircle", "g8_t2", 40)}
          <div><strong>支持完全离线私有化</strong><span>零外网依赖，适配专有云与内网</span></div>
        </div>
        <div class="trust-item">
          {_ic("apple-minimal", "lucide/terminal", "tinted-squircle", "g8_t3", 40)}
          <div><strong>GitOps 声明式交付</strong><span>完整 CLI 与本地 MCP 自动化接入</span></div>
        </div>
      </footer>
    </main>
    """
    return _page(body, theme, "SaaS Landing Section · FluxGrid Cloud", extra)


GOLDEN_SPECS = [
    ("01_apple_ppt_slide.html", "Apple Keynote 16:9 幻灯片", "apple-minimal", "PPT 16:9", 1440, 810, _golden_01_apple_ppt),
    ("02_linear_dark_bento.html", "Linear 暗夜极光 Bento 架构", "linear-dark", "AI Platform", 1440, None, _golden_02_linear_dark),
    ("03_consulting_executive.html", "麦肯锡 / BCG 结论先行汇报", "consulting-pro", "Executive Brief", 1440, None, _golden_03_consulting),
    ("04_editorial_magazine_card.html", "暖杂志深度评论专刊", "editorial-warm", "Editorial Print", 920, None, _golden_04_editorial),
    ("05_xiaohongshu_pop_poster.html", "小红书明快柔彩干货信息卡", "xiaohongshu-pop", "Social Poster", 840, None, _golden_05_xiaohongshu),
    ("06_glass_photo_overlay_poster.html", "实景底图真毛玻璃叠标海报", "glass-aurora", "Photo Overlay", 1280, 800, _golden_06_glass_photo),
    ("07_wechat_article_suite.html", "公众号克制高级排版组件套系", "editorial-warm", "WeChat 780px", 780, None, _golden_07_wechat),
    ("08_saas_landing_section.html", "现代 SaaS 官网产品功能区", "apple-minimal", "Web Landing", 1440, None, _golden_08_saas_landing),
]


def build_goldens() -> None:
    GOLD.mkdir(parents=True, exist_ok=True)
    for filename, _, _, _, _, _, builder in GOLDEN_SPECS:
        (GOLD / filename).write_text(builder(), encoding="utf8")


# ---------------------------------------------------------------------------
# 5 Gate A 2x Retina Proof Boards
# ---------------------------------------------------------------------------

def _proof_02_textboxes() -> str:
    theme = get_theme("apple-minimal")
    extra = """
    .tb-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 24px;
      align-items: start;
    }
    .tb-full { grid-column: 1 / -1; }
    .tb-slot { display: grid; gap: 10px; }
    .tb-label {
      font-family: var(--font-mono-num);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.06em;
      color: var(--ink-muted-on-canvas);
      text-transform: uppercase;
    }
    .glass-backdrop {
      padding: 24px;
      border-radius: calc(var(--radius-card) + 6px);
      background:
        radial-gradient(circle at 18% 25%, #38BDF8 0%, transparent 45%),
        radial-gradient(circle at 82% 20%, #A855F7 0%, transparent 48%),
        radial-gradient(circle at 55% 88%, #F472B6 0%, transparent 50%),
        linear-gradient(135deg, #0F172A, #1E293B);
    }
    .glass-scope .glass-frost {
      background:
        radial-gradient(circle at 12% 8%, rgba(56, 189, 248, 0.16), transparent 52%),
        rgba(11, 17, 32, 0.44);
      border-color: rgba(255, 255, 255, 0.24);
    }
    .glass-scope .eyebrow { color: #E2E8F0; }
    .glass-scope p { color: #E2E8F0; }
    .chroma-strip {
      margin-top: 32px;
      display: grid;
      gap: 14px;
    }
    .chroma-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 16px;
    }
    """
    b1 = textbox(
        "solid-gradient",
        "鲜活防泥化渐变焦点框",
        "采用 OKLCH 防脏灰插值、1px 顶部高光与角落径向微光，文字墨色根据渐变亮度自动切换深墨或纯白。",
        theme="apple-minimal",
        eyebrow="01 / SOLID-GRADIENT",
        metric="4.5:1+",
        trend="彩度保留 ≥ 78%",
        icon_svg=_ic("apple-minimal", "lucide/sparkles", "glass-pill", "tb1", 48),
        slot="tb1",
    )
    b2 = textbox(
        "soft-tint-border",
        "真 CSS 1.5px 圆角渐变细边框",
        "双 background-clip（padding-box / border-box）呈现细腻圆角流光边框，内部仅保留 3%–7% 极柔和氛围渐层，彻底告别顶部短条装饰。即便承载多行详细说明文案，卡片高度也能自然平滑撑开。",
        theme="apple-minimal",
        eyebrow="02 / SOFT-TINT-BORDER",
        icon_svg=_ic("apple-minimal", "lucide/layers", "tinted-squircle", "tb2", 48),
        slot="tb2",
    )
    dark_glass_css = serialize_css(get_theme("glass-aurora"), selector=".glass-scope")
    b3 = (
        f'<style>{dark_glass_css}</style><div class="glass-backdrop glass-scope">'
        + textbox(
            "glass-frost",
            "实景极光底上的真毛玻璃（backdrop-filter）",
            "将 20px 真实高斯模糊与 160% 饱和度增益置于多彩极光背景之上，配合 1px 顶部亮光内边，彻底取代生硬斜线伪玻璃。",
            theme="glass-aurora",
            eyebrow="03 / GLASS-FROST · TRUE BLUR",
            icon_svg=_ic("glass-aurora", "lucide/wand", "glass-pill", "tb3", 48),
            slot="tb3",
        )
        + "</div>"
    )
    b4 = textbox(
        "left-accent-bar",
        "纯净容器 + 左侧圆角渐变引导条",
        "适合长文要点提示、技术规范说明与产品特性拆解：保持阅读底面干净通透，用左侧 4.5px 圆角渐变竖条建立清晰扫读锚点。",
        theme="apple-minimal",
        eyebrow="04 / LEFT-ACCENT-BAR",
        icon_svg=_ic("apple-minimal", "lucide/compass", "tinted-squircle", "tb4", 48),
        slot="tb4",
    )
    b5 = textbox(
        "quote-callout",
        "杂志编辑部级金句引言框，长短句自然均衡无断层。",
        "大号低透明衬线引号与左侧渐变细线共同构成稳重节奏，底部署名栏通过渐变短横线与正文清晰区隔。",
        theme="apple-minimal",
        eyebrow="05 / QUOTE-CALLOUT",
        author="ICONCRAFT DESIGN SYSTEM · EDITORIAL SPEC",
        slot="tb5",
    )
    b6 = textbox(
        "aurora-banner",
        "16:9 演示文稿与文章头部结论横幅（Aurora Banner）",
        "极淡多光源 Mesh 极光底搭配左侧原子图标徽章与右侧等宽数字核心指标，一秒传递整页核心结论。",
        theme="apple-minimal",
        eyebrow="06 / AURORA-BANNER · EXECUTIVE STRIP",
        metric="+38.4%",
        trend="交付效率显著提升",
        icon_svg=_ic("apple-minimal", "lucide/rocket", "gradient-badge", "tb6", 52),
        slot="tb6",
    )

    chroma_cards = ""
    for idx, (tname, label, note) in enumerate([
        ("apple-minimal", "冷瓷深蓝 · 纯白前景", "深渐变自动配 #FFFFFF"),
        ("xiaohongshu-pop", "桃粉珊瑚 · 深墨前景", "#FF6B8B→#FF9E6D 零泥化"),
        ("neo-brutal", "活力明黄 · 黑墨前景", "#FDE047→#FB923C 零发暗"),
        ("linear-dark", "极光紫蓝 · 高对比前景", "暗夜主题同样通透明晰"),
    ]):
        t = get_theme(tname)
        scoped = serialize_css(t, selector=f".chr-{idx}")
        chroma_cards += (
            f"<style>{scoped}</style><div class='chr-{idx}'>"
            + textbox(
                "solid-gradient",
                label,
                note,
                theme=tname,
                eyebrow=tname.upper(),
                icon_svg=_ic(tname, "lucide/flame", "glass-pill", f"chr_{idx}", 40),
                slot=f"chr_{idx}",
            )
            + "</div>"
        )

    body = f"""
    <main class="page mesh">
      {page_header("GATE A · 02 / ADAPTIVE TEXTBOXES", "六种现代自适应渐变文本框", "无固定死高度、长短文自然撑开；并在真实色彩底面验证真毛玻璃与亮色防泥化能力。", variant="number", number="02")}
      <section class="tb-grid">
        <div class="tb-slot"><span class="tb-label">01 · solid-gradient</span>{b1}</div>
        <div class="tb-slot"><span class="tb-label">02 · soft-tint-border</span>{b2}</div>
        <div class="tb-slot"><span class="tb-label">03 · glass-frost (over live aurora backdrop)</span>{b3}</div>
        <div class="tb-slot"><span class="tb-label">04 · left-accent-bar</span>{b4}</div>
        <div class="tb-slot tb-full"><span class="tb-label">05 · quote-callout</span>{b5}</div>
        <div class="tb-slot tb-full"><span class="tb-label">06 · aurora-banner</span>{b6}</div>
      </section>
      <section class="chroma-strip">
        <span class="tb-label">ANTI-MUDDY CHROMA PROOF · 四主题实底渐变与智能深浅墨色对比</span>
        <div class="chroma-grid">{chroma_cards}</div>
      </section>
    </main>
    """
    return _page(body, theme, "Gate A · 02 Adaptive Gradient Textboxes", extra)


def _proof_03_layouts() -> str:
    theme = get_theme("apple-minimal")
    extra = """
    .board-stack { display: grid; gap: 28px; }
    .board {
      padding: 34px 36px;
      border-radius: 24px;
      background: var(--canvas-bg);
      color: var(--ink-primary);
      border: 1px solid rgba(15, 23, 42, 0.08);
      box-shadow: 0 12px 32px -12px rgba(15, 23, 42, 0.14);
    }
    .board-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border-hairline);
    }
    .board-label {
      font-family: var(--font-mono-num);
      font-size: 12px;
      font-weight: 760;
      letter-spacing: 0.08em;
      color: var(--ink-muted-on-canvas);
      text-transform: uppercase;
    }
    """
    sections = [
        ("bento", "linear-dark", "01 / BENTO GRID · LINEAR-DARK", "非均匀 12 列主次焦距网格", [
            dict(tag="CORE ENGINE", label="离线设计操作系统内核", description="将语义检索、OKLCH 配色推导、原子图标与响应式版式统一在零外网运行时内。", icon="lucide/cpu", metric="498", unit="SVGs", trend="100% 离线锁定", emphasis=True),
            dict(tag="ZERO HARDCODE", label="全主题派生图标", description="玻璃、贴纸、墨印、双色 8 种风格随主题实时联动。", icon="lucide/sparkles"),
            dict(tag="PERFORMANCE", label="双倍视网膜输出", description="自动测量真实内容高度，输出 2x/3x 超清 PNG 与真矢量 PDF。", metric="2x / 3x", trend="零裁切校验", icon="lucide/zap"),
        ]),
        ("hero-split", "apple-minimal", "02 / HERO-SPLIT · APPLE-MINIMAL", "左核心结论卡 + 右侧紧凑清单", [
            dict(tag="DESIGN ARCHITECTURE", label="把隐性审美经验变成稳定可复用的工程接口", description="无论是 AI 智能体还是产品团队，只需提供真实业务内容，即可获得清晰字阶、合理留白与高对比视觉输出。", icon="lucide/compass", metric="≥ 2.2×", trend="H1 / Body 强字阶", emphasis=True),
            dict(tag="STEP 01", label="8 维 Design Token", description="五阶表面 + 四阶墨色 + 双层物理阴影 + 60-30-10 纪律。", icon="lucide/palette"),
            dict(tag="STEP 02", label="自适应流式组件", description="6 种现代渐变文本框与 6 种版式随长短文案自然伸缩。", icon="lucide/layout-grid"),
            dict(tag="STEP 03", label="跨媒介生产交付", description="同一份结构化设计规格贯通 PPTX、PDF、海报与公众号。", icon="lucide/rocket"),
        ]),
        ("split-compare", "editorial-warm", "03 / SPLIT-COMPARE · EDITORIAL-WARM", "主题派生对比双栏（零硬编码蓝红块）", [
            dict(tag="BEFORE · 旧版封闭模板", label="硬编码色块与固定卡片高度", description="强行复用蓝红对比底色与固定高度，短文案留出 60% 空白荒漠，长文案则直接挤压重叠。", metric="60% 空洞", trend="仅 10 字段僵化输入", icon="lucide/triangle-alert"),
            dict(tag="AFTER · 主题派生现代对比", label="中性克制旧方案 vs 主题高亮新方案", description="完全读取当前主题的 compare_a_tokens / compare_b_tokens，在宣纸暖调下呈现克制而鲜明的新旧演进反差。", metric="100% 主题派生", trend="自适应饱满排版", icon="lucide/circle-check"),
        ]),
        ("kpi-dashboard", "consulting-pro", "04 / KPI-DASHBOARD · CONSULTING-PRO", "等宽数字 + 矢量 Sparkline + 进度条", [
            dict(tag="COST REDUCTION", label="单季履约降本", metric="18.6", unit="%", trend="+4.2 pp 超目标", description="华东三枢纽仓整合与干线集拼持续释放规模效应。", sparkline=[6.2, 8.9, 7.8, 12.1, 11.4, 15.6, 17.1, 18.6], icon="lucide/trending-up"),
            dict(tag="QUALITY PASS", label="首轮视觉过检率", metric="96.8", unit="%", trend="+21.5%", description="对比度、留白率与高饱和面积占比全自动量化护航。", progress=97, icon="lucide/shield-check"),
            dict(tag="CYCLE TIME", label="方案制作提速", metric="3.2", unit="×", trend="-68% 耗时", description="从业务草稿到可执行商业汇报页分钟级交付。", sparkline=[1.1, 1.5, 1.4, 2.0, 1.9, 2.6, 2.9, 3.2], icon="lucide/gauge"),
        ]),
    ]
    boards = []
    for idx, (kind, tname, title, sub, items) in enumerate(sections):
        t = get_theme(tname)
        scoped = serialize_css(t, selector=f".board-{idx}")
        boards.append(
            f"<style>{scoped}</style>"
            f'<section class="board board-{idx}">'
            f'<div class="board-bar"><span class="board-label">{title}</span><span class="pill">{sub}</span></div>'
            + render_layout(kind, items, theme=tname, slot=f"lay{idx}", cat=CAT)
            + "</section>"
        )
    body = f"""
    <main class="page">
      {page_header("GATE A · 03 / ANTI-MECHANICAL LAYOUTS", "四种高级版式实拍验证", "分别在暗夜、极简、暖杂志与权威咨询主题下展示焦点、叙事、对比与数据可视化能力。", variant="number", number="03")}
      <div class="board-stack">{"".join(boards)}</div>
    </main>
    """
    return _page(body, theme, "Gate A · 03 Four Modern Layouts", extra)


def _proof_04_brand_derivation() -> str:
    base_theme = get_theme("apple-minimal")
    extra = """
    .brand-list { display: grid; gap: 28px; }
    .brand-card {
      padding: 34px 36px;
      border-radius: 24px;
      background: var(--canvas-bg);
      color: var(--ink-primary);
      border: 1px solid var(--border-hairline);
      box-shadow: var(--shadow-card);
      display: grid;
      gap: 20px;
    }
    .brand-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 20px;
      flex-wrap: wrap;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--border-hairline);
    }
    .swatch-strip {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }
    .sw {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 5px 10px;
      border-radius: 999px;
      background: var(--surface-bg);
      border: 1px solid var(--border-hairline);
      font-family: var(--font-mono-num);
      font-size: 11.5px;
      color: var(--ink-primary);
    }
    .sw i {
      width: 12px;
      height: 12px;
      border-radius: 999px;
      border: 1px solid rgba(15, 23, 42, 0.16);
      display: inline-block;
    }
    """
    shared_items = [
        dict(
            tag="IDENTICAL BUSINESS SPEC",
            label="星图智能客服工作台 · 2.0 升级方案",
            description="完全相同的业务文案、指标与信息结构，仅输入不同的十六进制品牌主色，由 OKLCH 引擎实时生成和谐表面阶梯、邻近渐变与四级墨色。",
            icon="lucide/headset",
            metric="94.8%",
            trend="一次解决率 +16%",
            emphasis=True,
        ),
        dict(tag="CAPABILITY 01", label="多渠道意图秒级分流", description="工单、IM 与语音会话统一语义路由，高峰排队等待下降 52%。", icon="lucide/route"),
        dict(tag="CAPABILITY 02", label="知识库溯源防幻觉", description="每条回复附带内部政策原文引用，合规质检自动护航。", icon="lucide/book-open"),
        dict(tag="CAPABILITY 03", label="人机协同平滑接管", description="高敏情绪与大客诉一键转接资深坐席，完整保留上下文摘要。", icon="lucide/users"),
    ]
    brands = [
        ("#0EA5E9", "Sky Cloud Blue · 天空科技蓝"),
        ("#10B981", "Emerald Vitality · 翡翠生态绿"),
        ("#E11D48", "Rose Crimson · 玫瑰先锋红"),
    ]
    sections = []
    for idx, (hex_code, title) in enumerate(brands):
        t = derive_theme(hex_code, "apple-minimal")
        scoped = serialize_css(t, selector=f".br-{idx}")
        c_ratio = min_gradient_contrast(t.ink_on_accent, list(t.hero_gradient_stops))
        chroma_keep = (lch(t.hero_gradient_stops[0])[1] / max(1e-6, lch(hex_code)[1])) * 100.0
        swatches = "".join(
            f'<span class="sw"><i style="background:{val}"></i>{name} {val}</span>'
            for name, val in [
                ("Canvas", t.canvas_bg),
                ("Brand", t.brand_primary),
                ("Neighbor", t.brand_secondary),
                ("Accent", t.accent_highlight),
                ("OnAccent", t.ink_on_accent),
            ]
        )
        sections.append(
            f"<style>{scoped}</style>"
            f'<section class="brand-card br-{idx}">'
            f'<div class="brand-top">'
            f'<div><span class="tag">BRAND STUDY 0{idx + 1} · {hex_code}</span><h2 style="margin-top:4px">{title}</h2></div>'
            f'<div style="display:flex;gap:8px;flex-wrap:wrap">'
            f'<span class="pill pill-positive">Contrast {c_ratio:.2f}:1</span>'
            f'<span class="pill">Chroma {chroma_keep:.0f}%</span>'
            f"</div></div>"
            f'<div class="swatch-strip">{swatches}</div>'
            + render_layout("hero-split", shared_items, theme="apple-minimal", brand=hex_code, slot=f"br{idx}", cat=CAT)
            + "</section>"
        )

    body = f"""
    <main class="page">
      {page_header("GATE A · 04 / ARBITRARY BRAND DERIVATION", "同一份业务内容，三种任意品牌色动态推导", "输入 #0EA5E9 / #10B981 / #E11D48，观察五级表面色温、防泥化邻近渐变、原子图标与四级墨色的全局协同变化。", variant="number", number="04")}
      <div class="brand-list">{"".join(sections)}</div>
    </main>
    """
    return _page(body, base_theme, "Gate A · 04 Arbitrary Brand Derivation", extra)


def build_proofs() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    GOLD_OUT.mkdir(parents=True, exist_ok=True)
    reports = {}

    with BrowserRenderer() as br:
        # 1. Render all 8 independent Golden Templates at full resolution
        gallery_cards = []
        for idx, (filename, cn_title, tname, badge, w, h, _) in enumerate(GOLDEN_SPECS, start=1):
            src = GOLD / filename
            png_name = src.stem + ".png"
            png_path = GOLD_OUT / png_name
            rep = br.render(src, png_path=png_path, width=w, height=h, scale=2, inspect_dom=True)
            reports[f"golden/{src.stem}"] = rep
            print(f"[Golden {idx}/8] {filename} -> {png_path.name} ({rep['width']}x{rep['height']} @2x)", flush=True)
            rel_img = f"goldens/{png_name}"
            gallery_cards.append(
                f'<article class="tile surface">'
                f'<div class="tile-frame"><img src="{rel_img}" alt="{cn_title}"></div>'
                f'<div class="tile-meta">'
                f'<div class="card-head"><span class="tag">0{idx} · {badge}</span><span class="pill">{tname}</span></div>'
                f"<h3>{cn_title}</h3>"
                f'<code class="tile-file">templates/goldens/{filename}</code>'
                f"</div></article>"
            )

        # 2. Render Gate A Proof 01..05
        proofs = [
            ("01_style_matrix_v2", matrix(), 1360),
            ("02_gradient_textboxes_v2", _proof_02_textboxes(), 1440),
            ("03_layouts_v2", _proof_03_layouts(), 1440),
            ("04_brand_derivation", _proof_04_brand_derivation(), 1440),
            (
                "05_goldens_gallery",
                _page(
                    '<main class="page mesh">'
                    + page_header(
                        "GATE A · 05 / FEW-SHOT GOLDENS GALLERY",
                        "8 套完全独立的顶级审美黄金样板",
                        "覆盖 Apple 16:9 发布会、Linear 暗夜架构、麦肯锡商业汇报、暖杂志、小红书、实景真毛玻璃、公众号与 SaaS 官网八大真实场景。",
                        variant="number",
                        number="05",
                    )
                    + '<section class="gallery">'
                    + "".join(gallery_cards)
                    + "</section></main>",
                    get_theme("apple-minimal"),
                    "Gate A · 05 Eight Golden Templates Gallery",
                    """
                    .gallery { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
                    .tile { overflow: hidden; display: flex; flex-direction: column; }
                    .tile-frame {
                      background: #E8EDF4;
                      border-bottom: 1px solid var(--border-hairline);
                      aspect-ratio: 16 / 9;
                      overflow: hidden;
                    }
                    .tile-frame img {
                      width: 100%;
                      height: 100%;
                      object-fit: cover;
                      object-position: top center;
                      display: block;
                    }
                    .tile-meta { padding: 20px 22px; display: grid; gap: 8px; }
                    .tile-file {
                      font-family: var(--font-mono-num);
                      font-size: 11.5px;
                      color: var(--ink-muted);
                    }
                    """,
                ),
                1440,
            ),
        ]

        for name, html_str, width in proofs:
            html_path = OUT / f"{name}.html"
            png_path = OUT / f"{name}.png"
            html_path.write_text(html_str, encoding="utf8")
            rep = br.render(html_path, png_path=png_path, width=width, scale=2, inspect_dom=True)
            reports[name] = rep
            print(f"[Gate A] {name}.png -> {rep['width']}x{rep['height']} @2x | blocked={rep['blocked_requests']} | dom={rep.get('dom_audit')}", flush=True)

    return reports


if __name__ == "__main__":
    build_goldens()
    build_proofs()
