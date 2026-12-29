#!/usr/bin/env python3
"""Browser-engine hit-testing module (Order #22721 / Bid #93461).

Implements deterministic browser-engine hit testing with:
- RTL horizontal scroll mapping (CSSOM negative scroll_left) & scrollbar gutters,
- Nested ancestor overflow/overflow_x/overflow_y clipping & CSS containing blocks,
- 2D affine CSS transform composition, exact matrix inversion & singular rejection,
- CSS 2.1 Appendix E stacking contexts, reverse paint-order hit testing,
  inherited pointer_events/visibility with descendant recovery, and half-open
  [lo, hi) boundary ownership.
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

Matrix2D = Tuple[float, float, float, float, float, float]
IDENTITY_MATRIX: Matrix2D = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

_VALID_DIRECTIONS = frozenset({"ltr", "rtl"})
_VALID_OVERFLOWS = frozenset({"visible", "hidden", "scroll", "auto", "clip"})
_CLIPPING_OVERFLOWS = frozenset({"hidden", "scroll", "auto", "clip"})
_SCROLLABLE_OVERFLOWS = frozenset({"hidden", "scroll", "auto"})
_VALID_POSITIONS = frozenset({"static", "relative", "absolute", "fixed"})
_VALID_ISOLATIONS = frozenset({"auto", "isolate"})
_VALID_POINTER_EVENTS = frozenset({"auto", "none"})
_VALID_VISIBILITIES = frozenset({"visible", "hidden"})


class HitTestError(ValueError):
    """Raised when an input layout payload or transform definition is malformed."""


@dataclass
class ElementNode:
    """Normalized DOM layout box node for hit testing."""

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


def _round4(value: float) -> float:
    rounded = round(float(value), 4)
    return 0.0 if rounded == 0.0 else rounded


def _in_interval(v: float, lo: float, hi: float) -> bool:
    if (hi - lo) <= EPS:
        return False
    return (lo - EPS) <= v < (hi - EPS)


def _in_rect(x: float, y: float, x0: float, y0: float, x1: float, y1: float) -> bool:
    return _in_interval(x, x0, x1) and _in_interval(y, y0, y1)


def _to_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or value is None:
        raise HitTestError(f"{field_name} must be a number, got {value!r}")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise HitTestError(f"{field_name} must be a number, got {value!r}") from exc


def _to_optional_int(value: Any, field_name: str) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool):
        raise HitTestError(f"{field_name} must be an int or null, got {value!r}")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise HitTestError(f"{field_name} must be an int or null, got {value!r}")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise HitTestError(f"{field_name} must be an int or null, got {value!r}") from exc


def _normalize_enum(value: Any, valid: frozenset[str], field_name: str) -> str:
    if not isinstance(value, str):
        raise HitTestError(f"{field_name} must be a string, got {value!r}")
    norm = value.lower()
    if norm not in valid:
        raise HitTestError(f"unsupported {field_name}: {value!r}")
    return norm


def _mat_mul(m1: Matrix2D, m2: Matrix2D) -> Matrix2D:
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


def _mat_apply(m: Matrix2D, x: float, y: float) -> Tuple[float, float]:
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def _mat_invert(m: Matrix2D) -> Optional[Matrix2D]:
    a, b, c, d, e, f = m
    if not all(math.isfinite(v) for v in m):
        return None
    det = a * d - b * c
    if not math.isfinite(det) or abs(det) <= SINGULAR_EPS:
        return None
    inv: Matrix2D = (
        d / det,
        -b / det,
        -c / det,
        a / det,
        (c * f - d * e) / det,
        (b * e - a * f) / det,
    )
    if not all(math.isfinite(v) for v in inv):
        return None
    return inv


def _op_to_matrix(op: Any) -> Tuple[Optional[Matrix2D], bool]:
    """Validate a single transform op dict and convert it to (matrix, is_singular)."""
    if not isinstance(op, dict):
        raise HitTestError(f"transform operation must be a dict, got {type(op).__name__}")
    raw_type = op.get("type")
    if not isinstance(raw_type, str):
        raise HitTestError(f"transform operation missing valid 'type': {op!r}")
    op_type = raw_type.lower()

    if op_type == "translate":
        tx = 0.0 if "tx" not in op else _to_float(op["tx"], "translate.tx")
        ty = 0.0 if "ty" not in op else _to_float(op["ty"], "translate.ty")
        if not (math.isfinite(tx) and math.isfinite(ty)):
            return None, True
        return (1.0, 0.0, 0.0, 1.0, tx, ty), False

    if op_type == "scale":
        if "sx" not in op:
            raise HitTestError("scale transform requires 'sx'")
        sx = _to_float(op["sx"], "scale.sx")
        if "sy" not in op or op["sy"] is None:
            sy = sx
        else:
            sy = _to_float(op["sy"], "scale.sy")
        if not (math.isfinite(sx) and math.isfinite(sy)):
            return None, True
        return (sx, 0.0, 0.0, sy, 0.0, 0.0), False

    if op_type == "rotate":
        if "deg" not in op:
            raise HitTestError("rotate transform requires 'deg'")
        deg = _to_float(op["deg"], "rotate.deg")
        if not math.isfinite(deg):
            return None, True
        rad = math.radians(deg % 360.0)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)
        return (cos_a, sin_a, -sin_a, cos_a, 0.0, 0.0), False

    if op_type == "skew":
        ax = 0.0 if "ax" not in op else _to_float(op["ax"], "skew.ax")
        ay = 0.0 if "ay" not in op else _to_float(op["ay"], "skew.ay")
        if not (math.isfinite(ax) and math.isfinite(ay)):
            return None, True
        rad_x = math.radians(ax % 360.0)
        rad_y = math.radians(ay % 360.0)
        if abs(math.cos(rad_x)) <= SINGULAR_EPS or abs(math.cos(rad_y)) <= SINGULAR_EPS:
            return None, True
        return (1.0, math.tan(rad_y), math.tan(rad_x), 1.0, 0.0, 0.0), False

    if op_type == "matrix":
        values = op.get("values")
        if not isinstance(values, (list, tuple)) or len(values) != 6:
            raise HitTestError("matrix transform requires 'values' with exactly 6 numbers")
        a = _to_float(values[0], "matrix.values[0]")
        b = _to_float(values[1], "matrix.values[1]")
        c = _to_float(values[2], "matrix.values[2]")
        d = _to_float(values[3], "matrix.values[3]")
        e = _to_float(values[4], "matrix.values[4]")
        f = _to_float(values[5], "matrix.values[5]")
        mat: Matrix2D = (a, b, c, d, e, f)
        if not all(math.isfinite(v) for v in mat):
            return None, True
        return mat, False

    raise HitTestError(f"unsupported transform type: {raw_type!r}")


def _copy_transform_op(op: Dict[str, Any]) -> Dict[str, Any]:
    copied = dict(op)
    if isinstance(copied.get("values"), (list, tuple)):
        copied["values"] = list(copied["values"])
    return copied


def _build_local_to_cb_inverse(node: ElementNode) -> Optional[Matrix2D]:
    """Compose M_local_to_cb = T(x, y) * T(ox, oy) * M_T * T(-ox, -oy) and invert."""
    if not isinstance(node.transform, list):
        raise HitTestError("node.transform must be a list")

    # Validate every transform op even if an earlier op is singular.
    any_singular = False
    composed: Matrix2D = IDENTITY_MATRIX
    for op in node.transform:
        op_mat, is_singular = _op_to_matrix(op)
        if is_singular or op_mat is None:
            any_singular = True
        elif not any_singular:
            composed = _mat_mul(composed, op_mat)

    if any_singular:
        return None

    if not (math.isfinite(node.x) and math.isfinite(node.y)):
        return None

    if not node.transform:
        return (1.0, 0.0, 0.0, 1.0, -node.x, -node.y)

    if node.transform_origin is not None:
        ox, oy = node.transform_origin
    else:
        ox, oy = (node.width / 2.0, node.height / 2.0)

    if not (math.isfinite(ox) and math.isfinite(oy)):
        return None

    m = _mat_mul((1.0, 0.0, 0.0, 1.0, node.x + ox, node.y + oy), composed)
    m = _mat_mul(m, (1.0, 0.0, 0.0, 1.0, -ox, -oy))
    return _mat_invert(m)


def parse_node(raw: Dict[str, Any]) -> ElementNode:
    """Parse a raw JSON element dictionary into an ElementNode tree."""
    if not isinstance(raw, dict):
        raise HitTestError(f"element node must be a dict, got {type(raw).__name__}")
    if "id" not in raw or raw["id"] is None:
        raise HitTestError("element node must contain a non-null 'id'")

    origin_raw = raw.get("transform_origin")
    origin: Optional[Tuple[float, float]] = None
    if origin_raw is not None:
        if not isinstance(origin_raw, (list, tuple)) or len(origin_raw) != 2:
            raise HitTestError("transform_origin must be a 2-element list/tuple or null")
        origin = (
            _to_float(origin_raw[0], "transform_origin[0]"),
            _to_float(origin_raw[1], "transform_origin[1]"),
        )

    z_val = _to_optional_int(raw.get("z_index"), "z_index")

    sw_raw = raw.get("scroll_width")
    sh_raw = raw.get("scroll_height")
    scroll_width = None if sw_raw is None else _to_float(sw_raw, "scroll_width")
    scroll_height = None if sh_raw is None else _to_float(sh_raw, "scroll_height")

    transforms_raw = raw.get("transform")
    if transforms_raw is None:
        transforms: List[Dict[str, Any]] = []
    elif isinstance(transforms_raw, list):
        transforms = []
        for op in transforms_raw:
            _op_to_matrix(op)
            transforms.append(_copy_transform_op(op))
    else:
        raise HitTestError("transform must be a list or null")

    dir_raw = raw.get("direction")
    direction = None if dir_raw is None else _normalize_enum(dir_raw, _VALID_DIRECTIONS, "direction")

    overflow = _normalize_enum(raw.get("overflow", "visible"), _VALID_OVERFLOWS, "overflow")
    ox_raw = raw.get("overflow_x")
    oy_raw = raw.get("overflow_y")
    overflow_x = None if ox_raw is None else _normalize_enum(ox_raw, _VALID_OVERFLOWS, "overflow_x")
    overflow_y = None if oy_raw is None else _normalize_enum(oy_raw, _VALID_OVERFLOWS, "overflow_y")

    position = _normalize_enum(raw.get("position", "static"), _VALID_POSITIONS, "position")
    isolation = _normalize_enum(raw.get("isolation", "auto"), _VALID_ISOLATIONS, "isolation")

    pe_raw = raw.get("pointer_events")
    pointer_events = None if pe_raw is None else _normalize_enum(pe_raw, _VALID_POINTER_EVENTS, "pointer_events")

    vis_raw = raw.get("visibility")
    visibility = None if vis_raw is None else _normalize_enum(vis_raw, _VALID_VISIBILITIES, "visibility")

    display_raw = raw.get("display", "block")
    if not isinstance(display_raw, str):
        raise HitTestError(f"display must be a string, got {display_raw!r}")
    display = display_raw.lower()

    children_raw = raw.get("children")
    if children_raw is None:
        children: List[ElementNode] = []
    elif isinstance(children_raw, list):
        children = [parse_node(c) for c in children_raw]
    else:
        raise HitTestError("children must be a list or null")

    return ElementNode(
        id=str(raw["id"]),
        x=_to_float(raw.get("x", 0.0), "x"),
        y=_to_float(raw.get("y", 0.0), "y"),
        width=_to_float(raw.get("width", 0.0), "width"),
        height=_to_float(raw.get("height", 0.0), "height"),
        direction=direction,
        overflow=overflow,
        overflow_x=overflow_x,
        overflow_y=overflow_y,
        scroll_width=scroll_width,
        scroll_height=scroll_height,
        scroll_left=_to_float(raw.get("scroll_left", 0.0), "scroll_left"),
        scroll_top=_to_float(raw.get("scroll_top", 0.0), "scroll_top"),
        scrollbar_width=_to_float(raw.get("scrollbar_width", 0.0), "scrollbar_width"),
        scrollbar_height=_to_float(raw.get("scrollbar_height", 0.0), "scrollbar_height"),
        position=position,
        z_index=z_val,
        opacity=_to_float(raw.get("opacity", 1.0), "opacity"),
        isolation=isolation,
        transform=transforms,
        transform_origin=origin,
        pointer_events=pointer_events,
        visibility=visibility,
        display=display,
        children=children,
    )


@dataclass(slots=True)
class _RenderNode:
    dom_order: int
    node: ElementNode
    cb_index: Optional[int]
    children: List[int]
    position: str
    hittable: bool
    is_sc: bool
    effective_z: int
    width: float
    height: float
    client_x0: float
    client_x1: float
    client_y0: float
    client_y1: float
    clips_x: bool
    clips_y: bool
    scroll_origin_x: float
    scroll_origin_y: float
    m_inv: Optional[Matrix2D]


class _PreparedTree:
    """Precomputed containing blocks, inverse transforms, scroll metrics, and paint order."""

    def __init__(self, root: ElementNode) -> None:
        self.nodes: List[_RenderNode] = []
        self.paint_order_indices: List[int] = []
        self.paint_order: List[str] = []

        if str(root.display).lower() == "none":
            return

        # Iterative DOM pre-order traversal to build _RenderNode list.
        # Because every node's containing block is either None or a strict DOM ancestor,
        # DOM pre-order is guaranteed to be a topological order of containing blocks.
        stack: List[Tuple[ElementNode, Optional[int], Optional[int], Optional[int], str, str, str]] = [
            (root, None, None, None, "ltr", "auto", "visible")
        ]

        while stack:
            node, parent_idx, nearest_abs_cb, nearest_fixed_cb, parent_dir, parent_pe, parent_vis = stack.pop()

            if str(node.display).lower() == "none":
                continue

            idx = len(self.nodes)
            if parent_idx is not None:
                self.nodes[parent_idx].children.append(idx)

            eff_dir = (
                _normalize_enum(node.direction, _VALID_DIRECTIONS, "direction")
                if node.direction is not None
                else parent_dir
            )
            eff_pe = (
                _normalize_enum(node.pointer_events, _VALID_POINTER_EVENTS, "pointer_events")
                if node.pointer_events is not None
                else parent_pe
            )
            eff_vis = (
                _normalize_enum(node.visibility, _VALID_VISIBILITIES, "visibility")
                if node.visibility is not None
                else parent_vis
            )
            position = _normalize_enum(node.position, _VALID_POSITIONS, "position")
            isolation = _normalize_enum(node.isolation, _VALID_ISOLATIONS, "isolation")
            overflow = _normalize_enum(node.overflow, _VALID_OVERFLOWS, "overflow")
            eff_ox = (
                _normalize_enum(node.overflow_x, _VALID_OVERFLOWS, "overflow_x")
                if node.overflow_x is not None
                else overflow
            )
            eff_oy = (
                _normalize_enum(node.overflow_y, _VALID_OVERFLOWS, "overflow_y")
                if node.overflow_y is not None
                else overflow
            )

            # Resolve containing block per CSS 2.1 + CSS Transforms Level 1.
            if parent_idx is None:
                cb_index: Optional[int] = None
            elif position in ("static", "relative"):
                cb_index = parent_idx
            elif position == "absolute":
                cb_index = nearest_abs_cb if nearest_abs_cb is not None else 0
            else:  # position == "fixed"
                cb_index = nearest_fixed_cb

            # Client box & scrollbar gutter placement (RTL left gutter, LTR right gutter).
            width = float(node.width)
            height = float(node.height)
            sb_w = min(max(0.0, width), max(0.0, float(node.scrollbar_width)))
            sb_h = min(max(0.0, height), max(0.0, float(node.scrollbar_height)))

            if eff_dir == "rtl":
                client_x0 = sb_w
                client_x1 = width
            else:
                client_x0 = 0.0
                client_x1 = width - sb_w
            client_y0 = 0.0
            client_y1 = height - sb_h

            client_w = max(0.0, client_x1 - client_x0)
            client_h = max(0.0, client_y1 - client_y0)

            clips_x = eff_ox in _CLIPPING_OVERFLOWS
            clips_y = eff_oy in _CLIPPING_OVERFLOWS
            scrolls_x = eff_ox in _SCROLLABLE_OVERFLOWS
            scrolls_y = eff_oy in _SCROLLABLE_OVERFLOWS

            if scrolls_x:
                raw_sw = client_w if node.scroll_width is None else float(node.scroll_width)
                eff_sw = max(client_w, raw_sw)
                max_scroll_x = max(0.0, eff_sw - client_w)
                if eff_dir == "rtl":
                    clamped_sl = max(-max_scroll_x, min(0.0, float(node.scroll_left)))
                    scroll_origin_x = max_scroll_x + clamped_sl
                else:
                    clamped_sl = max(0.0, min(max_scroll_x, float(node.scroll_left)))
                    scroll_origin_x = clamped_sl
            else:
                scroll_origin_x = 0.0

            if scrolls_y:
                raw_sh = client_h if node.scroll_height is None else float(node.scroll_height)
                eff_sh = max(client_h, raw_sh)
                max_scroll_y = max(0.0, eff_sh - client_h)
                scroll_origin_y = max(0.0, min(max_scroll_y, float(node.scroll_top)))
            else:
                scroll_origin_y = 0.0

            m_inv = _build_local_to_cb_inverse(node)
            has_transform = len(node.transform) > 0

            # Stacking context triggers (CSS 2.1 Appendix E + opacity/transform/isolation).
            is_sc = (
                (parent_idx is None)
                or (position != "static" and node.z_index is not None)
                or (float(node.opacity) < 1.0)
                or has_transform
                or (isolation == "isolate")
            )
            effective_z = (
                int(node.z_index) if (position != "static" and node.z_index is not None) else 0
            )
            hittable = (eff_vis != "hidden") and (eff_pe != "none")

            self.nodes.append(
                _RenderNode(
                    dom_order=idx,
                    node=node,
                    cb_index=cb_index,
                    children=[],
                    position=position,
                    hittable=hittable,
                    is_sc=is_sc,
                    effective_z=effective_z,
                    width=width,
                    height=height,
                    client_x0=client_x0,
                    client_x1=client_x1,
                    client_y0=client_y0,
                    client_y1=client_y1,
                    clips_x=clips_x,
                    clips_y=clips_y,
                    scroll_origin_x=scroll_origin_x,
                    scroll_origin_y=scroll_origin_y,
                    m_inv=m_inv,
                )
            )

            next_abs_cb = idx if (position != "static" or has_transform) else nearest_abs_cb
            next_fixed_cb = idx if has_transform else nearest_fixed_cb

            for child in reversed(node.children):
                stack.append((child, idx, next_abs_cb, next_fixed_cb, eff_dir, eff_pe, eff_vis))

        self._build_paint_order()

    def _build_paint_order(self) -> None:
        if not self.nodes:
            return

        nodes = self.nodes
        out: List[int] = []

        def _paint_pseudo_inflow(root_idx: int) -> None:
            pstack = [root_idx]
            while pstack:
                cur = pstack.pop()
                out.append(cur)
                for child_idx in reversed(nodes[cur].children):
                    child = nodes[child_idx]
                    if child.is_sc or child.position != "static":
                        continue
                    pstack.append(child_idx)

        def _paint_sc(sc_idx: int) -> None:
            # 1. Stacking context root itself.
            out.append(sc_idx)

            neg_scs: List[Tuple[int, int, int]] = []
            pos_scs: List[Tuple[int, int, int]] = []
            inflow_static: List[int] = []
            layer6: List[int] = []

            cstack: List[Tuple[int, bool]] = [(c, False) for c in reversed(nodes[sc_idx].children)]
            while cstack:
                idx, inside_pos_non_sc = cstack.pop()
                rn = nodes[idx]
                if rn.is_sc:
                    z = rn.effective_z
                    if z < 0:
                        neg_scs.append((z, rn.dom_order, idx))
                    elif z > 0:
                        pos_scs.append((z, rn.dom_order, idx))
                    else:
                        layer6.append(idx)
                    continue

                if rn.position != "static":
                    layer6.append(idx)
                    for child_idx in reversed(rn.children):
                        cstack.append((child_idx, True))
                    continue

                if not inside_pos_non_sc:
                    inflow_static.append(idx)
                for child_idx in reversed(rn.children):
                    cstack.append((child_idx, inside_pos_non_sc))

            # 2. Child stacking contexts with z < 0, sorted by (z, dom_order).
            neg_scs.sort()
            for _, _, idx in neg_scs:
                _paint_sc(idx)

            # 3. In-flow non-positioned, non-SC descendants in DOM pre-order.
            out.extend(inflow_static)

            # 4. Layer 6 (in DOM pre-order): z == 0 SCs and positioned non-SCs.
            for idx in layer6:
                if nodes[idx].is_sc:
                    _paint_sc(idx)
                else:
                    _paint_pseudo_inflow(idx)

            # 5. Child stacking contexts with z > 0, sorted by (z, dom_order).
            pos_scs.sort()
            for _, _, idx in pos_scs:
                _paint_sc(idx)

        _paint_sc(0)
        self.paint_order_indices = out
        self.paint_order = [nodes[idx].node.id for idx in out]

    def hit_test(
        self,
        viewport_bounds: Optional[Tuple[float, float]],
        qid: str,
        qx: float,
        qy: float,
    ) -> Dict[str, Any]:
        if viewport_bounds is not None:
            vw, vh = viewport_bounds
            if not (math.isfinite(vw) and math.isfinite(vh)) or not _in_rect(qx, qy, 0.0, 0.0, vw, vh):
                return _miss_result(qid, qx, qy)

        if not self.nodes or not (math.isfinite(qx) and math.isfinite(qy)):
            return _miss_result(qid, qx, qy)

        n = len(self.nodes)
        local_pts: List[Optional[Tuple[float, float]]] = [None] * n
        content_pts: List[Optional[Tuple[float, float]]] = [None] * n

        # Single topological pass over CB DAG (DOM pre-order) computing local & content points.
        for idx, rn in enumerate(self.nodes):
            if rn.cb_index is None:
                px, py = qx, qy
            else:
                parent_pt = content_pts[rn.cb_index]
                if parent_pt is None:
                    continue
                px, py = parent_pt

            if rn.m_inv is None:
                continue

            lx, ly = _mat_apply(rn.m_inv, px, py)
            if not (math.isfinite(lx) and math.isfinite(ly)):
                continue
            local_pts[idx] = (lx, ly)

            if rn.clips_x and not _in_interval(lx, rn.client_x0, rn.client_x1):
                continue
            if rn.clips_y and not _in_interval(ly, rn.client_y0, rn.client_y1):
                continue

            cx = (lx - rn.client_x0) + rn.scroll_origin_x
            cy = (ly - rn.client_y0) + rn.scroll_origin_y
            if math.isfinite(cx) and math.isfinite(cy):
                content_pts[idx] = (cx, cy)

        # Evaluate hit targets in exact reverse paint_order (top-to-bottom).
        hit_chain: List[str] = []
        top_local: Optional[Tuple[float, float]] = None

        for idx in reversed(self.paint_order_indices):
            rn = self.nodes[idx]
            if not rn.hittable:
                continue
            pt = local_pts[idx]
            if pt is None:
                continue
            lx, ly = pt
            if _in_rect(lx, ly, 0.0, 0.0, rn.width, rn.height):
                if top_local is None:
                    top_local = (lx, ly)
                hit_chain.append(rn.node.id)

        if not hit_chain or top_local is None:
            return _miss_result(qid, qx, qy)

        return {
            "query_id": qid,
            "x": _round4(qx),
            "y": _round4(qy),
            "hit_id": hit_chain[0],
            "local_x": _round4(top_local[0]),
            "local_y": _round4(top_local[1]),
            "hit_chain": hit_chain,
        }


def _miss_result(qid: str, qx: float, qy: float) -> Dict[str, Any]:
    return {
        "query_id": qid,
        "x": _round4(qx),
        "y": _round4(qy),
        "hit_id": None,
        "local_x": None,
        "local_y": None,
        "hit_chain": [],
    }


def _parse_viewport(viewport: Any) -> Optional[Tuple[float, float]]:
    if viewport is None:
        return None
    if not isinstance(viewport, dict):
        raise HitTestError("viewport must be a dict or null")
    vw = _to_float(viewport.get("width", 0.0), "viewport.width")
    vh = _to_float(viewport.get("height", 0.0), "viewport.height")
    return (vw, vh)


def collect_paint_order(root: ElementNode) -> List[str]:
    """Return all non-display:none element IDs in bottom-to-top CSS 2.1 Appendix E paint order."""
    return _PreparedTree(root).paint_order


def hit_test_query(
    root: ElementNode,
    viewport: Optional[Dict[str, Any]],
    qid: str,
    qx: float,
    qy: float,
) -> Dict[str, Any]:
    """Run a single hit-test query against the layout tree."""
    viewport_bounds = _parse_viewport(viewport)
    prepared = _PreparedTree(root)
    return prepared.hit_test(viewport_bounds, qid, qx, qy)


def run(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Public entrypoint: execute hit-test queries over a browser layout tree."""
    if not isinstance(payload, dict) or not isinstance(payload.get("root"), dict):
        raise HitTestError("payload must be a dict containing a 'root' node dict")

    viewport_bounds = _parse_viewport(payload.get("viewport"))
    root = parse_node(payload["root"])

    queries_raw = payload.get("queries")
    if queries_raw is None:
        queries: List[Any] = []
    elif isinstance(queries_raw, list):
        queries = queries_raw
    else:
        raise HitTestError("queries must be a list or null")

    prepared = _PreparedTree(root)
    results: List[Dict[str, Any]] = []
    for idx, q in enumerate(queries):
        if not isinstance(q, dict):
            raise HitTestError(f"query at index {idx} must be a dict")
        if "x" not in q or "y" not in q:
            raise HitTestError(f"query at index {idx} must contain 'x' and 'y'")
        qid = f"q{idx}" if q.get("id") is None else str(q["id"])
        qx = _to_float(q["x"], f"queries[{idx}].x")
        qy = _to_float(q["y"], f"queries[{idx}].y")
        results.append(prepared.hit_test(viewport_bounds, qid, qx, qy))

    return {
        "status": "ok",
        "paint_order": list(prepared.paint_order),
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
