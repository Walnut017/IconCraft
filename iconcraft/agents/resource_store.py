"""Pure-stdlib MCP 2025-06-18 ResourceLink store, pagination, field mask, circuit breaker & steering errors."""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
import hashlib
import json
import re
from typing import Any, Sequence

MAX_SUMMARY_CHARS = 6000  # ~1,500 tokens hard cap for default summary/index responses
_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _safe_slug(val: str, fallback: str = "item") -> str:
    s = _SLUG_RE.sub("-", str(val or "").strip()).strip("-").lower()
    return s[:36] or fallback


@dataclass
class StoredResource:
    handle: str
    uri: str
    name: str
    mime_type: str
    text: str
    bytes: int
    meta: dict[str, Any] = field(default_factory=dict)
    obj: Any = None


class ResourceStore:
    """Bounded LRU server-side handle store enabling zero-loss out-of-band MCP hydration."""

    def __init__(self, max_entries: int = 128) -> None:
        self._max_entries = max(16, int(max_entries))
        self._by_handle: OrderedDict[str, StoredResource] = OrderedDict()
        self._by_uri: dict[str, str] = {}

    def put(
        self,
        namespace: str,
        label: str,
        text: str,
        *,
        mime_type: str = "application/json",
        name: str = "",
        meta: dict[str, Any] | None = None,
        obj: Any = None,
    ) -> StoredResource:
        ns = _safe_slug(namespace, "res")
        slug = _safe_slug(label, "item")
        raw = text.encode("utf8")
        digest = hashlib.sha256(raw).hexdigest()[:8]
        handle = f"ic-{ns}:{slug}:{digest}"
        uri = f"iconcraft://store/{ns}/{slug}/{digest}"

        if handle in self._by_handle:
            existing = self._by_handle.pop(handle)
            if obj is not None:
                existing.obj = obj
            self._by_handle[handle] = existing
            return existing

        res = StoredResource(
            handle=handle,
            uri=uri,
            name=name or f"{ns}/{slug}",
            mime_type=mime_type,
            text=text,
            bytes=len(raw),
            meta=dict(meta or {}),
            obj=obj,
        )
        self._by_handle[handle] = res
        self._by_uri[uri] = handle
        while len(self._by_handle) > self._max_entries:
            old_h, old_res = self._by_handle.popitem(last=False)
            self._by_uri.pop(old_res.uri, None)
        return res

    def get_by_handle(self, handle: str) -> StoredResource | None:
        res = self._by_handle.get(str(handle or "").strip())
        if res is not None:
            self._by_handle.move_to_end(res.handle)
        return res

    def get_by_uri(self, uri: str) -> StoredResource | None:
        h = self._by_uri.get(str(uri or "").strip())
        return self.get_by_handle(h) if h else None

    def list_uris(self) -> list[str]:
        return list(self._by_uri.keys())

    def clear(self) -> None:
        self._by_handle.clear()
        self._by_uri.clear()


_GLOBAL_STORE = ResourceStore()


def get_resource_store() -> ResourceStore:
    return _GLOBAL_STORE


def make_resource_link(res: StoredResource, description: str = "") -> dict[str, Any]:
    """Build a standard MCP 2025-06-18 resource_link content block."""
    link: dict[str, Any] = {
        "type": "resource_link",
        "uri": res.uri,
        "name": res.name,
        "mimeType": res.mime_type,
    }
    if description:
        link["description"] = description
    return link


def paginate_items(items: Sequence[Any], *, offset: int = 0, limit: int = 20) -> tuple[list[Any], dict[str, Any]]:
    """Slice a sequence deterministically returning (page_items, pagination_meta)."""
    total = len(items)
    off = max(0, int(offset or 0))
    lim = max(1, min(200, int(limit or 20)))
    sliced = list(items[off : off + lim])
    has_next = (off + lim) < total
    return sliced, {
        "total_count": total,
        "offset": off,
        "limit": lim,
        "returned": len(sliced),
        "has_next": has_next,
        "next_offset": (off + lim) if has_next else None,
    }


def apply_field_mask(items: Sequence[Any], fields: Sequence[str] | None) -> list[Any]:
    """Project only requested keys from dict items when a field mask is supplied."""
    if not fields:
        return list(items)
    keep = {str(f).strip() for f in fields if str(f).strip()}
    if not keep:
        return list(items)
    out: list[Any] = []
    for it in items:
        if isinstance(it, dict):
            out.append({k: v for k, v in it.items() if k in keep})
        else:
            out.append(it)
    return out


def _shrink_value(val: Any) -> Any:
    if isinstance(val, str) and len(val) > 220:
        return val[:200] + f"... [+{len(val) - 200} chars]"
    if isinstance(val, list):
        return [_shrink_value(x) for x in val[:3]]
    if isinstance(val, dict):
        items = list(val.items())
        out = {k: _shrink_value(v) for k, v in items[:6]}
        if len(items) > 6:
            out["_omitted_keys"] = len(items) - 6
        return out
    return val


def apply_circuit_breaker(
    tool_name: str,
    payload: dict[str, Any],
    *,
    detail: str = "summary",
    store: ResourceStore | None = None,
    max_chars: int = MAX_SUMMARY_CHARS,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Guard against accidental context-window bombs in non-full modes with zero data loss."""
    if str(detail or "summary").lower() == "full":
        return payload, []
    encoded = json.dumps(payload, ensure_ascii=False)
    if len(encoded) <= max_chars:
        return payload, []

    st = store or get_resource_store()
    res = st.put(
        "overflow",
        tool_name.replace("iconcraft_", ""),
        json.dumps(payload, ensure_ascii=False, indent=2),
        mime_type="application/json",
        name=f"{tool_name} (full payload)",
    )
    compact: dict[str, Any] = {
        "truncated": True,
        "tool": tool_name,
        "full_bytes": res.bytes,
        "resource_handle": res.handle,
        "resource_uri": res.uri,
        "hint": (
            f"Full response ({res.bytes} bytes) exceeded summary budget ({max_chars} chars). "
            "Read resource_uri via resources/read, pass detail='full', or paginate with offset/limit."
        ),
    }
    list_counts: dict[str, int] = {}
    for k, v in payload.items():
        if isinstance(v, list):
            list_counts[k] = len(v)
            compact[k] = [_shrink_value(x) for x in v[:3]]
        elif isinstance(v, (bool, int, float)) or v is None:
            compact[k] = v
        elif isinstance(v, str) and len(v) <= 220:
            compact[k] = v
        elif isinstance(v, dict):
            compact[k] = _shrink_value(v)
    if list_counts:
        compact["total_counts"] = list_counts
    return compact, [make_resource_link(res, f"Full lossless JSON for {tool_name}")]


def build_steering_error(tool_name: str, exc: Exception) -> dict[str, Any]:
    """Return an actionable self-correcting error payload guiding any LLM to recover in 1 turn."""
    msg = str(exc)
    low = msg.lower()
    hint = "Verify parameters via iconcraft_doctor or iconcraft_list(detail='index')."
    examples: list[str] = []

    if "theme" in low:
        hint = "Use one of the 10 calibrated theme IDs or pass brand='#RRGGBB' to derive one."
        examples = ["apple-minimal", "linear-dark", "consulting-pro", "weibei-ink", "gov-redhead"]
    elif "archetype" in low:
        hint = "Call iconcraft_list(kind='archetypes') to inspect all 14 orthogonal scene archetypes."
        examples = ["hero-cover", "executive-kpi", "bento-asymmetric", "gov-redhead-official", "social-card-cover"]
    elif "art_direction" in low or "art direction" in low:
        hint = "Call iconcraft_list(kind='art_directions') to list all 8 Art Direction recipes."
        examples = ["consulting-boardroom", "linear-dark-tech", "weibei-guofeng", "gov-redhead-gb9704", "xiaohongshu-editorial"]
    elif "not found" in low or "unknown" in low:
        hint = "Call iconcraft_search(query=..., limit=5) to discover exact asset IDs instead of guessing."
        examples = ["lucide/cpu", "seal/zhuwen", "frame/corner-huiwen", "texture/xuan-speckle"]
    elif "brand" in low:
        hint = "Pass a hex color '#006B54', a BrandKit/DTCG JSON path, or run `iconcraft brand init`."
        examples = ["#006B54", "#1E3A8A"]
    elif tool_name in ("iconcraft_plan", "iconcraft_compose", "iconcraft_refine"):
        hint = "Follow the 3-step golden workflow: iconcraft_plan -> iconcraft_compose(ir_handle=...) -> iconcraft_refine(ir_handle=...)."

    return {
        "error": type(exc).__name__,
        "tool": tool_name,
        "message": msg,
        "hint": hint,
        "valid_examples": examples,
    }


__all__ = [
    "MAX_SUMMARY_CHARS",
    "ResourceStore",
    "StoredResource",
    "apply_circuit_breaker",
    "apply_field_mask",
    "build_steering_error",
    "get_resource_store",
    "make_resource_link",
    "paginate_items",
]
