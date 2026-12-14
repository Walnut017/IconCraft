# Modern HTML/CSS Engine & Offline Browser Bridge (Phase 2)

IconCraft 2.0 pairs precision inline SVG atomic icons with a modern Flexbox/Grid HTML/CSS layout engine rendered strictly offline via local Chrome/Edge/Chromium/Playwright.

## Key Capabilities

- **Full-Field `craft --engine html`**: Honors `style`, `palette` (including `"auto"`, named palettes, and `#RRGGBB` hex colors), `--brand`, `scene` (`ppt`/`pdf`/`graphic`/`wechat`), `surface_mode`, `layout` (`bento`, `hero-split`, `process-flow`, `editorial-stack`, `split-compare`, `kpi-dashboard`, `floating-kit`), `icon_style`, `textbox_style`, `header`, `ambient_glow`, `dot_grid`, `card_elevation`, `emphasis`, and automatic offline semantic icon lookup via `metaphor_hint` / `label`.
- **Open Composition APIs**: `render_layout(kind, items, ...)` for structured business data and `compose(kind, children)` for custom HTML fragments, with zero fixed heights and zero horizontal text clipping.
- **Strict Offline Isolation**: Playwright sessions run with `offline=True`, `java_script_enabled=False`, and route interception blocking all non-`file://`/`data:` requests. CLI fallback enforces passive HTML validation, strict CSP, `--host-resolver-rules=MAP * ~NOTFOUND`, and a failing offline proxy.
- **8 Independent Golden Templates**: Available under `templates/goldens/` and inspectable via:

```sh
python -m iconcraft templates list
python -m iconcraft templates show 01_apple_ppt_slide
```

## Known Boundaries (Pre-Phase 3/4)

- `process-flow` in HTML uses structured row-grouped steps with smooth curved SVG connectors; full topological DAG routing and obstacle avoidance arrive in Phase 3 (`iconcraft diagram`).
- `07_wechat_article_suite.html` is a visual reference layout; strict WeChat inline-CSS whitelist export and mobile dark-mode copy preview arrive in Phase 4.
- When no local browser is installed, `render(..., svg_fallback=...)` validates and copies a caller-provided SVG rather than converting arbitrary HTML to SVG.
