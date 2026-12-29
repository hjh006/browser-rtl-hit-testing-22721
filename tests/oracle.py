#!/usr/bin/env python3
"""Independent forward screen-space polygon oracle & invariant verifier (Order #22721 / Bid #93461).

Completely self-contained (zero imports from solution/ or starter/):
1. Forward-transforms each element's 4 border-box rectangle vertices up through
   its containing-block chain (applying transforms, scroll offsets, and
   Sutherland-Hodgman convex polygon clipping in ancestor local space + viewport).
2. Uses exact `fractions.Fraction` arithmetic on rational workloads (dyadic/decimal
   coordinates with 90-deg rotations and 0/45-deg skews) and IEEE-754 float with
   orientation-invariant convex point-in-polygon checks for general angles.
3. Cross-checks candidate inverse-transform hit-test outputs (`hit_id`, `hit_chain`,
   `local_x`, `local_y`, `paint_order`) against both screen-space polygon membership
   and forward round-trip projection error `M_world_from_local(local_x, local_y) == (qx, qy)`.
4. Records structured failure diagnostics: `first_failing_point`, `stacking_order`,
   and `coord_error`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

Num = Union[Fraction, float]
Pt = Tuple[Num, Num]
Mat2D = Tuple[Num, Num, Num, Num, Num, Num]

FLOAT_EPS = 1e-9
SINGULAR_EPS = 1e-12
COORD_TOL = 0.01
CLIP_OVERFLOWS = frozenset({"hidden", "scroll", "auto", "clip"})
SCROLL_OVERFLOWS = frozenset({"hidden", "scroll", "auto"})


def _to_num(value: Any, exact: bool) -> Num:
    if exact:
        if isinstance(value, Fraction):
            return value
        if isinstance(value, int):
            return Fraction(value)
        return Fraction(str(float(value)))
    return float(value)


def _is_exact_workload(payload: Dict[str, Any]) -> bool:
    """Return True if all transforms in payload admit exact rational matrices."""
    def _check_node(raw: Dict[str, Any]) -> bool:
        for op in raw.get("transform") or []:
            kind = str(op.get("type", "")).lower()
            if kind == "rotate":
                deg = float(op.get("deg", 0.0)) % 90.0
                if deg != 0.0:
                    return False
            elif kind == "skew":
                ax = float(op.get("ax", 0.0)) % 180.0
                ay = float(op.get("ay", 0.0)) % 180.0
                if ax not in (0.0, 45.0, 90.0, 135.0) or ay not in (0.0, 45.0, 90.0, 135.0):
                    return False
        return all(_check_node(c) for c in (raw.get("children") or []))

    root = payload.get("root")
    if not isinstance(root, dict):
        return False
    return _check_node(root)


def _mat_id(exact: bool) -> Mat2D:
    z = Fraction(0) if exact else 0.0
    o = Fraction(1) if exact else 1.0
    return (o, z, z, o, z, z)


def _mat_mul(m1: Mat2D, m2: Mat2D) -> Mat2D:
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


def _mat_det(m: Mat2D) -> Num:
    return m[0] * m[3] - m[1] * m[2]


def _mat_is_singular(m: Mat2D, exact: bool) -> bool:
    if not exact and not all(math.isfinite(float(v)) for v in m):
        return True
    det = _mat_det(m)
    if exact:
        return det == 0
    return (not math.isfinite(float(det))) or abs(float(det)) <= SINGULAR_EPS


def _mat_inv(m: Mat2D, exact: bool) -> Optional[Mat2D]:
    if _mat_is_singular(m, exact):
        return None
    a, b, c, d, e, f = m
    det = a * d - b * c
    return (
        d / det,
        -b / det,
        -c / det,
        a / det,
        (c * f - d * e) / det,
        (b * e - a * f) / det,
    )


def _mat_apply(m: Mat2D, pt: Pt) -> Pt:
    a, b, c, d, e, f = m
    x, y = pt
    return (a * x + c * y + e, b * x + d * y + f)


def _tan_exact_or_float(deg: float, exact: bool) -> Optional[Num]:
    rem = deg % 180.0
    if rem == 90.0:
        return None
    if exact:
        if rem == 0.0:
            return Fraction(0)
        if rem == 45.0:
            return Fraction(1)
        if rem == 135.0:
            return Fraction(-1)
    rad = math.radians(deg)
    c = math.cos(rad)
    if abs(c) <= SINGULAR_EPS:
        return None
    return math.sin(rad) / c


def _sin_cos(deg: float, exact: bool) -> Tuple[Num, Num]:
    rem = deg % 360.0
    if rem == 0.0:
        return (_to_num(0, exact), _to_num(1, exact))
    if rem == 90.0:
        return (_to_num(1, exact), _to_num(0, exact))
    if rem == 180.0:
        return (_to_num(0, exact), _to_num(-1, exact))
    if rem == 270.0:
        return (_to_num(-1, exact), _to_num(0, exact))
    rad = math.radians(deg)
    return (math.sin(rad), math.cos(rad))


def _build_local_matrix(raw: Dict[str, Any], width: Num, height: Num, exact: bool) -> Optional[Mat2D]:
    z = _to_num(0, exact)
    o = _to_num(1, exact)
    x = _to_num(raw.get("x", 0.0), exact)
    y = _to_num(raw.get("y", 0.0), exact)
    t_pos: Mat2D = (o, z, z, o, x, y)
    ops = raw.get("transform") or []
    if not ops:
        return t_pos

    cur = _mat_id(exact)
    for op in ops:
        kind = str(op.get("type", "")).lower()
        if kind == "translate":
            tx = _to_num(op.get("tx", 0.0), exact)
            ty = _to_num(op.get("ty", 0.0), exact)
            step: Mat2D = (o, z, z, o, tx, ty)
        elif kind == "scale":
            sx = _to_num(op.get("sx", 1.0), exact)
            sy = _to_num(op.get("sy", op.get("sx", 1.0)), exact)
            step = (sx, z, z, sy, z, z)
        elif kind == "rotate":
            s, c = _sin_cos(float(op.get("deg", 0.0)), exact)
            step = (c, s, -s, c, z, z)
        elif kind == "skew":
            tx = _tan_exact_or_float(float(op.get("ax", 0.0)), exact)
            ty = _tan_exact_or_float(float(op.get("ay", 0.0)), exact)
            if tx is None or ty is None:
                return None
            step = (o, ty, tx, o, z, z)
        elif kind == "matrix":
            vals = op["values"]
            step = (
                _to_num(vals[0], exact),
                _to_num(vals[1], exact),
                _to_num(vals[2], exact),
                _to_num(vals[3], exact),
                _to_num(vals[4], exact),
                _to_num(vals[5], exact),
            )
        else:
            return None
        cur = _mat_mul(cur, step)

    orig_raw = raw.get("transform_origin")
    if isinstance(orig_raw, (list, tuple)) and len(orig_raw) == 2:
        ox = _to_num(orig_raw[0], exact)
        oy = _to_num(orig_raw[1], exact)
    else:
        two = Fraction(2) if exact else 2.0
        ox = width / two
        oy = height / two
    t_to: Mat2D = (o, z, z, o, ox, oy)
    t_from: Mat2D = (o, z, z, o, -ox, -oy)
    return _mat_mul(t_pos, _mat_mul(t_to, _mat_mul(cur, t_from)))


def _clip_poly_halfplane(
    poly: List[Pt],
    axis: int,
    bound: Num,
    keep_ge: bool,
) -> List[Pt]:
    """Sutherland-Hodgman clip against p[axis] >= bound (or <= bound)."""
    if not poly:
        return []

    def _inside(p: Pt) -> bool:
        return p[axis] >= bound if keep_ge else p[axis] <= bound

    def _intersect(a: Pt, b: Pt) -> Pt:
        da = a[axis]
        db = b[axis]
        denom = db - da
        if denom == 0:
            return a
        t = (bound - da) / denom
        if axis == 0:
            return (bound, a[1] + t * (b[1] - a[1]))
        return (a[0] + t * (b[0] - a[0]), bound)

    out: List[Pt] = []
    n = len(poly)
    for i in range(n):
        prev_pt = poly[i - 1]
        curr_pt = poly[i]
        in_prev = _inside(prev_pt)
        in_curr = _inside(curr_pt)
        if in_curr:
            if not in_prev:
                out.append(_intersect(prev_pt, curr_pt))
            out.append(curr_pt)
        elif in_prev:
            out.append(_intersect(prev_pt, curr_pt))
    return out


def _poly_abs_area(poly: Sequence[Pt]) -> Num:
    n = len(poly)
    if n < 3:
        return 0
    acc = poly[0][0] * 0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        acc = acc + (x1 * y2 - x2 * y1)
    return abs(acc) / 2


def _point_in_convex_poly(pt: Pt, poly: Sequence[Pt], exact: bool) -> bool:
    """Orientation-invariant convex polygon inclusion test (supports CW & CCW)."""
    n = len(poly)
    if n < 3:
        return False
    px, py = pt
    eps = Fraction(0) if exact else FLOAT_EPS
    has_pos = False
    has_neg = False
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
        if cross > eps:
            has_pos = True
        elif cross < -eps:
            has_neg = True
        if has_pos and has_neg:
            return False
    return True


def _in_half_open(val: Num, lo: Num, hi: Num, exact: bool) -> bool:
    if exact:
        return hi > lo and lo <= val < hi
    if (float(hi) - float(lo)) <= FLOAT_EPS:
        return False
    return (float(lo) - FLOAT_EPS) <= float(val) < (float(hi) - FLOAT_EPS)


@dataclass
class OracleNode:
    id: str
    width: Num
    height: Num
    position: str
    z_index: Optional[int]
    opacity: float
    isolation: str
    has_transform: bool
    display: str
    dom_order: int
    is_root: bool
    eff_direction: str
    eff_visibility: str
    eff_pointer_events: str
    clips_x: bool
    clips_y: bool
    client_x0: Num
    client_x1: Num
    client_y0: Num
    client_y1: Num
    scroll_origin_x: Num
    scroll_origin_y: Num
    local_to_cb: Optional[Mat2D]
    cb_ancestors: List[OracleNode] = field(default_factory=list)
    children: List[OracleNode] = field(default_factory=list)
    # Forward-computed geometry
    screen_poly: List[Pt] = field(default_factory=list)
    world_from_local: Optional[Mat2D] = None
    local_from_world: Optional[Mat2D] = None
    local_to_anc_local: List[Tuple[OracleNode, Mat2D]] = field(default_factory=list)


def _build_oracle_tree(payload: Dict[str, Any], exact: bool) -> Tuple[Optional[OracleNode], Dict[str, OracleNode]]:
    root_raw = payload["root"]
    by_id: Dict[str, OracleNode] = {}
    counter = [0]
    root_holder: List[Optional[OracleNode]] = [None]
    z = _to_num(0, exact)

    def _build(
        raw: Dict[str, Any],
        is_root: bool,
        dom_parent: Optional[OracleNode],
        nearest_pos_or_tf: Optional[OracleNode],
        nearest_tf: Optional[OracleNode],
        p_dir: str,
        p_vis: str,
        p_pe: str,
    ) -> Optional[OracleNode]:
        disp = str(raw.get("display", "block")).lower()
        if disp == "none":
            return None

        dom_ord = counter[0]
        counter[0] += 1
        w = _to_num(raw.get("width", 0.0), exact)
        h = _to_num(raw.get("height", 0.0), exact)
        eff_dir = p_dir if raw.get("direction") is None else str(raw["direction"]).lower()
        eff_vis = p_vis if raw.get("visibility") is None else str(raw["visibility"]).lower()
        eff_pe = p_pe if raw.get("pointer_events") is None else str(raw["pointer_events"]).lower()

        ov = str(raw.get("overflow", "visible")).lower()
        ov_x = ov if raw.get("overflow_x") is None else str(raw["overflow_x"]).lower()
        ov_y = ov if raw.get("overflow_y") is None else str(raw["overflow_y"]).lower()
        clips_x = ov_x in CLIP_OVERFLOWS
        clips_y = ov_y in CLIP_OVERFLOWS
        scrolls_x = ov_x in SCROLL_OVERFLOWS
        scrolls_y = ov_y in SCROLL_OVERFLOWS

        sb_w = min(max(z, w), max(z, _to_num(raw.get("scrollbar_width", 0.0), exact)))
        sb_h = min(max(z, h), max(z, _to_num(raw.get("scrollbar_height", 0.0), exact)))
        if eff_dir == "rtl":
            cx0, cx1 = sb_w, w
        else:
            cx0, cx1 = z, w - sb_w
        cy0, cy1 = z, h - sb_h
        cw = max(z, cx1 - cx0)
        ch = max(z, cy1 - cy0)

        if scrolls_x:
            sw = cw if raw.get("scroll_width") is None else max(cw, _to_num(raw["scroll_width"], exact))
            max_sx = max(z, sw - cw)
            sl = _to_num(raw.get("scroll_left", 0.0), exact)
            if eff_dir == "rtl":
                clamped_sl = min(z, max(-max_sx, sl))
                sox = max_sx + clamped_sl
            else:
                sox = max(z, min(max_sx, sl))
        else:
            sox = z

        if scrolls_y:
            sh = ch if raw.get("scroll_height") is None else max(ch, _to_num(raw["scroll_height"], exact))
            max_sy = max(z, sh - ch)
            st = _to_num(raw.get("scroll_top", 0.0), exact)
            soy = max(z, min(max_sy, st))
        else:
            soy = z

        pos = str(raw.get("position", "static")).lower()
        z_raw = raw.get("z_index")
        z_idx = None if z_raw is None else int(z_raw)
        has_tf = bool(raw.get("transform"))
        m_local = _build_local_matrix(raw, w, h, exact)

        if is_root:
            cb: Optional[OracleNode] = None
        elif pos == "fixed":
            cb = nearest_tf
        elif pos == "absolute":
            cb = nearest_pos_or_tf if nearest_pos_or_tf is not None else root_holder[0]
        else:
            cb = dom_parent

        cb_anc = [] if cb is None else (cb.cb_ancestors + [cb])
        node = OracleNode(
            id=str(raw["id"]),
            width=w,
            height=h,
            position=pos,
            z_index=z_idx,
            opacity=float(raw.get("opacity", 1.0)),
            isolation=str(raw.get("isolation", "auto")).lower(),
            has_transform=has_tf,
            display=disp,
            dom_order=dom_ord,
            is_root=is_root,
            eff_direction=eff_dir,
            eff_visibility=eff_vis,
            eff_pointer_events=eff_pe,
            clips_x=clips_x,
            clips_y=clips_y,
            client_x0=cx0,
            client_x1=cx1,
            client_y0=cy0,
            client_y1=cy1,
            scroll_origin_x=sox,
            scroll_origin_y=soy,
            local_to_cb=m_local,
            cb_ancestors=cb_anc,
        )
        if is_root:
            root_holder[0] = node
        by_id[node.id] = node

        next_tf = node if has_tf else nearest_tf
        next_pos_or_tf = node if (pos != "static" or has_tf) else nearest_pos_or_tf
        for c_raw in raw.get("children") or []:
            c_node = _build(c_raw, False, node, next_pos_or_tf, next_tf, eff_dir, eff_vis, eff_pe)
            if c_node is not None:
                node.children.append(c_node)
        return node

    root = _build(root_raw, True, None, None, None, "ltr", "visible", "auto")
    if root is None:
        return None, by_id

    viewport = payload.get("viewport")
    vp_bounds: Optional[Tuple[Num, Num]] = None
    if viewport is not None:
        vp_bounds = (_to_num(viewport.get("width", 0.0), exact), _to_num(viewport.get("height", 0.0), exact))

    # Independently forward-transform rectangle vertices into screen space & clip
    o = _to_num(1, exact)
    for node in by_id.values():
        if node.width <= z or node.height <= z or node.local_to_cb is None or _mat_is_singular(node.local_to_cb, exact):
            continue
        poly: List[Pt] = [(z, z), (node.width, z), (node.width, node.height), (z, node.height)]
        poly = [_mat_apply(node.local_to_cb, pt) for pt in poly]
        cum_mat: Mat2D = node.local_to_cb
        anc_maps: List[Tuple[OracleNode, Mat2D]] = []
        valid = True

        for anc in reversed(node.cb_ancestors):
            if anc.local_to_cb is None or _mat_is_singular(anc.local_to_cb, exact):
                valid = False
                break
            shift_x = anc.client_x0 - anc.scroll_origin_x
            shift_y = anc.client_y0 - anc.scroll_origin_y
            t_scroll: Mat2D = (o, z, z, o, shift_x, shift_y)
            poly = [_mat_apply(t_scroll, pt) for pt in poly]
            cum_mat = _mat_mul(t_scroll, cum_mat)
            anc_maps.append((anc, cum_mat))

            if anc.clips_x:
                if anc.client_x1 <= anc.client_x0:
                    valid = False
                    break
                poly = _clip_poly_halfplane(poly, 0, anc.client_x0, True)
                poly = _clip_poly_halfplane(poly, 0, anc.client_x1, False)
            if anc.clips_y:
                if anc.client_y1 <= anc.client_y0:
                    valid = False
                    break
                poly = _clip_poly_halfplane(poly, 1, anc.client_y0, True)
                poly = _clip_poly_halfplane(poly, 1, anc.client_y1, False)
            if len(poly) < 3 or _poly_abs_area(poly) <= (Fraction(0) if exact else FLOAT_EPS * FLOAT_EPS):
                valid = False
                break

            poly = [_mat_apply(anc.local_to_cb, pt) for pt in poly]
            cum_mat = _mat_mul(anc.local_to_cb, cum_mat)

        if valid and vp_bounds is not None:
            vw, vh = vp_bounds
            if vw <= z or vh <= z:
                valid = False
            else:
                poly = _clip_poly_halfplane(poly, 0, z, True)
                poly = _clip_poly_halfplane(poly, 0, vw, False)
                poly = _clip_poly_halfplane(poly, 1, z, True)
                poly = _clip_poly_halfplane(poly, 1, vh, False)
                if len(poly) < 3 or _poly_abs_area(poly) <= (Fraction(0) if exact else FLOAT_EPS * FLOAT_EPS):
                    valid = False

        if valid:
            inv_world = _mat_inv(cum_mat, exact)
            if inv_world is not None:
                node.screen_poly = poly
                node.world_from_local = cum_mat
                node.local_from_world = inv_world
                node.local_to_anc_local = anc_maps

    return root, by_id


def _oracle_is_sc(node: OracleNode) -> bool:
    return (
        node.is_root
        or (node.position != "static" and node.z_index is not None)
        or node.opacity < 1.0
        or node.has_transform
        or node.isolation == "isolate"
    )


def _oracle_paint_order(root: Optional[OracleNode]) -> List[OracleNode]:
    """Independent CSS 2.1 Appendix E stacking-context flattener."""
    if root is None:
        return []

    def _flatten(sc: OracleNode) -> List[OracleNode]:
        neg: List[Tuple[int, int, OracleNode]] = []
        static_flow: List[OracleNode] = []
        layer6: List[List[OracleNode]] = []
        pos: List[Tuple[int, int, OracleNode]] = []

        def _visit(parent: OracleNode, flow_target: List[OracleNode]) -> None:
            for ch in parent.children:
                if _oracle_is_sc(ch):
                    z_eff = int(ch.z_index) if (ch.position != "static" and ch.z_index is not None) else 0
                    if z_eff < 0:
                        neg.append((z_eff, ch.dom_order, ch))
                    elif z_eff > 0:
                        pos.append((z_eff, ch.dom_order, ch))
                    else:
                        layer6.append(_flatten(ch))
                elif ch.position != "static":
                    pseudo: List[OracleNode] = [ch]
                    layer6.append(pseudo)
                    _visit(ch, pseudo)
                else:
                    flow_target.append(ch)
                    _visit(ch, flow_target)

        _visit(sc, static_flow)
        res: List[OracleNode] = [sc]
        for _, _, n in sorted(neg, key=lambda x: (x[0], x[1])):
            res.extend(_flatten(n))
        res.extend(static_flow)
        for grp in layer6:
            res.extend(grp)
        for _, _, n in sorted(pos, key=lambda x: (x[0], x[1])):
            res.extend(_flatten(n))
        return res

    return _flatten(root)


def _oracle_hit_node(
    node: OracleNode,
    qpt: Pt,
    vp_bounds: Optional[Tuple[Num, Num]],
    exact: bool,
) -> Optional[Tuple[float, float]]:
    """Verify hit using forward screen-space polygon + exact half-open ownership."""
    if node.eff_visibility != "visible" or node.eff_pointer_events != "auto":
        return None
    if not node.screen_poly or node.local_from_world is None:
        return None
    z = _to_num(0, exact)
    if vp_bounds is not None:
        if not (_in_half_open(qpt[0], z, vp_bounds[0], exact) and _in_half_open(qpt[1], z, vp_bounds[1], exact)):
            return None

    # Step 1: Forward screen-space clipped polygon containment check
    if not _point_in_convex_poly(qpt, node.screen_poly, exact):
        return None

    # Step 2: Recover exact local coordinate & verify half-open ownership forward
    lx, ly = _mat_apply(node.local_from_world, qpt)
    if not (_in_half_open(lx, z, node.width, exact) and _in_half_open(ly, z, node.height, exact)):
        return None

    for anc, m_to_anc in node.local_to_anc_local:
        alx, aly = _mat_apply(m_to_anc, (lx, ly))
        if anc.clips_x and not _in_half_open(alx, anc.client_x0, anc.client_x1, exact):
            return None
        if anc.clips_y and not _in_half_open(aly, anc.client_y0, anc.client_y1, exact):
            return None

    return (float(lx), float(ly))


def oracle_run(payload: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, OracleNode], bool]:
    """Execute independent forward-polygon oracle on payload."""
    exact = _is_exact_workload(payload)
    root, by_id = _build_oracle_tree(payload, exact)
    paint_nodes = _oracle_paint_order(root)

    viewport = payload.get("viewport")
    vp_bounds: Optional[Tuple[Num, Num]] = None
    if viewport is not None:
        vp_bounds = (_to_num(viewport.get("width", 0.0), exact), _to_num(viewport.get("height", 0.0), exact))

    results: List[Dict[str, Any]] = []
    for idx, q in enumerate(payload.get("queries") or []):
        qid = str(q.get("id", f"q{idx}"))
        qx = _to_num(q["x"], exact)
        qy = _to_num(q["y"], exact)
        hits: List[Tuple[str, float, float]] = []
        for node in reversed(paint_nodes):
            pt = _oracle_hit_node(node, (qx, qy), vp_bounds, exact)
            if pt is not None:
                hits.append((node.id, pt[0], pt[1]))
        if not hits:
            results.append({
                "query_id": qid,
                "x": round(float(qx), 4),
                "y": round(float(qy), 4),
                "hit_id": None,
                "local_x": None,
                "local_y": None,
                "hit_chain": [],
            })
        else:
            top_id, lx, ly = hits[0]
            rlx = round(lx, 4)
            rly = round(ly, 4)
            results.append({
                "query_id": qid,
                "x": round(float(qx), 4),
                "y": round(float(qy), 4),
                "hit_id": top_id,
                "local_x": 0.0 if rlx == 0.0 else rlx,
                "local_y": 0.0 if rly == 0.0 else rly,
                "hit_chain": [h[0] for h in hits],
            })

    return {
        "status": "ok",
        "paint_order": [n.id for n in paint_nodes],
        "results": results,
    }, by_id, exact


def _check_schema(out: Any, payload: Dict[str, Any]) -> List[str]:
    if not isinstance(out, dict):
        return ["B1_SCHEMA:output_not_dict"]
    for key in ("status", "paint_order", "results"):
        if key not in out:
            return [f"B1_SCHEMA:missing_key={key}"]
    if out["status"] != "ok":
        return [f"B1_SCHEMA:status={out['status']}"]
    if not isinstance(out["paint_order"], list):
        return ["B1_SCHEMA:paint_order_not_list"]
    if not isinstance(out["results"], list):
        return ["B1_SCHEMA:results_not_list"]
    exp_n = len(payload.get("queries") or [])
    if len(out["results"]) != exp_n:
        return [f"B1_SCHEMA:results_len={len(out['results'])}!=exp={exp_n}"]
    for idx, r in enumerate(out["results"]):
        if not isinstance(r, dict):
            return [f"B1_SCHEMA:result_{idx}_not_dict"]
        for fld in ("query_id", "x", "y", "hit_id", "local_x", "local_y", "hit_chain"):
            if fld not in r:
                return [f"B1_SCHEMA:result_{idx}_missing_{fld}"]
        if not isinstance(r["hit_chain"], list):
            return [f"B1_SCHEMA:result_{idx}_hit_chain_not_list"]
    return []


def verify_case(
    case_spec: Dict[str, Any],
    candidate_output: Any,
) -> Tuple[bool, List[str], List[str], Dict[str, Any]]:
    """Verify candidate output against independent forward screen-space polygon oracle."""
    payload = case_spec["payload"]
    schema_errs = _check_schema(candidate_output, payload)
    if schema_errs:
        return False, schema_errs, schema_errs, {
            "first_failing_point": None,
            "stacking_order": None,
            "coord_error": None,
        }

    expected, by_id, exact = oracle_run(payload)
    bug_cls = case_spec.get("bug_class", "general")
    blockers: List[str] = []
    diffs: List[str] = []
    first_failing_point: Optional[Dict[str, Any]] = None
    max_coord_error = 0.0

    def _tag(detail: str) -> None:
        if bug_cls == "rtl_scroll":
            blockers.append(f"B2_RTL_SCROLL_MAPPING:{detail}")
        elif bug_cls == "clip_cb":
            blockers.append(f"B3_CLIP_AND_CONTAINMENT:{detail}")
        elif bug_cls == "transform":
            blockers.append(f"B4_AFFINE_TRANSFORM_INVERSION:{detail}")
        elif bug_cls == "stacking":
            blockers.append(f"B5_STACKING_CONTEXT_ORDER:{detail}")
        elif bug_cls == "pointer_vis":
            blockers.append(f"B6_POINTER_AND_VISIBILITY:{detail}")
        else:
            blockers.append(f"B5_STACKING_CONTEXT_ORDER:{detail}")

    # 1. Verify CSS 2.1 Appendix E stacking / paint order
    if candidate_output["paint_order"] != expected["paint_order"]:
        diffs.append(
            f"paint_order: got={candidate_output['paint_order']} exp={expected['paint_order']}"
        )
        blockers.append("B5_STACKING_CONTEXT_ORDER:paint_order")

    # 2. Verify every hit-test query + forward geometric round-trip invariant
    for cr, er in zip(candidate_output["results"], expected["results"]):
        qid = er["query_id"]
        q_failed = False

        if cr["query_id"] != qid:
            diffs.append(f"query_id: got={cr['query_id']} exp={qid}")
            blockers.append(f"B1_SCHEMA:query_id_{qid}")
            q_failed = True

        # Forward screen-space projection check on candidate's claimed local_x/local_y
        cand_hit = cr["hit_id"]
        if cand_hit is not None:
            if cr["local_x"] is None or cr["local_y"] is None:
                diffs.append(f"q[{qid}]: hit_id={cand_hit} missing local_x/local_y")
                blockers.append(f"B1_SCHEMA:missing_local_coords_{qid}")
                q_failed = True
            elif cand_hit in by_id and by_id[cand_hit].world_from_local is not None:
                m_fwd = by_id[cand_hit].world_from_local
                assert m_fwd is not None
                fx, fy = _mat_apply(
                    m_fwd,
                    (_to_num(cr["local_x"], exact), _to_num(cr["local_y"], exact)),
                )
                fwd_err = math.hypot(float(fx) - float(er["x"]), float(fy) - float(er["y"]))
                max_coord_error = max(max_coord_error, round(fwd_err, 6))
                if fwd_err > COORD_TOL:
                    diffs.append(
                        f"q[{qid}]: forward round-trip error={fwd_err:.4f} "
                        f"(fwd=({float(fx):.4f},{float(fy):.4f}) != q=({er['x']},{er['y']}))"
                    )
                    blockers.append(f"B4_AFFINE_TRANSFORM_INVERSION:forward_roundtrip_{qid}")
                    q_failed = True

        if cr["hit_id"] != er["hit_id"]:
            diffs.append(f"q[{qid}].hit_id: got={cr['hit_id']} exp={er['hit_id']}")
            _tag(f"hit_id_{qid}")
            q_failed = True

        if cr["hit_chain"] != er["hit_chain"]:
            diffs.append(f"q[{qid}].hit_chain: got={cr['hit_chain']} exp={er['hit_chain']}")
            _tag(f"hit_chain_{qid}")
            q_failed = True

        if er["hit_id"] is None:
            if cr["local_x"] is not None or cr["local_y"] is not None:
                diffs.append(f"q[{qid}]: expected null local coords on miss")
                blockers.append(f"B1_SCHEMA:non_null_local_on_miss_{qid}")
                q_failed = True
        elif cr["hit_id"] == er["hit_id"] and cr["local_x"] is not None and cr["local_y"] is not None:
            dx = abs(float(cr["local_x"]) - float(er["local_x"]))
            dy = abs(float(cr["local_y"]) - float(er["local_y"]))
            err = math.hypot(dx, dy)
            max_coord_error = max(max_coord_error, round(err, 6))
            if dx > COORD_TOL or dy > COORD_TOL:
                diffs.append(
                    f"q[{qid}].local: got=({cr['local_x']},{cr['local_y']}) "
                    f"exp=({er['local_x']},{er['local_y']}) err={err:.4f}"
                )
                _tag(f"local_coords_{qid}")
                q_failed = True

        if q_failed and first_failing_point is None:
            first_failing_point = {
                "query_id": qid,
                "x": er["x"],
                "y": er["y"],
                "got_hit_id": cr["hit_id"],
                "expected_hit_id": er["hit_id"],
                "got_hit_chain": cr["hit_chain"],
                "expected_hit_chain": er["hit_chain"],
            }

    uniq = list(dict.fromkeys(blockers))
    diag = {
        "exact_rational_oracle": exact,
        "first_failing_point": first_failing_point,
        "stacking_order": {
            "got": candidate_output["paint_order"],
            "expected": expected["paint_order"],
            "matched": candidate_output["paint_order"] == expected["paint_order"],
        },
        "coord_error": round(max_coord_error, 6),
    }
    return (len(diffs) == 0 and len(uniq) == 0), uniq, diffs, diag
