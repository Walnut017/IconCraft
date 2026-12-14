# Atomic Icons & Theme-Derived Visual Foundry (Phase 1)

IconCraft 2.0 treats SVG strictly as a precision vector foundry for **atomic icons, styled badges, compound topologies, and vector connectors**. All 8 atomic icon styles derive 100% of their paint, rim highlights, shadows, and foreground contrast from `ThemeTokens` (zero hardcoded `#20375C`, `#E37036`, or `#30244C` values).

## 8 Zero-Hardcode Styles

| Style | Behavior |
| --- | --- |
| `minimal-line` | Optically normalized stroke in `ink_primary` / `brand_primary`. |
| `gradient-stroke` | `gradientUnits="userSpaceOnUse"` explicit `x1="0" y1="0" x2="{unit}" y2="{unit}"` adaptive gradient stroke. |
| `duotone-soft` | Translucent brand fill (`20%` opacity) paired with crisp primary contour. |
| `gradient-badge` | Squircle container + vibrant anti-muddy gradient + radial specular sheen + 1px top highlight rim + auto dark/light `ink_on_accent`. |
| `glass-pill` | Theme-adaptive frosted shell (dark translucent glass on dark themes, milk-glass on light themes) + internal brand bloom + top highlight rim. Note: standalone SVG simulates glass highlights and does not blur background web content; real `backdrop-filter` blur lives in the HTML engine. |
| `tinted-squircle` | Subtle `surface_tinted` squircle + 16% brand hairline border + brand glyph. |
| `sticker-pop` | Clean theme-aware die-cut edge + soft shadow + dark-mode contrast lining + `-3°` tilt. |
| `editorial-ink` | Primary ink contour + theme `accent_highlight` geometric mark. |

## CLI Usage

```sh
python -m iconcraft asset lucide/sparkles --theme linear-dark --style glass-pill --size 64 --format svg-snippet
python -m iconcraft kit --icons lucide/cpu lucide/layers lucide/rocket lucide/shield-check --theme apple-minimal --brand "#0EA5E9" --style gradient-badge --out build/my_kit --png
```

`kit` writes deterministic-ID `.svg` files, transparent `@2x`/`@3x` `.png` renders (when a local renderer is available), `tokens.css`, `kit_manifest.json`, and `ATTRIBUTION.md`.
