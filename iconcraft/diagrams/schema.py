"""Declarative DiagramSpec v2 schema supporting xyflow-modern, d2-executive, and excalidraw-sketch aesthetics."""
import re

from ..schema import OPTIONS

DIAGRAM_TYPES = (
    "layered-arch",
    "swimlane",
    "dag-flow",
    "flywheel",
    "funnel",
    "timeline",
    "hub-spoke",
    "sequence",
)
DIAGRAM_STYLES = ("xyflow-modern", "d2-executive", "excalidraw-sketch")
DIRECTIONS = ("LR", "TB")
NODE_ROLES = ("start", "primary", "normal", "decision", "end")
NODE_SHAPES = (
    "auto",
    "capsule",
    "gradient-hero",
    "split-band",
    "layered-stack",
    "diamond-gate",
    "editorial-note",
    "metric-kpi",
    "glass-tile",
    "actor",
)
EDGE_KINDS = ("primary", "normal", "feedback", "dashed", "sync", "async", "self")

_STYLES = set(OPTIONS["style"].split())
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_TOP_KEYS = {
    "schema_version", "title", "subtitle", "style", "palette", "brand",
    "diagram_type", "diagram_style", "direction", "clusters", "nodes", "edges",
    "center_label", "messages", "fragments", "autonumber",
}
_CLUSTER_KEYS = {"id", "label", "sublabel", "nodes"}
_NODE_KEYS = {"id", "label", "sublabel", "icon", "role", "shape", "metric", "tag", "cluster", "date"}
_EDGE_KEYS = {"from", "to", "label", "kind"}
_MSG_KEYS = {"from", "to", "label", "kind", "activate_from", "activate_to", "deactivate_from", "deactivate_to", "note", "note_target", "step"}
_FRAG_KEYS = {"kind", "label", "start_step", "end_step", "else_step", "else_label"}


def normalize_diagram_spec(spec: dict) -> dict:
    """Validate and normalize a declarative DiagramSpec v2 dictionary."""
    if not isinstance(spec, dict) or type(spec.get("schema_version")) is not int:
        raise ValueError("schema_version")
    if spec["schema_version"] != 2:
        raise ValueError("Unsupported diagram schema_version; expected 2")
    extra_keys = set(spec) - _TOP_KEYS
    if extra_keys:
        raise ValueError(f"Unknown DiagramSpec fields: {sorted(extra_keys)}")

    data = dict(spec)
    title = data.get("title", "")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title")
    data["title"] = title.strip()

    subtitle = data.setdefault("subtitle", "")
    if not isinstance(subtitle, str):
        raise ValueError("subtitle")

    style = data.setdefault("style", "apple-minimal")
    if style not in _STYLES:
        raise ValueError(f"Invalid style: {style}")

    palette = data.setdefault("palette", "auto")
    if not isinstance(palette, str) or not palette.strip():
        raise ValueError("palette")

    brand = data.get("brand")
    if brand is not None:
        if not isinstance(brand, str) or not _HEX_RE.fullmatch(brand.strip()):
            raise ValueError("brand")
        data["brand"] = brand.strip().upper()
    elif _HEX_RE.fullmatch(palette.strip()):
        data["brand"] = palette.strip().upper()

    diagram_type = data.setdefault("diagram_type", "layered-arch")
    from .registry import (
        registered_diagram_styles,
        registered_diagram_types,
        registered_node_shapes,
    )
    allowed_types = registered_diagram_types()
    if diagram_type not in allowed_types:
        raise ValueError(f"Invalid diagram_type: {diagram_type}")

    diagram_style = data.setdefault("diagram_style", "xyflow-modern")
    allowed_styles = registered_diagram_styles()
    if diagram_style not in allowed_styles:
        raise ValueError(f"Invalid diagram_style: {diagram_style}")

    direction = data.setdefault("direction", "LR")
    if direction not in DIRECTIONS:
        raise ValueError(f"Invalid direction: {direction}")

    center_label = data.get("center_label")
    if center_label is not None and not isinstance(center_label, str):
        raise ValueError("center_label")

    autonumber = data.setdefault("autonumber", diagram_type == "sequence")
    if not isinstance(autonumber, bool):
        raise ValueError("autonumber must be a boolean")

    raw_nodes = data.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValueError("nodes must be a non-empty list")

    nodes = []
    node_ids: set[str] = set()
    allowed_shapes = registered_node_shapes()
    for raw_node in raw_nodes:
        if not isinstance(raw_node, dict) or (set(raw_node) - _NODE_KEYS):
            raise ValueError("Invalid node fields")
        nid = raw_node.get("id")
        label = raw_node.get("label")
        if not isinstance(nid, str) or not nid.strip() or nid in node_ids:
            raise ValueError(f"Invalid or duplicate node id: {nid!r}")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"Node {nid} requires a non-empty label")
        node_ids.add(nid)
        node = dict(raw_node)
        node.setdefault("sublabel", "")
        node.setdefault("metric", "")
        node.setdefault("tag", "")
        node.setdefault("icon", "")
        node.setdefault("date", "")
        role = node.setdefault("role", "normal")
        if role not in NODE_ROLES:
            raise ValueError(f"Invalid node role: {role}")
        shape = node.setdefault("shape", "auto")
        if shape not in allowed_shapes:
            raise ValueError(f"Invalid node shape: {shape}")
        for key in ("sublabel", "metric", "tag", "icon", "date"):
            if not isinstance(node[key], str):
                raise ValueError(f"Node {nid} field {key} must be a string")
        if "cluster" in node and node["cluster"] is not None and not isinstance(node["cluster"], str):
            raise ValueError(f"Node {nid} cluster must be a string")
        nodes.append(node)
    data["nodes"] = nodes

    raw_clusters = data.setdefault("clusters", [])
    if not isinstance(raw_clusters, list):
        raise ValueError("clusters must be a list")
    clusters = []
    cluster_ids: set[str] = set()
    assigned_node_to_cluster: dict[str, str] = {}
    for raw_cluster in raw_clusters:
        if not isinstance(raw_cluster, dict) or (set(raw_cluster) - _CLUSTER_KEYS):
            raise ValueError("Invalid cluster fields")
        cid = raw_cluster.get("id")
        clabel = raw_cluster.get("label")
        cnodes = raw_cluster.get("nodes", [])
        if not isinstance(cid, str) or not cid.strip() or cid in cluster_ids:
            raise ValueError(f"Invalid or duplicate cluster id: {cid!r}")
        if not isinstance(clabel, str) or not clabel.strip():
            raise ValueError(f"Cluster {cid} requires a label")
        if not isinstance(cnodes, list) or not all(isinstance(n, str) for n in cnodes):
            raise ValueError(f"Cluster {cid} nodes must be string ids")
        for member in cnodes:
            if member not in node_ids:
                raise ValueError(f"Cluster {cid} references unknown node {member}")
            if member in assigned_node_to_cluster:
                raise ValueError(f"Node {member} belongs to multiple clusters")
            assigned_node_to_cluster[member] = cid
        cluster_ids.add(cid)
        c_dict = dict(raw_cluster)
        c_dict.setdefault("sublabel", "")
        c_dict["nodes"] = list(cnodes)
        clusters.append(c_dict)

    cluster_map = {c["id"]: c for c in clusters}
    for node in nodes:
        cid = node.get("cluster")
        if cid:
            if cid not in cluster_map:
                new_c = {"id": cid, "label": cid, "sublabel": "", "nodes": [node["id"]]}
                clusters.append(new_c)
                cluster_map[cid] = new_c
                assigned_node_to_cluster[node["id"]] = cid
            elif node["id"] not in cluster_map[cid]["nodes"]:
                if node["id"] in assigned_node_to_cluster:
                    raise ValueError(f"Node {node['id']} belongs to multiple clusters")
                cluster_map[cid]["nodes"].append(node["id"])
                assigned_node_to_cluster[node["id"]] = cid
        elif node["id"] in assigned_node_to_cluster:
            node["cluster"] = assigned_node_to_cluster[node["id"]]
    data["clusters"] = clusters

    raw_edges = data.setdefault("edges", [])
    if not isinstance(raw_edges, list):
        raise ValueError("edges must be a list")
    edges = []
    for raw_edge in raw_edges:
        if not isinstance(raw_edge, dict) or (set(raw_edge) - _EDGE_KEYS):
            raise ValueError("Invalid edge fields")
        src, dst = raw_edge.get("from"), raw_edge.get("to")
        if src not in node_ids or dst not in node_ids:
            raise ValueError(f"Edge references unknown node: {src!r} -> {dst!r}")
        if src == dst and diagram_type != "sequence":
            raise ValueError(f"Self-loop edge not supported on {src!r}")
        edge = dict(raw_edge)
        edge.setdefault("label", "")
        kind = edge.setdefault("kind", "normal")
        if kind not in EDGE_KINDS:
            raise ValueError(f"Invalid edge kind: {kind}")
        if not isinstance(edge["label"], str):
            raise ValueError("Edge label must be a string")
        edges.append(edge)
    data["edges"] = edges

    raw_msgs = data.setdefault("messages", [])
    if not isinstance(raw_msgs, list):
        raise ValueError("messages must be a list")
    messages = []
    for idx, raw_msg in enumerate(raw_msgs):
        if not isinstance(raw_msg, dict) or (set(raw_msg) - _MSG_KEYS):
            raise ValueError("Invalid message fields")
        src, dst = raw_msg.get("from"), raw_msg.get("to")
        if src not in node_ids or dst not in node_ids:
            raise ValueError(f"Message references unknown participant: {src!r} -> {dst!r}")
        msg = dict(raw_msg)
        msg.setdefault("label", "")
        msg.setdefault("kind", "self" if src == dst else "sync")
        msg.setdefault("step", idx + 1)
        messages.append(msg)
    data["messages"] = messages

    raw_frags = data.setdefault("fragments", [])
    if not isinstance(raw_frags, list):
        raise ValueError("fragments must be a list")
    fragments = []
    for raw_frag in raw_frags:
        if not isinstance(raw_frag, dict) or (set(raw_frag) - _FRAG_KEYS):
            raise ValueError("Invalid fragment fields")
        fragments.append(dict(raw_frag))
    data["fragments"] = fragments
    return data
