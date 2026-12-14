"""Offline ELK.js layout solver + specialized geometric solvers for all 7 diagram topologies."""
from collections import defaultdict
from dataclasses import dataclass, field
import json
import math
import shutil
import subprocess

from ..tokens.typography import measure, wrap_text
from ..vendor import verify_and_extract


@dataclass
class NodeBox:
    id: str
    label: str
    sublabel: str
    icon: str
    role: str
    metric: str
    tag: str
    cluster: str | None
    date: str
    x: float
    y: float
    w: float
    h: float
    rank: int = 0
    order: int = 0
    sublabel_lines: tuple[str, ...] = ()
    label_lines: tuple[str, ...] = ()
    extra: dict = field(default_factory=dict)

    @property
    def cx(self) -> float:
        return self.x + self.w / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.h / 2.0

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h


@dataclass
class ClusterBox:
    id: str
    label: str
    sublabel: str
    x: float
    y: float
    w: float
    h: float
    lane_index: int = 0
    node_ids: tuple[str, ...] = ()


@dataclass
class DiagramLayout:
    diagram_type: str
    diagram_style: str
    direction: str
    title: str
    subtitle: str
    width: float
    height: float
    nodes: dict[str, NodeBox]
    clusters: list[ClusterBox]
    edges: list[dict]
    center_hub: dict | None = None
    spine: dict | None = None
    content_top: float = 128.0
    elk_routes: list[dict] | None = None
    engine_name: str = "elkjs"


def _measure_node_box(
    node: dict,
    *,
    min_w: float = 216.0,
    max_w: float = 286.0,
) -> tuple[float, float, tuple[str, ...], tuple[str, ...]]:
    has_icon = bool(node.get("icon"))
    has_metric = bool(node.get("metric"))
    has_tag = bool(node.get("tag"))
    icon_pad = 50.0 if has_icon else 0.0
    label_text = node["label"]
    sub_text = node.get("sublabel", "")

    natural_label_w = measure(label_text, 15.5) + 40.0 + icon_pad
    if has_metric:
        natural_label_w = max(natural_label_w, measure(node["metric"], 12) + 84.0 + icon_pad)
    if sub_text:
        natural_label_w = max(natural_label_w, min(max_w, measure(sub_text, 12.5) * 0.65 + 56.0))
    w = max(min_w, min(max_w, natural_label_w))

    text_max_w = w - 36.0 - (48.0 if has_icon else 0.0)
    lbl_wrap = wrap_text(label_text, max(96.0, text_max_w), 15.5, max_lines=2)
    label_lines = tuple(lbl_wrap["lines"])

    sub_lines: tuple[str, ...] = ()
    if sub_text.strip():
        sub_wrap = wrap_text(sub_text, max(112.0, w - 38.0), 12.5, max_lines=3)
        sub_lines = tuple(sub_wrap["lines"])

    tag_h = 18.0 if has_tag else 0.0
    header_h = max(42.0 if has_icon else 24.0, len(label_lines) * 22.0 + 4.0)
    body_h = len(sub_lines) * 18.5 + (8.0 if sub_lines else 0.0)
    metric_h = 28.0 if has_metric else 0.0
    h = max(86.0, 28.0 + tag_h + header_h + body_h + metric_h)
    return round(w, 1), round(h, 1), label_lines, sub_lines


def _solve_with_elk(spec: dict) -> DiagramLayout | None:
    """Invoke offline SHA-256 verified elk.bundled.js via Node.js for industrial-grade layered layout."""
    node_bin = shutil.which("node")
    if not node_bin:
        return None
    try:
        elk_js = verify_and_extract("elk.bundled.js.gz")
    except Exception:
        return None

    direction = spec["direction"]
    nodes_raw = spec["nodes"]
    clusters_raw = spec.get("clusters", [])
    edges = spec["edges"]
    node_map = {n["id"]: n for n in nodes_raw}
    measured = {n["id"]: _measure_node_box(n) for n in nodes_raw}

    cluster_of = {}
    for c in clusters_raw:
        for nid in c["nodes"]:
            cluster_of[nid] = c["id"]

    elk_children = []
    cluster_nodes_map: dict[str, list[dict]] = defaultdict(list)
    for n in nodes_raw:
        w, h, _, _ = measured[n["id"]]
        node_obj = {"id": n["id"], "width": w, "height": h}
        cid = cluster_of.get(n["id"])
        if cid:
            cluster_nodes_map[cid].append(node_obj)
        else:
            elk_children.append(node_obj)

    shared_spacing = {
        "elk.spacing.nodeNode": "44",
        "elk.layered.spacing.nodeNodeBetweenLayers": "92" if direction == "LR" else "76",
        "elk.spacing.edgeNode": "30",
        "elk.layered.spacing.edgeNodeBetweenLayers": "38",
        "elk.spacing.edgeEdge": "20",
    }

    for c in clusters_raw:
        if not cluster_nodes_map[c["id"]]:
            continue
        elk_children.append(
            {
                "id": c["id"],
                "layoutOptions": {
                    "elk.padding": "[top=54,left=28,bottom=28,right=28]",
                    **shared_spacing,
                },
                "children": cluster_nodes_map[c["id"]],
            }
        )

    elk_edges = []
    for idx, e in enumerate(edges):
        e_obj: dict = {
            "id": f"e{idx}",
            "sources": [e["from"]],
            "targets": [e["to"]],
        }
        lbl = e.get("label", "").strip()
        if lbl:
            e_obj["labels"] = [
                {
                    "text": lbl,
                    "width": round(measure(lbl, 11.5) + 24.0, 1),
                    "height": 24.0,
                    "layoutOptions": {"elk.edgeLabels.placement": "CENTER"},
                }
            ]
        elk_edges.append(e_obj)

    elk_graph = {
        "id": "root",
        "layoutOptions": {
            "elk.algorithm": "layered",
            "elk.direction": "RIGHT" if direction == "LR" else "DOWN",
            "elk.edgeRouting": "ORTHOGONAL",
            "elk.hierarchyHandling": "INCLUDE_CHILDREN",
            "elk.layered.nodePlacement.strategy": "BRANDES_KOEPF",
            "elk.layered.crossingMinimization.strategy": "LAYER_SWEEP",
            "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
            "elk.spacing.componentComponent": "48",
            "elk.padding": "[top=24,left=24,bottom=24,right=24]",
            **shared_spacing,
        },
        "children": elk_children,
        "edges": elk_edges,
    }

    js_runner = (
        f"const ELK = require({json.dumps(str(elk_js))});"
        "const elk = new ELK();"
        "const g = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
        "elk.layout(g).then(r => process.stdout.write(JSON.stringify(r)))"
        ".catch(e => { process.stderr.write(String(e)); process.exit(1); });"
    )
    res = subprocess.run(
        [node_bin, "-e", js_runner],
        input=json.dumps(elk_graph),
        text=True,
        capture_output=True,
        timeout=30,
    )
    if res.returncode != 0:
        return None
    solved = json.loads(res.stdout)

    header_h = 132.0 if spec.get("subtitle") else 104.0
    pad_x = 52.0
    offset_x = pad_x
    offset_y = header_h + 18.0

    container_offsets: dict[str, tuple[float, float]] = {"root": (offset_x, offset_y)}
    boxes: dict[str, NodeBox] = {}
    cluster_boxes: list[ClusterBox] = []
    cluster_meta = {c["id"]: c for c in clusters_raw}

    def collect_children(parent: dict, ox: float, oy: float):
        for child in parent.get("children", []):
            abs_x = round(ox + child.get("x", 0.0), 1)
            abs_y = round(oy + child.get("y", 0.0), 1)
            cid = child["id"]
            if "children" in child:
                container_offsets[cid] = (abs_x, abs_y)
                cmeta = cluster_meta[cid]
                cluster_boxes.append(
                    ClusterBox(
                        id=cid,
                        label=cmeta["label"],
                        sublabel=cmeta.get("sublabel", ""),
                        x=abs_x,
                        y=abs_y,
                        w=round(child["width"], 1),
                        h=round(child["height"], 1),
                        lane_index=len(cluster_boxes),
                        node_ids=tuple(cmeta["nodes"]),
                    )
                )
                collect_children(child, abs_x, abs_y)
            else:
                n = node_map[cid]
                w, h, l_lines, s_lines = measured[cid]
                boxes[cid] = NodeBox(
                    id=cid,
                    label=n["label"],
                    sublabel=n.get("sublabel", ""),
                    icon=n.get("icon", ""),
                    role=n.get("role", "normal"),
                    metric=n.get("metric", ""),
                    tag=n.get("tag", ""),
                    cluster=cluster_of.get(cid),
                    date=n.get("date", ""),
                    x=abs_x,
                    y=abs_y,
                    w=w,
                    h=h,
                    label_lines=l_lines,
                    sublabel_lines=s_lines,
                )

    collect_children(solved, offset_x, offset_y)

    # Extract exact edge sections & label positions translated to root canvas coordinates
    elk_routes: list[dict] = []
    raw_edges_by_id: dict[str, tuple[dict, tuple[float, float]]] = {}

    def collect_edges(parent: dict, ox: float, oy: float):
        for edge in parent.get("edges", []):
            cont = edge.get("container")
            eox, eoy = container_offsets.get(cont, (ox, oy)) if cont else (ox, oy)
            raw_edges_by_id[edge["id"]] = (edge, (eox, eoy))
        for ch in parent.get("children", []):
            collect_edges(ch, ox + ch.get("x", 0.0), oy + ch.get("y", 0.0))

    collect_edges(solved, offset_x, offset_y)

    for idx, spec_edge in enumerate(edges):
        eid = f"e{idx}"
        elk_edge, (eox, eoy) = raw_edges_by_id[eid]
        pts: list[tuple[float, float]] = []
        for sec in elk_edge.get("sections", []):
            sp = sec["startPoint"]
            ep = sec["endPoint"]
            bps = sec.get("bendPoints", [])
            if not pts:
                pts.append((round(sp["x"] + eox, 1), round(sp["y"] + eoy, 1)))
            for bp in bps:
                pts.append((round(bp["x"] + eox, 1), round(bp["y"] + eoy, 1)))
            pts.append((round(ep["x"] + eox, 1), round(ep["y"] + eoy, 1)))

        label_pos = None
        for lbl_obj in elk_edge.get("labels", []):
            if "x" in lbl_obj and "y" in lbl_obj:
                label_pos = (
                    round(lbl_obj["x"] + eox + lbl_obj.get("width", 0.0) / 2.0, 1),
                    round(lbl_obj["y"] + eoy + lbl_obj.get("height", 0.0) / 2.0, 1),
                )
                break

        elk_routes.append(
            {
                "src": spec_edge["from"],
                "dst": spec_edge["to"],
                "kind": spec_edge.get("kind", "normal"),
                "label": spec_edge.get("label", "").strip(),
                "points": pts,
                "label_pos": label_pos,
            }
        )

    all_right = max([b.right for b in boxes.values()] + [c.x + c.w for c in cluster_boxes], default=960.0)
    all_bottom = max([b.bottom for b in boxes.values()] + [c.y + c.h for c in cluster_boxes], default=420.0)
    for r in elk_routes:
        for px, py in r["points"]:
            all_right = max(all_right, px + 24.0)
            all_bottom = max(all_bottom, py + 24.0)

    width = max(1080.0, round(all_right + pad_x, 1))
    height = max(500.0, round(all_bottom + 56.0, 1))

    return DiagramLayout(
        diagram_type=spec["diagram_type"],
        diagram_style=spec["diagram_style"],
        direction=direction,
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        width=width,
        height=height,
        nodes=boxes,
        clusters=cluster_boxes,
        edges=edges,
        content_top=header_h,
        elk_routes=elk_routes,
        engine_name="elkjs",
    )


def _acyclic_forward_edges(node_ids: list[str], edges: list[dict]) -> list[tuple[str, str]]:
    adj: dict[str, list[str]] = defaultdict(list)
    forward: list[tuple[str, str]] = []
    candidates = [e for e in edges if e.get("kind") != "feedback"]

    def reaches(start: str, target: str) -> bool:
        seen = set()
        stack = [start]
        while stack:
            cur = stack.pop()
            if cur == target:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(adj[cur])
        return False

    for e in candidates:
        u, v = e["from"], e["to"]
        if not reaches(v, u):
            adj[u].append(v)
            forward.append((u, v))
    return forward


def _assign_ranks_and_order(node_ids: list[str], forward_edges: list[tuple[str, str]], clusters: list[dict]) -> tuple[dict[str, int], dict[int, list[str]]]:
    preds: dict[str, list[str]] = defaultdict(list)
    succs: dict[str, list[str]] = defaultdict(list)
    indeg = {nid: 0 for nid in node_ids}
    for u, v in forward_edges:
        succs[u].append(v)
        preds[v].append(u)
        indeg[v] += 1

    rank = {nid: 0 for nid in node_ids}
    queue = [nid for nid in node_ids if indeg[nid] == 0]
    processed = []
    while queue:
        u = queue.pop(0)
        processed.append(u)
        for v in succs[u]:
            rank[v] = max(rank[v], rank[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    for nid in node_ids:
        if nid not in processed:
            processed.append(nid)

    layers: dict[int, list[str]] = defaultdict(list)
    cluster_idx = {}
    for ci, c in enumerate(clusters):
        for nid in c["nodes"]:
            cluster_idx[nid] = ci

    for nid in processed:
        layers[rank[nid]].append(nid)

    max_rank = max(layers) if layers else 0
    for r in range(max_rank + 1):
        layers[r].sort(key=lambda n: (cluster_idx.get(n, 999), node_ids.index(n)))

    for _ in range(4):
        for r in range(1, max_rank + 1):
            pos = {nid: i for i, nid in enumerate(layers[r - 1])}
            layers[r].sort(
                key=lambda nid: (
                    sum(pos[p] for p in preds[nid] if p in pos) / len([p for p in preds[nid] if p in pos])
                    if any(p in pos for p in preds[nid])
                    else float(layers[r].index(nid)),
                    cluster_idx.get(nid, 999),
                )
            )
        for r in range(max_rank - 1, -1, -1):
            pos = {nid: i for i, nid in enumerate(layers[r + 1])}
            layers[r].sort(
                key=lambda nid: (
                    sum(pos[s] for s in succs[nid] if s in pos) / len([s for s in succs[nid] if s in pos])
                    if any(s in pos for s in succs[nid])
                    else float(layers[r].index(nid)),
                    cluster_idx.get(nid, 999),
                )
            )

    return rank, dict(layers)


def _solve_layered_python(spec: dict) -> DiagramLayout:
    direction = spec["direction"]
    nodes_raw = spec["nodes"]
    clusters_raw = spec.get("clusters", [])
    edges = spec["edges"]
    node_ids = [n["id"] for n in nodes_raw]
    node_map = {n["id"]: n for n in nodes_raw}

    forward_edges = _acyclic_forward_edges(node_ids, edges)
    ranks, layers = _assign_ranks_and_order(node_ids, forward_edges, clusters_raw)
    max_rank = max(layers) if layers else 0

    measured = {nid: _measure_node_box(node_map[nid]) for nid in node_ids}
    has_edge_labels = any(e.get("label") for e in edges)
    has_feedback = any(e.get("kind") == "feedback" for e in edges)

    pad_x = 68.0
    header_h = 132.0 if spec.get("subtitle") else 104.0
    top_margin = header_h + (68.0 if clusters_raw else 30.0) + (56.0 if has_feedback and direction == "LR" else 0.0)

    rank_gap = 108.0 if (has_edge_labels and direction == "LR") else 84.0
    if direction == "TB":
        rank_gap = 92.0 if has_edge_labels else 72.0
    cross_gap = 38.0

    cluster_of = {}
    for c in clusters_raw:
        for nid in c["nodes"]:
            cluster_of[nid] = c["id"]

    boxes: dict[str, NodeBox] = {}
    if direction == "LR":
        rank_widths = {r: max((measured[nid][0] for nid in layers.get(r, [])), default=220.0) for r in range(max_rank + 1)}
        rank_x = {}
        cur_x = pad_x
        for r in range(max_rank + 1):
            rank_x[r] = cur_x
            extra_c_gap = 0.0
            if r < max_rank and clusters_raw:
                c_cur = {cluster_of.get(n) for n in layers.get(r, []) if cluster_of.get(n)}
                c_nxt = {cluster_of.get(n) for n in layers.get(r + 1, []) if cluster_of.get(n)}
                if c_cur and c_nxt and not (c_cur & c_nxt):
                    extra_c_gap = 48.0
            cur_x += rank_widths[r] + rank_gap + extra_c_gap

        col_heights = {}
        for r, nids in layers.items():
            total_h = sum(measured[n][1] for n in nids) + max(0, len(nids) - 1) * cross_gap
            for a, b in zip(nids, nids[1:]):
                if cluster_of.get(a) != cluster_of.get(b):
                    total_h += 28.0
            col_heights[r] = total_h
        max_col_h = max(col_heights.values(), default=120.0)

        for r, nids in layers.items():
            cur_y = top_margin + (max_col_h - col_heights[r]) / 2.0
            for idx, nid in enumerate(nids):
                if idx > 0 and cluster_of.get(nids[idx - 1]) != cluster_of.get(nid):
                    cur_y += 28.0
                w, h, l_lines, s_lines = measured[nid]
                x = rank_x[r] + (rank_widths[r] - w) / 2.0
                n = node_map[nid]
                boxes[nid] = NodeBox(
                    id=nid, label=n["label"], sublabel=n.get("sublabel", ""),
                    icon=n.get("icon", ""), role=n.get("role", "normal"),
                    metric=n.get("metric", ""), tag=n.get("tag", ""),
                    cluster=cluster_of.get(nid), date=n.get("date", ""),
                    x=round(x, 1), y=round(cur_y, 1), w=w, h=h,
                    rank=r, order=idx, label_lines=l_lines, sublabel_lines=s_lines,
                )
                cur_y += h + cross_gap
    else:
        rank_heights = {r: max((measured[nid][1] for nid in layers.get(r, [])), default=96.0) for r in range(max_rank + 1)}
        rank_y = {}
        cur_y = top_margin
        for r in range(max_rank + 1):
            rank_y[r] = cur_y
            extra_c_gap = 0.0
            if r < max_rank and clusters_raw:
                c_cur = {cluster_of.get(n) for n in layers.get(r, []) if cluster_of.get(n)}
                c_nxt = {cluster_of.get(n) for n in layers.get(r + 1, []) if cluster_of.get(n)}
                if c_cur and c_nxt and not (c_cur & c_nxt):
                    extra_c_gap = 50.0
            cur_y += rank_heights[r] + rank_gap + extra_c_gap

        row_widths = {}
        for r, nids in layers.items():
            total_w = sum(measured[n][0] for n in nids) + max(0, len(nids) - 1) * cross_gap
            for a, b in zip(nids, nids[1:]):
                if cluster_of.get(a) != cluster_of.get(b):
                    total_w += 32.0
            row_widths[r] = total_w
        max_row_w = max(row_widths.values(), default=240.0)

        for r, nids in layers.items():
            cur_x = pad_x + (max_row_w - row_widths[r]) / 2.0
            for idx, nid in enumerate(nids):
                if idx > 0 and cluster_of.get(nids[idx - 1]) != cluster_of.get(nid):
                    cur_x += 32.0
                w, h, l_lines, s_lines = measured[nid]
                y = rank_y[r] + (rank_heights[r] - h) / 2.0
                n = node_map[nid]
                boxes[nid] = NodeBox(
                    id=nid, label=n["label"], sublabel=n.get("sublabel", ""),
                    icon=n.get("icon", ""), role=n.get("role", "normal"),
                    metric=n.get("metric", ""), tag=n.get("tag", ""),
                    cluster=cluster_of.get(nid), date=n.get("date", ""),
                    x=round(cur_x, 1), y=round(y, 1), w=w, h=h,
                    rank=r, order=idx, label_lines=l_lines, sublabel_lines=s_lines,
                )
                cur_x += w + cross_gap

    cluster_boxes: list[ClusterBox] = []
    for idx, c in enumerate(clusters_raw):
        members = [boxes[nid] for nid in c["nodes"] if nid in boxes]
        if not members:
            continue
        cx0 = min(b.x for b in members) - 26.0
        cy0 = min(b.y for b in members) - 50.0
        cx1 = max(b.right for b in members) + 26.0
        cy1 = max(b.bottom for b in members) + 26.0
        cluster_boxes.append(
            ClusterBox(
                id=c["id"], label=c["label"], sublabel=c.get("sublabel", ""),
                x=round(cx0, 1), y=round(cy0, 1),
                w=round(cx1 - cx0, 1), h=round(cy1 - cy0, 1),
                lane_index=idx, node_ids=tuple(c["nodes"]),
            )
        )

    all_right = max([b.right for b in boxes.values()] + [c.x + c.w for c in cluster_boxes], default=900.0)
    all_bottom = max([b.bottom for b in boxes.values()] + [c.y + c.h for c in cluster_boxes], default=420.0)
    extra_right = 70.0 if (has_feedback and direction == "TB") else 0.0
    extra_bottom = 70.0 if has_feedback else 44.0
    width = max(1080.0, round(all_right + pad_x + extra_right, 1))
    height = max(500.0, round(all_bottom + extra_bottom, 1))

    return DiagramLayout(
        diagram_type=spec["diagram_type"],
        diagram_style=spec["diagram_style"],
        direction=direction,
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        width=width,
        height=height,
        nodes=boxes,
        clusters=cluster_boxes,
        edges=edges,
        content_top=header_h,
        engine_name="python-layered",
    )


def _solve_swimlane(spec: dict) -> DiagramLayout:
    direction = spec["direction"]
    nodes_raw = spec["nodes"]
    clusters_raw = list(spec.get("clusters", []))
    edges = spec["edges"]
    node_ids = [n["id"] for n in nodes_raw]
    node_map = {n["id"]: n for n in nodes_raw}

    if not clusters_raw:
        clusters_raw = [{"id": "lane-main", "label": "主业务泳道", "sublabel": "", "nodes": list(node_ids)}]
    else:
        clustered = {nid for c in clusters_raw for nid in c["nodes"]}
        unassigned = [nid for nid in node_ids if nid not in clustered]
        if unassigned:
            clusters_raw.append({"id": "lane-other", "label": "协同支持", "sublabel": "", "nodes": unassigned})

    lane_of = {}
    for li, c in enumerate(clusters_raw):
        for nid in c["nodes"]:
            lane_of[nid] = li

    forward_edges = _acyclic_forward_edges(node_ids, edges)
    ranks, _ = _assign_ranks_and_order(node_ids, forward_edges, clusters_raw)
    max_rank = max(ranks.values(), default=0)

    measured = {nid: _measure_node_box(node_map[nid], min_w=204.0, max_w=254.0) for nid in node_ids}
    cell_nodes: dict[tuple[int, int], list[str]] = defaultdict(list)
    for nid in node_ids:
        cell_nodes[(lane_of[nid], ranks[nid])].append(nid)

    header_h = 132.0 if spec.get("subtitle") else 104.0
    has_feedback = any(e.get("kind") == "feedback" for e in edges)
    outer_pad = 52.0
    lane_header_w = 172.0
    lane_gap = 14.0
    rank_gap = 92.0
    stack_gap = 22.0
    lane_pad = 28.0

    boxes: dict[str, NodeBox] = {}
    cluster_boxes: list[ClusterBox] = []

    if direction == "LR":
        rank_widths = {}
        for r in range(max_rank + 1):
            in_rank = [nid for nid in node_ids if ranks[nid] == r]
            rank_widths[r] = max((measured[n][0] for n in in_rank), default=208.0)

        rank_x = {}
        cur_x = outer_pad + lane_header_w + 36.0
        for r in range(max_rank + 1):
            rank_x[r] = cur_x
            cur_x += rank_widths[r] + rank_gap
        lane_total_w = cur_x - rank_gap + 38.0 - outer_pad

        cur_y = header_h + (66.0 if has_feedback else 26.0)
        for li, c in enumerate(clusters_raw):
            lane_cell_heights = []
            for r in range(max_rank + 1):
                members = cell_nodes[(li, r)]
                if members:
                    ch = sum(measured[m][1] for m in members) + max(0, len(members) - 1) * stack_gap
                    lane_cell_heights.append(ch)
            lane_inner_h = max(lane_cell_heights, default=96.0)
            lane_h = lane_inner_h + lane_pad * 2

            for r in range(max_rank + 1):
                members = cell_nodes[(li, r)]
                if not members:
                    continue
                total_h = sum(measured[m][1] for m in members) + max(0, len(members) - 1) * stack_gap
                sy = cur_y + (lane_h - total_h) / 2.0
                for idx, nid in enumerate(members):
                    w, h, l_lines, s_lines = measured[nid]
                    nx = rank_x[r] + (rank_widths[r] - w) / 2.0
                    n = node_map[nid]
                    boxes[nid] = NodeBox(
                        id=nid, label=n["label"], sublabel=n.get("sublabel", ""),
                        icon=n.get("icon", ""), role=n.get("role", "normal"),
                        metric=n.get("metric", ""), tag=n.get("tag", ""),
                        cluster=c["id"], date=n.get("date", ""),
                        x=round(nx, 1), y=round(sy, 1), w=w, h=h,
                        rank=r, order=idx, label_lines=l_lines, sublabel_lines=s_lines,
                        extra={"lane": li, "lane_header_w": lane_header_w},
                    )
                    sy += h + stack_gap

            cluster_boxes.append(
                ClusterBox(
                    id=c["id"], label=c["label"], sublabel=c.get("sublabel", ""),
                    x=round(outer_pad, 1), y=round(cur_y, 1),
                    w=round(lane_total_w, 1), h=round(lane_h, 1),
                    lane_index=li, node_ids=tuple(c["nodes"]),
                )
            )
            cur_y += lane_h + lane_gap

        width = max(1160.0, round(outer_pad * 2 + lane_total_w, 1))
        height = max(560.0, round(cur_y + 46.0, 1))
    else:
        lane_header_h = 56.0
        rank_heights = {}
        for r in range(max_rank + 1):
            in_rank = [nid for nid in node_ids if ranks[nid] == r]
            rank_heights[r] = max((measured[n][1] for n in in_rank), default=92.0)
        rank_y = {}
        cur_y = header_h + lane_header_h + 46.0
        for r in range(max_rank + 1):
            rank_y[r] = cur_y
            cur_y += rank_heights[r] + rank_gap
        lane_total_h = cur_y - rank_gap + 34.0 - (header_h + 24.0)

        cur_x = outer_pad
        for li, c in enumerate(clusters_raw):
            lane_cell_widths = []
            for r in range(max_rank + 1):
                members = cell_nodes[(li, r)]
                if members:
                    cw = sum(measured[m][0] for m in members) + max(0, len(members) - 1) * stack_gap
                    lane_cell_widths.append(cw)
            lane_inner_w = max(lane_cell_widths, default=212.0)
            lane_w = lane_inner_w + lane_pad * 2

            for r in range(max_rank + 1):
                members = cell_nodes[(li, r)]
                if not members:
                    continue
                total_w = sum(measured[m][0] for m in members) + max(0, len(members) - 1) * stack_gap
                sx = cur_x + (lane_w - total_w) / 2.0
                for idx, nid in enumerate(members):
                    w, h, l_lines, s_lines = measured[nid]
                    ny = rank_y[r] + (rank_heights[r] - h) / 2.0
                    n = node_map[nid]
                    boxes[nid] = NodeBox(
                        id=nid, label=n["label"], sublabel=n.get("sublabel", ""),
                        icon=n.get("icon", ""), role=n.get("role", "normal"),
                        metric=n.get("metric", ""), tag=n.get("tag", ""),
                        cluster=c["id"], date=n.get("date", ""),
                        x=round(sx, 1), y=round(ny, 1), w=w, h=h,
                        rank=r, order=idx, label_lines=l_lines, sublabel_lines=s_lines,
                        extra={"lane": li, "lane_header_h": lane_header_h},
                    )
                    sx += w + stack_gap

            cluster_boxes.append(
                ClusterBox(
                    id=c["id"], label=c["label"], sublabel=c.get("sublabel", ""),
                    x=round(cur_x, 1), y=round(header_h + 24.0, 1),
                    w=round(lane_w, 1), h=round(lane_total_h, 1),
                    lane_index=li, node_ids=tuple(c["nodes"]),
                )
            )
            cur_x += lane_w + lane_gap

        width = max(1100.0, round(cur_x + outer_pad, 1))
        height = max(580.0, round(header_h + lane_total_h + 64.0, 1))

    return DiagramLayout(
        diagram_type="swimlane",
        diagram_style=spec["diagram_style"],
        direction=direction,
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        width=width,
        height=height,
        nodes=boxes,
        clusters=cluster_boxes,
        edges=edges,
        content_top=header_h,
        engine_name="swimlane-grid",
    )


def _solve_flywheel(spec: dict) -> DiagramLayout:
    nodes_raw = spec["nodes"]
    n_count = len(nodes_raw)
    edges = list(spec["edges"])
    if not edges and n_count >= 2:
        edges = [
            {"from": nodes_raw[i]["id"], "to": nodes_raw[(i + 1) % n_count]["id"], "label": "", "kind": "primary"}
            for i in range(n_count)
        ]

    measured = {n["id"]: _measure_node_box(n, min_w=222.0, max_w=264.0) for n in nodes_raw}
    max_w = max(m[0] for m in measured.values())
    max_h = max(m[1] for m in measured.values())

    chord_needed = math.hypot(max_w * 0.88, max_h * 0.98) + 74.0
    min_r = (chord_needed * n_count) / math.tau if n_count > 1 else 220.0
    rx = max(295.0, min_r * 1.16)
    ry = max(228.0, min_r * 0.90)

    header_h = 132.0 if spec.get("subtitle") else 104.0
    width = max(1220.0, round(rx * 2 + max_w + 180.0, 1))
    height = max(780.0, round(header_h + ry * 2 + max_h + 130.0, 1))
    cx = width / 2.0
    cy = header_h + (height - header_h) / 2.0

    boxes: dict[str, NodeBox] = {}
    for i, node in enumerate(nodes_raw):
        angle = -math.pi / 2.0 + i * (math.tau / n_count)
        w, h, l_lines, s_lines = measured[node["id"]]
        nx = cx + rx * math.cos(angle) - w / 2.0
        ny = cy + ry * math.sin(angle) - h / 2.0
        boxes[node["id"]] = NodeBox(
            id=node["id"], label=node["label"], sublabel=node.get("sublabel", ""),
            icon=node.get("icon", ""), role=node.get("role", "normal"),
            metric=node.get("metric", ""), tag=node.get("tag", ""),
            cluster=node.get("cluster"), date=node.get("date", ""),
            x=round(nx, 1), y=round(ny, 1), w=w, h=h,
            rank=i, order=i, label_lines=l_lines, sublabel_lines=s_lines,
            extra={"angle": angle, "cx": cx, "cy": cy, "rx": rx, "ry": ry},
        )

    center_label = spec.get("center_label") or spec["title"]
    center_hub = {
        "cx": round(cx, 1),
        "cy": round(cy, 1),
        "r": 88.0,
        "label": center_label,
        "sublabel": f"{n_count} 阶段自增强闭环",
    }
    return DiagramLayout(
        diagram_type="flywheel",
        diagram_style=spec["diagram_style"],
        direction=spec["direction"],
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        width=width,
        height=height,
        nodes=boxes,
        clusters=[],
        edges=edges,
        center_hub=center_hub,
        content_top=header_h,
        engine_name="polar-ring",
    )


def _solve_funnel(spec: dict) -> DiagramLayout:
    nodes_raw = spec["nodes"]
    n_count = len(nodes_raw)
    edges = spec["edges"]
    header_h = 132.0 if spec.get("subtitle") else 104.0

    width = 1200.0
    funnel_center_x = 376.0
    top_w = 548.0
    bot_w = 224.0
    layer_h = 90.0
    layer_gap = 18.0
    cur_y = header_h + 36.0

    boxes: dict[str, NodeBox] = {}
    for i, node in enumerate(nodes_raw):
        t0 = i / max(1, n_count)
        t1 = (i + 1) / max(1, n_count)
        w_top = top_w - (top_w - bot_w) * t0
        w_bot = top_w - (top_w - bot_w) * t1
        _, _, l_lines, s_lines = _measure_node_box(node, min_w=w_bot, max_w=w_top)
        boxes[node["id"]] = NodeBox(
            id=node["id"],
            label=node["label"],
            sublabel=node.get("sublabel", ""),
            icon=node.get("icon", ""),
            role=node.get("role", "normal"),
            metric=node.get("metric", ""),
            tag=node.get("tag", ""),
            cluster=node.get("cluster"),
            date=node.get("date", ""),
            x=round(funnel_center_x - w_top / 2.0, 1),
            y=round(cur_y, 1),
            w=round(w_top, 1),
            h=layer_h,
            rank=i,
            order=i,
            label_lines=l_lines,
            sublabel_lines=s_lines,
            extra={
                "w_top": round(w_top, 1),
                "w_bot": round(w_bot, 1),
                "center_x": funnel_center_x,
                "panel_x": 726.0,
                "panel_w": 412.0,
                "step_index": i,
                "step_count": n_count,
            },
        )
        cur_y += layer_h + layer_gap

    height = max(580.0, round(cur_y + 46.0, 1))
    return DiagramLayout(
        diagram_type="funnel",
        diagram_style=spec["diagram_style"],
        direction="TB",
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        width=width,
        height=height,
        nodes=boxes,
        clusters=[],
        edges=edges,
        content_top=header_h,
        engine_name="funnel-taper",
    )


def _solve_timeline(spec: dict) -> DiagramLayout:
    nodes_raw = spec["nodes"]
    n_count = len(nodes_raw)
    edges = list(spec["edges"])
    if not edges and n_count >= 2:
        edges = [
            {"from": nodes_raw[i]["id"], "to": nodes_raw[i + 1]["id"], "label": "", "kind": "primary"}
            for i in range(n_count - 1)
        ]
    header_h = 132.0 if spec.get("subtitle") else 104.0
    measured = {n["id"]: _measure_node_box(n, min_w=220.0, max_w=264.0) for n in nodes_raw}
    max_h = max(m[1] for m in measured.values())
    pad_x = 68.0
    col_step = max(m[0] for m in measured.values()) * 0.74 + 58.0
    spine_y = header_h + max_h + 98.0

    boxes: dict[str, NodeBox] = {}
    cur_x = pad_x
    for i, node in enumerate(nodes_raw):
        w, h, l_lines, s_lines = measured[node["id"]]
        above = i % 2 == 0
        ny = (spine_y - 56.0 - h) if above else (spine_y + 56.0)
        boxes[node["id"]] = NodeBox(
            id=node["id"], label=node["label"], sublabel=node.get("sublabel", ""),
            icon=node.get("icon", ""), role=node.get("role", "normal"),
            metric=node.get("metric", ""), tag=node.get("tag", ""),
            cluster=node.get("cluster"), date=node.get("date", ""),
            x=round(cur_x, 1), y=round(ny, 1), w=w, h=h,
            rank=i, order=i, label_lines=l_lines, sublabel_lines=s_lines,
            extra={"above": above, "spine_y": spine_y, "dot_x": round(cur_x + w / 2.0, 1)},
        )
        cur_x += col_step

    width = max(1120.0, round(max(b.right for b in boxes.values()) + pad_x, 1))
    height = max(580.0, round(spine_y + max_h + 112.0, 1))
    spine = {"x1": pad_x + 40.0, "y1": spine_y, "x2": width - pad_x - 40.0, "y2": spine_y}
    return DiagramLayout(
        diagram_type="timeline",
        diagram_style=spec["diagram_style"],
        direction="LR",
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        width=width,
        height=height,
        nodes=boxes,
        clusters=[],
        edges=edges,
        spine=spine,
        content_top=header_h,
        engine_name="timeline-spine",
    )


def _solve_hub_spoke(spec: dict) -> DiagramLayout:
    nodes_raw = spec["nodes"]
    edges = spec["edges"]
    header_h = 132.0 if spec.get("subtitle") else 104.0

    deg = defaultdict(int)
    for e in edges:
        deg[e["from"]] += 1
        deg[e["to"]] += 1

    hub_node = next(
        (n for n in nodes_raw if n.get("role") in ("primary", "start")),
        max(nodes_raw, key=lambda n: deg[n["id"]]),
    )
    spokes = [n for n in nodes_raw if n["id"] != hub_node["id"]]

    hub_m = _measure_node_box(hub_node, min_w=244.0, max_w=286.0)
    spoke_m = {n["id"]: _measure_node_box(n, min_w=204.0, max_w=248.0) for n in spokes}

    max_sw = max((m[0] for m in spoke_m.values()), default=220.0)
    max_sh = max((m[1] for m in spoke_m.values()), default=96.0)
    n_spokes = len(spokes)
    chord = math.hypot(max_sw * 0.88, max_sh * 0.96) + 56.0
    min_r = (chord * n_spokes) / math.tau if n_spokes > 1 else 260.0
    rx = max(320.0, min_r * 1.14)
    ry = max(236.0, min_r * 0.90)

    width = max(1220.0, round(rx * 2 + max_sw + 180.0, 1))
    height = max(780.0, round(header_h + ry * 2 + max_sh + 130.0, 1))
    cx = width / 2.0
    cy = header_h + (height - header_h) / 2.0

    boxes: dict[str, NodeBox] = {}
    hw, hh, hl, hsl = hub_m
    boxes[hub_node["id"]] = NodeBox(
        id=hub_node["id"], label=hub_node["label"], sublabel=hub_node.get("sublabel", ""),
        icon=hub_node.get("icon", ""), role="primary",
        metric=hub_node.get("metric", ""), tag=hub_node.get("tag", ""),
        cluster=hub_node.get("cluster"), date=hub_node.get("date", ""),
        x=round(cx - hw / 2.0, 1), y=round(cy - hh / 2.0, 1), w=hw, h=hh,
        rank=0, order=0, label_lines=hl, sublabel_lines=hsl,
        extra={"is_hub": True},
    )

    for i, node in enumerate(spokes):
        angle = -math.pi / 2.0 + i * (math.tau / max(1, n_spokes))
        w, h, ll, sl = spoke_m[node["id"]]
        sx = cx + rx * math.cos(angle) - w / 2.0
        sy = cy + ry * math.sin(angle) - h / 2.0
        boxes[node["id"]] = NodeBox(
            id=node["id"], label=node["label"], sublabel=node.get("sublabel", ""),
            icon=node.get("icon", ""), role=node.get("role", "normal"),
            metric=node.get("metric", ""), tag=node.get("tag", ""),
            cluster=node.get("cluster"), date=node.get("date", ""),
            x=round(sx, 1), y=round(sy, 1), w=w, h=h,
            rank=1, order=i, label_lines=ll, sublabel_lines=sl,
            extra={"angle": angle},
        )

    return DiagramLayout(
        diagram_type="hub-spoke",
        diagram_style=spec["diagram_style"],
        direction=spec["direction"],
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        width=width,
        height=height,
        nodes=boxes,
        clusters=[],
        edges=edges,
        content_top=header_h,
        engine_name="radial-hub",
    )


def solve_diagram(spec: dict) -> DiagramLayout:
    """Solve node positions and routes using ELK.js (for layered/DAG) or specialized geometric solvers."""
    dtype = spec["diagram_type"]
    if dtype in ("layered-arch", "dag-flow"):
        elk_layout = _solve_with_elk(spec)
        if elk_layout is not None:
            return elk_layout
        return _solve_layered_python(spec)
    if dtype == "swimlane":
        return _solve_swimlane(spec)
    if dtype == "flywheel":
        return _solve_flywheel(spec)
    if dtype == "funnel":
        return _solve_funnel(spec)
    if dtype == "timeline":
        return _solve_timeline(spec)
    if dtype == "hub-spoke":
        return _solve_hub_spoke(spec)
    raise ValueError(f"Unsupported diagram_type: {dtype}")
