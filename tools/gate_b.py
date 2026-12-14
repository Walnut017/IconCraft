"""Generate all 6 Gate B v2 flagship diagram proofs (ELK.js + xyflow + D2 + Excalidraw + Mermaid)."""
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from iconcraft.catalog import Catalog
from iconcraft.diagrams import export_diagram, export_mermaid, normalize_diagram_spec
from iconcraft.html_engine.browser import BrowserRenderer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "gate_v2_b"
CAT = Catalog()


def _clean_export(sub_dir: Path) -> None:
    if sub_dir.exists():
        shutil.rmtree(sub_dir)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    json_proofs = [
        ("01_layered_ai_arch", ROOT / "examples" / "diagram_arch.json"),
        ("02_swimlane_approval", ROOT / "examples" / "diagram_swimlane.json"),
        ("03_growth_flywheel", ROOT / "examples" / "diagram_flywheel.json"),
        ("04_conversion_funnel", ROOT / "examples" / "diagram_funnel.json"),
    ]

    with BrowserRenderer() as br:
        for stem, spec_path in json_proofs:
            spec = normalize_diagram_spec(json.loads(spec_path.read_bytes()))
            sub_dir = OUT / stem
            _clean_export(sub_dir)
            summary = export_diagram(spec, sub_dir, png=True, pptx=True, cat=CAT, renderer=br)
            target_png = OUT / f"{stem}.png"
            target_png.write_bytes((sub_dir / "diagram.png").read_bytes())
            print(
                f"[Gate B v2] {target_png.name} | engine={summary['engine']} style={summary['diagram_style']} "
                f"| nodes={summary['nodes']} edges={summary['edges']} | render={summary['render']}",
                flush=True,
            )

        # 05: Mermaid Flowchart -> Upgraded automatically via ELK + Excalidraw Rough.js!
        sub_5 = OUT / "05_excalidraw_sketch_flow"
        _clean_export(sub_5)
        res_5 = export_mermaid(
            (ROOT / "examples" / "diagram_flowchart.mmd").read_text("utf8"),
            sub_5,
            title="Mermaid 语法直通 · Excalidraw 手绘风白板",
            subtitle="自动解析 Mermaid subgraph 并匹配 21,521 离线图标，由 Rough.js 手绘渲染",
            style="editorial-warm",
            diagram_style="excalidraw-sketch",
            png=True,
            pptx=True,
            cat=CAT,
            renderer=br,
        )
        (OUT / "05_excalidraw_sketch_flow.png").write_bytes((sub_5 / "diagram.png").read_bytes())
        print(f"[Gate B v2] 05_excalidraw_sketch_flow.png | {res_5['mermaid_track']} | render={res_5['render']}", flush=True)

        # 06: Native Flagship Sequence Diagram Engine (upgraded automatically from Mermaid sequenceDiagram!)
        sub_6 = OUT / "06_mermaid_sequence_themed"
        _clean_export(sub_6)
        res_6 = export_mermaid(
            (ROOT / "examples" / "diagram_sequence.mmd").read_text("utf8"),
            sub_6,
            title="Mermaid 时序图 · 原生双层时序引擎直出",
            subtitle="告别默认丑框：角色图标卡 × 激活期胶囊 × 自调用回环 × 零碰线步序",
            style="apple-minimal",
            diagram_style="xyflow-modern",
            brand="#0EA5E9",
            png=True,
            pptx=True,
            cat=CAT,
            renderer=br,
        )
        (OUT / "06_mermaid_sequence_themed.png").write_bytes((sub_6 / "diagram.png").read_bytes())
        print(f"[Gate B v2] 06_mermaid_sequence_themed.png | {res_6['mermaid_track']} | render={res_6['render']}", flush=True)


if __name__ == "__main__":
    main()
