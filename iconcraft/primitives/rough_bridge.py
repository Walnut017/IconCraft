"""Offline bridge liberating bundled ``rough.js.gz`` for general visual design.

Supports both standalone rough SVG overlays (explicit geometry) and
selector-bound overlays that dynamically hug HTML cards, badges, or nodes
(``target="#card-a"`` or ``from="#n1", to="#n2"``) while resolving CSS theme
variables (``var(--...)``) at runtime.
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Sequence

from iconcraft.vendor import verify_and_extract

ROUGH_KINDS: tuple[str, ...] = (
    "rectangle",
    "circle",
    "ellipse",
    "line",
    "polygon",
    "linearPath",
    "curve",
    "arc",
    "arrow",
    "path",
)


def rough_script_tag(*, inline: bool = False) -> str:
    """Return a <script> tag loading the SHA-256 verified rough.js bundle."""
    js_path = verify_and_extract("rough.js.gz")
    if inline:
        code = js_path.read_text(encoding="utf8").replace("</script>", "<\\/script>")
        return f'<script data-ic-vendor="rough">{code}</script>'
    return f'<script src="{js_path.as_uri()}" data-ic-vendor="rough"></script>'


def render_rough_overlay(
    *,
    container_selector: str = "body",
    svg_id: str | None = None,
    elements: Sequence[dict[str, Any]] = (),
    seed: int = 1337,
    roughness: float = 1.4,
    bowing: float = 1.2,
    resolve_css_vars: bool = True,
    z_index: int = 3,
    include_script: bool = False,
    inline_script: bool = False,
) -> str:
    """Render a rough.js overlay <svg> + self-contained runtime binder script."""
    sid = svg_id or f"ic-rough-{uuid.uuid4().hex[:8]}"
    specs_json = json.dumps(list(elements), ensure_ascii=False).replace("</", "<\\/")
    container_json = json.dumps(container_selector, ensure_ascii=False)
    sid_json = json.dumps(sid, ensure_ascii=False)

    script_prefix = rough_script_tag(inline=inline_script) + "\n" if include_script else ""
    svg_tag = (
        f'<svg id="{sid}" data-ic-primitive="rough-overlay" '
        f'style="position:absolute;inset:0;width:100%;height:100%;'
        f'pointer-events:none;overflow:visible;z-index:{int(z_index)};"></svg>'
    )

    js = f"""<script>
(function() {{
  function resolveColor(val, rootStyle) {{
    if (!{str(resolve_css_vars).lower()} || typeof val !== "string") return val;
    var trimmed = val.trim();
    if (!trimmed.startsWith("var(") || !trimmed.endsWith(")")) return val;
    var inner = trimmed.slice(4, -1).trim();
    var comma = inner.indexOf(",");
    var prop = (comma >= 0 ? inner.slice(0, comma) : inner).trim();
    var fallback = comma >= 0 ? inner.slice(comma + 1).trim() : "";
    var resolved = rootStyle.getPropertyValue(prop).trim();
    if (!resolved) return fallback ? resolveColor(fallback, rootStyle) : val;
    return resolved.startsWith("var(") ? resolveColor(resolved, rootStyle) : resolved;
  }}

  function rayBoxHit(cx, cy, tx, ty, rect, pad) {{
    var dx = tx - cx;
    var dy = ty - cy;
    var hw = Math.max(0, rect.width * 0.5 + (pad || 0));
    var hh = Math.max(0, rect.height * 0.5 + (pad || 0));
    if (Math.abs(dx) < 1e-6 && Math.abs(dy) < 1e-6) return [cx + hw, cy];
    var txHit = Math.abs(dx) > 1e-6 ? hw / Math.abs(dx) : Infinity;
    var tyHit = Math.abs(dy) > 1e-6 ? hh / Math.abs(dy) : Infinity;
    var t = Math.min(txHit, tyHit);
    return [cx + dx * t, cy + dy * t];
  }}

  function drawAll() {{
    if (typeof window.rough === "undefined") return;
    var svg = document.getElementById({sid_json});
    if (!svg) return;
    var container = document.querySelector({container_json}) || svg.parentElement || document.body;
    if (!container) return;
    var cRect = container.getBoundingClientRect();
    var w = Math.max(1, cRect.width || container.scrollWidth || 800);
    var h = Math.max(1, cRect.height || container.scrollHeight || 600);
    svg.setAttribute("viewBox", "0 0 " + w.toFixed(1) + " " + h.toFixed(1));
    while (svg.firstChild) svg.removeChild(svg.firstChild);

    var rootStyle = getComputedStyle(container);
    var rc = window.rough.svg(svg);
    var specs = {specs_json};

    for (var i = 0; i < specs.length; i++) {{
      var item = specs[i] || {{}};
      var kind = item.kind || "rectangle";
      var opts = Object.assign({{
        seed: {int(seed)} + i * 17,
        roughness: {float(roughness)},
        bowing: {float(bowing)}
      }}, item.options || {{}});
      if (item.stroke) opts.stroke = item.stroke;
      if (item.fill) opts.fill = item.fill;
      if (item.fillStyle) opts.fillStyle = item.fillStyle;
      if (item.strokeWidth !== undefined) opts.strokeWidth = item.strokeWidth;
      if (item.roughness !== undefined) opts.roughness = item.roughness;
      if (item.bowing !== undefined) opts.bowing = item.bowing;
      if (item.seed !== undefined) opts.seed = item.seed;
      if (opts.stroke) opts.stroke = resolveColor(opts.stroke, rootStyle);
      if (opts.fill) opts.fill = resolveColor(opts.fill, rootStyle);

      var pad = Number(item.pad || 0);
      var node = null;

      if (kind === "rectangle" || kind === "ellipse" || kind === "circle") {{
        var x = Number(item.x || 0), y = Number(item.y || 0);
        var rw = Number(item.width || 80), rh = Number(item.height || 60);
        if (item.target) {{
          var el = container.querySelector(item.target) || document.querySelector(item.target);
          if (!el) continue;
          var r = el.getBoundingClientRect();
          x = r.left - cRect.left - pad;
          y = r.top - cRect.top - pad;
          rw = r.width + pad * 2;
          rh = r.height + pad * 2;
        }}
        if (kind === "rectangle") {{
          node = rc.rectangle(x, y, rw, rh, opts);
        }} else if (kind === "circle") {{
          var cx = item.cx !== undefined ? Number(item.cx) : (x + rw * 0.5);
          var cy = item.cy !== undefined ? Number(item.cy) : (y + rh * 0.5);
          var diam = Number(item.diameter || Math.max(rw, rh));
          node = rc.circle(cx, cy, diam, opts);
        }} else {{
          var ecx = item.cx !== undefined ? Number(item.cx) : (x + rw * 0.5);
          var ecy = item.cy !== undefined ? Number(item.cy) : (y + rh * 0.5);
          node = rc.ellipse(ecx, ecy, rw, rh, opts);
        }}
      }} else if (kind === "line" || kind === "arrow") {{
        var x1 = Number(item.x1 || 0), y1 = Number(item.y1 || 0);
        var x2 = Number(item.x2 || 100), y2 = Number(item.y2 || 0);
        if (item.from && item.to) {{
          var fEl = container.querySelector(item.from) || document.querySelector(item.from);
          var tEl = container.querySelector(item.to) || document.querySelector(item.to);
          if (!fEl || !tEl) continue;
          var fr = fEl.getBoundingClientRect();
          var tr = tEl.getBoundingClientRect();
          var fcx = (fr.left - cRect.left) + fr.width * 0.5;
          var fcy = (fr.top - cRect.top) + fr.height * 0.5;
          var tcx = (tr.left - cRect.left) + tr.width * 0.5;
          var tcy = (tr.top - cRect.top) + tr.height * 0.5;
          var p0 = rayBoxHit(fcx, fcy, tcx, tcy, fr, pad || 4);
          var p1 = rayBoxHit(tcx, tcy, fcx, fcy, tr, pad || 4);
          x1 = p0[0]; y1 = p0[1]; x2 = p1[0]; y2 = p1[1];
        }}
        if (kind === "line") {{
          node = rc.line(x1, y1, x2, y2, opts);
        }} else {{
          var g = document.createElementNS("http://www.w3.org/2000/svg", "g");
          var bow = Number(item.bow || 0);
          if (Math.abs(bow) > 0.01) {{
            var ang = Math.atan2(y2 - y1, x2 - x1);
            var dist = Math.hypot(x2 - x1, y2 - y1);
            var mx = (x1 + x2) * 0.5 + Math.cos(ang + Math.PI * 0.5) * dist * bow * 0.45;
            var my = (y1 + y2) * 0.5 + Math.sin(ang + Math.PI * 0.5) * dist * bow * 0.45;
            g.appendChild(rc.curve([[x1, y1], [mx, my], [x2, y2]], opts));
            var tipAng = Math.atan2(y2 - my, x2 - mx);
          }} else {{
            g.appendChild(rc.line(x1, y1, x2, y2, opts));
            var tipAng = Math.atan2(y2 - y1, x2 - x1);
          }}
          var hs = Number(item.headSize || 11);
          var a1 = tipAng + Math.PI * 0.82;
          var a2 = tipAng - Math.PI * 0.82;
          g.appendChild(rc.line(x2, y2, x2 + Math.cos(a1) * hs, y2 + Math.sin(a1) * hs, opts));
          g.appendChild(rc.line(x2, y2, x2 + Math.cos(a2) * hs, y2 + Math.sin(a2) * hs, opts));
          node = g;
        }}
      }} else if (kind === "polygon" && Array.isArray(item.points)) {{
        node = rc.polygon(item.points, opts);
      }} else if (kind === "linearPath" && Array.isArray(item.points)) {{
        node = rc.linearPath(item.points, opts);
      }} else if (kind === "curve" && Array.isArray(item.points)) {{
        node = rc.curve(item.points, opts);
      }} else if (kind === "arc") {{
        node = rc.arc(
          Number(item.x || 0), Number(item.y || 0),
          Number(item.width || 80), Number(item.height || 80),
          Number(item.start || 0), Number(item.stop || Math.PI),
          Boolean(item.closed), opts
        );
      }} else if (kind === "path" && item.d) {{
        node = rc.path(item.d, opts);
      }}

      if (node) svg.appendChild(node);
    }}
    svg.setAttribute("data-ic-rough-ready", "1");
  }}

  if (document.readyState === "loading") {{
    document.addEventListener("DOMContentLoaded", drawAll);
  }} else {{
    drawAll();
  }}
  if (document.fonts && document.fonts.ready) {{
    document.fonts.ready.then(drawAll);
  }}
  window.addEventListener("resize", drawAll);
}})();
</script>"""

    return script_prefix + svg_tag + "\n" + js


__all__ = [
    "ROUGH_KINDS",
    "render_rough_overlay",
    "rough_script_tag",
]
