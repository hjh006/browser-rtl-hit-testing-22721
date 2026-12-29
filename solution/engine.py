#!/usr/bin/env python3
"""Reference browser-engine RTL hit-testing module (Order #22721 / Bid #93461).

Implements deterministic hit testing with:
- RTL horizontal scroll mapping (CSSOM negative scroll_left in [-max_scroll, 0])
  and direction-aware vertical/horizontal scrollbar gutters.
- Nested overflow/overflow_x/overflow_y clipping in ancestor local coordinates
  and CSS 2.1 / CSS Transforms Level 1 containing-block resolution.
- 2D affine CSS transform composition, transform_origin handling, exact matrix
  inversion, and singular (det == 0) matrix rejection.
- CSS 2.1 Appendix E stacking context paint order, reverse paint-order hit
  testing, and pointer_events / visibility descendant recovery.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EPS = 1e-9
SINGULAR_EPS = 1e-12
Affine2D = Tuple[float, float, float, float, float, float]
IDENTITY_MATRIX: Affine2D = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
CLIP_OVERFLOWS = frozenset({"hidden", "scroll", "auto", "clip"})
SCROLL_OVERFLOWS = frozenset({"hidden", "scroll", "auto"})


class HitTestError(ValueError):
    """Raised when an input layout payload or transform definition is malformed."""


@dataclass
class ElementNode:
    """Normalized DOM layout box node with resolved hit-testing geometry."""

    id: str
    x: float
    y: float
    width: float
    height: float
    direction: Optional[str] = None
    overflow: str = "visible"
    overflow_x: Optional[str] = None
    overflow_y: Optional[str] = None
    scroll_width: Optional[float] = None
    scroll_height: Optional[float] = None
    scroll_left: float = 0.0
    scroll_top: float = 0.0
    scrollbar_width: float = 0.0
    scrollbar_height: float = 0.0
    position: str = "static"
    z_index: Optional[int] = None
    opacity: float = 1.0
    isolation: str = "auto"
    transform: List[Dict[str, Any]] = field(default_factory=list)
    transform_origin: Optional[Tuple[float, float]] = None
    pointer_events: Optional[str] = None
    visibility: Optional[str] = None
    display: str = "block"
    children: List[ElementNode] = field(default_factory=list)

    # Resolved runtime properties (computed in resolve_tree)
    dom_order: int = 0
    is_root: bool = False
    effective_direction: str = "ltr"
    effective_visibility: str = "visible"
    effective_pointer_events: str = "auto"
    clips_x: bool = False
    clips_y: bool = False
    client_x0: float = 0.0
    client_x1: float = 0.0
    client_y0: float = 0.0
    client_y1: float = 0.0
    scroll_origin_x: float = 0.0
    scroll_origin_y: float = 0.0
    inv_matrix: Optional[Affine2D] = IDENTITY_MATRIX
    cb_chain: List[ElementNode] = field(default_factory=list)


def _round4(value: float) -> float:
    rounded = round(float(value), 4)
    return 0.0 if rounded == 0.0 else rounded


def _in_interval(value: float, lo: float, hi: float) -> bool:
    if (hi - lo) <= EPS:
        return False
    return (lo - EPS) <= value < (hi - EPS)


def _in_rect(x: float, y: float, x0: float, y0: float, x1: float, y1: float) -> bool:
    return _in_interval(x, x0, x1) and _in_interval(y, y0, y1)


def _sin_cos_deg(deg: float) -> Tuple[float, float]:
    rem = deg % 360.0
    if rem == 0.0:
        return 0.0, 1.0
    if rem == 90.0:
        return 1.0, 0.0
    if rem == 180.0:
        return 0.0, -1.0
    if rem == 270.0:
        return -1.0, 0.0
    rad = math.radians(deg)
    return math.sin(rad), math.cos(rad)


def mat_mul(m1: Affine2D, m2: Affine2D) -> Affine2D:
    """Multiply two 2D affine matrices [a, b, c, d, e, f]."""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def mat_invert(m: Affine2D) -> Optional[Affine2D]:
    """Invert a 2D affine matrix, returning None if singular or non-finite."""
    a, b, c, d, e, f = m
    if not all(math.isfinite(v) for v in m):
        return None
    det = a * d - b * c
    if not math.isfinite(det) or abs(det) <= SINGULAR_EPS:
        return None
    inv_det = 1.0 / det
    return (
        d * inv_det,
        -b * inv_det,
        -c * inv_det,
        a * inv_det,
        (c * f - d * e) * inv_det,
        (b * e - a * f) * inv_det,
    )


def mat_apply(m: Affine2D, x: float, y: float) -> Tuple[float, float]:
    """Apply 2D affine matrix m to point (x, y)."""
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def build_transform_matrix(ops: List[Dict[str, Any]]) -> Optional[Affine2D]:
    """Compose a CSS transform list left-to-right as M = M_1 * M_2 * ... * M_k."""
    cur = IDENTITY_MATRIX
    for op in ops:
        kind = str(op.get("type", "")).lower()
        if kind == "translate":
            tx = float(op.get("tx", 0.0))
            ty = float(op.get("ty", 0.0))
            step: Affine2D = (1.0, 0.0, 0.0, 1.0, tx, ty)
        elif kind == "scale":
            sx = float(op.get("sx", 1.0))
            sy = float(op.get("sy", sx))
            step = (sx, 0.0, 0.0, sy, 0.0, 0.0)
        elif kind == "rotate":
            s, c = _sin_cos_deg(float(op.get("deg", 0.0)))
            step = (c, s, -s, c, 0.0, 0.0)
        elif kind == "skew":
            sin_ax, cos_ax = _sin_cos_deg(float(op.get("ax", 0.0)))
            sin_ay, cos_ay = _sin_cos_deg(float(op.get("ay", 0.0)))
            if abs(cos_ax) <= SINGULAR_EPS or abs(cos_ay) <= SINGULAR_EPS:
                return None
            step = (1.0, sin_ay / cos_ay, sin_ax / cos_ax, 1.0, 0.0, 0.0)
        elif kind == "matrix":
            vals = op.get("values")
            if not isinstance(vals, (list, tuple)) or len(vals) != 6:
                raise HitTestError("matrix transform requires 6-element 'values'")
            step = (
                float(vals[0]),
                float(vals[1]),
                float(vals[2]),
                float(vals[3]),
                float(vals[4]),
                float(vals[5]),
            )
        else:
            raise HitTestError(f"Unsupported transform type: {kind!r}")
        cur = mat_mul(cur, step)
    return cur


def build_local_to_parent_matrix(node: ElementNode) -> Optional[Affine2D]:
    """Build local-box to containing-block content-space affine matrix."""
    t_pos: Affine2D = (1.0, 0.0, 0.0, 1.0, node.x, node.y)
    if not node.transform:
        return t_pos
    m_t = build_transform_matrix(node.transform)
    if m_t is None:
        return None
    if node.transform_origin is not None:
        ox, oy = node.transform_origin
    else:
        ox, oy = node.width / 2.0, node.height / 2.0
    t_to_origin: Affine2D = (1.0, 0.0, 0.0, 1.0, ox, oy)
    t_from_origin: Affine2D = (1.0, 0.0, 0.0, 1.0, -ox, -oy)
    return mat_mul(t_pos, mat_mul(t_to_origin, mat_mul(m_t, t_from_origin)))


def parse_node(raw: Dict[str, Any]) -> ElementNode:
    """Parse a raw JSON element dictionary into an ElementNode tree."""
    origin_raw = raw.get("transform_origin")
    origin: Optional[Tuple[float, float]] = None
    if isinstance(origin_raw, (list, tuple)) and len(origin_raw) == 2:
        origin = (float(origin_raw[0]), float(origin_raw[1]))

    z_raw = raw.get("z_index")
    z_val = None if z_raw is None else int(z_raw)

    sw_raw = raw.get("scroll_width")
    sh_raw = raw.get("scroll_height")
    transforms = raw.get("transform") or []

    return ElementNode(
        id=str(raw["id"]),
        x=float(raw.get("x", 0.0)),
        y=float(raw.get("y", 0.0)),
        width=float(raw.get("width", 0.0)),
        height=float(raw.get("height", 0.0)),
        direction=None if raw.get("direction") is None else str(raw["direction"]).lower(),
        overflow=str(raw.get("overflow", "visible")).lower(),
        overflow_x=None if raw.get("overflow_x") is None else str(raw["overflow_x"]).lower(),
        overflow_y=None if raw.get("overflow_y") is None else str(raw["overflow_y"]).lower(),
        scroll_width=None if sw_raw is None else float(sw_raw),
        scroll_height=None if sh_raw is None else float(sh_raw),
        scroll_left=float(raw.get("scroll_left", 0.0)),
        scroll_top=float(raw.get("scroll_top", 0.0)),
        scrollbar_width=float(raw.get("scrollbar_width", 0.0)),
        scrollbar_height=float(raw.get("scrollbar_height", 0.0)),
        position=str(raw.get("position", "static")).lower(),
        z_index=z_val,
        opacity=float(raw.get("opacity", 1.0)),
        isolation=str(raw.get("isolation", "auto")).lower(),
        transform=[dict(t) for t in transforms],
        transform_origin=origin,
        pointer_events=None if raw.get("pointer_events") is None else str(raw["pointer_events"]).lower(),
        visibility=None if raw.get("visibility") is None else str(raw["visibility"]).lower(),
        display=str(raw.get("display", "block")).lower(),
        children=[parse_node(c) for c in (raw.get("children") or [])],
    )


def _resolve_scroll_and_client(node: ElementNode) -> None:
    """Resolve client clip bounds, scrollbar gutters, and LTR/RTL scroll origins."""
    eff_ox = node.overflow_x if node.overflow_x is not None else node.overflow
    eff_oy = node.overflow_y if node.overflow_y is not None else node.overflow

    node.clips_x = eff_ox in CLIP_OVERFLOWS
    node.clips_y = eff_oy in CLIP_OVERFLOWS
    scrolls_x = eff_ox in SCROLL_OVERFLOWS
    scrolls_y = eff_oy in SCROLL_OVERFLOWS

    sb_w = min(max(0.0, node.width), max(0.0, node.scrollbar_width))
    sb_h = min(max(0.0, node.height), max(0.0, node.scrollbar_height))

    if node.effective_direction == "rtl":
        node.client_x0 = sb_w
        node.client_x1 = node.width
    else:
        node.client_x0 = 0.0
        node.client_x1 = node.width - sb_w

    node.client_y0 = 0.0
    node.client_y1 = node.height - sb_h

    client_w = max(0.0, node.client_x1 - node.client_x0)
    client_h = max(0.0, node.client_y1 - node.client_y0)

    if scrolls_x:
        eff_sw = max(client_w, node.scroll_width if node.scroll_width is not None else client_w)
        max_scroll_x = max(0.0, eff_sw - client_w)
        if node.effective_direction == "rtl":
            clamped_sl = min(0.0, max(-max_scroll_x, node.scroll_left))
            node.scroll_origin_x = max_scroll_x + clamped_sl
        else:
            clamped_sl = max(0.0, min(max_scroll_x, node.scroll_left))
            node.scroll_origin_x = clamped_sl
    else:
        node.scroll_origin_x = 0.0

    if scrolls_y:
        eff_sh = max(client_h, node.scroll_height if node.scroll_height is not None else client_h)
        max_scroll_y = max(0.0, eff_sh - client_h)
        clamped_st = max(0.0, min(max_scroll_y, node.scroll_top))
        node.scroll_origin_y = clamped_st
    else:
        node.scroll_origin_y = 0.0


def resolve_tree(root: ElementNode) -> None:
    """Resolve inherited properties, containing-block chains, clips, scrolls, and inverses."""
    counter = [0]

    def _walk(
        node: ElementNode,
        is_root: bool,
        dom_parent: Optional[ElementNode],
        nearest_pos_or_tf: Optional[ElementNode],
        nearest_tf: Optional[ElementNode],
        parent_dir: str,
        parent_vis: str,
        parent_pe: str,
    ) -> None:
        if node.display == "none":
            return
        node.dom_order = counter[0]
        counter[0] += 1
        node.is_root = is_root

        node.effective_direction = node.direction if node.direction is not None else parent_dir
        node.effective_visibility = node.visibility if node.visibility is not None else parent_vis
        node.effective_pointer_events = node.pointer_events if node.pointer_events is not None else parent_pe

        _resolve_scroll_and_client(node)

        fwd = build_local_to_parent_matrix(node)
        node.inv_matrix = None if fwd is None else mat_invert(fwd)

        if is_root:
            cb: Optional[ElementNode] = None
        elif node.position == "fixed":
            cb = nearest_tf
        elif node.position == "absolute":
            cb = nearest_pos_or_tf if nearest_pos_or_tf is not None else root
        else:
            cb = dom_parent

        node.cb_chain = [node] if cb is None else (cb.cb_chain + [node])

        has_tf = len(node.transform) > 0
        next_tf = node if has_tf else nearest_tf
        next_pos_or_tf = node if (node.position != "static" or has_tf) else nearest_pos_or_tf

        for child in node.children:
            _walk(
                child,
                is_root=False,
                dom_parent=node,
                nearest_pos_or_tf=next_pos_or_tf,
                nearest_tf=next_tf,
                parent_dir=node.effective_direction,
                parent_vis=node.effective_visibility,
                parent_pe=node.effective_pointer_events,
            )

    _walk(
        root,
        is_root=True,
        dom_parent=None,
        nearest_pos_or_tf=None,
        nearest_tf=None,
        parent_dir="ltr",
        parent_vis="visible",
        parent_pe="auto",
    )


def creates_stacking_context(node: ElementNode) -> bool:
    """Return True if node establishes a CSS 2.1 Appendix E stacking context."""
    if node.is_root:
        return True
    if node.position != "static" and node.z_index is not None:
        return True
    if node.opacity < 1.0:
        return True
    if len(node.transform) > 0:
        return True
    if node.isolation == "isolate":
        return True
    return False


def _stacking_context_z(node: ElementNode) -> int:
    if node.position != "static" and node.z_index is not None:
        return int(node.z_index)
    return 0


def collect_paint_nodes(root: ElementNode) -> List[ElementNode]:
    """Build exact CSS 2.1 Appendix E bottom-to-top paint order."""
    if root.display == "none":
        return []

    def _paint_sc(sc_root: ElementNode) -> List[ElementNode]:
        neg_scs: List[Tuple[int, int, ElementNode]] = []
        layer3_static: List[ElementNode] = []
        layer6_entries: List[List[ElementNode]] = []
        pos_scs: List[Tuple[int, int, ElementNode]] = []

        def _collect(parent: ElementNode, normal_bucket: List[ElementNode]) -> None:
            for child in parent.children:
                if child.display == "none":
                    continue
                if creates_stacking_context(child):
                    z = _stacking_context_z(child)
                    if z < 0:
                        neg_scs.append((z, child.dom_order, child))
                    elif z > 0:
                        pos_scs.append((z, child.dom_order, child))
                    else:
                        layer6_entries.append(_paint_sc(child))
                elif child.position != "static":
                    pseudo_bucket: List[ElementNode] = [child]
                    layer6_entries.append(pseudo_bucket)
                    _collect(child, pseudo_bucket)
                else:
                    normal_bucket.append(child)
                    _collect(child, normal_bucket)

        _collect(sc_root, layer3_static)

        ordered: List[ElementNode] = [sc_root]
        for _, _, neg_node in sorted(neg_scs, key=lambda item: (item[0], item[1])):
            ordered.extend(_paint_sc(neg_node))
        ordered.extend(layer3_static)
        for entry in layer6_entries:
            ordered.extend(entry)
        for _, _, pos_node in sorted(pos_scs, key=lambda item: (item[0], item[1])):
            ordered.extend(_paint_sc(pos_node))
        return ordered

    return _paint_sc(root)


def test_node_at_point(node: ElementNode, qx: float, qy: float) -> Optional[Tuple[float, float]]:
    """Map viewport point (qx, qy) down node's containing-block chain and test local hit."""
    if node.effective_visibility != "visible" or node.effective_pointer_events != "auto":
        return None

    px, py = qx, qy
    for anc in node.cb_chain[:-1]:
        if anc.inv_matrix is None:
            return None
        alx, aly = mat_apply(anc.inv_matrix, px, py)
        if anc.clips_x and not _in_interval(alx, anc.client_x0, anc.client_x1):
            return None
        if anc.clips_y and not _in_interval(aly, anc.client_y0, anc.client_y1):
            return None
        px = (alx - anc.client_x0) + anc.scroll_origin_x
        py = (aly - anc.client_y0) + anc.scroll_origin_y

    if node.inv_matrix is None:
        return None
    lx, ly = mat_apply(node.inv_matrix, px, py)
    if _in_rect(lx, ly, 0.0, 0.0, node.width, node.height):
        return (lx, ly)
    return None


def hit_test_query(
    paint_nodes: List[ElementNode],
    viewport: Optional[Dict[str, Any]],
    qid: str,
    qx: float,
    qy: float,
) -> Dict[str, Any]:
    """Run reverse-paint-order hit testing for a single query point."""
    if viewport is not None:
        vw = float(viewport.get("width", 0.0))
        vh = float(viewport.get("height", 0.0))
        if not _in_rect(qx, qy, 0.0, 0.0, vw, vh):
            return {
                "query_id": qid,
                "x": _round4(qx),
                "y": _round4(qy),
                "hit_id": None,
                "local_x": None,
                "local_y": None,
                "hit_chain": [],
            }

    hits: List[Tuple[str, float, float]] = []
    for node in reversed(paint_nodes):
        local_pt = test_node_at_point(node, qx, qy)
        if local_pt is not None:
            hits.append((node.id, local_pt[0], local_pt[1]))

    if not hits:
        return {
            "query_id": qid,
            "x": _round4(qx),
            "y": _round4(qy),
            "hit_id": None,
            "local_x": None,
            "local_y": None,
            "hit_chain": [],
        }

    top_id, top_lx, top_ly = hits[0]
    return {
        "query_id": qid,
        "x": _round4(qx),
        "y": _round4(qy),
        "hit_id": top_id,
        "local_x": _round4(top_lx),
        "local_y": _round4(top_ly),
        "hit_chain": [h[0] for h in hits],
    }


def run(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Public entrypoint: execute hit-test queries over a browser layout tree."""
    if not isinstance(payload, dict) or not isinstance(payload.get("root"), dict):
        raise HitTestError("payload must be a dict containing a 'root' node dict")
    root = parse_node(payload["root"])
    resolve_tree(root)
    paint_nodes = collect_paint_nodes(root)
    viewport = payload.get("viewport")
    queries = payload.get("queries") or []

    results: List[Dict[str, Any]] = []
    for idx, q in enumerate(queries):
        qid = str(q.get("id", f"q{idx}"))
        qx = float(q["x"])
        qy = float(q["y"])
        results.append(hit_test_query(paint_nodes, viewport, qid, qx, qy))

    return {
        "status": "ok",
        "paint_order": [n.id for n in paint_nodes],
        "results": results,
    }


def main(argv: List[str]) -> int:
    if len(argv) != 2:
        sys.stderr.write("Usage: python3 engine.py <payload.json>\n")
        return 2
    payload = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(run(payload), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
