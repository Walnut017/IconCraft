---
name: iconcraft
description: Select consistent, attributable local SVG icons for Chinese or English concepts, compare numbered candidates against reference images and export PowerPoint, WeChat or print assets. Use for 图标选型、流程图标、业务概念配图、图标一致性检查 and visual review. No remote icon service.
---

# IconCraft

Run commands from the directory containing this file. Use absolute paths for the user's brief and a fresh output directory. Keep the entire repository together. If local execution is unavailable, report that constraint. Never claim a render or a visual review without evidence.

1. Read the request, audience and medium. Identify what the symbols must distinguish. Prefer text alone for abstract claims or purely decorative repetition. For a supplied image, examine stroke vs fill, recurring silhouettes, relative size, negative space, dominant color and nearby text in the host's vision mode. Do not upload references to an additional service.
2. Run `python -m iconcraft doctor`. Never install or fetch anything at runtime. If dependencies are missing use SVG only.
3. Copy the structure of [the brief](examples/brief.json) outside the repository. Keep natural Chinese labels short. Set one family per group, outline or duotone. Use the actual domain and a verified six-digit hex color. Run `python -m iconcraft plan BRIEF`.
4. Review evidence and ambiguity for every item. For an uncertain concept run `python -m iconcraft preview "QUERY" --family outline --out candidates.svg`. PNG is optional. Exit 3 means review even when a candidate grid exists. Only select an ID shown for that query. To resolve a partial match after review add a choices object mapping the exact label to that ID. Never force an unrelated fallback. If there is no match, keep the text and explain the gap. Do not turn negative concepts into affirmative pictograms.
5. Run `python -m iconcraft render BRIEF --out NEW_FOLDER` and optionally add `--rich` when both adapters are available. Run `python -m iconcraft verify NEW_FOLDER`. When style is uncertain, try both families in separate folders and compare their previews in context. Preserve relative weight and alignment. Check phone-size legibility, projector contrast or print size as applicable. Avoid a universal green palette and unnecessary containers.
6. Return the chosen files with ATTRIBUTION.md, reasons for choices and unresolved issues. Record human or host visual observations separately from the integrity report. When vision is unavailable state UNREVIEWED. Label images in PPT as movable pictures, not editable paths. The HTML is a local preview, not proof of WeChat compatibility. Avoid disclosing private briefs in examples or logs.

## Paired visual review

Before committing to a style, run python -m iconcraft compare BRIEF --medium mobile --out NEW_FOLDER (or projection / print). Omit choices for comparison. Add --png only if the renderer is installed. Examine A and B at target scale without consulting key.json. Use [the rubric](docs/review.md). Never fill ratings if the images cannot be inspected. Run python -m iconcraft score NEW_FOLDER after recording observations. A REVIEW result requires a revision or a human decision. Apply the chosen family to the original brief before render.

## Art direction
Read [the art guide](docs/art.md). Use inspect on a local raster reference and optionally a single-icon crop. Confirm palette, whitespace and perceived weight by sight. Render one of the six compound recipes with art when the concept requires relationships. Always check actual minimum size, keep a caption and avoid substitution for engineering diagrams. Run tools/cases.py for matched evaluation briefs. Use panel only with independently completed copies of the same review. Never invent a reviewer identity or declare measured improvement from a preference comparison.

## Semantic selection
Search before drafting. EXCLUDED vetoes misleading matches. SUGGESTED means review 3–6 metaphors when available; inspect previews, then explicitly set choices in the brief, matching its family to the selected pack. See examples/semantic.json. If packs differ, split the export or choose a consistent pack. Do not equate suggestion scores with correctness. Never publish user imports without a rights check.
