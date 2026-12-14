"""xyflow Smooth Bezier, SmoothStep rounded orthogonal, and Excalidraw waypoint router."""
from collections import defaultdict
from dataclasses import dataclass
import math

from ..tokens.typography import measure
from .solver import DiagramLayout, NodeBox


@dataclass
class RoutedEdge:
    src: str
    dst: str
    kind: str
    label: str
    path_d: str
    start: tuple[float, float]
    end: tuple[float, float]
    arrow_points: tuple[tuple[float, float], tuple[float, float], tuple[float, float]]
    label_pos: tuple[float, float] | None
    label_w: float = 0.0
    label_h: float = 24.0
    waypoints: tuple[tuple[float, float], ...] = ()
    mid_chevron: tuple[tuple[float, float], tuple[float, float]] | None = None


def _segment_hits_box(p1: tuple[float, float], p2: tuple[float, float], box: NodeBox, margin: float = 8.0) -> bool:
    x1, y1 = p1
    x2, y2 = p2
    bx0, by0 = box.x - margin, box.y - margin
    bx1, by1 = box.right + margin, box.bottom + margin
    if max(x1, x2) <= bx0 or min(x1, x2) >= bx1 or max(y1, y2) <= by0 or min(y1, y2) >= by1:
        return False
    for i in range(1, 10):
        t = i / 10.0
        px = x1 + (x2 - x1) * t
        py = y1 + (y2 - y1) * t
        if bx0 < px < bx1 and by0 < py < by1:
            return True
    return False


def _rounded_ortho_path(pts: list[tuple[float, float]], radius: float = 14.0) -> str:
    cleaned: list[tuple[float, float]] = []
    for p in pts:
        if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > 0.5:
            cleaned.append(p)
    if len(cleaned) < 2:
        return ""
    if len(cleaned) == 2:
        return f"M{cleaned[0][0]:.1f} {cleaned[0][1]:.1f} L{cleaned[1][0]:.1f} {cleaned[1][1]:.1f}"

    cmds = [f"M{cleaned[0][0]:.1f} {cleaned[0][1]:.1f}"]
    for i in range(1, len(cleaned) - 1):
        p0, p1, p2 = cleaned[i - 1], cleaned[i], cleaned[i + 1]
        d1 = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d2 = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        r = min(radius, d1 * 0.45, d2 * 0.45)
        if r < 1.5:
            cmds.append(f"L{p1[0]:.1f} {p1[1]:.1f}")
            continue
        ux1, uy1 = (p1[0] - p0[0]) / d1, (p1[1] - p0[1]) / d1
        ux2, uy2 = (p2[0] - p1[0]) / d2, (p2[1] - p1[1]) / d2
        a = (p1[0] - ux1 * r, p1[1] - uy1 * r)
        b = (p1[0] + ux2 * r, p1[1] + uy2 * r)
        cmds.append(f"L{a[0]:.1f} {a[1]:.1f}")
        cmds.append(f"Q{p1[0]:.1f} {p1[1]:.1f} {b[0]:.1f} {b[1]:.1f}")
    cmds.append(f"L{cleaned[-1][0]:.1f} {cleaned[-1][1]:.1f}")
    return " ".join(cmds)


def _xyflow_bezier_path(start: tuple[float, float], end: tuple[float, float], direction: str) -> tuple[str, tuple[float, float], tuple[float, float]]:
    """Compute React Flow / xyflow-style smooth cubic Bezier curve and approach control point."""
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if direction == "LR":
        offset = max(42.0, abs(dx) * 0.48)
        c1 = (round(start[0] + offset, 1), start[1])
        c2 = (round(end[0] - offset, 1), end[1])
    else:
        offset = max(36.0, abs(dy) * 0.48)
        c1 = (start[0], round(start[1] + offset, 1))
        c2 = (end[0], round(end[1] - offset, 1))
    d = f"M{start[0]:.1f} {start[1]:.1f} C{c1[0]:.1f} {c1[1]:.1f}, {c2[0]:.1f} {c2[1]:.1f}, {end[0]:.1f} {end[1]:.1f}"
    mid = _cubic_midpoint(start, c1, c2, end)
    return d, c2, mid


def _arrowhead(tip: tuple[float, float], approach: tuple[float, float], size: float = 8.5) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    dx = tip[0] - approach[0]
    dy = tip[1] - approach[1]
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    base = (tip[0] - ux * size, tip[1] - uy * size)
    left = (base[0] + px * size * 0.56, base[1] + py * size * 0.56)
    right = (base[0] - px * size * 0.56, base[1] - py * size * 0.56)
    return (
        (round(left[0], 1), round(left[1], 1)),
        (round(tip[0], 1), round(tip[1], 1)),
        (round(right[0], 1), round(right[1], 1)),
    )


def _polyline_midpoint(pts: list[tuple[float, float]]) -> tuple[float, float]:
    segs = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    total = sum(segs)
    if total <= 1e-6:
        return pts[0]
    half = total * 0.5
    acc = 0.0
    for (a, b), length in zip(zip(pts, pts[1:]), segs):
        if acc + length >= half:
            t = (half - acc) / max(1e-6, length)
            return (round(a[0] + (b[0] - a[0]) * t, 1), round(a[1] + (b[1] - a[1]) * t, 1))
        acc += length
    return pts[-1]


def _cubic_midpoint(p0, c1, c2, p3) -> tuple[float, float]:
    t = 0.5
    mt = 1.0 - t
    x = mt**3 * p0[0] + 3 * mt**2 * t * c1[0] + 3 * mt * t**2 * c2[0] + t**3 * p3[0]
    y = mt**3 * p0[1] + 3 * mt**2 * t * c1[1] + 3 * mt * t**2 * c2[1] + t**3 * p3[1]
    return (round(x, 1), round(y, 1))


def _box_boundary_point(box: NodeBox, target_x: float, target_y: float) -> tuple[float, float]:
    dx = target_x - box.cx
    dy = target_y - box.cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return (box.right, box.cy)
    half_w = box.w / 2.0
    half_h = box.h / 2.0
    tx = half_w / abs(dx) if abs(dx) > 1e-6 else 1e9
    ty = half_h / abs(dy) if abs(dy) > 1e-6 else 1e9
    scale = min(tx, ty)
    return (round(box.cx + dx * scale, 1), round(box.cy + dy * scale, 1))


def _route_elk_paths(layout: DiagramLayout) -> list[RoutedEdge]:
    """Convert ELK's solved sections into xyflow Bezier curves or smooth rounded orthogonal paths."""
    nodes = layout.nodes
    style_mode = layout.diagram_style
    radius = 16.0 if style_mode == "xyflow-modern" else 10.0
    routed: list[RoutedEdge] = []

    for r in layout.elk_routes or []:
        u, v = nodes[r["src"]], nodes[r["dst"]]
        pts = list(r["points"])
        if len(pts) < 2:
            pts = [_box_boundary_point(u, v.cx, v.cy), _box_boundary_point(v, u.cx, u.cy)]
        start, end = pts[0], pts[-1]
        kind = r["kind"]

        # In xyflow-modern, render clean forward direct/S-step transitions as smooth cubic Beziers
        is_forward_LR = layout.direction == "LR" and end[0] > start[0] + 24.0
        is_forward_TB = layout.direction == "TB" and end[1] > start[1] + 24.0
        if style_mode == "xyflow-modern" and kind != "feedback" and len(pts) <= 4 and (is_forward_LR or is_forward_TB):
            path_d, ctrl2, bez_mid = _xyflow_bezier_path(start, end, layout.direction)
            arrow = _arrowhead(end, ctrl2)
            # Only use bezier midpoint if ELK didn't already compute a collision-free label point
            mid = r["label_pos"] or bez_mid
        else:
            path_d = _rounded_ortho_path(pts, radius=radius)
            arrow = _arrowhead(end, pts[-2])
            mid = r["label_pos"] or _polyline_midpoint(pts)

        chev_pt = mid
        tdx, tdy = end[0] - start[0], end[1] - start[1]
        tlen = math.hypot(tdx, tdy) or 1.0
        mid_chev = (chev_pt, (round(tdx / tlen, 3), round(tdy / tlen, 3))) if (kind == "primary" and not r["label"] and tlen > 64.0) else None
        lbl = r["label"]
        lbl_w = round(measure(lbl, 11.5) + 22.0, 1) if lbl else 0.0
        routed.append(
            RoutedEdge(
                src=u.id,
                dst=v.id,
                kind=kind,
                label=lbl,
                path_d=path_d,
                start=start,
                end=end,
                arrow_points=arrow,
                label_pos=mid if lbl else None,
                label_w=lbl_w,
                waypoints=tuple(pts),
                mid_chevron=mid_chev,
            )
        )
    return _resolve_pill_overlaps(routed, list(nodes.values()))


def _route_orthogonal(layout: DiagramLayout) -> list[RoutedEdge]:
    nodes = layout.nodes
    direction = layout.direction
    edges = layout.edges
    radius = 15.0 if layout.diagram_style == "xyflow-modern" else 10.0

    out_counts: dict[tuple[str, str], int] = defaultdict(int)
    in_counts: dict[tuple[str, str], int] = defaultdict(int)
    edge_ports: list[tuple[str, str]] = []

    for e in edges:
        u, v = nodes[e["from"]], nodes[e["to"]]
        if e.get("kind") == "feedback":
            sp = "top" if direction == "LR" else "right"
            dp = "top" if direction == "LR" else "right"
        elif direction == "LR":
            if u.right <= v.x + 2:
                sp, dp = "right", "left"
            elif v.right <= u.x + 2:
                sp, dp = "left", "right"
            elif u.bottom <= v.y:
                sp, dp = "bottom", "top"
            else:
                sp, dp = "top", "bottom"
        else:
            if u.bottom <= v.y + 2:
                sp, dp = "bottom", "top"
            elif v.bottom <= u.y + 2:
                sp, dp = "top", "bottom"
            elif u.right <= v.x:
                sp, dp = "right", "left"
            else:
                sp, dp = "left", "right"
        edge_ports.append((sp, dp))
        out_counts[(e["from"], sp)] += 1
        in_counts[(e["to"], dp)] += 1

    out_used: dict[tuple[str, str], int] = defaultdict(int)
    in_used: dict[tuple[str, str], int] = defaultdict(int)

    def port_xy(box: NodeBox, side: str, idx: int, total: int) -> tuple[float, float]:
        frac = (idx + 1) / (total + 1)
        if side == "right":
            return (box.right, round(box.y + box.h * frac, 1))
        if side == "left":
            return (box.x, round(box.y + box.h * frac, 1))
        if side == "bottom":
            return (round(box.x + box.w * frac, 1), box.bottom)
        return (round(box.x + box.w * frac, 1), box.y)

    min_top_y = min(
        [b.y for b in nodes.values()] + ([c.y for c in layout.clusters] if layout.clusters and layout.diagram_type != "swimlane" else [])
    )
    max_right_x = max(b.right for b in nodes.values())
    feedback_idx = 0
    routed: list[RoutedEdge] = []

    for e, (sp, dp) in zip(edges, edge_ports):
        u, v = nodes[e["from"]], nodes[e["to"]]
        oi = out_used[(e["from"], sp)]
        out_used[(e["from"], sp)] += 1
        ii = in_used[(e["to"], dp)]
        in_used[(e["to"], dp)] += 1

        start = port_xy(u, sp, oi, out_counts[(e["from"], sp)])
        end = port_xy(v, dp, ii, in_counts[(e["to"], dp)])
        others = [b for nid, b in nodes.items() if nid not in (u.id, v.id)]
        kind = e.get("kind", "normal")

        if kind == "feedback":
            if direction == "LR":
                env_y = round(min(min_top_y - 34.0, min(u.y, v.y) - 46.0) - feedback_idx * 28.0, 1)
                pts = [start, (start[0], env_y), (end[0], env_y), end]
                mid = (round((start[0] + end[0]) / 2.0, 1), env_y)
            else:
                env_x = round(max(max_right_x + 44.0, max(u.right, v.right) + 48.0) + feedback_idx * 28.0, 1)
                pts = [start, (env_x, start[1]), (env_x, end[1]), end]
                mid = (env_x, round((start[1] + end[1]) / 2.0, 1))
            feedback_idx += 1
            path_d = _rounded_ortho_path(pts, radius=radius)
            arrow = _arrowhead(end, pts[-2])
        elif direction == "LR" and sp == "right" and dp == "left":
            mid_x = round((start[0] + end[0]) / 2.0, 1)
            pts = [start, (mid_x, start[1]), (mid_x, end[1]), end]
            blocking = [obs for obs in others if any(_segment_hits_box(a, b, obs) for a, b in zip(pts, pts[1:]))]
            if blocking:
                mid_y = (start[1] + end[1]) / 2.0
                candidates_y = [mid_y]
                for obs in blocking:
                    candidates_y.extend([obs.y - 24.0, obs.bottom + 24.0])
                candidates_y.extend([min(b.y for b in others) - 24.0, max(b.bottom for b in others) + 24.0])
                candidates_y.sort(key=lambda gy: abs(gy - mid_y))
                x_leave = round(start[0] + 24.0, 1)
                x_arrive = round(end[0] - 24.0, 1)
                chosen_pts = pts
                for gy in candidates_y:
                    gy = round(gy, 1)
                    cand = [start, (x_leave, start[1]), (x_leave, gy), (x_arrive, gy), (x_arrive, end[1]), end]
                    if not any(_segment_hits_box(a, b, obs) for obs in others for a, b in zip(cand, cand[1:])):
                        chosen_pts = cand
                        break
                pts = chosen_pts
            if layout.diagram_style == "xyflow-modern" and not blocking and len(pts) <= 4:
                path_d, ctrl2, mid = _xyflow_bezier_path(start, end, "LR")
                arrow = _arrowhead(end, ctrl2)
            else:
                path_d = _rounded_ortho_path(pts, radius=radius)
                arrow = _arrowhead(end, pts[-2])
                mid = _polyline_midpoint(pts)
        elif direction == "TB" and sp == "bottom" and dp == "top":
            mid_y = round((start[1] + end[1]) / 2.0, 1)
            pts = [start, (start[0], mid_y), (end[0], mid_y), end]
            blocking = [obs for obs in others if any(_segment_hits_box(a, b, obs) for a, b in zip(pts, pts[1:]))]
            if blocking:
                mid_x = (start[0] + end[0]) / 2.0
                candidates_x = [mid_x]
                for obs in blocking:
                    candidates_x.extend([obs.x - 24.0, obs.right + 24.0])
                candidates_x.extend([min(b.x for b in others) - 24.0, max(b.right for b in others) + 24.0])
                candidates_x.sort(key=lambda gx: abs(gx - mid_x))
                y_leave = round(start[1] + 22.0, 1)
                y_arrive = round(end[1] - 22.0, 1)
                chosen_pts = pts
                for gx in candidates_x:
                    gx = round(gx, 1)
                    cand = [start, (start[0], y_leave), (gx, y_leave), (gx, y_arrive), (end[0], y_arrive), end]
                    if not any(_segment_hits_box(a, b, obs) for obs in others for a, b in zip(cand, cand[1:])):
                        chosen_pts = cand
                        break
                pts = chosen_pts
            if layout.diagram_style == "xyflow-modern" and not blocking and len(pts) <= 4:
                path_d, ctrl2, mid = _xyflow_bezier_path(start, end, "TB")
                arrow = _arrowhead(end, ctrl2)
            else:
                path_d = _rounded_ortho_path(pts, radius=radius)
                arrow = _arrowhead(end, pts[-2])
                mid = _polyline_midpoint(pts)
        else:
            if sp in ("left", "right") and dp in ("top", "bottom"):
                pts = [start, (end[0], start[1]), end]
            elif sp in ("top", "bottom") and dp in ("left", "right"):
                pts = [start, (start[0], end[1]), end]
            else:
                mid_x = round((start[0] + end[0]) / 2.0, 1)
                mid_y = round((start[1] + end[1]) / 2.0, 1)
                pts = [start, (mid_x, start[1]), (mid_x, end[1]), end] if sp in ("left", "right") else [start, (start[0], mid_y), (end[0], mid_y), end]
            path_d = _rounded_ortho_path(pts, radius=radius)
            arrow = _arrowhead(end, pts[-2])
            mid = _polyline_midpoint(pts)

        lbl = e.get("label", "").strip()
        lbl_w = round(measure(lbl, 11.5) + 22.0, 1) if lbl else 0.0
        routed.append(
            RoutedEdge(
                src=u.id, dst=v.id, kind=kind, label=lbl,
                path_d=path_d, start=start, end=end,
                arrow_points=arrow, label_pos=mid if lbl else None,
                label_w=lbl_w, waypoints=tuple(pts),
            )
        )
    return _resolve_pill_overlaps(routed, list(nodes.values()))


def _route_flywheel(layout: DiagramLayout) -> list[RoutedEdge]:
    nodes = layout.nodes
    hub = layout.center_hub or {"cx": layout.width / 2.0, "cy": layout.height / 2.0, "rx": 340.0, "ry": 258.0}
    cx, cy = hub["cx"], hub["cy"]
    rx = float(hub.get("rx", 340.0))
    ry = float(hub.get("ry", 258.0))
    routed: list[RoutedEdge] = []

    for e in layout.edges:
        u, v = nodes[e["from"]], nodes[e["to"]]
        au = float(u.extra.get("angle", math.atan2(u.cy - cy, u.cx - cx)))
        av = float(v.extra.get("angle", math.atan2(v.cy - cy, v.cx - cx)))
        da = (av - au) % math.tau
        if da > math.pi:
            da -= math.tau
        am = au + da * 0.5
        mid_orbit = (cx + rx * 1.04 * math.cos(am), cy + ry * 1.04 * math.sin(am))
        start = _box_boundary_point(u, mid_orbit[0], mid_orbit[1])
        end = _box_boundary_point(v, mid_orbit[0], mid_orbit[1])
        ctrl = (
            round(2.0 * mid_orbit[0] - 0.5 * (start[0] + end[0]), 1),
            round(2.0 * mid_orbit[1] - 0.5 * (start[1] + end[1]), 1),
        )
        path_d = f"M{start[0]:.1f} {start[1]:.1f} Q{ctrl[0]:.1f} {ctrl[1]:.1f} {end[0]:.1f} {end[1]:.1f}"
        arrow = _arrowhead(end, ctrl, size=9.0)
        mid = (round(mid_orbit[0], 1), round(mid_orbit[1], 1))
        lbl = e.get("label", "").strip()
        routed.append(
            RoutedEdge(
                src=u.id, dst=v.id, kind=e.get("kind", "primary"), label=lbl,
                path_d=path_d, start=start, end=end, arrow_points=arrow,
                label_pos=mid if lbl else None,
                label_w=round(measure(lbl, 11.5) + 22.0, 1) if lbl else 0.0,
                waypoints=(start, ctrl, end),
            )
        )
    return _resolve_pill_overlaps(routed, list(nodes.values()))


def _route_hub_spoke(layout: DiagramLayout) -> list[RoutedEdge]:
    nodes = layout.nodes
    routed: list[RoutedEdge] = []
    for e in layout.edges:
        u, v = nodes[e["from"]], nodes[e["to"]]
        start = _box_boundary_point(u, v.cx, v.cy)
        end = _box_boundary_point(v, u.cx, u.cy)
        dx, dy = end[0] - start[0], end[1] - start[1]
        if abs(dx) >= abs(dy):
            c1 = (round(start[0] + dx * 0.48, 1), start[1])
            c2 = (round(end[0] - dx * 0.48, 1), end[1])
        else:
            c1 = (start[0], round(start[1] + dy * 0.48, 1))
            c2 = (end[0], round(end[1] - dy * 0.48, 1))
        path_d = f"M{start[0]:.1f} {start[1]:.1f} C{c1[0]:.1f} {c1[1]:.1f}, {c2[0]:.1f} {c2[1]:.1f}, {end[0]:.1f} {end[1]:.1f}"
        arrow = _arrowhead(end, c2)
        mid = _cubic_midpoint(start, c1, c2, end)
        lbl = e.get("label", "").strip()
        routed.append(
            RoutedEdge(
                src=u.id, dst=v.id, kind=e.get("kind", "normal"), label=lbl,
                path_d=path_d, start=start, end=end, arrow_points=arrow,
                label_pos=mid if lbl else None,
                label_w=round(measure(lbl, 11.5) + 22.0, 1) if lbl else 0.0,
                waypoints=(start, c1, c2, end),
            )
        )
    return _resolve_pill_overlaps(routed, list(nodes.values()))


def _route_funnel_or_timeline(layout: DiagramLayout) -> list[RoutedEdge]:
    nodes = layout.nodes
    routed: list[RoutedEdge] = []
    if layout.diagram_type == "funnel":
        for e in layout.edges:
            u, v = nodes[e["from"]], nodes[e["to"]]
            start = (round(u.extra["center_x"], 1), round(u.bottom, 1))
            end = (round(v.extra["center_x"], 1), round(v.y, 1))
            path_d = f"M{start[0]:.1f} {start[1]:.1f} L{end[0]:.1f} {end[1]:.1f}"
            arrow = _arrowhead(end, start, size=7.5)
            mid = (round((start[0] + end[0]) / 2.0, 1), round((start[1] + end[1]) / 2.0, 1))
            lbl = e.get("label", "").strip()
            if not lbl and v.extra.get("step_rate"):
                lbl = f"转化 {v.extra['step_rate']}"
            routed.append(
                RoutedEdge(
                    src=u.id, dst=v.id, kind=e.get("kind", "primary"), label=lbl,
                    path_d=path_d, start=start, end=end, arrow_points=arrow,
                    label_pos=mid if lbl else None,
                    label_w=round(measure(lbl, 11.5) + 22.0, 1) if lbl else 0.0,
                    waypoints=(start, end),
                )
            )
        return routed

    for e in layout.edges:
        u, v = nodes[e["from"]], nodes[e["to"]]
        start = _box_boundary_point(u, v.cx, v.cy)
        end = _box_boundary_point(v, u.cx, u.cy)
        c1 = (round((start[0] + end[0]) / 2.0, 1), start[1])
        c2 = (round((start[0] + end[0]) / 2.0, 1), end[1])
        path_d = f"M{start[0]:.1f} {start[1]:.1f} C{c1[0]:.1f} {c1[1]:.1f}, {c2[0]:.1f} {c2[1]:.1f}, {end[0]:.1f} {end[1]:.1f}"
        arrow = _arrowhead(end, c2)
        mid = _cubic_midpoint(start, c1, c2, end)
        lbl = e.get("label", "").strip()
        routed.append(
            RoutedEdge(
                src=u.id, dst=v.id, kind=e.get("kind", "primary"), label=lbl,
                path_d=path_d, start=start, end=end, arrow_points=arrow,
                label_pos=mid if lbl else None,
                label_w=round(measure(lbl, 11.5) + 22.0, 1) if lbl else 0.0,
                waypoints=(start, c1, c2, end),
            )
        )
    return routed


def _resolve_pill_overlaps(edges: list[RoutedEdge], boxes: list[NodeBox]) -> list[RoutedEdge]:
    placed: list[tuple[float, float, float, float]] = [
        (b.x - 5, b.y - 5, b.right + 5, b.bottom + 5) for b in boxes
    ]
    for re in edges:
        if not re.label_pos:
            continue
        x, y = re.label_pos
        hw, hh = re.label_w / 2.0, re.label_h / 2.0
        for step in range(10):
            rect = (x - hw, y - hh, x + hw, y + hh)
            clash = any(not (rect[2] <= px0 or rect[0] >= px1 or rect[3] <= py0 or rect[1] >= py1) for px0, py0, px1, py1 in placed)
            if not clash:
                break
            offset = (1 if step % 2 == 0 else -1) * (16.0 * ((step // 2) + 1))
            y = re.label_pos[1] + offset
        re.label_pos = (round(x, 1), round(y, 1))
        placed.append((x - hw - 4, y - hh - 4, x + hw + 4, y + hh + 4))
    return edges


def route_edges(layout: DiagramLayout) -> list[RoutedEdge]:
    if layout.diagram_type == "sequence":
        return []
    if layout.elk_routes is not None:
        return _route_elk_paths(layout)
    dtype = layout.diagram_type
    if dtype in ("layered-arch", "dag-flow", "swimlane"):
        return _route_orthogonal(layout)
    if dtype == "flywheel":
        return _route_flywheel(layout)
    if dtype == "hub-spoke":
        return _route_hub_spoke(layout)
    return _route_funnel_or_timeline(layout)
