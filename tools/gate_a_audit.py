"""Pixel-level & DOM quantitative visual audit for Gate A rendered PNG proofs."""
import colorsys
import json
from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]
GATE_A = ROOT / "build" / "gate_v2_a"


def analyze_png(path: Path) -> dict:
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        # Downsample uniformly to ~360px wide for fast, deterministic pixel telemetry
        sample_w = min(w, 360)
        sample_h = max(1, round(h * (sample_w / w)))
        small = rgb.resize((sample_w, sample_h), Image.Resampling.BILINEAR)
        pixels = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
        total = len(pixels)

        # Estimate background tone from border corners
        corners = [
            small.getpixel((2, 2)),
            small.getpixel((sample_w - 3, 2)),
            small.getpixel((2, sample_h - 3)),
            small.getpixel((sample_w - 3, sample_h - 3)),
        ]
        bg = tuple(round(sum(c[i] for c in corners) / 4) for i in range(3))

        high_chroma = 0
        canvas_like = 0
        for r, g, b in pixels:
            _, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if s >= 0.48 and v >= 0.28:
                high_chroma += 1
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) <= 26:
                canvas_like += 1

        return {
            "file": str(path.relative_to(ROOT)),
            "dimensions_px": f"{w}x{h}",
            "high_chroma_area_ratio": round(high_chroma / total, 4),
            "canvas_breathing_ratio": round(canvas_like / total, 4),
        }


def main():
    targets = sorted(GATE_A.glob("*.png")) + sorted((GATE_A / "goldens").glob("*.png"))
    results = [analyze_png(p) for p in targets]
    out_path = GATE_A / "gate_a_metrics.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8")
    for row in results:
        print(
            f"{row['file']:<52} {row['dimensions_px']:<12} "
            f"high_chroma={row['high_chroma_area_ratio']*100:5.1f}%  "
            f"breathing={row['canvas_breathing_ratio']*100:5.1f}%"
        )


if __name__ == "__main__":
    main()
