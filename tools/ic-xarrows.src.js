/*!
 * IconCraft XArrows (ic-xarrows) v1.0.0
 * Zero-framework offline DOM-to-DOM vector connector runtime.
 * Combines react-xarrows smooth/grid anchor routing with perfect-arrows arcs.
 * License: MIT (IconCraft Project)
 */
(function (global) {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var seq = 0;

  function resolveColor(val, rootStyle) {
    if (!val || typeof val !== "string") return val || "#334155";
    var s = val.trim();
    if (!s.startsWith("var(") || !s.endsWith(")")) return s;
    var inner = s.slice(4, -1).trim();
    var comma = inner.indexOf(",");
    var prop = (comma >= 0 ? inner.slice(0, comma) : inner).trim();
    var fb = comma >= 0 ? inner.slice(comma + 1).trim() : "";
    var got = rootStyle ? rootStyle.getPropertyValue(prop).trim() : "";
    if (!got) return fb ? resolveColor(fb, rootStyle) : s;
    return got.startsWith("var(") ? resolveColor(got, rootStyle) : got;
  }

  function svgEl(tag, attrs) {
    var el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        if (attrs[k] !== undefined && attrs[k] !== null && attrs[k] !== "") {
          el.setAttribute(k, String(attrs[k]));
        }
      }
    }
    return el;
  }

  function anchorPoint(rect, originRect, anchor) {
    var left = rect.left - originRect.left;
    var top = rect.top - originRect.top;
    var cx = left + rect.width * 0.5;
    var cy = top + rect.height * 0.5;
    switch (anchor) {
      case "top":
        return { x: cx, y: top, nx: 0, ny: -1, side: "top" };
      case "bottom":
        return { x: cx, y: top + rect.height, nx: 0, ny: 1, side: "bottom" };
      case "left":
        return { x: left, y: cy, nx: -1, ny: 0, side: "left" };
      case "right":
        return { x: left + rect.width, y: cy, nx: 1, ny: 0, side: "right" };
      default:
        return { x: cx, y: cy, nx: 0, ny: 0, side: "center" };
    }
  }

  function pickAutoAnchors(r1, r2, originRect, sAnchor, eAnchor, preferAxis) {
    var sList = sAnchor && sAnchor !== "auto" ? [sAnchor] : ["top", "right", "bottom", "left"];
    var eList = eAnchor && eAnchor !== "auto" ? [eAnchor] : ["top", "right", "bottom", "left"];
    var best = null;
    var bestScore = Infinity;

    var c1x = r1.left + r1.width * 0.5;
    var c1y = r1.top + r1.height * 0.5;
    var c2x = r2.left + r2.width * 0.5;
    var c2y = r2.top + r2.height * 0.5;
    var dxCenter = Math.abs(c2x - c1x);
    var dyCenter = Math.abs(c2y - c1y);

    for (var i = 0; i < sList.length; i++) {
      var p1 = anchorPoint(r1, originRect, sList[i]);
      for (var j = 0; j < eList.length; j++) {
        var p2 = anchorPoint(r2, originRect, eList[j]);
        var d = Math.hypot(p2.x - p1.x, p2.y - p1.y);
        // Subtle directional sanity bonus so opposite facing sides are preferred
        var vx = p2.x - p1.x;
        var vy = p2.y - p1.y;
        var len = Math.max(1, d);
        var align1 = (p1.nx * vx + p1.ny * vy) / len;
        var align2 = (p2.nx * -vx + p2.ny * -vy) / len;
        var score = d - (align1 + align2) * 28;
        if (preferAxis === "horizontal" || dxCenter > dyCenter * 1.15) {
          if (p1.side === "left" || p1.side === "right") score -= 10;
          if (p2.side === "left" || p2.side === "right") score -= 10;
        } else if (dyCenter > dxCenter * 1.15) {
          if (p1.side === "top" || p1.side === "bottom") score -= 10;
          if (p2.side === "top" || p2.side === "bottom") score -= 10;
        }
        if (score < bestScore) {
          bestScore = score;
          best = { start: p1, end: p2 };
        }
      }
    }
    return best;
  }

  function rayBoxHit(rect, originRect, tx, ty, pad) {
    var left = rect.left - originRect.left;
    var top = rect.top - originRect.top;
    var cx = left + rect.width * 0.5;
    var cy = top + rect.height * 0.5;
    var dx = tx - cx;
    var dy = ty - cy;
    var hw = Math.max(0, rect.width * 0.5 + pad);
    var hh = Math.max(0, rect.height * 0.5 + pad);
    if (Math.abs(dx) < 1e-6 && Math.abs(dy) < 1e-6) return { x: cx + hw, y: cy };
    var txH = Math.abs(dx) > 1e-6 ? hw / Math.abs(dx) : Infinity;
    var tyH = Math.abs(dy) > 1e-6 ? hh / Math.abs(dy) : Infinity;
    var t = Math.min(txH, tyH);
    return { x: cx + dx * t, y: cy + dy * t };
  }

  function parseBreak(val, span) {
    if (!val) return span * 0.5;
    var s = String(val).trim();
    if (s.endsWith("%")) {
      var p = parseFloat(s.slice(0, -1));
      return isNaN(p) ? span * 0.5 : span * (p / 100);
    }
    var n = parseFloat(s.replace("px", ""));
    return isNaN(n) ? span * 0.5 : n;
  }

  function buildArrowhead(x, y, angRad, style, size, color, sw) {
    if (style === "none" || size <= 0) return null;
    var deg = (angRad * 180) / Math.PI;
    var tr = "translate(" + x.toFixed(2) + " " + y.toFixed(2) + ") rotate(" + deg.toFixed(2) + ")";
    var s = size;
    if (style === "triangle") {
      return svgEl("polygon", {
        points: "0,0 " + (-s).toFixed(2) + "," + (-s * 0.48).toFixed(2) + " " + (-s * 0.78).toFixed(2) + ",0 " + (-s).toFixed(2) + "," + (s * 0.48).toFixed(2),
        fill: color,
        transform: tr,
      });
    }
    if (style === "stealth") {
      return svgEl("polygon", {
        points: (s * 0.1).toFixed(2) + ",0 " + (-s * 1.1).toFixed(2) + "," + (-s * 0.5).toFixed(2) + " " + (-s * 0.65).toFixed(2) + ",0 " + (-s * 1.1).toFixed(2) + "," + (s * 0.5).toFixed(2),
        fill: color,
        transform: tr,
      });
    }
    if (style === "open") {
      return svgEl("path", {
        d: "M " + (-s * 0.95).toFixed(2) + " " + (-s * 0.48).toFixed(2) + " L 0 0 L " + (-s * 0.95).toFixed(2) + " " + (s * 0.48).toFixed(2),
        fill: "none",
        stroke: color,
        "stroke-width": sw.toFixed(2),
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
        transform: tr,
      });
    }
    if (style === "circle") {
      var r = s * 0.36;
      return svgEl("circle", { cx: (-r).toFixed(2), cy: 0, r: r.toFixed(2), fill: color, transform: tr });
    }
    if (style === "diamond") {
      return svgEl("polygon", {
        points: "0,0 " + (-s * 0.55).toFixed(2) + "," + (-s * 0.36).toFixed(2) + " " + (-s * 1.1).toFixed(2) + ",0 " + (-s * 0.55).toFixed(2) + "," + (s * 0.36).toFixed(2),
        fill: color,
        transform: tr,
      });
    }
    if (style === "bar") {
      return svgEl("line", {
        x1: 0, y1: (-s * 0.52).toFixed(2), x2: 0, y2: (s * 0.52).toFixed(2),
        stroke: color, "stroke-width": Math.max(2, sw).toFixed(2), "stroke-linecap": "round", transform: tr,
      });
    }
    return null;
  }

  function buildTail(x, y, angRad, style, size, color, sw) {
    if (!style || style === "none" || size <= 0) return null;
    var deg = (angRad * 180) / Math.PI;
    var tr = "translate(" + x.toFixed(2) + " " + y.toFixed(2) + ") rotate(" + deg.toFixed(2) + ")";
    var s = size;
    if (style === "circle") {
      return svgEl("circle", { cx: 0, cy: 0, r: (s * 0.5).toFixed(2), fill: color, transform: tr });
    }
    if (style === "bar") {
      return svgEl("line", {
        x1: 0, y1: (-s * 0.75).toFixed(2), x2: 0, y2: (s * 0.75).toFixed(2),
        stroke: color, "stroke-width": Math.max(2, sw).toFixed(2), "stroke-linecap": "round", transform: tr,
      });
    }
    if (style === "diamond") {
      return svgEl("polygon", {
        points: (s * 0.65).toFixed(2) + ",0 0," + (-s * 0.45).toFixed(2) + " " + (-s * 0.65).toFixed(2) + ",0 0," + (s * 0.45).toFixed(2),
        fill: color,
        transform: tr,
      });
    }
    return null;
  }

  function findHostContainer(arrowEl) {
    var explicit = arrowEl.closest("[data-ic-xarrows-root]");
    if (explicit) return explicit;
    var p = arrowEl.parentElement;
    while (p && p !== document.body && p !== document.documentElement) {
      var cs = getComputedStyle(p);
      if (cs.position !== "static") return p;
      p = p.parentElement;
    }
    return document.body;
  }

  function ensureLayer(container) {
    var children = container.children;
    for (var i = 0; i < children.length; i++) {
      if (children[i].tagName && children[i].tagName.toLowerCase() === "svg" && children[i].getAttribute("data-ic-xarrows-layer") === "1") {
        return children[i];
      }
    }
    if (getComputedStyle(container).position === "static" && container !== document.body) {
      container.style.position = "relative";
    }
    var layer = svgEl("svg", {
      "data-ic-xarrows-layer": "1",
      "data-ic-primitive": "xarrows-layer",
    });
    layer.style.position = "absolute";
    layer.style.inset = "0";
    layer.style.width = "100%";
    layer.style.height = "100%";
    layer.style.pointerEvents = "none";
    layer.style.overflow = "visible";
    layer.style.zIndex = "5";
    container.appendChild(layer);
    return layer;
  }

  function queryNode(sel, container) {
    if (!sel) return null;
    if (container && container.querySelector) {
      var local = container.querySelector(sel);
      if (local) return local;
    }
    return document.querySelector(sel);
  }

  function computePathSpec(el, r1, r2, originRect) {
    var mode = (el.getAttribute("path") || el.getAttribute("data-path") || "smooth").toLowerCase();
    var sAnchor = (el.getAttribute("start-anchor") || el.getAttribute("data-start-anchor") || "auto").toLowerCase();
    var eAnchor = (el.getAttribute("end-anchor") || el.getAttribute("data-end-anchor") || "auto").toLowerCase();
    var padStart = parseFloat(el.getAttribute("pad-start") || el.getAttribute("data-pad-start") || "4") || 0;
    var padEnd = parseFloat(el.getAttribute("pad-end") || el.getAttribute("data-pad-end") || "6") || 0;
    var curveness = parseFloat(el.getAttribute("curveness") || el.getAttribute("data-curveness") || "0.55");
    if (isNaN(curveness)) curveness = 0.55;

    if (mode === "perfect") {
      var c1x = r1.left - originRect.left + r1.width * 0.5;
      var c1y = r1.top - originRect.top + r1.height * 0.5;
      var c2x = r2.left - originRect.left + r2.width * 0.5;
      var c2y = r2.top - originRect.top + r2.height * 0.5;
      var bow = parseFloat(el.getAttribute("bow") || el.getAttribute("data-bow") || "0.18");
      if (isNaN(bow)) bow = 0.18;
      var ang = Math.atan2(c2y - c1y, c2x - c1x);
      var dist = Math.hypot(c2x - c1x, c2y - c1y);
      var sector = Math.floor(8 * (0.5 + ((ang / (Math.PI * 2)) % 8)));
      var rot = (sector % 2 === 0 ? 1 : -1) * (el.hasAttribute("flip") ? -1 : 1);
      var perp = Math.min(dist * 0.45, dist * (bow + 0.15) * 0.42);
      var ctrlX = (c1x + c2x) * 0.5 + Math.cos(ang + rot * Math.PI * 0.5) * perp;
      var ctrlY = (c1y + c2y) * 0.5 + Math.sin(ang + rot * Math.PI * 0.5) * perp;
      var pStart = rayBoxHit(r1, originRect, ctrlX, ctrlY, padStart);
      var pEnd = rayBoxHit(r2, originRect, ctrlX, ctrlY, padEnd);
      var mx = 0.25 * pStart.x + 0.5 * ctrlX + 0.25 * pEnd.x;
      var my = 0.25 * pStart.y + 0.5 * ctrlY + 0.25 * pEnd.y;
      return {
        d: "M " + pStart.x.toFixed(2) + " " + pStart.y.toFixed(2) + " Q " + ctrlX.toFixed(2) + " " + ctrlY.toFixed(2) + " " + pEnd.x.toFixed(2) + " " + pEnd.y.toFixed(2),
        sx: pStart.x, sy: pStart.y, ex: pEnd.x, ey: pEnd.y,
        ae: Math.atan2(pEnd.y - ctrlY, pEnd.x - ctrlX),
        as: Math.atan2(pStart.y - ctrlY, pStart.x - ctrlX),
        mx: mx, my: my,
      };
    }

    var pair = pickAutoAnchors(r1, r2, originRect, sAnchor, eAnchor, mode === "grid" ? "auto" : null);
    var p1 = pair.start;
    var p2 = pair.end;
    var sx = p1.x + p1.nx * padStart;
    var sy = p1.y + p1.ny * padStart;
    var ex = p2.x + p2.nx * padEnd;
    var ey = p2.y + p2.ny * padEnd;
    var dx = ex - sx;
    var dy = ey - sy;

    if (mode === "straight") {
      var stAng = Math.atan2(dy, dx);
      return {
        d: "M " + sx.toFixed(2) + " " + sy.toFixed(2) + " L " + ex.toFixed(2) + " " + ey.toFixed(2),
        sx: sx, sy: sy, ex: ex, ey: ey,
        ae: stAng, as: stAng + Math.PI,
        mx: (sx + ex) * 0.5, my: (sy + ey) * 0.5,
      };
    }

    if (mode === "grid") {
      var radius = parseFloat(el.getAttribute("radius") || el.getAttribute("data-radius") || "10") || 0;
      var gbreak = el.getAttribute("grid-break") || el.getAttribute("data-grid-break") || "50%";
      var horizStart = p1.side === "left" || p1.side === "right";
      var pts;
      var ae, as, mx, my;
      if (Math.abs(dx) < 2 || Math.abs(dy) < 2) {
        var ang0 = Math.atan2(dy, dx);
        return {
          d: "M " + sx.toFixed(2) + " " + sy.toFixed(2) + " L " + ex.toFixed(2) + " " + ey.toFixed(2),
          sx: sx, sy: sy, ex: ex, ey: ey, ae: ang0, as: ang0 + Math.PI, mx: (sx + ex) * 0.5, my: (sy + ey) * 0.5,
        };
      }
      if (horizStart) {
        var midX = sx + parseBreak(gbreak, dx);
        pts = [{ x: sx, y: sy }, { x: midX, y: sy }, { x: midX, y: ey }, { x: ex, y: ey }];
        mx = midX; my = (sy + ey) * 0.5;
        ae = ex >= midX ? 0 : Math.PI;
        as = midX >= sx ? Math.PI : 0;
      } else {
        var midY = sy + parseBreak(gbreak, dy);
        pts = [{ x: sx, y: sy }, { x: sx, y: midY }, { x: ex, y: midY }, { x: ex, y: ey }];
        mx = (sx + ex) * 0.5; my = midY;
        ae = ey >= midY ? Math.PI * 0.5 : -Math.PI * 0.5;
        as = midY >= sy ? -Math.PI * 0.5 : Math.PI * 0.5;
      }
      var segs = ["M " + pts[0].x.toFixed(2) + " " + pts[0].y.toFixed(2)];
      for (var k = 1; k < pts.length - 1; k++) {
        var a = pts[k - 1], b = pts[k], c = pts[k + 1];
        var l1 = Math.hypot(b.x - a.x, b.y - a.y);
        var l2 = Math.hypot(c.x - b.x, c.y - b.y);
        var cr = Math.min(radius, l1 * 0.45, l2 * 0.45);
        if (cr < 1 || l1 < 1e-4 || l2 < 1e-4) {
          segs.push("L " + b.x.toFixed(2) + " " + b.y.toFixed(2));
        } else {
          var ax = b.x - ((b.x - a.x) / l1) * cr;
          var ay = b.y - ((b.y - a.y) / l1) * cr;
          var cxp = b.x + ((c.x - b.x) / l2) * cr;
          var cyp = b.y + ((c.y - b.y) / l2) * cr;
          segs.push("L " + ax.toFixed(2) + " " + ay.toFixed(2));
          segs.push("Q " + b.x.toFixed(2) + " " + b.y.toFixed(2) + " " + cxp.toFixed(2) + " " + cyp.toFixed(2));
        }
      }
      segs.push("L " + pts[pts.length - 1].x.toFixed(2) + " " + pts[pts.length - 1].y.toFixed(2));
      return { d: segs.join(" "), sx: sx, sy: sy, ex: ex, ey: ey, ae: ae, as: as, mx: mx, my: my };
    }

    // Default: "smooth" cubic Bezier perpendicular to chosen anchors
    var dTotal = Math.hypot(dx, dy);
    var handle = Math.max(28, dTotal * 0.45 * curveness);
    var c1x = sx + p1.nx * handle;
    var c1y = sy + p1.ny * handle;
    var c2x = ex + p2.nx * handle;
    var c2y = ey + p2.ny * handle;
    var midX = 0.125 * sx + 0.375 * c1x + 0.375 * c2x + 0.125 * ex;
    var midY = 0.125 * sy + 0.375 * c1y + 0.375 * c2y + 0.125 * ey;
    var aeS = Math.hypot(ex - c2x, ey - c2y) > 1 ? Math.atan2(ey - c2y, ex - c2x) : Math.atan2(dy, dx);
    var asS = Math.hypot(sx - c1x, sy - c1y) > 1 ? Math.atan2(sy - c1y, sx - c1x) : Math.atan2(-dy, -dx);
    return {
      d: "M " + sx.toFixed(2) + " " + sy.toFixed(2) + " C " + c1x.toFixed(2) + " " + c1y.toFixed(2) + " " + c2x.toFixed(2) + " " + c2y.toFixed(2) + " " + ex.toFixed(2) + " " + ey.toFixed(2),
      sx: sx, sy: sy, ex: ex, ey: ey, ae: aeS, as: asS, mx: midX, my: midY,
    };
  }

  function renderAll() {
    var nodes = document.querySelectorAll("ic-arrow, [data-ic-arrow]");
    var layersMap = new Map();

    // First clear existing layers so stale nodes never persist
    var existingLayers = document.querySelectorAll("svg[data-ic-xarrows-layer='1']");
    for (var L = 0; L < existingLayers.length; L++) {
      var lyr = existingLayers[L];
      while (lyr.firstChild) lyr.removeChild(lyr.firstChild);
    }

    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      var fromSel = el.getAttribute("from") || el.getAttribute("data-from");
      var toSel = el.getAttribute("to") || el.getAttribute("data-to");
      if (!fromSel || !toSel) continue;

      var container = findHostContainer(el);
      var fromEl = queryNode(fromSel, container);
      var toEl = queryNode(toSel, container);
      if (!fromEl || !toEl) continue;

      var layer = ensureLayer(container);
      if (!layersMap.has(layer)) {
        var lr = layer.getBoundingClientRect();
        var lw = Math.max(1, lr.width || container.scrollWidth || 800);
        var lh = Math.max(1, lr.height || container.scrollHeight || 600);
        layer.setAttribute("viewBox", "0 0 " + lw.toFixed(1) + " " + lh.toFixed(1));
        layersMap.set(layer, lr);
      }

      var originRect = layersMap.get(layer);
      var r1 = fromEl.getBoundingClientRect();
      var r2 = toEl.getBoundingClientRect();
      var spec = computePathSpec(el, r1, r2, originRect);

      var cs = getComputedStyle(container);
      var color = resolveColor(el.getAttribute("color") || el.getAttribute("data-color") || "#334155", cs);
      var gradTo = el.getAttribute("grad-to") || el.getAttribute("data-grad-to");
      if (gradTo) gradTo = resolveColor(gradTo, cs);
      var sw = parseFloat(el.getAttribute("stroke-width") || el.getAttribute("data-stroke-width") || "2.2") || 2.2;
      var head = (el.getAttribute("head") || el.getAttribute("data-head") || "triangle").toLowerCase();
      var tail = (el.getAttribute("tail") || el.getAttribute("data-tail") || "none").toLowerCase();
      var headSize = parseFloat(el.getAttribute("head-size") || el.getAttribute("data-head-size") || "10") || 10;
      var tailSize = parseFloat(el.getAttribute("tail-size") || el.getAttribute("data-tail-size") || "6") || 6;
      var dashAttr = el.getAttribute("dash") || el.getAttribute("data-dash");
      var opacity = parseFloat(el.getAttribute("opacity") || "1");
      if (isNaN(opacity)) opacity = 1;

      var g = svgEl("g", {
        "data-ic-primitive": "xarrow",
        "data-ic-asset": el.getAttribute("path") || "smooth",
      });

      var strokePaint = color;
      if (gradTo) {
        seq += 1;
        var gid = "ic_xa_g_" + seq;
        var defs = svgEl("defs");
        var lg = svgEl("linearGradient", {
          id: gid,
          gradientUnits: "userSpaceOnUse",
          x1: spec.sx.toFixed(2),
          y1: spec.sy.toFixed(2),
          x2: spec.ex.toFixed(2),
          y2: spec.ey.toFixed(2),
        });
        lg.appendChild(svgEl("stop", { offset: "0%", "stop-color": color }));
        lg.appendChild(svgEl("stop", { offset: "100%", "stop-color": gradTo }));
        defs.appendChild(lg);
        g.appendChild(defs);
        strokePaint = "url(#" + gid + ")";
      }

      var pathAttrs = {
        d: spec.d,
        fill: "none",
        stroke: strokePaint,
        "stroke-width": sw.toFixed(2),
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
      };
      if (dashAttr) {
        pathAttrs["stroke-dasharray"] = dashAttr === "true" || dashAttr === "" ? "6 4" : dashAttr;
      }
      if (opacity < 1) pathAttrs.opacity = opacity.toFixed(3);
      g.appendChild(svgEl("path", pathAttrs));

      var tailEl = buildTail(spec.sx, spec.sy, spec.as, tail, tailSize, color, sw);
      if (tailEl) g.appendChild(tailEl);

      var headColor = gradTo || color;
      var headEl = buildArrowhead(spec.ex, spec.ey, spec.ae, head, headSize, headColor, sw);
      if (headEl) g.appendChild(headEl);

      var labelText = el.getAttribute("label") || el.getAttribute("data-label");
      if (labelText) {
        var labelBg = resolveColor(el.getAttribute("label-bg") || el.getAttribute("data-label-bg") || "#ffffff", cs);
        var labelColor = resolveColor(el.getAttribute("label-color") || el.getAttribute("data-label-color") || color, cs);
        var textW = 0;
        for (var cIdx = 0; cIdx < labelText.length; cIdx++) {
          textW += labelText.charCodeAt(cIdx) > 127 ? 13 : 7.8;
        }
        var pillW = Math.max(40, textW + 18);
        g.appendChild(svgEl("rect", {
          x: (spec.mx - pillW * 0.5).toFixed(2),
          y: (spec.my - 11).toFixed(2),
          width: pillW.toFixed(2),
          height: "22",
          rx: "11",
          fill: labelBg,
          stroke: color,
          "stroke-opacity": "0.28",
          "stroke-width": "1",
        }));
        var txt = svgEl("text", {
          x: spec.mx.toFixed(2),
          y: (spec.my + 4).toFixed(2),
          "text-anchor": "middle",
          "font-size": "11.5",
          "font-weight": "600",
          fill: labelColor,
        });
        txt.textContent = labelText;
        g.appendChild(txt);
      }

      layer.appendChild(g);
    }

    document.documentElement.setAttribute("data-ic-xarrows-ready", "1");
  }

  var scheduled = false;
  function scheduleRender() {
    if (scheduled) return;
    scheduled = true;
    var raf = global.requestAnimationFrame || function (cb) { return setTimeout(cb, 16); };
    raf(function () {
      scheduled = false;
      renderAll();
    });
  }

  function init() {
    renderAll();
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(scheduleRender);
    }
    global.addEventListener("resize", scheduleRender);
    if (typeof MutationObserver !== "undefined" && document.body) {
      var mo = new MutationObserver(function (muts) {
        for (var i = 0; i < muts.length; i++) {
          var t = muts[i].target;
          if (t && t.closest && (t.closest("svg[data-ic-xarrows-layer]") || t.getAttribute && t.getAttribute("data-ic-xarrows-ready"))) {
            continue;
          }
          scheduleRender();
          break;
        }
      });
      mo.observe(document.body, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["from", "to", "path", "head", "tail", "color", "dash", "label", "start-anchor", "end-anchor"],
      });
    }
  }

  global.IconCraftXArrows = {
    renderAll: renderAll,
    scheduleRender: scheduleRender,
    version: "1.0.0",
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})(typeof window !== "undefined" ? window : this);
